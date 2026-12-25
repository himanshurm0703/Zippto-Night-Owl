from pathlib import Path
import re
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto • Night Owl", page_icon="🌘", layout="wide")
root = Path("results")


def table(name):
    return pd.read_csv(root / (name + ".csv"))


@st.cache_data
def load():
    return pd.read_parquet(root / "view.parquet")


def metrics(frame):
    buyers = frame.buyer.value_counts()
    return pd.Series(
        {
            "Orders": len(frame),
            "GMV": frame.gmv.sum(),
            "AOV": frame.gmv.mean(),
            "CM / order": frame.cm.mean(),
            "Repeat %": 100 * (buyers >= 2).mean(),
            "On time %": 100 * frame.ontime.mean(),
            "Total CM": frame.cm.sum(),
        }
    )


def breakdown(frame, key):
    return pd.DataFrame(
        {name: metrics(part) for name, part in frame.groupby(key)}
    ).T.rename_axis(key)


def show(data):
    st.dataframe(
        data.style.format("{:,.2f}", subset=data.select_dtypes("float").columns),
        width="stretch",
    )


st.sidebar.title("◒  Night Owl")
st.sidebar.caption("Zippto  /  OPERATIONS RESEARCH")
page = st.sidebar.radio(
    "Workspace",
    [
        "Performance",
        "Unit economics",
        "Fee experiment",
        "12 answers",
        "Quality & AI",
        "Outlook",
        "Ask the data",
    ],
)
st.sidebar.divider()
df = load()
if page in ["Performance", "Ask the data"]:
    st.sidebar.caption("FILTERS  /  Delivered orders")
    for key, label in [
        ("city", "City"),
        ("band", "Hour band"),
        ("week", "Launch week"),
        ("arm", "Experiment group"),
    ]:
        val = st.sidebar.selectbox(label, ["All", *sorted(df[key].unique())])
        if val != "All":
            df = df[df[key] == val]
    if df.empty:
        st.warning("No deliveries match these filters.")
        st.stop()
else:
    st.sidebar.caption("Full study • fixed scope for comparability")
st.sidebar.caption("00:00–03:59 IST  /  Night\n\nWeek 1 starts 28 Sep 2026")
st.sidebar.download_button(
    "Download research report", Path("Report.pdf").read_bytes(), "Report.pdf"
)
st.caption(
    "Zippto   /   NIGHT DELIVERY                                      28 SEP – 22 NOV 2026   •   INR"
)
if page == "Performance":
    st.title("Delivery performance")
    m = metrics(df)
    for col, (name, v) in zip(st.columns(6), m.iloc[:6].items()):
        display = (
            f"{v:,.0f}"
            if name == "Orders"
            else (
                f"{v:.2f}%"
                if "%" in name
                else f"₹{v:,.2f}" if name != "GMV" else f"₹{v/1e5:,.2f}L"
            )
        )
        col.metric(name, display, border=True)
    st.caption(
        "Repeat counts buyers with 2+ deliveries within the current selection. L = lakh. Margin includes allocated store costs."
    )
    a, b = st.columns([3, 2])
    with a:
        st.subheader("Weekly trend")
        choice = st.selectbox("Metric", m.index)
        trend = breakdown(df, "week")[choice]
        if len(trend)>1:
            st.line_chart(trend, color="#087F76", height=230)
        else:
            st.bar_chart(trend, height=230)
    with b:
        st.subheader("Contribution per order")
        st.caption("INR by service city")
        st.bar_chart(breakdown(df, "city")["CM / order"], color="#4A65A1", height=300)
    st.subheader("Drill into operations")
    show(breakdown(df, "city"))
    city = st.selectbox("Select city", sorted(df.city.unique()))
    sub = df[df.city == city]
    show(breakdown(sub, "store_id"))
    store = st.selectbox(
        "Select store for hourly detail", sorted(sub.store_id.unique())
    )
    show(breakdown(sub[sub.store_id == store], "hour"))
    st.download_button(
        "Export weekly KPIs", breakdown(df, "week").to_csv(), "weekly.csv"
    )
elif page == "Unit economics":
    st.title("Where the margin goes")
    st.write(
        "The average night delivery earns ₹48.71 before store costs. Keeping stores open costs ₹70.23 per order."
    )
    eco = table("economics")
    st.caption(
        "Per delivery, INR • revenue = 22% × (GMV − discount) + fee. Adjusted also subtracts 22% of refunds as a sensitivity."
    )
    show(eco.set_index(["city", "band"]))
    st.subheader("What would break even?")
    factor = st.slider("Night volume change (%)", -50, 100, 0, 5)
    e = eco[eco.band == "Night"].set_index("city")
    variable = e.cm + e.fixed
    show(
        pd.DataFrame(
            {
                "Current orders / store-night": e.orders / 224,
                "Break-even orders": 2300 / variable,
                "Scenario CM / order": variable - e.fixed / (1 + factor / 100),
            }
        )
    )
    st.caption(
        "Holds basket, fees, store count and per-order costs constant. Each city has four enabled stores for 56 nights."
    )
