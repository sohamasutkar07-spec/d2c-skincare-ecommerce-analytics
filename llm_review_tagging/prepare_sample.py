"""
Step 1: build the 494-review sample used for LLM tagging.

Why outside data: the project's own Reviews.csv only has star ratings (no text),
so theme tagging needs real review text. This uses the public
"Sephora Skincare Reviews & Sentiment" dataset by Natasha Messier (MIT licence,
Kaggle; mirrored on Hugging Face). 494 reviews are sampled to match the size of
the project's own review table, restricted to the same face-care categories the
D2C catalogue sells (serums, moisturisers, cleansers, sunscreens, toners, exfoliants).

Run from the repo root:  python llm_review_tagging/prepare_sample.py
"""
from pathlib import Path
import pandas as pd

SRC = ("https://huggingface.co/datasets/haoxianc/natashamessier_sephora-skincare-reviews-and-sentiment"
       "/resolve/main/sephora_data/raw_data/review_data.csv")
HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "review_sample_494.csv"
CATEGORY_PATTERN = r"(?i)serum|moisturi[sz]er|cream|cleanser|face wash|sunscreen|spf|toner|exfoliat"
N, SEED = 494, 42


def main():
    raw = pd.read_csv(SRC)
    print(f"Downloaded {len(raw):,} reviews")
    df = raw.dropna(subset=["text"]).drop_duplicates(subset=["text"]).drop_duplicates(subset=["review_id"])
    df = df[df["item_reviewed"].str.contains(CATEGORY_PATTERN, na=False)]
    df = df[~df["item_reviewed"].str.contains(r"(?i)lip|eye|body|hair", na=False)]
    print(f"Face-care reviews after filtering: {len(df):,}")
    sample = df.sample(n=N, random_state=SEED)
    sample = sample.rename(columns={"rating_value": "rating", "item_reviewed": "product",
                                    "date_published": "review_date"})
    sample = sample[["review_id", "review_date", "product", "rating", "title", "text"]]
    sample["rating"] = sample["rating"].astype(int)
    sample.to_csv(OUT, index=False)
    print(f"Saved {len(sample)} reviews to {OUT.relative_to(HERE.parent)}")
    print(sample["rating"].value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
