# EDA figures and summary report for the generated dataset
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import config as C

EDA = C.ROOT / "eda"
FIG = EDA / "figures"
FIG.mkdir(parents=True, exist_ok=True)

INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
S = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
    "axes.titlecolor": INK, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelsize": 9, "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "legend.fontsize": 8, "lines.linewidth": 2,
    "font.family": "DejaVu Sans", "savefig.dpi": 150,
})
figs = []


def save(fig, name, title):
    path = FIG / f"{len(figs) + 1:02d}_{name}.png"
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    figs.append((path, title))
    return path


def money(v):
    return f"${v:,.0f}" if abs(v) >= 100 else f"${v:,.2f}"


df = pd.read_parquet(C.OUT / "transactions.parquet")
holders = pd.read_csv(C.OUT / "cardholders.csv")
df["tier"] = df.cardholder_id.map(holders.set_index("cardholder_id").tier)
df["home_metro"] = df.cardholder_id.map(holders.set_index("cardholder_id").metro)
df["year"] = df.timestamp.dt.year
df["month"] = df.timestamp.dt.to_period("M")
legit = df[df.is_fraud == 0]
N = len(df)

mon = legit.groupby("month").agg(n=("amount", "size"), dollars=("amount", "sum"))
x = mon.index.to_timestamp()
fig, ax = plt.subplots(figsize=(7.2, 2.6))
ax.plot(x, mon.n / 1000, color=S[0])
ax.set_ylabel("transactions (thousands)")
ax.set_title("Transactions per month")
ax.set_ylim(0)
for d in mon.n.groupby(mon.index.year).idxmax():
    ax.annotate(f"{d.strftime('%b %y')}", (d.to_timestamp(), mon.n[d] / 1000), textcoords="offset points",
                xytext=(0, 6), ha="center", fontsize=7, color=INK2)
save(fig, "transactions_per_month", "Transactions per month")

fig, ax = plt.subplots(figsize=(7.2, 2.6))
ax.plot(x, mon.dollars / 1e6, color=S[0])
ax.set_ylabel("card spend ($ millions)")
ax.set_title("Card spending per month")
ax.set_ylim(0)
save(fig, "spend_per_month", "Card spending per month")

fig, ax = plt.subplots(figsize=(7.2, 2.8))
bins = np.logspace(np.log10(0.5), np.log10(legit.amount.max()), 70)
ax.hist(legit.amount, bins=bins, color=S[0], edgecolor=SURF, linewidth=0.5)
ax.set_xscale("log")
ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"${v:,.0f}" if v >= 1 else f"${v:.1f}"))
for q, lab, yf in [(0.5, "median", 0.95), (0.99, "99th pct", 0.75)]:
    v = legit.amount.quantile(q)
    ax.axvline(v, color=INK2, linewidth=1, linestyle="--")
    ax.text(v * 1.08, ax.get_ylim()[1] * yf, f"{lab} {money(v)}", fontsize=7, color=INK2)
ax.set_xlabel("purchase amount (log scale)")
ax.set_ylabel("transactions")
ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v / 1000:.0f}k"))
ax.set_title("Purchase amounts: most are small, a long tail is large")
save(fig, "amount_histogram", "Distribution of purchase amounts")

order = legit.groupby("category").amount.median().sort_values().index
fig, ax = plt.subplots(figsize=(7.2, 4.4))
data = [legit.amount[legit.category == c].values for c in order]
bp = ax.boxplot(data, vert=False, labels=order, showfliers=False, whis=(5, 95), patch_artist=True, widths=0.6,
                medianprops=dict(color=INK, linewidth=1.5), whiskerprops=dict(color=MUTED),
                capprops=dict(color=MUTED))
for b in bp["boxes"]:
    b.set(facecolor="#9ec5f4", edgecolor=S[0])