elif page == "Fee experiment":
    st.title("More orders, lower contribution")
    st.write(
        "The waiver added 0.0966 night orders per assigned user but reduced contribution before fixed costs by ₹12.48 per user."
    )
    s = table("experiment").set_index("Metric")
    st.line_chart(s.tail(8)[["Control", "Free"]], color=["#4A65A1", "#087F76"])
    st.caption(
        "Weekly night orders per assigned user. Week 8 shows essentially no gap. The late vs early comparison pairs weeks within each user."
    )
    st.dataframe(
        s.style.format("{:.4f}").format({"p": "{:.3g}"}), width="stretch", height=470
    )
    st.caption(
        "Free minus control • 95% pointwise intervals • conversion difference in percentage points. Users with zero orders included. AOV and CM/order are ratios. Shared costs can couple arms."
    )
    st.subheader("Assignment checks")
    st.dataframe(table("balance"), hide_index=True)
    st.write(
        "Split p = 0.341. City mix p = 0.492. Free accounts were 2.95 days younger on average. See the report for adjusted estimates."
    )
elif page == "12 answers":
    st.title("Answers & executable SQL")
    st.caption(
        "Run build.py to register the DuckDB tables. d covers all 16 weeks, post starts at launch and nights is its midnight subset."
    )
    st.download_button(
        "Export answers + queries", (root / "answers.csv").read_bytes(), "answers.csv"
    )
    for title, answer, sql in table("answers").values:
        with st.expander(title, expanded=True):
            st.code(answer, language=None)
            st.code(sql, language="sql", wrap_lines=True)
elif page == "Quality & AI":
    st.title("From raw records to deliveries")
    st.dataframe(table("audit"), hide_index=True, width="stretch")
    st.write(
        "The first three checks overlap. Refunds follow the original order after removing the -R suffix. No refunds were unmatched."
    )
    st.subheader("AI judgment")
    st.write(
        "AI proposed checking every service city against the customer’s home city as a hard rule. That assertion failed on 917 raw rows. Store and rider cities agreed, so the pipeline uses the store for sales and the customer for randomisation checks. A separate SQL calculation verifies night volume and contribution."
    )
elif page == "Outlook":
    st.title("Does the habit carry into daytime?")
    show(table("day").set_index("Night buyer"))
    st.write(
        "Day orders per assigned user over equal eight-week windows. Grouping by actual night use creates selection bias. The randomized daytime gap was +0.033, with a 95% interval from −0.026 to +0.091."
    )
    st.subheader("Four-week night demand")
    st.dataframe(table("forecast"), hide_index=True)
    st.write(
        "Last weekly volume carried forward. Rolling one-step mean absolute error was 55 orders versus 77.5 and 89.1 for two- and four-week averages. Four validation weeks give limited evidence. Assumes unchanged fees and coverage."
    )
else:
    st.title("Ask the data")
    st.caption(
        "Local keyword chat • uses sidebar filters. Try “Compare margin by city”, “Night repeat in Mumbai” or “Orders by week”."
    )

    def answer(q):
        q = q.lower()
        f = df
        for key in ["city", "band", "arm"]:
            hits = [v for v in load()[key].unique() if v.lower().replace("_", " ") in q]
            if hits:
                f = f[f[key].isin(hits)]
        w = re.search(r"week\s+(\d+)", q)
        if w:
            f = f[f.week == int(w[1])]
        if f.empty:
            return "No matching deliveries. Check filters."
        choices = {
            "margin": "CM / order",
            "profit": "Total CM",
            "gmv": "GMV",
            "aov": "AOV",
            "repeat": "Repeat %",
            "on time": "On time %",
            "on-time": "On time %",
            "order": "Orders",
        }
        metric = next((v for k, v in choices.items() if k in q), None)
        if not metric:
            return "Supported metrics include orders, GMV, AOV, margin, profit, repeat and on-time."
        key = next(
            (
                k
                for term, k in [
                    ("city", "city"),
                    ("cities", "city"),
                    ("week", "week"),
                    ("store", "store_id"),
                    ("hour", "hour"),
                    ("group", "arm"),
                    ("band", "band"),
                ]
                if term in q
            ),
            "band",
        )
        return (
            breakdown(f, key)[metric]
            .map(lambda v: f"{v:,.2f}")
            .rename(metric)
            .to_frame()
        )

    for q in st.session_state.get("history", []):
        st.chat_message("user").write(q)
        st.chat_message("assistant").write(answer(q))
    if q := st.chat_input("Ask about deliveries"):
        st.session_state.setdefault("history", []).append(q)
        st.rerun()
