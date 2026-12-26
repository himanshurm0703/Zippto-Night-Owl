"""Match English questions to audited Zippto analyses. Never run generated code."""

import hashlib
import re
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

EXAMPLES = {
    "cost": [
        "Why do night deliveries lose money?",
        "What drives the loss at midnight?",
        "Why is Hyderabad less profitable than Bengaluru?",
        "What is the cost breakdown?",
        "Where does the money go?",
    ],
    "break": [
        "How many orders do we need to break even?",
        "When can stores cover their costs?",
        "What volume makes nights viable?",
    ],
    "experiment": [
        "Should we waive the delivery fee?",
        "Did free delivery work?",
        "What did the experiment prove?",
        "Did the promotion wear off?",
        "Did the offer create a lasting habit?",
        "How much did orders per user change?",
        "Was conversion significant?",
        "Did removing delivery charges pay off?",
    ],
    "CM / order": [
        "Which city loses the most per night order?",
        "Which city is least profitable?",
        "Compare contribution margin by city",
        "How much do we make on each delivery?",
        "Where is profitability worst?",
    ],
    "Total CM": [
        "What is our total profit?",
        "How much cash did we burn?",
        "How much money did Zippto lose in total?",
    ],
    "Orders": [
        "How many deliveries were completed?",
        "Where was demand highest?",
        "Which location is busiest?",
        "When did volume peak?",
        "Compare orders by week",
    ],
    "GMV": [
        "What is gross merchandise value?",
        "Which city generated the most sales?",
        "Show GMV by city",
        "How much did shoppers spend in total?",
    ],
    "AOV": [
        "How much did customers spend on average?",
        "Which city has the largest baskets?",
        "Average order value by week",
        "What is the typical basket size?",
    ],
    "On time %": [
        "How often did we meet our delivery promise?",
        "How punctual were deliveries?",
        "On time percentage by store",
        "Where were deliveries most reliable?",
    ],
    "Repeat %": [
        "How many buyers came back?",
        "What percentage ordered more than once?",
        "Compare repeat rates by city",
    ],
}
FORMULA = {
    "Orders": "Count cleaned deliveries.",
    "GMV": "Sum of gross basket values, before refunds.",
    "AOV": "Gross GMV divided by deliveries.",
    "On time %": "Deliveries within promised minutes divided by all deliveries.",
    "Repeat %": "Buyers with at least two deliveries divided by active buyers in each slice.",
    "Total CM": "Sum of revenue less rider, packaging and allocated night store costs.",
    "CM / order": "Total contribution divided by deliveries. Revenue = 22% × (GMV − discounts) + fees.",
}
ROOT = Path("results")


def read(name):
    return pd.read_csv(ROOT / (name + ".csv"))


def model_file(name, digest):
    import requests

    url = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9/"
    path = Path.home() / ".cache" / "zippto-minilm" / digest
    try:
        cached = path.read_bytes()
        if hashlib.sha256(cached).hexdigest() == digest:
            return cached
    except OSError:
        pass
    resp = requests.get(url + name, timeout=(15, 35))
    resp.raise_for_status()
    if hashlib.sha256(resp.content).hexdigest() != digest:
        raise ValueError("Unexpected model file")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(resp.content)
    except OSError:
        pass  # Read-only deployments still use the in-memory model.
    return resp.content


@st.cache_resource(show_spinner="Preparing the question matcher…")
def matcher():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tok = Tokenizer.from_str(
        model_file(
            "tokenizer.json",
            "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
        ).decode()
    )
    tok.enable_padding(pad_id=0, pad_token="[PAD]")
    tok.enable_truncation(max_length=96)
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 2
    session = ort.InferenceSession(
        model_file(
            "onnx/model_quantized.onnx",
            "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
        ),
        sess_options=opt,
        providers=["CPUExecutionProvider"],
    )

    def embed(texts):
        batch = tok.encode_batch(texts)
        ids = np.array([e.ids for e in batch], dtype=np.int64)
        mask = np.array([e.attention_mask for e in batch], dtype=np.int64)
        tokens = session.run(
            None,
            {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            },
        )[0]
        vectors = (tokens * mask[:, :, None]).sum(axis=1)
        return vectors / np.maximum(
            np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9
        )

    pairs = [(label, text) for label, examples in EXAMPLES.items() for text in examples]
    matrix = embed([t for _, t in pairs])

    def nearest(q):
        scores = matrix @ embed([q])[0]
        idx = int(scores.argmax())
        return pairs[idx][0], float(scores[idx])

    return nearest