ax.set_xscale("log")
ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"${v:,.0f}"))
ax.set_xlabel("purchase amount (log scale); box = middle 50%, whiskers = 5th-95th percentile")
ax.set_title("Purchase amount by category")
ax.grid(axis="y", visible=False)
save(fig, "amount_by_category", "Purchase amount by category")

cat = pd.DataFrame({"rows": legit.category.value_counts(normalize=True) * 100,
                    "dollars": legit.groupby("category").amount.sum() / legit.amount.sum() * 100})
cat = cat.sort_values("rows")
fig, ax = plt.subplots(figsize=(7.2, 4.4))
yy = np.arange(len(cat))
ax.barh(yy + 0.2, cat.rows, height=0.38, color=S[0], label="share of transactions")
ax.barh(yy - 0.2, cat.dollars, height=0.38, color=S[1], label="share of dollars")
ax.set_yticks(yy, cat.index)
ax.xaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
ax.legend(loc="lower right")
ax.set_title("Category mix: how often vs how much money")
ax.grid(axis="y", visible=False)
save(fig, "category_mix", "Category share of transactions vs dollars")

on = legit.groupby("month").channel.apply(lambda s: (s == "online").mean() * 100)
fig, ax = plt.subplots(figsize=(7.2, 2.5))
ax.plot(on.index.to_timestamp(), on.values, color=S[0])
ax.set_ylim(0, 35)
ax.yaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
ax.set_title("Share of purchases made online, by month")
save(fig, "online_share", "Online share of purchases by month")

ip = legit[legit.channel == "in_person"]
em = pd.crosstab(ip.year, ip.entry_mode, normalize="index")[["chip", "tap", "wallet", "swipe"]] * 100
fig, ax = plt.subplots(figsize=(7.2, 2.6))
left = np.zeros(len(em))
for i, m in enumerate(em.columns):
    ax.barh(em.index.astype(str), em[m], left=left, color=S[i], edgecolor=SURF, linewidth=2, label=m, height=0.6)
    for j, v in enumerate(em[m]):
        if v > 6:
            ax.text(left[j] + v / 2, j, f"{v:.0f}%", ha="center", va="center", fontsize=7,
                    color=INK if S[i] == "#eda100" else "white")
    left += em[m].values
ax.xaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
ax.set_xlim(0, 100)
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18))
ax.set_title("How in-store purchases are paid (share of in-store transactions)")
ax.grid(axis="y", visible=False)
save(fig, "entry_mode_by_year", "In-store entry mode by year")

fig, ax = plt.subplots(figsize=(7.2, 2.6))
for i, ch in enumerate(["in_person", "online"]):
    h = legit[legit.channel == ch].timestamp.dt.hour.value_counts(normalize=True).sort_index() * 100
    ax.plot(h.index, h.values, color=S[i], label=ch.replace("_", "-"))
    ax.text(h.index[-1] + 0.3, h.values[-1], ch.replace("_", "-"), fontsize=7, color=INK2, va="center")
ax.set_xticks(range(0, 24, 3), [f"{h:02d}:00" for h in range(0, 24, 3)])
ax.yaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
ax.legend(loc="upper left")
ax.set_title("Time of day (share of each channel's purchases per hour)")
save(fig, "hour_of_day", "Purchases by hour of day")

dow = legit.timestamp.dt.dayofweek.value_counts(normalize=True).sort_index() * 100
fig, ax = plt.subplots(figsize=(7.2, 2.3))
ax.bar(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], dow.values, color=S[0], width=0.6)
ax.yaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
ax.set_title("Day of week (share of purchases)")
ax.grid(axis="x", visible=False)
save(fig, "day_of_week", "Purchases by day of week")

n_per_tier = holders.tier.value_counts()
pt = legit.groupby(["tier", "year"]).size().unstack().div(n_per_tier, axis=0) / 12
fig, ax = plt.subplots(figsize=(7.2, 2.8))
for i, t in enumerate(pt.index):
    ax.plot(pt.columns, pt.loc[t], color=S[i], marker="o", markersize=5, label=t)
    ax.text(pt.columns[-1] + 0.08, pt.loc[t].iloc[-1], f"{t}", fontsize=7, color=INK2, va="center")
