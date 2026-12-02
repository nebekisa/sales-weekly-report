"""Plain-language observations built only from numbers already calculated.
They describe what the data shows. They never explain why.
"""
from __future__ import annotations

import pandas as pd


def build_insights(k: dict, top: pd.DataFrame, countries, comp, daily_df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    net_products = k["gross_sales"] - k["refunds"]

    if not top.empty and net_products > 0:
        r = top.iloc[0]
        out.append(f"Top product by net sales: {r['product_name']} ({r['product_code']}), "
                   f"{r['net_sales'] / net_products * 100:.1f}% of net product sales.")
    if countries is not None and not countries.empty and net_products > 0:
        r = countries.iloc[0]
        out.append(f"Largest country by net sales: {r['country']}, "
                   f"{r['net_sales'] / net_products * 100:.1f}% of net product sales.")
    if k["gross_sales"] > 0:
        out.append(f"Refunds are {k['refunds'] / k['gross_sales'] * 100:.1f}% of gross sales.")
    pct = k.get("sale_rows_without_customer_pct")
    if pct:
        out.append(f"{pct:.1f}% of sales rows have no customer ID, so customer figures cover known customers only.")
    if not daily_df.empty and daily_df["gross_sales"].max() > 0:
        r = daily_df.loc[daily_df["gross_sales"].idxmax()]
        out.append(f"Highest-sales day: {r['date']:%a %d %b %Y} ({r['gross_sales']:,.2f} gross sales).")
    if comp:
        g = comp["table"].set_index("metric").loc["gross_sales"]
        prev = f"{comp['previous_week']:%d %b %Y}"
        if pd.isna(g["pct_change"]):
            text = (f"Gross sales changed by {g['change']:+,.2f} versus the previous week (week of {prev}); "
                    "no percentage because the previous week had no sales.")
        else:
            text = f"Gross sales changed {g['pct_change']:+.1f}% versus the previous week (week of {prev})."
        if not (comp["current_complete"] and comp["previous_complete"]):
            text += " One of the two weeks is incomplete in the data, so compare with care."
        out.append(text)
    return out