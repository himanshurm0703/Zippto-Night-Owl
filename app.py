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


import base64
import altair as alt

st.html(Path("midnight.css"))
owl = base64.b64encode(Path("owl.svg").read_bytes()).decode()
st.sidebar.html(
    f"""<div class="brand"><img width="62" height="56" alt="" src="data:image/svg+xml;base64,{owl}"><b>Zippto</b>Night Owl</div>"""
)
nav = {
    "Performance": ("home", "Overview"),
    "Unit economics": ("bar_chart", "Unit economics"),
    "Fee experiment": ("science", "Fee experiment"),
    "12 answers": ("table_rows", "12 answers"),
    "Quality & AI": ("verified", "Quality & AI"),
    "Outlook": ("trending_up", "Outlook"),
    "Ask the data": ("chat", "Ask the data"),
}
page = st.sidebar.radio(
    "Workspace",
    list(nav),
    format_func=lambda k: f":material/{nav[k][0]}:  {nav[k][1]}",
    label_visibility="collapsed",
)
st.sidebar.divider()
st.sidebar.download_button(
    "Research report",
    Path("Report.pdf").read_bytes(),
    "Report.pdf",
    icon=":material/download:",
    width="stretch",
)
st.sidebar.caption("Night window · 00:00–04:00 IST  \nWeek 1 starts 28 Sep 2026")
df = load()
if page in ["Performance", "Ask the data"]:
    hero = st.empty()
    bar = st.columns([1, 1, 1, 1.15, 0.87], vertical_alignment="bottom")
    selection = {}
    for i, (key, label, all_label) in enumerate(
        [
            ("city", "City", "All cities"),
            ("band", "Hour band", "All hours"),
            ("week", "Launch week", "All weeks"),
            ("arm", "Experiment group", "Both groups"),
        ]
    ):

        def fmt(v, all_label=all_label, key=key):
            if v == "All":
                return all_label
            return f"Week {v}" if key == "week" else str(v).replace("_", " ").title()

        options = ["All", *sorted(df[key].unique())]
        val = bar[i].selectbox(
            label,
            options,
            index=(
                options.index("Night") if key == "band" and page == "Performance" else 0
            ),
            format_func=fmt,
        )
        selection[key] = val
        if val != "All":
            df = df[df[key] == val]
    if df.empty:
        st.warning("No deliveries match these filters.")
        st.stop()
    band = selection["band"]
    title = (
        {
            "All": "Delivery overview",
            "Night": "Night delivery overview",
            "Day": "Day delivery overview",
        }[band]
        if page == "Performance"
        else "Ask the data"
    )
    span = {"All": "All hours", "Night": "00:00–04:00", "Day": "04:00–24:00"}[band]
    dates = "28 Sep – 22 Nov 2026"
    if selection["week"] != "All":
        start = pd.Timestamp("2026-09-28") + pd.Timedelta(
            weeks=int(selection["week"]) - 1
        )
        dates = f"{start:%d %b} – {start+pd.Timedelta(days=6):%d %b %Y}"
    art = base64.b64encode(Path("skyline.png").read_bytes()).decode()
    hero.html(
        f'<div class="hero"><img alt="" src="data:image/png;base64,{art}"><div><strong>{title}</strong>{dates} &nbsp; • &nbsp; {span} IST</div></div>'
    )
    weekly = breakdown(df, "week")
    bar[-1].download_button(
        "Export",
        weekly.to_csv(),
        "weekly.csv",
        icon=":material/download:",
        type="primary",
        width="stretch",
    )
else:
    st.caption("ZIPPTO   /   NIGHT OWL       •       FULL STUDY     /     INR")