ax.set_xticks(pt.columns)
ax.set_ylabel("purchases / cardholder / month")
ax.set_ylim(0)
ax.legend(title="income tier (q1 lowest)", ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12), title_fontsize=7)
ax.set_title("Card use rises with income and over time")
save(fig, "purchases_by_tier", "Purchases per cardholder per month by income tier")

cm = legit.groupby(["cardholder_id", "month"]).amount.sum().reset_index()
cm["tier"] = cm.cardholder_id.map(holders.set_index("cardholder_id").tier)
fig, ax = plt.subplots(figsize=(7.2, 2.8))
tiers = sorted(cm.tier.unique())
bp = ax.boxplot([cm.amount[cm.tier == t] for t in tiers], labels=tiers, showfliers=False, whis=(5, 95),
                patch_artist=True, widths=0.5, medianprops=dict(color=INK, linewidth=1.5),
                whiskerprops=dict(color=MUTED), capprops=dict(color=MUTED))
for b in bp["boxes"]:
    b.set(facecolor="#9ec5f4", edgecolor=S[0])
ax.set_yscale("log")
ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"${v:,.0f}"))
ax.set_xlabel("income tier (q1 lowest, q5 highest)")
ax.set_title("Monthly card spending per cardholder (log scale)")
ax.grid(axis="x", visible=False)
save(fig, "monthly_spend_by_tier", "Monthly spend per cardholder by tier")

met = legit[legit.channel == "in_person"].groupby("merchant_city").amount.mean().sort_values()
fig, ax = plt.subplots(figsize=(7.2, 3.4))
ax.barh(met.index, met.values, color=S[0], height=0.6)
for i, v in enumerate(met.values):
    ax.text(v + 0.5, i, money(v), va="center", fontsize=7, color=INK2)
ax.set_xlabel("average in-store purchase ($)")
ax.set_title("Average in-store purchase by metro (price levels differ by city)")
ax.grid(axis="y", visible=False)
save(fig, "ticket_by_metro", "Average in-store purchase by metro")

ipl = legit[legit.channel == "in_person"]
cnt = ipl.groupby(["cardholder_id", "merchant_id"]).size()
top3 = cnt.groupby(level=0).apply(lambda s: s.nlargest(3).sum() / s.sum() * 100)
uniq = ipl.groupby("cardholder_id").merchant_id.nunique()
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6))
axs[0].hist(uniq, bins=30, color=S[0], edgecolor=SURF)
axs[0].set_title("Different stores used per person")
axs[0].set_xlabel("unique in-store merchants (4 years)")
axs[1].hist(top3, bins=30, color=S[0], edgecolor=SURF)
axs[1].set_title("Share of visits at top-3 stores")
axs[1].xaxis.set_major_formatter(mt.PercentFormatter(decimals=0))
axs[1].set_xlabel("per cardholder")
for a in axs:
    a.grid(axis="x", visible=False)
save(fig, "merchant_loyalty", "Merchant loyalty")

ipl = ipl.assign(away=ipl.merchant_city != ipl.home_metro)
away = ipl.groupby("tier").away.mean() * 100
fig, ax = plt.subplots(figsize=(7.2, 2.3))
ax.bar(away.index, away.values, color=S[0], width=0.55)
for i, v in enumerate(away.values):
    ax.text(i, v + 0.05, f"{v:.1f}%", ha="center", fontsize=7, color=INK2)
ax.yaxis.set_major_formatter(mt.PercentFormatter(decimals=1))
ax.set_title("In-store purchases made away from home (trips), by income tier")
ax.grid(axis="x", visible=False)
save(fig, "away_from_home", "Purchases away from home by tier")

