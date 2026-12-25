"""Rebuild the analysis from the original contest archive."""

from pathlib import Path
import hashlib, json, sys, zipfile, urllib.request
import pandas as pd
import numpy as np
import duckdb
from scipy.stats import norm, chi2_contingency, binomtest

out = Path("results")
archive = Path(sys.argv[1] if len(sys.argv) > 1 else "input.zip")
if not archive.exists():
    urllib.request.urlretrieve(
        "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip",
        archive,
    )
assert (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    == "51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e"
)
z = zipfile.ZipFile(archive)


def read(name):
    return pd.read_csv(z.open(name + ".csv"))


raw = read("orders")
stores = read("stores").set_index("store_id", verify_integrity=True)
users = read("customers").merge(read("experiment_assignment"), validate="1:1")
assert len(users) == len(read("customers")) == len(read("experiment_assignment"))
assert users.assigned_at.eq("2026-09-28").all()
cost = json.loads(z.read("cost_sheet.json"))
rates = read("cost_rider_by_hour").set_index("hour").rider_cost_per_order
utc = raw.created_at.str.endswith("Z")
assert utc.equals(raw.source_system.eq("legacy_pos"))
audit = []


def log(issue, n, before, after, fix):
    audit.append([issue, int(n), before, after, fix])


N = len(raw)
o = raw.copy()
o["time"] = pd.to_datetime(
    o.created_at.str.rstrip("Z"), format="mixed"
) + pd.to_timedelta(utc.astype(int) * 330, unit="m")
log("UTC stamps", utc.sum(), N, N, "Add 330 minutes to Z timestamps only")
city = o.store_id.map(stores.city)
assert city.notna().all()
log(
    "City variants",
    o.city.ne(city).sum(),
    N,
    N,
    "Use store city after matching store ID",
)
o["city"] = city
assert o.city.eq(o.rider_id.map(read("riders").set_index("rider_id").city)).all()
log(
    "Outside home city",
    o.city.ne(o.customer_id.map(users.set_index("customer_id").city)).sum(),
    N,
    N,
    "Keep service city for sales, home city for balance",
)
o = o.drop(columns=["created_at", "source_system"]).drop_duplicates()
assert o.order_id.is_unique
log(
    "Duplicate records",
    N - len(o),
    N,
    len(o),
    "Verify normalized copies agree, keep one per ID",
)
for issue, flag, fix in [
    ("Test", o.is_test, "Drop flagged transactions"),
    ("Cancelled", o.status.eq("CANCELLED"), "Exclude from fulfilled sales"),
]:
    n = len(o)
    o = o.loc[~flag.loc[o.index]].copy()
    log(issue, n - len(o), n, len(o), fix)
r = o[o.status.eq("REFUNDED")].copy()
d = o[o.status.eq("DELIVERED")].copy()
r["parent"] = r.order_id.str.removesuffix("-R")
print("refunds", len(r), sum(~r.parent.isin(d.order_id)), flush=True)
assert r.gmv.lt(0).all()
d["refund"] = -d.order_id.map(r.groupby("parent").gmv.sum()).fillna(0)
assert np.isclose(d.refund.sum(), -r.gmv.sum()) and (d.refund <= d.gmv).all()
log(
    "Refund records",
    len(r),
    len(o),
    len(d),
    "Strip -R and attach absolute amount to original delivery",
)
assert d.delivered_minutes.notna().all()
d["hour"] = d.time.dt.hour
d["date"] = d.time.dt.normalize()
launch = pd.Timestamp("2026-09-28")
d["week"] = (d.date - launch).dt.days // 7 + 1
d["band"] = np.where(d.hour < 4, "Night", "Day")
d["arm"] = d.customer_id.map(users.set_index("customer_id").experiment_group)
d["ontime"] = (d.delivered_minutes <= d.promised_minutes).astype(int)
d["rider"] = d.hour.map(rates)
d["pack"] = cost["packaging_cost_per_order"]
d["revenue"] = (d.gmv - d.discount) * cost["gross_margin_on_goods"] + d.delivery_fee
d["variable"] = d.revenue - d.rider - d.pack
d["fixed"] = 0.0
night = d.band.eq("Night")
print(
    d.groupby(["week", "band"]).size(),
    d[night].groupby("arm").delivery_fee.describe(),
    audit,
    flush=True,
)
assert d[night].week.min() == 1 and d[night].store_id.map(stores.night_enabled).all()
assert d.date.max() == launch + pd.Timedelta(days=55)
grid = pd.MultiIndex.from_product(
    [stores.index[stores.night_enabled], pd.date_range(launch, periods=56)],
    names=["store_id", "date"],
)
counts = d[night].groupby(["store_id", "date"]).size().reindex(grid, fill_value=0)
fee = cost["night_store_cost_per_store_per_night_inr"]
d.loc[night, "fixed"] = fee / d[night].groupby(["store_id", "date"]).order_id.transform(
    "size"
)
# Pool empty-night overhead within the same store and week.
idle = counts[counts == 0].reset_index()
idle["week"] = (idle.date - launch).dt.days // 7 + 1
print("idle", len(idle), idle.head())
for (s, w), rows in idle.groupby(["store_id", "week"]):
    mask = night & d.store_id.eq(s) & d.week.eq(w)
    assert mask.any()
    d.loc[mask, "fixed"] += len(rows) * fee / mask.sum()