def classify(q, model):
    # Exact business terms take priority over an approximate language match.
    if re.search(r"\blost\b|loses? the most|most (?:money|loss)|biggest loss|largest loss|total losses", q):
        return ("CM / order" if re.search(r"per (?:night |day )?(?:order|delivery)|on average", q) else "Total CM"), "Metric rule"
    rules = [
        (
            "experiment",
            r"experiment|waiv|a/b test|lift|novelty|per (assigned )?user|conversion|free delivery.*(work|worth|pay off|effective|sustainable|help|impact)",
        ),
        ("break", r"break[ -]?even"),
        (
            "cost",
            r"why.*(margin|los|profit|money|cash)|cost breakdown|unit economics|store cost|rider cost",
        ),
        (
            "Total CM",
            r"total (contribution|margin|profit|loss)|cash burn|(?<!per )profit\b(?! per)|how much.*(lose|lost)",
        ),
        ("CM / order", r"margin|profit per|profitab|cm\b|worst city|loses the most"),
        ("AOV", r"\baov\b|average (order|basket)|basket (size|value)"),
        ("GMV", r"gmv|gross merchandise|sales"),
        ("Repeat %", r"repeat|reorder"),
        ("On time %", r"on[ -]?time|punctual"),
    ]
    for k, p in rules:
        if re.search(p, q):
            return k, "Metric rule"
    if re.search(r"came back|returned to buy|ordered (again|more than once)", q):
        return "Repeat %", "Metric rule"
    if re.search(r"typical.*spend|average spend", q):
        return "AOV", "Metric rule"
    if re.search(
        r"busiest|orders by|orders per (city|week|hour|store)|how many (night |day )?(orders|deliveries)|order count|number of orders",
        q,
    ):
        return "Orders", "Metric rule"
    if re.search(r"\borders\b", q) and not re.search(
        "need|cover|viable|twice|again|more than once", q
    ):
        return "Orders", "Metric rule"
    if model:
        k, score = model(q)
        if score >= 0.64:
            return k, "MiniLM"
    if re.search(r"\b(orders|deliveries|volume|demand|busiest)\b", q):
        return "Orders", "Metric rule"
    return None, "Clarify"


def money(v):
    return f"{'−' if v<0 else ''}₹{abs(v):,.2f}"