if page == "Performance":
    m = metrics(df)
    with st.container(key="cards"):
        for col, (name, v) in zip(st.columns(6, gap="small"), m.iloc[:6].items()):
            display = (
                f"{v:,.0f}"
                if name == "Orders"
                else (
                    f"{v:.2f}%"
                    if "%" in name
                    else (
                        f"₹{v/1e5:,.2f}L"
                        if name == "GMV"
                        else ("−" if v < 0 else "") + f"₹{abs(v):,.2f}"
                    )
                )
            )
            col.metric(
                {
                    "Orders": (band + " orders" if band != "All" else "Orders"),
                    "AOV": "Avg. order value",
                    "Repeat %": "Repeat rate",
                    "On time %": "On time",
                }.get(name, name),
                display,
            )
    default = band == "Night" and all(
        selection[k] == "All" for k in ["city", "arm", "week"]
    )
    a, b = st.columns([1.12, 1])
    with a, st.container(key="panelTrend"):
        if default:
            st.subheader("Orders per assigned user")
            st.caption("Weekly night orders · includes users with zero purchases")
            trend = (
                table("experiment")
                .tail(8)[["Control", "Free"]]
                .rename(columns={"Free": "Free delivery"})
                .reset_index(drop=True)
            )
            trend["Week"] = ["W" + str(i) for i in range(1, 9)]
            trend = trend.melt("Week", var_name="Group", value_name="Orders")
            chart = (
                alt.Chart(trend)
                .mark_line(
                    point=alt.OverlayMarkDef(filled=True, size=64), strokeWidth=3
                )
                .encode(
                    x=alt.X("Week:O", title=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Orders:Q", title=None, scale=alt.Scale(zero=False)),
                    color=alt.Color(
                        "Group:N",
                        scale=alt.Scale(
                            domain=["Free delivery", "Control"],
                            range=["#C6A0FA", "#81EDC5"],
                        ),
                        legend=alt.Legend(orient="top", title=None),
                    ),
                    tooltip=["Week", "Group", alt.Tooltip("Orders:Q", format=".5f")],
                )
            )
        else:
            st.subheader("Weekly deliveries")
            st.caption("Delivered orders in the current selection")
            chart = (
                alt.Chart(weekly.reset_index())
                .mark_bar(color="#C6A0FA", size=32)
                .encode(
                    x=alt.X("week:O", title="Launch week", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Orders:Q", title=None),
                    tooltip=["week", "Orders"],
                )
            )
        st.altair_chart(
            chart.properties(height=212, background="transparent"), width="stretch"
        )
    cities = (
        breakdown(df, "city").reset_index().rename(columns={"CM / order": "Margin"})
    )
    with b, st.container(key="panelCity"):
        st.subheader("Margin per order by city")
        st.caption("Contribution after store costs · INR")
        base = alt.Chart(cities).encode(
            y=alt.Y(
                "city:N",
                sort=cities.sort_values("Margin", ascending=False).city.tolist(),
                title=None,
                axis=alt.Axis(labelFontSize=13),
            ),
            x=alt.X(
                "Margin:Q",
                axis=alt.Axis(tickCount=5),
                title=None,
                scale=alt.Scale(
                    domain=[
                        min(0, cities.Margin.min()) * 1.35,
                        max(0, cities.Margin.max()) * 1.35,
                    ]
                ),
            ),
            tooltip=["city", alt.Tooltip("Margin:Q", format=".2f")],
        )
        bars = base.mark_bar(size=25, cornerRadius=4).encode(
            color=alt.condition(
                "datum.Margin < 0", alt.value("#FFA4B3"), alt.value("#81EDC5")
            )
        )
        labels = base.mark_text(dx=-5, align="right", color="#fff", fontSize=13).encode(
            text=alt.Text("Margin:Q", format=".2f")
        )
        positive = base.mark_text(dx=5, align="left", color="#fff", fontSize=13).encode(
            text=alt.Text("Margin:Q", format=".2f")
        )
        st.altair_chart(
            (
                bars
                + labels.transform_filter("datum.Margin < 0")
                + positive.transform_filter("datum.Margin >= 0")
            ).properties(height=212, background="transparent"),
            width="stretch",
        )
    insight = (
        "Free delivery lifted night orders per assigned user by 14.85%, but the gap closed by week 8."
        if default
        else f"These deliveries generated {'a loss of' if m['Total CM']<0 else 'a contribution of'} ₹{abs(m['Total CM']):,.2f} after store costs."
    )
    st.html(f'<div class="note"><b>✧ &nbsp; Insight</b>{insight}</div>')
    st.caption(
        "Repeat counts buyers with 2+ deliveries in this selection. L = lakh. Margin includes allocated store costs."
    )
    with st.expander("Explore weekly metrics"):
        choice = st.selectbox("Metric", m.index)
        st.bar_chart(weekly[choice], height=230, color="#C6A0FA")
    st.subheader("Drill into operations")
    show(breakdown(df, "city"))
    city = st.selectbox("Select city", sorted(df.city.unique()))
    sub = df[df.city == city]
    show(breakdown(sub, "store_id"))
    store = st.selectbox(
        "Select store for hourly detail", sorted(sub.store_id.unique())
    )
    show(breakdown(sub[sub.store_id == store], "hour"))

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
    st.line_chart(s.tail(8)[["Control", "Free"]], color=["#C6A0FA", "#81EDC5"])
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
