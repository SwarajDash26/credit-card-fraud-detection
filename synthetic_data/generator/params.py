# Step 2: turn the cleaned tables into simulation parameters
import numpy as np
import pandas as pd

import config as C

TIERS = ["q1", "q2", "q3", "q4", "q5"]


def ce_items(year):
    q = pd.read_csv(C.INTER / "ce_quintile_means.csv")
    return q[q.year == year].set_index("item")


def detail_ratios():
    d = pd.read_csv(C.INTER / "ce_detail_2022.csv").set_index("item")["mean"]
    g = lambda k: d[k]
    av_digital = (g("Rental, streaming, and downloading videos [I]") + g("Streaming and downloading audio [I]")
                  + g("Video game software [I]"))
    av = g("Audio and visual equipment and services")
    misc = g("Miscellaneous household equipment")
    return {
        "fast_food": g("Food and nonalcoholic beverages at fast food (new UCC Q20221) [D]") / g("Food away from home"),
        "hotel": g("Lodging on out of town trips [I]") / g("Other lodging [I]"),
        "airline": g("Airline fares [I]") / g("Public and other transportation [I]"),
        "rideshare": (g("Taxi fares and limousine services [I]") + g("Taxi fares and limousine services on trips [I]"))
                     / g("Public and other transportation [I]"),
        "jewelry": (g("Jewelry [I]") + g("Watches [I]")) / g("Other apparel products and services"),
        "av_digital": av_digital / av,
        "av_electronics": (av - av_digital - g("Cable and satellite television services [I]")) / av,
        "computers": (g("Computers and computer hardware for nonbusiness use [I]") + g("Computer accessories [D]")) / misc,
        "software": g("Computer software [D]") / misc,
        "pet_goods": g("Pet food [D]") / g("Pets"),
        "pc_products": g("Personal care products") / g("Personal care products and services"),
    }


# CE items -> our 16 categories
def card_able_spend(ce, r):
    x = lambda item: ce.loc[item, TIERS].astype(float).values
    alc, fa, pc = x("Alcoholic beverages"), x("Food away from home"), x("Personal care products and services")
    pub, misc = x("Public and other transportation"), x("Miscellaneous household equipment")
    av, oapp = x("Audio and visual equipment and services"), x("Other apparel products and services")
    furn = x("Furniture")
    s = {
        "grocery": x("Food at home") - x("Food prepared by consumer unit on out of town trips") + 0.5 * alc,
        "restaurant": fa * (1 - r["fast_food"]) + 0.5 * alc,
        "fast_food": fa * r["fast_food"],
        "gas": x("Gasoline, other fuels, and motor oil"),
        "pharmacy": x("Drugs") + x("Medical supplies") + 0.5 * pc * r["pc_products"],
        "discount_store": (x("Housekeeping supplies") + x("Small appliances and miscellaneous housewares")
                           + x("Household textiles") + 0.5 * pc * r["pc_products"]
                           + x("Pets") * r["pet_goods"] + x("Toys, hobbies, and playground equipment")),
        "electronics": av * r["av_electronics"] + misc * r["computers"],
        "digital_goods": av * r["av_digital"] + misc * r["software"] + x("Fees and admissions"),
        "clothing": x("Apparel and services") - oapp * r["jewelry"],
        "jewelry": oapp * r["jewelry"],
        "home_improvement": misc * (1 - r["computers"] - r["software"]) + x("Major appliances") + 0.5 * furn,
        "online_retail": 0.5 * furn + x("Reading"),
        "airline": pub * r["airline"],
        "hotel": x("Other lodging") * r["hotel"],
        "rideshare": pub * r["rideshare"],
    }
    for c in ["discount_store", "electronics", "clothing", "home_improvement"]:
        s["online_retail"] = s["online_retail"] + 0.2 * s[c]
        s[c] = 0.8 * s[c]
    df = pd.DataFrame(s, index=TIERS)
    df["gift_cards"] = df.sum(axis=1) * C.GIFT_CARD_SHARE / (1 - C.GIFT_CARD_SHARE)
    return df[C.CATS]


MSA_ITEM = {
    "grocery": "Food at home", "restaurant": "Food away from home", "fast_food": "Food away from home",
    "gas": "Gasoline, other fuels, and motor oil", "pharmacy": "Healthcare",
    "discount_store": "Housekeeping supplies", "online_retail": "Household furnishings and equipment",
    "digital_goods": "Entertainment", "electronics": "Entertainment", "clothing": "Apparel and services",
    "jewelry": "Apparel and services", "home_improvement": "Household furnishings and equipment",
    "gift_cards": "Average annual expenditures", "airline": "Public and other transportation",
    "hotel": "Other lodging", "rideshare": "Public and other transportation",
}