assert np.isclose(d.fixed.sum(), fee * len(grid))
d["cm"] = d.variable - d.fixed
d["net"] = d.gmv - d.refund
d["adjusted"] = d.cm - 0.22 * d.refund
pd.DataFrame(audit, columns=["Issue", "Affected", "Before", "After", "Action"]).to_csv(
    out / "audit.csv", index=False
)
post = d[d.week > 0].copy()
nights = post[post.band == "Night"]
print(
    post.groupby(["city", "band"]).agg(
        {"cm": "mean", "adjusted": "mean", "gmv": "size", "fixed": "sum"}
    )
)
answers = []
db = duckdb.connect()
for table in ["raw", "d", "post", "nights", "users"]:
    db.register(table, globals()[table])
for block in Path("questions.sql").read_text().split("-- ")[1:]:
    question, sql = block.strip().split("\n", 1)
    result = db.execute(sql).df()
    answers.append(
        [
            question,
            result.to_string(
                index=False, float_format=lambda v: f"{v:,.6f}".rstrip("0").rstrip(".")
            ),
            sql,
        ]
    )
pd.DataFrame(answers, columns=["Question", "Answer", "SQL"]).to_csv(
    out / "answers.csv", index=False
)
for a in answers:
    print(*a[:2])
cols = [
    "gmv",
    "discount",
    "delivery_fee",
    "revenue",
    "rider",
    "pack",
    "fixed",
    "cm",
    "adjusted",
]
eco = post.groupby(["city", "band"])[cols].mean()
eco["orders"] = post.groupby(["city", "band"]).size()
eco.to_csv(out / "economics.csv")
print(
    post.groupby("band")[cols].mean().T,
    nights.cm.sum(),
    nights.variable.mean(),
    nights.customer_id.nunique(),
)
# Each assigned user contributes one independent observation, even with zero purchases.
u = users.set_index("customer_id")
t = u.experiment_group.eq("free_delivery")


def total(frame, col=None):
    g = frame.groupby("customer_id")
    return (g.size() if col is None else g[col].sum()).reindex(u.index, fill_value=0)


def compare(name, y, x=None):
    # Linearized ratio influence per customer accounts for repeat orders.
    means = []
    var = 0
    for mask in [~t, t]:
        a = y[mask]
        b = x[mask] if x is not None else pd.Series(1.0, index=a.index)
        m = a.sum() / b.sum()
        means.append(m)
        var += ((a - m * b) / b.mean()).var() / len(a)
    diff = means[1] - means[0]
    se = np.sqrt(var)
    return [
        name,
        *means,
        diff,
        diff - 1.96 * se,
        diff + 1.96 * se,
        2 * norm.sf(abs(diff / se)),
    ]


