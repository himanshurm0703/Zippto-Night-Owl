<div align="center">

<img src="owl.svg" width="76" alt="Zippto crescent owl">

# Zippto Night Owl

**MIDNIGHT INTELLIGENCE**  ·  India AI Open  /  Data Analyst (Build)

*The city sleeps. The data speaks.*

[![Live dashboard](https://img.shields.io/badge/Open_live_dashboard-BE9BFF?style=for-the-badge&logo=streamlit&logoColor=151632)](https://zippto-night-owl-himanshu.streamlit.app/)
[![CFO memo](https://img.shields.io/badge/CFO_memo_%26_report-25274B?style=for-the-badge)](Report.pdf)
[![SQL](https://img.shields.io/badge/12_SQL_answers-25274B?style=for-the-badge&logo=duckdb&logoColor=FFDD68)](results/answers.csv)

[![Night delivery overview with the midnight skyline, delivery rider, order frequency and margins by city](night-owl-overview.jpg)](https://zippto-night-owl-himanshu.streamlit.app/)

![Python](https://img.shields.io/badge/Python_3.12-191B38?style=flat-square&logo=python&logoColor=FFD86E)
![DuckDB](https://img.shields.io/badge/DuckDB-191B38?style=flat-square&logo=duckdb&logoColor=FFDD68)
![Streamlit](https://img.shields.io/badge/Streamlit-191B38?style=flat-square&logo=streamlit)
![AI](https://img.shields.io/badge/AI-MiniLM-BE9BFF?style=flat-square&labelColor=191B38)

[Decision](#decision)  ·  [A/B test](#experiment)  ·  [Forecast](#forecast)  ·  [Ask Night Owl](#owl)  ·  [SQL](#sql)  ·  [Setup](#setup)

</div>

<a id="decision"></a>

## 🌙 Should Zippto keep delivering after midnight?

**End the blanket delivery-fee waiver. Test paid service first in Bengaluru.** Night buyers came back, but every city lost money after store costs. Bengaluru came closest to breaking even at a loss of ₹1.77 per delivery.

| 16-week deliveries | Night deliveries in 8 launch weeks | Assigned customers | Night contribution |
| :---: | :---: | :---: | :---: |
| **316,981** | **29,343** | **42,000** | **−₹6.32 lakh** |

The pilot ran from **28 September to 22 November 2026**, between midnight and 4 AM IST. Of customers who tried night delivery, **85.72%** ordered again. That repeat rate describes buyers. The experiment below includes everyone assigned to either group, even people who never ordered.

### Where should the next pilot run?

| City | Night deliveries | Contribution per delivery | Recommended action |
| --- | ---: | ---: | --- |
| Bengaluru | 10,070 | −₹1.77 | Test paid delivery at the busiest stores first. |
| Mumbai | 8,973 | −₹9.41 | Compare peak hours with the full four-hour shift. |
| Gurugram | 5,239 | −₹50.65 | Review staffing costs before extending coverage. |
| Hyderabad | 5,061 | −₹52.14 | Pause expansion and test a smaller delivery area. |

These [city averages](results/economics.csv) combine both fee groups. A paid-only pilot would show whether order volume can cover staffing after the offer ends.

<a id="experiment"></a>

## 🧪 What did free delivery buy?

For every 1,000 assigned customers, the waiver generated approximately **97 additional night orders** over eight weeks. The lost fees outweighed the additional contribution from those orders.

| Metric | ₹25 delivery | Free delivery | Difference |
| --- | ---: | ---: | ---: |
| Night orders per assigned customer | 0.6501 | 0.7467 | **+14.85%** |
| Ordered at least once at night | 21.18% | 21.53% | +0.35 percentage points |
| Average night basket | ₹474.54 | ₹475.54 | +₹0.99 |
| Contribution per assigned customer before fixed costs | ₹40.30 | ₹27.82 | **−₹12.48** |

Differences use unrounded values. The [95% confidence interval](results/experiment.csv) for the contribution change runs from **−₹14.16 to −₹10.80** per assigned customer. The conversion interval includes zero, so the evidence for attracting new night buyers is weaker.

![Weekly night orders per assigned customer in the free and paid groups](night-owl-experiment.jpg)

The two lines nearly meet in week eight. That makes a longer follow-up worthwhile before assuming the early lift will persist.

<a id="forecast"></a>

## 📈 How many orders should the team plan for?

The [four-week outlook](results/forecast.csv) estimates **3,538 night deliveries per week**, or **14,152** over the four weeks beginning 23 November 2026. The [forecast code](build.py) compares one-, two- and four-week moving averages on the last four observed weeks and chooses the smallest mean absolute error.

Only eight launch weeks were available. Use this as a staffing baseline and revisit it if fees or operating hours change.

<a id="owl"></a>

## 🦉 Ask Night Owl

[Try the live dashboard](https://zippto-night-owl-himanshu.streamlit.app/) and select **Ask the data**. Try these questions in sequence.

- Which city has the lowest night margin?
- What about Mumbai?
- What if rider costs fall by 10%?
- Did free delivery work?
- Q12

The last six exchanges stay in the current Streamlit session. Changing filters clears the conversation. The export at the top covers the filter selection. The answer states its own scope.

**Method.** Direct KPI names, filters and Q1–Q12 use deterministic rules. For paraphrases like “Where was demand highest?”, the app runs [MiniLM](https://huggingface.co/Xenova/all-MiniLM-L6-v2) on the Streamlit server. It compares each question with example sentences using cosine similarity of normalized, mean-pooled text embeddings. The 0.64 cutoff is a heuristic, not a probability. The pinned model and tokenizer are downloaded on first use, checked against known hashes and cached locally. A failed download leaves direct metric rules and SQL lookups available. No customer rows or questions are sent to a model API.

**Limits.** This is a retrieval-based assistant, not an open-ended text generator. It can misinterpret a paraphrase. Check the displayed measure, filters and “How I answered” section. Pandas calculates metrics through the same kpis.py function as Overview. SQL is displayed from the published answer table. No user-supplied code is run. The fee test uses the full randomized population. Scenarios change only night rider cost, keeping demand, prices and coverage fixed. They are illustrations, not predicted savings.

<a id="sql"></a>

## 🔍 From raw orders to 12 SQL answers

[DuckDB queries](questions.sql)  ·  [Results with SQL](results/answers.csv)  ·  [Cleaning log](results/audit.csv)  ·  [Group balance](results/balance.csv)

| Questions | What they measure |
| --- | --- |
| 01–03 | Delivered orders, city-level net GMV and night share |
| 04–06 | Average basket, on-time delivery and contribution per order |
| 07–09 | Lowest city margin, repeat buying and refunds as a share of GMV |
| 10–12 | Duplicate records, UTC timestamps and randomized order-frequency lift |

### 🧹 Checks that changed the analysis

- **Time zones** — The raw data contained 102,224 UTC records. Placement times are normalized before assigning the midnight-to-4 AM window.
- **Duplicates and refunds** — The pipeline removes 3,702 duplicate records, excludes tests and cancellations, and links refunds to the original delivery.
- **Service city** — A buyer-city check flagged 917 records. Store and rider agreement provided a better check for where the delivery happened.
- **Staffing** — Each enabled store-night costs ₹2,300. The full calendar keeps those costs in the calculation even if a shift has no orders.

## 📂 Repository guide

| Files | Purpose |
| --- | --- |
| [Report.pdf](Report.pdf) | CFO decision memo, methodology and answer table |
| [build.py](build.py) · [questions.sql](questions.sql) | Rebuild the analysis and run the 12 queries |
| [results/](results/) | Published metrics, experiment estimates and dashboard extract |
| [app.py](app.py) · [kpis.py](kpis.py) | Streamlit pages and shared metric calculations |
| [night_owl.py](night_owl.py) | Question matching and scenario logic |
| [test_app.py](test_app.py) · [test_chat.py](test_chat.py) | Dashboard and assistant tests |

<a id="setup"></a>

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

---

<div align="center">

**Himanshu Meshram**  ·  India AI Open  ·  Data Analyst (Build)

[GitHub](https://github.com/himanshurm0703)  ·  [Explore Night Owl](https://zippto-night-owl-himanshu.streamlit.app/)  ·  [Read the CFO memo](Report.pdf)

</div>