fr = df.groupby("month").is_fraud.mean() * 100
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6), gridspec_kw={"width_ratios": [1.5, 1]})
axs[0].plot(fr.index.to_timestamp(), fr.values, color=S[7])
axs[0].set_ylim(0)
axs[0].yaxis.set_major_formatter(mt.PercentFormatter(decimals=1))
axs[0].set_title("Fraud share of rows, by month")
axs[0].xaxis.set_major_locator(matplotlib.dates.YearLocator())
axs[0].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
ft = df[df.is_fraud == 1].fraud_type.value_counts().sort_values()
axs[1].barh(ft.index.str.replace("_", " "), ft.values, color=S[7], height=0.6)
axs[1].set_title("Fraud rows by type")
axs[1].grid(axis="y", visible=False)
save(fig, "fraud_overview", "Fraud overview")

def col_dict():
    rows = [["Column", "Type", "Missing", "Unique", "Example"]]
    for c in df.columns.drop(["tier", "home_metro", "year", "month"]):
        s = df[c]
        ex = s.dropna()
        ex = ex[ex.astype(str) != ""]
        e = str(ex.iloc[len(ex) // 2]) if len(ex) else ""
        rows.append([c, str(s.dtype).replace("datetime64[ns]", "datetime"), f"{s.isna().mean():.0%}",
                     f"{s.nunique():,}", e[:28]])
    return rows


amt = legit.amount
q = amt.quantile([.01, .25, .5, .75, .95, .99])
amount_tbl = [["", "Count", "Mean", "Std", "Min", "1%", "25%", "Median", "75%", "95%", "99%", "Max"]]


def amt_row(name, s):
    qq = s.quantile([.01, .25, .5, .75, .95, .99]).values
    return [name, f"{len(s):,}", money(s.mean()), money(s.std()), money(s.min()), *[money(v) for v in qq], money(s.max())]


amount_tbl.append(amt_row("All", amt))
for y in C.YEARS:
    amount_tbl.append(amt_row(str(y), amt[legit.year == y]))
for ch in ["in_person", "online"]:
    amount_tbl.append(amt_row(ch.replace("_", "-"), amt[legit.channel == ch]))

cat_tbl = [["Category", "MCC", "Rows %", "Dollars %", "Mean", "Median", "95th pct", "Online %"]]
g = legit.groupby("category")
cs = pd.DataFrame({"rows": g.size() / len(legit) * 100, "dol": g.amount.sum() / amt.sum() * 100,
                   "mean": g.amount.mean(), "med": g.amount.median(), "p95": g.amount.quantile(.95),
                   "on": g.channel.apply(lambda s: (s == "online").mean() * 100)}).sort_values("rows", ascending=False)
for c, r in cs.iterrows():
    cat_tbl.append([c, C.CATEGORIES[c], f"{r.rows:.1f}", f"{r.dol:.1f}", money(r["mean"]), money(r.med),
                    money(r.p95), f"{r.on:.0f}"])

tier_tbl = [["Tier", "Avg income (CE 2022)", "Cardholders", "Purchases / month", "Avg purchase", "Spend / month", "Online %"]]
inc = pd.read_csv(C.INTER / "ce_tier_income.csv", index_col=0)["2022"]
gt = legit.groupby("tier")
for t, gg in gt:
    nh = n_per_tier[t]
    tier_tbl.append([t, money(inc[t]), f"{nh}", f"{len(gg) / nh / 48:.1f}", money(gg.amount.mean()),
                     money(gg.amount.sum() / nh / 48), f"{(gg.channel == 'online').mean() * 100:.0f}"])

year_tbl = [["Year", "Transactions", "Card spend", "Avg purchase", "Online %", "Declined %", "Active cards"]]
for y, gg in legit.groupby("year"):
    year_tbl.append([str(y), f"{len(gg):,}", f"${gg.amount.sum() / 1e6:,.1f}M", money(gg.amount.mean()),
                     f"{(gg.channel == 'online').mean() * 100:.1f}", f"{(~gg.approved).mean() * 100:.2f}",
                     f"{gg.card_id.nunique():,}"])

miss_cols = ["merchant_zip", "shipping_zip", "device_id", "wallet_token_age_days", "avs_match", "cvv_match"]
miss_tbl = [["Column", "Filled: in-store rows", "Filled: online rows", "Why it is blank"]]
why = {"merchant_zip": "online shops have no physical location",
       "shipping_zip": "only online orders of physical goods are shipped",
       "device_id": "known only online, or for phone-wallet taps",
       "wallet_token_age_days": "only for phone-wallet (wallet) payments",
       "avs_match": "address check happens only online",
       "cvv_match": "online only; blank online = saved card (no CVV asked)"}
for c in miss_cols:
    miss_tbl.append([c, f"{df.loc[df.channel == 'in_person', c].notna().mean():.0%}",
                     f"{df.loc[df.channel == 'online', c].notna().mean():.0%}", why[c]])

peak = mon.n.idxmax()
dec_lift = mon.n[mon.index.month == 12].mean() / mon.n[mon.index.month != 12].mean() - 1
jan_drop = mon.n[mon.index.month == 1].mean() / mon.n[mon.index.month != 1].mean() - 1
skew = amt.skew()
top2 = cs.rows.sort_values(ascending=False)
q5q1 = pt.loc["q5"].mean() / pt.loc["q1"].mean()
spend_q5q1 = (gt.amount.sum()["q5"] / n_per_tier["q5"]) / (gt.amount.sum()["q1"] / n_per_tier["q1"])

ss = getSampleStyleSheet()
ACC = colors.HexColor("#1F4E79")
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=14, textColor=ACC, spaceBefore=10, spaceAfter=4, keepWithNext=1)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=11, textColor=ACC, spaceBefore=6, spaceAfter=3, keepWithNext=1)
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=9, leading=12, spaceAfter=4)
SM = ParagraphStyle("SM", parent=B, fontSize=7.5, leading=9.5, textColor=colors.HexColor("#52514e"))
CELL = ParagraphStyle("CELL", parent=B, fontSize=7.2, leading=8.8, spaceAfter=0)


