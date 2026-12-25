# Zippto Night Owl

**Himanshu Meshram · India AI Open · Data Analyst (Build)**

Should a grocery network stay open after midnight and waive its delivery fee? Across eight launch weeks, 29,343 night deliveries lost ₹631,513.43. The waiver increased frequency by 14.85% while reducing night contribution before fixed charges by ₹12.48 per assigned user. End the blanket waiver and test paid coverage selectively.

[Decision memo and report](Report.pdf) · [12 answers with SQL](results/answers.csv) · [Queries](questions.sql) · [Experiment](results/experiment.csv) · [Cleaning log](results/audit.csv)

## Run locally

Use Python 3.12 from the project root. The dashboard reads the included results without a database or API key. The first semantic question downloads a small pretrained model.

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS or Linux instead: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Reproduce and verify

```bash
python build.py
python test_app.py
python test_chat.py
```

Alternatively run `python build.py path/to/zippto_night_owl_v1.1.zip` to use a local copy. The default command retrieves the [organizer's v1.1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) and checks its SHA-256. The input archive stays out of Git. The report is a fixed version of the v1.1 analysis. The extract uses replacement buyer keys for repeat counting.

1. Pandas reads the seven inputs. Normalize placement times and city before deduplicating. Remove tests and cancellations. Refund amounts follow parent deliveries. Night means [00:00, 04:00) IST from 28 September 2026.
2. Apply hourly rider and packaging charges. Allocate ₹2,300 per enabled store-night using a complete calendar. A zero-order night would be pooled within its store-week. An entirely empty store-week stops the build to avoid silent cost loss. No such nights occurred.
3. DuckDB runs questions.sql against raw, d (all cleaned deliveries), post, nights and users. An independent SQL calculation reconciles aggregate night contribution to within a paisa.
4. SciPy and NumPy compare treatment arms using all 42,000 assignments. The report covers ratio uncertainty, robust covariate adjustment, novelty and limitations. The forecast is a short-history baseline.
5. Streamlit presents the launch period. Choose the filters above the cards on Overview (Night by default), then drill from city to store and hour. Experiment tables deliberately retain all assignments. Open Ask the data to explore the same KPIs conversationally.
6. The Streamlit test exercises all pages, stacked filters and chat. The report contains the one-page CFO memo, AI error and SQL answer table.

## Hosting

Deploy the repository root with Streamlit Community Cloud, Python 3.12 and entry point `app.py`. Keep `results/`, `.streamlit/` and `Report.pdf` in place. Verify the live application in a signed-out browser.

## AI disclosure

ChatGPT assisted with code, diagnostic checks, experiment analysis, documentation and the dashboard. A proposed strict raw customer-city match failed on 917 records. Store and rider agreement provided a better service-city check. See page 2 for the correction and independent reconciliation.


## Ask Night Owl

[Try the live dashboard](https://zippto-night-owl-himanshu.streamlit.app/) and select **Ask the data**. Try these questions in sequence.

- Which city has the lowest night margin?
- What about Mumbai?
- What if rider costs fall by 10%?
- Did free delivery work?
- Q12

The last six exchanges stay in the current Streamlit session. Changing filters clears the conversation. The export at the top covers the filter selection. The answer states its own scope.

**Method.** Direct KPI names, filters and Q1–Q12 use deterministic rules. For paraphrases like “Where was demand highest?”, the app runs [MiniLM](https://huggingface.co/Xenova/all-MiniLM-L6-v2) on the Streamlit server. It compares each question with example sentences using cosine similarity of normalized, mean-pooled text embeddings. The 0.64 cutoff is a heuristic, not a probability. The pinned model and tokenizer are downloaded on first use, checked against known hashes and cached locally. A failed download leaves direct metric rules and SQL lookups available. No customer rows or questions are sent to a model API.

**Limits.** This is a retrieval-based assistant, not an open-ended text generator. It can misinterpret a paraphrase. Check the displayed measure, filters and “How I answered” section. Pandas calculates metrics through the same kpis.py function as Overview. SQL is displayed from the published answer table. No user-supplied code is run. The fee test uses the full randomized population. Scenarios change only night rider cost, keeping demand, prices and coverage fixed. They are illustrations, not predicted savings.
