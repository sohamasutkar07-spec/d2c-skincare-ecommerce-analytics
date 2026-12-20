"""
Step 2: send every review to an LLM and tag its theme and sentiment.

Default provider is Claude (Anthropic API). A free Google Gemini key also works.
    export ANTHROPIC_API_KEY=...   python llm_review_tagging/tag_reviews.py
    export GEMINI_API_KEY=...      python llm_review_tagging/tag_reviews.py --provider gemini

Reviews go out in batches of 20 with a fixed JSON schema, so every answer is
machine-readable and uses only the allowed theme labels. Results are cached in
outputs/llm_tags.csv; re-running only tags reviews that are still missing.
"""
import argparse
import json
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SAMPLE = HERE / "data" / "review_sample_494.csv"
OUT = HERE / "outputs" / "llm_tags.csv"
BATCH = 20

THEMES = {
    "skin_irritation": "redness, burning, stinging, itching, rash, breakouts or allergic reaction caused by the product",
    "not_effective": "no visible results, did not do what it claimed",
    "texture_feel": "greasy, sticky, heavy, pilling, too thick or thin, absorbs badly (or praise for texture)",
    "scent": "smell or fragrance",
    "packaging": "pump, bottle, leaking, damaged or wasteful packaging",
    "price_value": "too expensive, small size, worth or not worth the money",
    "delivery_service": "shipping, late delivery, wrong item, customer service",
    "positive_results": "clearer, softer, brighter, hydrated skin, or the product worked well",
    "other": "anything that fits none of the above",
}

SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "review_id": {"type": "string"},
                    "sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
                    "primary_theme": {"type": "string", "enum": list(THEMES)},
                    "mentions_irritation": {"type": "boolean"},
                },
                "required": ["review_id", "sentiment", "primary_theme", "mentions_irritation"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}

INSTRUCTIONS = (
    "You label skincare product reviews for an e-commerce analytics project.\n"
    "For each review return:\n"
    "- sentiment: the customer's overall feeling about the product.\n"
    "- primary_theme: the ONE theme the review is mainly about, from this list:\n"
    + "\n".join(f"  - {k}: {v}" for k, v in THEMES.items())
    + "\n- mentions_irritation: true if the review reports any skin reaction to the product "
    "(redness, burning, stinging, itching, rash, breakouts, allergy), even if it is not the main theme.\n"
    "Use the star rating only as a hint; judge from the text. Return one result per review, "
    "using the review_id exactly as given."
)


def build_prompt(rows: pd.DataFrame) -> str:
    items = [{"review_id": str(r.review_id), "stars": int(r.rating),
              "title": "" if pd.isna(r.title) else str(r.title), "text": str(r.text)}
             for r in rows.itertuples()]
    return INSTRUCTIONS + "\n\nReviews (JSON):\n" + json.dumps(items, ensure_ascii=False)


def call_claude(prompt: str) -> list[dict]:
    import anthropic
    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model="claude-opus-5-5",
        max_tokens=16000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Batch stopped early: {resp.stop_reason}")
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text)["results"]


def call_gemini(prompt: str) -> list[dict]:
    from google import genai
    from google.genai import types
    client = genai.Client()  # reads GEMINI_API_KEY
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json",
                                           response_json_schema=SCHEMA),
    )
    return json.loads(resp.text)["results"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["claude", "gemini"], default="claude")
    a = ap.parse_args()
    call = call_claude if a.provider == "claude" else call_gemini

    reviews = pd.read_csv(SAMPLE, dtype={"review_id": str})
    done = pd.read_csv(OUT, dtype={"review_id": str}) if OUT.exists() else pd.DataFrame()
    todo = reviews[~reviews["review_id"].isin(done.get("review_id", []))]
    print(f"{len(done)} already tagged, {len(todo)} to go ({a.provider})")

    for start in range(0, len(todo), BATCH):
        chunk = todo.iloc[start:start + BATCH]
        for attempt in range(5):
            try:
                results = pd.DataFrame(call(build_prompt(chunk)))
                break
            except Exception as e:  # free tiers rate-limit: wait and retry
                if attempt == 4 or "429" not in str(e):
                    raise
                print("  rate limited, waiting 30s")
                time.sleep(30)
        results = results[results["review_id"].isin(chunk["review_id"])]
        results["model"] = a.provider
        done = pd.concat([done, results], ignore_index=True).drop_duplicates("review_id", keep="last")
        done.to_csv(OUT, index=False)
        print(f"  tagged {len(done)}/{len(reviews)}")
        if a.provider == "gemini":
            time.sleep(5)  # stay under the free tier's 15 requests/minute

    missing = set(reviews["review_id"]) - set(done["review_id"])
    print("All reviews tagged." if not missing else f"{len(missing)} still missing; re-run to retry.")


if __name__ == "__main__":
    main()