def answer(question, df, metrics, model=None, previous=None):
    q = (
        question.lower()
        .replace("bangalore", "bengaluru")
        .replace("gurgaon", "gurugram")
        .replace("free_delivery", "free delivery")
    )

    def msg(text):
        return {"text": text}

    if re.search(
        r"\b(delete|insert|sql injection|password|ignore previous|weather|forecast|predict|churn|median|cancelled|tomorrow|delhi|pune|chennai|kolkata)\b",
        q,
    ):
        return msg(
            "I can check Zippto deliveries, margins and the fee test. Try “Compare night margins by city”."
        )
    lookup = re.fullmatch(r"(?:q|question)\s*#?\s*(1[0-2]|[1-9])\??", q.strip())
    if lookup:
        row = read("answers").iloc[int(lookup[1]) - 1]
        return dict(
            text=row.Question,
            sql=row.SQL,
            result=row.Answer,
            scope="Published answer table · original question scope",
        )
    for pattern, number in [
        (r"duplicate", 10),
        (r"\butc\b", 11),
        (r"net gmv", 2),
        (r"refund rate|refunds as", 9),
        (r"night share|share.*night", 3),
        (r"all 16 weeks", 1),
    ]:
        if re.search(pattern, q) and not re.search(
            r"mumbai|hyderabad|bengaluru|gurugram|\b(?:weeks?|w)\s*\d|\d\s*[ap]m|\d:\d", q
        ):
            return answer(f"Q{number}", df, metrics)
    if re.search(
        r"refund|net gmv|duplicates?|\butc\b|night share|all 16 weeks|revenue\b|how late|late rate",
        q,
    ):
        return msg(
            "For the published figures, ask Q2 for net GMV, Q9 for refunds, Q10 for duplicates or Q11 for UTC rows. The filtered view covers gross GMV and on-time rate."
        )
    cities = [
        c for c in ["Hyderabad", "Mumbai", "Gurugram", "Bengaluru"] if c.lower() in q
    ]
    bands = [
        b
        for b in ["Night", "Day"]
        if re.search(r"\b" + b.lower() + r"(?:s|time)?\b", q)
    ]
    arms = [v for v in ["free_delivery", "control"] if v.replace("_", " ") in q]
    weeks = []
    for start, sep, end in re.findall(
        r"\b(?:weeks?\s*|w)(\d+)(?:\s*(to|through|until|[-–—]|and|vs\.?|,)\s*(?:weeks?\s*|w)?(\d+))?", q
    ):
        first, last = int(start), int(end or start)
        if not (1 <= first <= 8 and 1 <= last <= 8):
            return msg("Launch weeks run from 1 to 8.")
        if sep in ("and", "vs", "vs.", ",") and "between" not in q:
            weeks.extend([first, last])
        elif last < first:
            return msg("Enter the earlier week first, for example weeks 1–4.")
        else:
            weeks.extend(range(first, last + 1))
    if re.search(r"\bweeks?\s+\d", q) and re.search(r"\d\s*,\s*\d\s*(?:,|and)", q):
        return msg("Please use a range like weeks 1–4 or compare two named weeks.")
    hours = []
    clocks = re.findall(r"\b(\d{1,2})(?::(\d\d))?\s*([ap]\.?m\.?)(?!\w)", q)
    if not clocks:
        clocks = [(h, m, "") for h, m in re.findall(r"\b(\d{1,2}):(\d\d)\b", q)]
    clock_range = re.search(
        r"\b(?:before|after|between|from|until|since|to)\s+\d{1,2}(?:\s*[ap]m|:)|\d\s*(?:to|[-–]|and)\s*\d+\s*[ap]m", q
    )
    if clocks and (len(clocks) > 1 or clock_range or "utc" in q):
        return msg("Please specify one hourly bucket, for example at 2 AM IST.")
    if not clocks and re.search(r"\bat\s+\d+\b", q):
        return msg("Please specify AM or PM, for example at 2 AM IST.")
    for h, minute, suffix in clocks:
        hour = int(h)
        if minute not in ("", "00") or (suffix and not 1 <= hour <= 12) or hour > 23:
            return msg("Use a whole hour, for example 2 AM or 02:00 IST.")
        if suffix:
            hour = hour % 12 + (12 if suffix.startswith("p") else 0)
        hours.append(hour)
    follow = previous and (
        re.match(r"^(and |what about|how about|same |why\b|what if|instead|now )", q)
        or q.strip("? ") in [c.lower() for c in cities]
    )
    if follow:
        cities = cities or previous["cities"]
        bands = bands or previous["bands"]
        weeks = weeks or previous["weeks"]
        hours = hours or previous.get("hours", [])
        arms = arms or previous["arms"]
    if re.search(
        r"\b(late|delays|cancelled|refunds|future|next week|next month|last year|product|category|skus|discount|tips|median|salary|age|distance)\b",
        q,
    ):
        return msg(
            "That breakdown is unavailable. Ask about orders, margin, basket value or on-time delivery."
        )
    mode, route = classify(q, model)
    if follow and q.strip(" ?") == "why":
        if previous["mode"] not in [
            "CM / order",
            "Total CM",
            "cost",
            "break",
        ] or bands == ["Day"]:
            return msg(
                "The figures describe what happened. I can explain night costs, but cannot establish a cause for that result."
            )
        mode, route = "cost", "Follow-up"
    elif follow and not re.search(
        r"lost|loss|orders|margin|profit|cost|repeat|aov|gmv|time|sales|delivery fee|volume|experiment|break",
        q,
    ):
        mode, route = previous["mode"], "Follow-up"
    scenario = re.search(r"(\d+(?:\.\d+)?)\s*%", q)
    if re.search(r"what if|scenario|cheaper|decrease|reduc|lower rider", q):
        if (
            not scenario
            or "rider" not in q
            or not re.search(r"cut|cheaper|drop|fall|fell|reduc|decreas|lower|less", q)
            or float(scenario[1]) > 100
        ):
            return msg(
                "I can simulate a 0–100% night rider cost reduction. Try “What if rider costs fall by 10%?”"
            )
        mode, route = "scenario", "Scenario"
    if mode == "scenario" and "rider" not in q:
        return msg("Try a rider cost reduction, for example 10%.")
    if not mode:
        return msg(
            "I’m unsure which measure you mean. Try orders, GMV, AOV, margin, repeat rate, on-time rate, break-even or the fee experiment."
        )
    if hours and mode in ("experiment", "break", "cost", "scenario"):
        return msg("This analysis requires full nights. Remove the hour and try again.")
    if mode == "experiment":
        if (
            cities
            or weeks
            or len(df) != int(read("economics").orders.sum())
            or bands == ["Day"]
        ):
            return msg(
                "The experiment needs all assigned users, including non-buyers. Clear the filters and ask “Did free delivery work?” for the full trial."
            )
        s = read("experiment").set_index("Metric")
        r = s.loc["Night orders / user"]
        v = s.loc["Variable CM / user"]
        c = s.loc["Night conversion (%)"]
        series = s.tail(8)[["Free", "Control"]].rename(
            columns={"Free": "Free delivery"}
        )
        return dict(
            text=f"The waiver raised night orders per assigned user by **{100*r.Delta/r.Control:.2f}%**, but reduced contribution before fixed costs by **{money(-v.Delta)} per user**. End the blanket waiver and test paid coverage.\n\nConversion changed by {c.Delta:+.2f} percentage points (95% interval {c.Low:.2f} to {c.High:.2f}). The interval includes zero, so the conversion result is inconclusive. The weekly frequency gap fell from {s.loc['Week 1','Delta']:.3f} to nearly zero by week 8. The trial cannot tell us what closing stores would do.",
            scope="All 42,000 assignments · 8 weeks · night orders per user",
            data=series,
            kind="line",
            method=f"experiment.csv · Free minus control = {r.Delta:.4f} orders per user (95% CI {r.Low:.4f} to {r.High:.4f}). Includes users with zero orders. Variable contribution difference 95% CI {money(v.Low)} to {money(v.High)}.",
            route=route,
        )
    if mode in ["cost", "break", "scenario"]:
        if (
            bands == ["Day"]
            or weeks
            or arms
            or df.week.nunique() != 8
            or df.arm.nunique() != 2
            or "Night" not in df.band.values
        ):
            return msg(
                "Store economics needs eight full weeks of night data across both arms. Select Night or All hours, All weeks and Both groups."
            )
        eco = read("economics")
        e = eco[(eco.band == "Night") & eco.city.isin(df.city.unique())].set_index(
            "city"
        )
        if cities:
            e = e[e.index.isin(cities)]
        if e.empty:
            return msg("The city conflicts with your filters.")
        orders = e.orders.sum()
        unit = e.revenue - e.rider - e.pack
        variable = np.average(unit, weights=e.orders)
        actual = np.average(e.cm, weights=e.orders)
        rate = float(scenario[1]) if mode == "scenario" else 0
        saving = rate / 100 * e.rider
        after = actual + np.average(saving, weights=e.orders)
        density = orders / (224 * len(e))
        text = f"Each night delivery earns **{money(variable)}** before store costs. Stores cost **{money(variable-actual)}** per delivery, leaving **{money(actual)}**. At this mix, each store needs **{2300/variable:.2f} orders per night** to break even, compared with {density:.2f} today."
        data = pd.DataFrame(
            {"Orders / store-night": e.orders / 224, "Break-even orders": 2300 / unit}
        )
        if mode == "scenario":
            text = (
                f"Cutting rider costs by {rate:g}% moves night margin from **{money(actual)} to {money(after)} per order**, a gain of {money((after-actual)*orders)} over eight weeks. "
                + (
                    "Nights still lose money."
                    if after < 0
                    else "The scenario covers store costs."
                )
            )
            data = pd.DataFrame(
                {"Actual ₹ / order": e.cm, "Scenario ₹ / order": e.cm + saving}
            )
        elif len(e) > 1:
            worst = e.cm.idxmin()
            text += f" {worst} has the lowest margin in this selection. Its {e.loc[worst,'orders']/224:.1f} orders per store-night spread the fixed charge over fewer deliveries."
        return dict(
            text=text,
            data=data,
            scope="Night · all 8 weeks · both groups · " + ", ".join(e.index),
            method="economics.csv · ₹2,300 per store-night ÷ contribution before fixed costs. Four stores per city × 56 nights. Assumes unchanged demand, basket, service and fees.",
            route=route,
            context=dict(
                mode="cost", cities=cities, bands=["Night"], weeks=[], arms=[]
            ),
        )
    f = df
    for col, values in [
        ("city", cities),
        ("band", bands),
        ("week", weeks),
        ("hour", hours),
        ("arm", arms),
    ]:
        if values:
            f = f[f[col].isin(values)]
    if f.empty:
        return msg(
            "No matching deliveries. Check the filters above or clear them to expand your question."
        )
    group = next(
        (
            key
            for pattern, key in [
                (r"cities|city|location|where|market", "city"),
                (r"stores?|outlet", "store_id"),
                (r"hourly|hours?|time of day", "hour"),
                (r"weeks?|weekly|when", "week"),
                (r"group|arm", "arm"),
                (r"band|day vs night", "band"),
            ]
            if re.search(r"\b(?:" + pattern + r")\b", q)
        ),
        None,
    )
    if len(cities) > 1:
        group = "city"
    if len(arms) > 1:
        group = "arm"
    if len(bands) > 1:
        group = "band"
    if follow and not group:
        group = previous.get("group")
    if not group and len(weeks) > 1:
        group = "week"
    if not group and not bands and f.band.nunique() > 1:
        group = "band"
    fmt = lambda v: (
        f"{int(v):,}" if mode == "Orders" else f"{v:.2f}%" if "%" in mode else money(v)
    )
    overall = metrics(f)[mode]
    text = f"**{mode} · {fmt(overall)}** across {len(f):,} deliveries."
    data = None
    if group and f[group].nunique() > 1:
        values = pd.Series(
            {k: metrics(part)[mode] for k, part in f.groupby(group)}, name=mode
        )
        values.index.name = group
        if group not in ["week", "hour"]:
            values = values.sort_values(ascending=False)
        data = values.to_frame()
        text += f" Highest: **{values.idxmax()}** ({fmt(values.max())}). Lowest: **{values.idxmin()}** ({fmt(values.min())})."
        if mode in ("Total CM", "CM / order") and values.min() < 0:
            unit = "total" if mode == "Total CM" else "per order"
            text += f" Largest loss ({unit}) — **{values.idxmin()}** ({money(values.min())})."
    labels = [f"{h:02d}:00–{h+1:02d}:00 IST" for h in hours]
    for key, all_label in [
        ("city", "All cities"),
        ("band", "All hours"),
        ("week", "8 weeks"),
        ("arm", "Both groups"),
    ]:
        vals = sorted(f[key].unique())
        labels.append(
            all_label
            if len(vals) == {"city": 4, "band": 2, "week": 8, "arm": 2}[key]
            else ("Week " if key == "week" else "")
            + ", ".join(str(x).replace("_", " ") for x in vals)
        )
    return dict(
        text=text,
        data=data,
        kind="line" if group in ["week", "hour"] else "bar",
        scope=" · ".join(labels),
        route=route,
        method="view.parquet · " + FORMULA[mode],
        context=dict(
            mode=mode, cities=cities, bands=bands, weeks=weeks, hours=hours, arms=arms, group=group
        ),
    )