def p(t, st=B):
    return Paragraph(t, st)


def table(rows, widths, font=7.2):
    data = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=[w * inch for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACC), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F9")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C9D3DF")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    for i in range(len(rows[0])):
        data[0][i].style = ParagraphStyle("hd", parent=CELL, textColor=colors.white, fontName="Helvetica-Bold")
    return t


def figure(i, caption):
    path, _ = figs[i - 1]
    w = 7.0 * inch
    from PIL import Image as PI
    with PI.open(path) as im:
        h = w * im.size[1] / im.size[0]
    return KeepTogether([Image(str(path), width=w, height=h),
                         p(f"<b>Figure {i}.</b> {caption} <font color='#898781'>(file: eda/figures/{path.name})</font>", SM),
                         Spacer(1, 4)])


def bullets(items):
    return [p(f"&bull; {t}") for t in items]


s = []
s.append(p("Synthetic Card Transactions: Exploratory Data Analysis", ParagraphStyle("T", parent=ss["Title"], fontSize=18, textColor=ACC)))
s.append(p(f"Dataset: <b>synthetic_data/output/transactions.parquet</b> | {N:,} rows x 27 columns | "
           f"{df.timestamp.min():%b %d %Y} to {df.timestamp.max():%b %d %Y} | seed {C.SEED}. "
           f"All figures are also saved as PNG files in <b>synthetic_data/eda/figures/</b>. "
           f"Statistics describe normal (non-fraud) purchases unless stated; fraud has its own short section.", SM))

