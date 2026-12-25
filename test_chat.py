"""Run with python test_chat.py after installing requirements."""

from streamlit.testing.v1 import AppTest
from night_owl import answer, matcher, classify
import pandas as pd
from kpis import metrics

df = pd.read_parquet("results/view.parquet")
model = matcher()


def ask(q, previous=None):
    r = answer(q, df, metrics, model, previous)
    print(q, r["text"][:85], r.get("route"))
    return r


r = ask("Which city is busiest at night?")
assert r["data"].loc["Bengaluru", "Orders"] == 10070
r = ask("Night margin by city")
assert round(r["data"].loc["Hyderabad", "CM / order"], 2) == -52.14
assert "9.41" in ask("What about Mumbai?", r["context"])["text"]
assert "48.71" in ask("Why do nights lose money?")["text"]
assert "47.22" in ask("How many orders do we need to break even?")["text"]
assert "15.72" in ask("What if rider costs fall by 10%?")["text"]
assert "14.85%" in ask("Did free delivery work?")["text"]
assert "0.35" in ask("Was conversion significant?")["text"]
assert "29,343" in ask("How many night orders?")["text"]
assert "85.72%" in ask("How many night shoppers came back?")["text"]
assert "80.31%" in ask("Night on time percentage")["text"]
assert "unsure" in ask("Who won the cricket match?")["text"]
assert "Launch weeks" in ask("Show orders week 10")["text"]
assert (
    "all assigned"
    in answer("Did free delivery work?", df[df.week == 1], metrics, model)["text"]
)
for i in range(1, 13):
    assert answer(f"Q{i}", df, metrics)["sql"]
for q, k in [
    ("How often did we meet our delivery promise?", "On time %"),
    ("Which location has the largest baskets?", "AOV"),
    ("How much cash did we burn?", "Total CM"),
    ("Where was demand highest?", "Orders"),
]:
    assert classify(q.lower(), model) == (k, "MiniLM")
assert "29,343" in answer("night orders", df, metrics)["text"]
print("PASS model, calculations, SQL lookups, fallback and scope")