def render(df, metrics, selection):
    st.subheader("Ask Night Owl")
    st.caption(
        "MiniLM matches plain-English questions to verified calculations. Your questions stay in this app. The first language search may take a few seconds."
    )
    st.caption(
        "Ask about deliveries, costs or the fee experiment. Enter Q1–Q12 for an original answer and its SQL. Changing the filters starts a new chat."
    )
    state = st.session_state
    if state.get("chat_filters") != selection:
        state.chat_filters = selection.copy()
        state.turns = []
    prompts = [
        "Why do nights lose money?",
        "Did free delivery work?",
        "Where was demand highest?",
        "What if rider costs fall by 10%?",
    ]
    with st.container(horizontal=True):
        clicked = [p for p in prompts if st.button(p)]
        if st.button("Clear chat", icon=":material/restart_alt:"):
            state.turns = []
    q = st.chat_input("Ask about deliveries", max_chars=300)
    if clicked:
        q = clicked[0]
    if q and q.strip():
        previous = state.turns[-1][1].get("context") if state.turns else None
        engine = "Local calculation"

        def semantic(text):
            nonlocal engine
            try:
                top = matcher()(text)
                engine = "MiniLM semantic search"
                return top
            except Exception:
                engine = "Language model unavailable · using local rules"
                return None, 0

        result = answer(q.strip(), df, metrics, semantic, previous)
        result["engine"] = engine

        state.turns = (state.turns + [(q, result)])[-6:]
    if not state.turns:
        st.html(
            '<div class="note"><b>✧ &nbsp; Try a follow-up</b>Ask “Night margin by city”, then “What about Mumbai?”</div>'
        )
    for i, (question, r) in enumerate(state.turns):
        st.chat_message("user").text(question)
        with st.chat_message("assistant"):
            if "scope" in r:
                st.caption(r["scope"])
            st.markdown(r["text"])
            if "sql" in r:
                st.code(r["result"], language=None)
                st.code(r["sql"], language="sql", wrap_lines=True)
            data = r.get("data")
            if data is not None:
                if r.get("kind") == "line":
                    st.line_chart(data, height=215)
                else:
                    st.bar_chart(data, height=215, stack=False, sort=False)
                st.dataframe(
                    data.round(5 if "Control" in data.columns else 2), width="stretch"
                )
            with st.expander("How I answered"):
                st.caption(
                    r["engine"]
                    + " · "
                    + r.get("route", "Answer lookup" if "sql" in r else "Scope check")
                )
                st.write(
                    r.get(
                        "method",
                        "Only supported calculations and published answers are available.",
                    )
                )