def city_factors():
    msa = pd.read_csv(C.INTER / "ce_msa_2023_2024.csv").set_index(["metro", "item"])["mean"]
    nat = (ce_items(2023)["all"] + ce_items(2024)["all"]) / 2
    nat["Average annual expenditures"] = nat["Annual aggregate expenditures"]
    rows = []
    for metro in C.METROS:
        for c, item in MSA_ITEM.items():
            raw = msa[(metro, item)] / nat[item]
            f = np.clip(1 + C.CITY_SHRINK * (raw - 1), 0.7, 1.5)
            rows.append([metro, c, raw, f])
    return pd.DataFrame(rows, columns=["metro", "category", "raw_ratio", "factor"])


def monthly_table():
    p = pd.read_csv(C.INTER / "prices_monthly.csv").set_index("month")
    e = pd.read_csv(C.INTER / "ecommerce_monthly.csv").set_index("month")["ecom_share_pct"]
    s = pd.read_csv(C.INTER / "seasonal_monthly.csv").set_index("month")["seasonal"]
    m = pd.DataFrame(index=pd.period_range(C.START, C.END, freq="M").astype(str))
    for c in C.CATS:
        col = {"grocery": "cpi_food_home_idx", "gas": "cpi_gas_idx", "airline": "cpi_airfare_idx"}.get(c, "cpi_all_idx")
        m[f"cpi_{c}"] = p.loc[m.index, col].values
    m["seasonal"] = s.loc[m.index].values
    m["ecom_trend"] = (e.loc[m.index] / e.loc["2022-01":"2022-12"].mean()).values
    return m.rename_axis("month").reset_index()


def tier_year_params(spend):
    diary = pd.read_csv(C.REF / "diary_payments_by_year.csv").set_index("year")
    inc = pd.read_csv(C.REF / "diary_instrument_share_by_income_2024.csv")
    tier_income = pd.read_csv(C.INTER / "ce_tier_income.csv", index_col=0)["2022"]
    share = {}
    for t in TIERS:
        y = tier_income[t]
        band = inc[(inc.income_low <= y) & ((inc.income_high.isna()) | (inc.income_high >= y))].iloc[0]
        share[t] = band.credit_share_pct / 100
    mean_share = np.mean(list(share.values()))
    rows = []
    for year in C.YEARS:
        dy = diary.loc[min(year, 2024)]
        overall_share = dy.credit_share_pct / 100
        for t in TIERS:
            count = dy.credit_per_month * C.PURCHASE_SHARE_OF_PAYMENTS * share[t] / mean_share / C.CARD_HOLDING_SHARE
            dollars = spend.loc[t] * share[t] * (overall_share / 0.35) / C.CARD_HOLDING_SHARE / 12
            base_ticket = pd.Series({c: C.TICKET[c][0] for c in C.CATS})
            raw_counts = dollars / base_ticket
            k = raw_counts.sum() / count
            for c in C.CATS:
                rows.append([t, year, c, share[t], count, dollars[c], raw_counts[c] / raw_counts.sum(),
                             base_ticket[c] * k, C.TICKET[c][1], k])
    return pd.DataFrame(rows, columns=["tier", "year", "category", "credit_share", "purchases_per_month",
                                       "dollars_per_month", "count_share", "ticket_mean_2022usd", "sigma",
                                       "ticket_scale"])


def main():
    r = detail_ratios()
    spend = card_able_spend(ce_items(2022), r)
    spend.round(1).to_csv(C.INTER / "tier_category_spend_2022.csv")
    cf = city_factors()
    cf.to_csv(C.INTER / "city_factors.csv", index=False)
    m = monthly_table()
    m.to_csv(C.INTER / "monthly.csv", index=False)
    ty = tier_year_params(spend)
    ty.to_csv(C.INTER / "params_tier_year.csv", index=False)

    print("detail ratios:", {k: round(v, 3) for k, v in r.items()})
    print("\ncard-able $/household/yr (CE 2022):\n", spend.sum(axis=1).round(0).to_dict())
    print("\ncategory share of dollars, tier q3 (%):\n", (100 * spend.loc["q3"] / spend.loc["q3"].sum()).round(1).to_dict())
    s = ty.groupby(["tier", "year"]).agg(purchases=("purchases_per_month", "first"),
                                         dollars=("dollars_per_month", "sum")).reset_index()
    s["avg_ticket_2022usd"] = s.dollars / s.purchases
    print("\n", s.round(1).pivot(index="tier", columns="year", values=["purchases", "avg_ticket_2022usd"]))
    print("\ncity factors (gas, grocery, restaurant):\n",
          cf[cf.category.isin(["gas", "grocery", "restaurant"])].pivot(index="metro", columns="category", values="factor").round(2))


if __name__ == "__main__":
    main()
