# LLM Review Tagging: Theme and Sentiment

**Python | LLM API (Google Gemini or Claude) | structured JSON output**

## Why outside reviews

The project's own `Reviews.csv` holds only star ratings, with no review text, so there is nothing for an LLM to read. To test the 35.44% skin-irritation finding against real customer language, this uses **494 real Sephora face-care reviews** (same count as the project's review table) from the public *Sephora Skincare Reviews & Sentiment* dataset by Natasha Messier (MIT licence, [Kaggle](https://www.kaggle.com/datasets/natashamessier/sephora-skincare-reviews-and-sentiment)). The sample is limited to serums, moisturisers, cleansers, sunscreens, toners and exfoliants to match the D2C catalogue.

## Pipeline

1. `prepare_sample.py` downloads the dataset, filters to face-care products, and samples 494 reviews (seed 42) into `data/review_sample_494.csv`.
2. `tag_reviews.py` sends reviews to the LLM in batches of 20 with a fixed JSON schema. For each review it returns `sentiment` (positive / neutral / negative), one `primary_theme` from 9 fixed labels, and `mentions_irritation` (true/false). Results go to `outputs/llm_tags.csv`. The run in this repo used **Gemini 3.5 Flash-Lite** on the free tier; `--provider claude` uses Claude instead.
3. `analyze_tags.py` builds the summaries, the comparison with 35.44%, and a 50-review hand-check sheet.

## Results

**Sanity check:** the LLM's sentiment agreed with the star rating bucket (1-2 negative, 3 neutral, 4-5 positive) for **95.95%** of reviews.

**Main theme, all 494 reviews** (`outputs/theme_summary.csv`): positive results 44.1%, texture/feel 17.0%, **skin irritation 14.0%**, scent 7.7%, price/value 7.1%, not effective 4.1%, packaging 3.6%.

**Comparison with the 35.44% finding** (`outputs/irritation_comparison.csv`):

| Measure | Base | Share |
|---|---:|---:|
| D2C project: return records citing skin irritation | 79 returns | **35.44%** |
| Sephora 1-2 star reviews: irritation is the main theme | 120 reviews | **46.67%** |
| Sephora 1-2 star reviews: mention any irritation | 120 reviews | 50.83% |
| Sephora all reviews: mention any irritation | 494 reviews | 17.41% |

**Takeaway:** among unhappy skincare customers in real reviews, skin irritation is also the number one complaint, and by a wider margin (about 47% of negative reviews vs 35% of returns). That supports treating irritation as the top customer-experience risk for a skincare D2C brand and backs the original recommendation of a formulation review. Irritation rarely shows up in positive reviews, so it is concentrated in the customers who are most likely to return a product.

**Caveats:** these are different populations (Sephora reviewers vs a synthetic D2C brand's returns), so this is a benchmark, not a like-for-like test. Negative reviews are only a proxy for returns.

## Hand check (50 reviews)

`outputs/hand_check_50.csv` holds 50 randomly chosen reviews with the LLM's labels. Fill in `human_sentiment`, `human_theme` and `human_irritation`, then run `python llm_review_tagging/analyze_tags.py` again to get the agreement rates.

## Run it

```bash
pip install pandas google-genai anthropic
python llm_review_tagging/prepare_sample.py
export GEMINI_API_KEY=...        # or ANTHROPIC_API_KEY=... and add --provider claude
python llm_review_tagging/tag_reviews.py --provider gemini
python llm_review_tagging/analyze_tags.py
```
Never commit API keys.
