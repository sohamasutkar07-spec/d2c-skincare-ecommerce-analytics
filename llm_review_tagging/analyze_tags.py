"""
Step 3: summarise the LLM tags, build the 50-review hand-check sheet, and
compare the irritation share with the project's 35.44% skin-irritation finding.

    python llm_review_tagging/analyze_tags.py

First run writes outputs/hand_check_50.csv. Fill in the human_sentiment,
human_theme and human_irritation columns yourself, save, and run again:
the script then reports how often the LLM agreed with you.
"""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
RETURNS = HERE.parent / "data" / "Returns.csv"
BASELINE = 35.44  # % of return records citing skin irritation (sql/05, Q2)


def pct(x) -> float:
    return round(100 * float(x), 2)


def main():
    reviews = pd.read_csv(HERE / "data" / "review_sample_494.csv", dtype={"review_id": str})
    tags = pd.read_csv(OUT / "llm_tags.csv", dtype={"review_id": str})
    df = reviews.merge(tags, on="review_id", how="inner")
    print(f"Tagged reviews: {len(df)} of {len(reviews)}\n")

    # 1. Theme and sentiment mix
    themes = df["primary_theme"].value_counts().rename("reviews").to_frame()
    themes["share_%"] = (themes["reviews"] / len(df) * 100).round(2)
    themes.to_csv(OUT / "theme_summary.csv")
    print("Primary theme, all reviews:\n", themes.to_string(), "\n")

    # Star rating vs LLM sentiment: a cheap sanity check on the tagging
    star_bucket = pd.cut(df["rating"], [0, 2, 3, 5], labels=["negative", "neutral", "positive"])
    agree = (star_bucket.astype(str) == df["sentiment"]).mean()
    print(f"LLM sentiment matches star bucket (1-2 neg, 3 neutral, 4-5 pos): {pct(agree)}%\n")

    # 2. Comparison with the 35.44% return finding
    neg = df[df["rating"] <= 2]
    neg_themes = neg["primary_theme"].value_counts().rename("reviews").to_frame()
    neg_themes["share_%"] = (neg_themes["reviews"] / len(neg) * 100).round(2)
    neg_themes.to_csv(OUT / "negative_review_themes.csv")
    irr_primary = pct((neg["primary_theme"] == "skin_irritation").mean())
    irr_any_neg = pct(neg["mentions_irritation"].mean())
    irr_any_all = pct(df["mentions_irritation"].mean())
    returns = pd.read_csv(RETURNS)
    check = pct((returns["return_reason"] == "Skin irritation").mean())
    comparison = pd.DataFrame([
        ["Project returns: share citing skin irritation", len(returns), check],
        ["Sephora 1-2 star reviews: irritation is main theme", len(neg), irr_primary],
        ["Sephora 1-2 star reviews: mention any irritation", len(neg), irr_any_neg],
        ["Sephora all reviews: mention any irritation", len(df), irr_any_all],
    ], columns=["measure", "base_count", "share_%"])
    comparison.to_csv(OUT / "irritation_comparison.csv", index=False)
    print("Negative (1-2 star) review themes:\n", neg_themes.to_string(), "\n")
    print("Irritation comparison:\n", comparison.to_string(index=False))
    assert abs(check - BASELINE) < 0.01, "Returns.csv no longer gives 35.44%"

    # 3. Hand check of 50 reviews
    sheet = OUT / "hand_check_50.csv"
    if not sheet.exists():
        hc = df.sample(n=50, random_state=7)[["review_id", "rating", "title", "text",
                                              "sentiment", "primary_theme", "mentions_irritation"]]
        hc = hc.rename(columns={"sentiment": "llm_sentiment", "primary_theme": "llm_theme",
                                "mentions_irritation": "llm_irritation"})
        hc[["human_sentiment", "human_theme", "human_irritation"]] = ""
        hc.to_csv(sheet, index=False)
        print(f"\nWrote {sheet.relative_to(HERE.parent)}: fill the human_* columns and re-run.")
    else:
        hc = pd.read_csv(sheet, dtype=str).dropna(subset=["human_theme"])
        if len(hc):
            lower = lambda s: s.str.strip().str.lower()
            print(f"\nHand check on {len(hc)} reviews:")
            print(f"  sentiment agreement:  {pct((lower(hc.llm_sentiment) == lower(hc.human_sentiment)).mean())}%")
            print(f"  theme agreement:      {pct((lower(hc.llm_theme) == lower(hc.human_theme)).mean())}%")
            print(f"  irritation agreement: {pct((lower(hc.llm_irritation) == lower(hc.human_irritation)).mean())}%")


if __name__ == "__main__":
    main()