s.append(p("1. What is in the dataset", H1))
s.append(table([
    ["Item", "Value", "Item", "Value"],
    ["Transactions", f"{N:,}", "Cardholders", f"{df.cardholder_id.nunique():,}"],
    ["Normal / fraud rows", f"{len(legit):,} / {df.is_fraud.sum():,}", "Cards (incl. reissues)", f"{df.card_id.nunique():,}"],
    ["Total card spend", f"${df.amount.sum() / 1e6:,.1f}M", "Merchants used", f"{df.merchant_id.nunique():,}"],
    ["Months covered", "48 (Jan 2022 - Dec 2025)", "Home metros", "12"],
    ["Categories", "16", "Duplicate txn_id", f"{df.txn_id.duplicated().sum()}"],
], [1.6, 1.9, 1.6, 1.9]))
s.append(Spacer(1, 6))
s.append(p("1.1 Column dictionary", H2))
s.append(table(col_dict(), [1.7, 0.8, 0.6, 0.7, 3.2]))
s.append(p("1.2 Blank values are structural, not data errors", H2))
s.append(p("Blanks appear only where a field cannot exist for that kind of purchase. They should be kept as information "
           "(e.g. 'no device' = in-store), not filled in."))
s.append(table(miss_tbl, [1.6, 1.2, 1.2, 3.0]))

s.append(p("2. Volume over time", H1))
s.append(table(year_tbl, [0.6, 1.0, 1.0, 1.0, 0.9, 0.9, 1.1]))
s.append(Spacer(1, 4))
s.append(figure(1, f"Monthly transaction counts rise each year and peak every December (busiest month: {peak.strftime('%b %Y')})."))
s.append(figure(2, "Monthly card spending follows the same pattern as counts."))

s.append(p("3. Purchase amounts", H1))
s.append(table(amount_tbl, [0.65, 0.65, 0.55, 0.55, 0.5, 0.5, 0.5, 0.55, 0.55, 0.55, 0.6, 0.6]))
s.append(Spacer(1, 4))
s.append(figure(3, f"Amounts are strongly right-skewed (skewness {skew:.1f}): the mean ({money(amt.mean())}) is well above the median ({money(amt.median())})."))
s.append(figure(4, "Each category has its own price range: fast food and digital goods are cheap; airline, hotel, jewelry and electronics are expensive."))

s.append(p("4. What people buy", H1))
s.append(table(cat_tbl, [1.3, 0.55, 0.65, 0.75, 0.75, 0.75, 0.75, 0.7]))
s.append(Spacer(1, 4))
s.append(figure(5, "Frequent categories (fast food, grocery, gas) are not the same as the categories where money goes (grocery, restaurant, gas, hotel)."))

s.append(p("5. How and when people pay", H1))
s.append(figure(6, "The online share rises gradually from about 23% to 27% (calibrated each year to the Diary of Consumer Payment Choice)."))
s.append(figure(7, "Chip still dominates in stores, but tap and phone wallets grow every year; swipes stay rare (~2%)."))
s.append(figure(8, "In-store purchases follow shop hours (lunch and evening peaks); online purchases spread later into the evening."))
s.append(figure(9, "Fridays and Saturdays are slightly busier."))

s.append(p("6. Who is buying", H1))
s.append(table(tier_tbl, [0.5, 1.2, 0.85, 1.1, 0.95, 1.0, 0.75]))
s.append(Spacer(1, 4))
s.append(figure(10, "Higher-income tiers use the card more often; every tier uses it more over time."))
s.append(figure(11, "Monthly spend per person varies a lot within each tier (personal habits), and the tiers overlap."))

s.append(p("7. Where people buy", H1))
s.append(figure(12, "Price levels differ by city (from the BLS metro spending tables): the same purchase costs more in San Francisco or Seattle than in Miami."))
s.append(figure(13, "People are loyal to a few stores: most of their in-store visits go to their top 3 merchants."))
s.append(figure(14, "About 1% of in-store purchases happen in another city (trips); the top income tier travels about twice as much as the others."))

s.append(p("8. Fraud at a glance", H1))
s.append(p(f"Fraud rows: {df.is_fraud.sum():,} ({df.is_fraud.mean():.2%} of rows). Strong class imbalance: about "
           f"1 fraud row per {int(1 / df.is_fraud.mean()):,} rows. The detailed fraud checks are in output/checks_report.txt."))