pre = total(d[d.week <= 0])
day = total(post[post.band == "Day"])
n = total(nights)
rows = [
    compare("Pre orders / user", pre),
    compare("Pre GMV / user", total(d[d.week <= 0], "gmv")),
    compare("Signup age (days)", (launch - pd.to_datetime(u.signup_date)).dt.days),
    compare("Night conversion (%)", 100 * (n > 0)),
    compare("Night orders / user", n),
    compare("Night AOV", total(nights, "gmv"), n),
    compare("Night CM / order", total(nights, "cm"), n),
    compare("Night CM / user", total(nights, "cm")),
    compare("Variable CM / user", total(nights, "variable")),
    compare("Day orders / user", day),
    compare("All CM / user", total(post, "cm")),
]
weekly = [total(nights[nights.week == w]) for w in range(1, 9)]
rows.append(compare("Late minus early / wk", (sum(weekly[4:]) - sum(weekly[:4])) / 4))
rows.extend(compare("Week " + str(i), v) for i, v in enumerate(weekly, 1))
stats = pd.DataFrame(
    rows, columns=["Metric", "Control", "Free", "Delta", "Low", "High", "p"]
)
stats.to_csv(out / "experiment.csv", index=False)
print(stats.to_string(index=False))
balance = pd.crosstab(u.city, t)
print(balance, binomtest(int(t.sum()), len(u)).pvalue, chi2_contingency(balance).pvalue)
balance.columns = ["Control", "Free"]
balance.to_csv(out / "balance.csv")
cohort = (
    pd.DataFrame({"Before": pre, "After": day, "Change": day - pre})
    .groupby(n.gt(0).rename("Night buyer"))
    .mean()
)
print(cohort)
cohort.to_csv(out / "day.csv")
# Compare trailing windows on the last four one-step rolling origins.
v = nights.groupby("week").size().to_numpy()
errors = {
    k: np.mean([abs(v[i] - v[i - k : i].mean()) for i in range(4, 8)])
    for k in [1, 2, 4]
}
k = min(errors, key=errors.get)
print(errors, k, v[-k:].mean())
pd.DataFrame(
    {
        "Monday": pd.date_range("2026-11-23", periods=4, freq="7D"),
        "Night orders": round(v[-k:].mean()),
    }
).to_csv(out / "forecast.csv", index=False)
# Compact anonymous dashboard extract. No source identifiers.
view = post[
    ["city", "band", "week", "arm", "store_id", "hour", "gmv", "cm", "ontime"]
].copy()
view["buyer"] = pd.factorize(post.customer_id)[0]
view.to_parquet(out / "view.parquet", index=False, compression="zstd")
# Sensitivity to the small imbalance in account age, using HC1 robust OLS.
X = pd.get_dummies(u.city, drop_first=True, dtype=float)
X["age"] = (launch - pd.to_datetime(u.signup_date)).dt.days
X["pre"] = pre
X["intercept"] = 1.0
X["treated"] = t.astype(float)
X = X.to_numpy()
inv = np.linalg.inv(X.T @ X)
for label, y in [("Frequency", n), ("Variable profit", total(nights, "variable"))]:
    beta = inv @ X.T @ y.to_numpy()
    residual = y.to_numpy() - X @ beta
    score = X * residual[:, None]
    se = np.sqrt((inv @ score.T @ score @ inv)[-1, -1] * len(u) / (len(u) - X.shape[1]))
    print(label, beta[-1], beta[-1] - 1.96 * se, beta[-1] + 1.96 * se)
print("non-test mismatch", sum(d.city != d.customer_id.map(u.city)))
print("status duplicates", raw[raw.duplicated("order_id")].status.value_counts())
print("raw exact", raw.duplicated().sum())
assert d.arm.notna().all() and d.cm.notna().all()
assert nights.delivery_fee.eq(nights.arm.map({"control": 25, "free_delivery": 0})).all()
# Independent check using direct UTC conversion, SQL dedup and aggregate fixed charges.
check = db.execute("""
WITH clean AS (
SELECT DISTINCT order_id,gmv,discount,delivery_fee,
CASE WHEN ends_with(created_at,'Z') THEN CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata'
ELSE CAST(created_at AS TIMESTAMP) END AS local_ts
FROM raw WHERE NOT is_test AND status='DELIVERED')
SELECT count(*),sum((gmv-discount)*.22+delivery_fee-58-7)-16*56*2300
FROM clean WHERE local_ts >= '2026-09-28' AND hour(local_ts)<4
""").fetchone()
print("independent", check)
assert check[0] == len(nights) and abs(check[1] - nights.cm.sum()) < 0.01