s.append(figure(15, "The fraud share is low and jumps around month to month (attacks come in bursts); card testing produces the most rows (many tiny test charges per attack)."))

s.append(p("9. Observations and what we assume from them", H1))
obs = [
    f"<b>Growth over time.</b> Transactions grow from {len(legit[legit.year == 2022]):,} (2022) to "
    f"{len(legit[legit.year == 2025]):,} (2025). <i>Assumption for modelling:</i> the data is not stationary; random "
    f"train/test splits would leak the future, so we use time-based splits.",
    f"<b>Seasonality.</b> December has {dec_lift:+.0%} more transactions than the other months, January {jan_drop:+.0%}. "
    f"<i>Assumption:</i> month or holiday features help, and alert thresholds should not be fixed across the year.",
    f"<b>Skewed amounts.</b> Median {money(amt.median())}, mean {money(amt.mean())}, 99th percentile {money(q[.99])}. "
    f"<i>Assumption:</i> use log(amount) or amount compared with the person's own usual amount rather than raw dollars.",
    f"<b>Category matters for amount.</b> A $300 purchase is normal for airline/electronics but very unusual for fast food. "
    f"<i>Assumption:</i> compare amounts within category (e.g. amount / category median).",
    f"<b>Frequent vs valuable.</b> {top2.index[0]} and {top2.index[1]} are the most frequent categories, but most money goes to "
    f"grocery, restaurants, gas and travel. <i>Assumption:</i> look at metrics by count and by dollars.",
    f"<b>Income drives activity.</b> The top tier makes {q5q1:.1f}x as many purchases and spends {spend_q5q1:.1f}x as much "
    f"as the lowest tier. <i>Assumption:</i> 'normal' must be judged per person, not against one global average.",
    "<b>Habits are stable.</b> People reuse a few stores and shop at predictable hours. <i>Assumption:</i> 'new merchant', "
    "'unusual hour for this person' and 'far from home' are meaningful signals; trips explain some of the far-away cases.",
    "<b>Payment technology shifts.</b> Tap and phone wallets rise each year; online share rises from 2022 to 2023. "
    "<i>Assumption:</i> feature distributions drift; a model trained on 2022 needs retraining or monitoring.",
    "<b>Blanks carry meaning.</b> Missing values follow the channel (in-store vs online). <i>Assumption:</i> do not impute; "
    "encode 'not applicable' explicitly.",
    f"<b>Rare fraud.</b> {df.is_fraud.mean():.2%} of rows. <i>Assumption:</i> accuracy is meaningless (predicting 'never fraud' "
    f"is {1 - df.is_fraud.mean():.1%} accurate); use precision/recall and AUPRC, and class weights.",
]
s.extend(bullets(obs))
s.append(Spacer(1, 4))
s.append(p("Limits to keep in mind: this is simulated data. Patterns above reflect the sources and assumptions in "
           "generator/config.py (e.g. merchant counts, hour curves, trip rules), so they "
           "show what the simulator was built to do, not new facts about real cardholders.", SM))

doc = SimpleDocTemplate(str(EDA / "EDA_Report.pdf"), pagesize=letter, leftMargin=0.7 * inch, rightMargin=0.7 * inch,
                        topMargin=0.6 * inch, bottomMargin=0.7 * inch, title="Synthetic Card Transactions EDA",
                        author="CS205 Fraud Detection")


def footer(c, d):
    c.saveState()
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.grey)
    c.drawString(0.7 * inch, 0.45 * inch, "CS205 Fraud Detection - EDA of the synthetic dataset")
    c.drawRightString(7.8 * inch, 0.45 * inch, f"Page {d.page}")
    c.restoreState()


doc.build(s, onFirstPage=footer, onLaterPages=footer)
print(f"wrote {EDA / 'EDA_Report.pdf'} and {len(figs)} figures in {FIG}")
