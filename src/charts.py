"""Plotly charts. Pure functions: take metric tables, return figures."""
from __future__ import annotations

import plotly.graph_objects as go

PRIMARY = "#1F4E79"
ACCENT = "#C55A11"


def _style(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=16)),
        height=height,
        margin=dict(l=10, r=10, t=50, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_yaxes(gridcolor="#E6E6E6", zeroline=True, zerolinecolor="#BBBBBB")
    return fig


def weekly_chart(w) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(
        x=w["week_start"], y=w["gross_sales"], name="Gross sales",
        marker=dict(color=PRIMARY, opacity=[1.0 if c else 0.45 for c in w["complete_week"]]),
        customdata=w[["orders", "complete_week"]].to_numpy(),
        hovertemplate=("Week of %{x|%d %b %Y}<br>Gross sales: %{y:,.2f}"
                       "<br>Orders: %{customdata[0]}<br>Complete week: %{customdata[1]}<extra></extra>"),
    )
    fig.add_scatter(
        x=w["week_start"], y=w["net_sales"], name="Net sales", mode="lines+markers",
        line=dict(color=ACCENT, width=3),
        hovertemplate="Week of %{x|%d %b %Y}<br>Net sales: %{y:,.2f}<extra></extra>",
    )
    fig.update_xaxes(tickvals=w["week_start"], tickformat="%d %b")
    return _style(fig, "Weekly sales (lighter bar = week not fully covered by the data)")


def daily_chart(d) -> go.Figure:
    fig = go.Figure()
    fig.add_scatter(
        x=d["date"], y=d["gross_sales"], name="Gross sales", mode="lines+markers",
        line=dict(color=PRIMARY, width=2),
        customdata=d[["orders"]].to_numpy(),
        hovertemplate="%{x|%a %d %b %Y}<br>Gross sales: %{y:,.2f}<br>Orders: %{customdata[0]}<extra></extra>",
    )
    fig.update_xaxes(tickformat="%d %b")
    return _style(fig, "Daily gross sales")


def _hbar(df, label, value_col, title, hover_name) -> go.Figure:
    d = df.iloc[::-1]  # largest bar on top
    fig = go.Figure(go.Bar(
        x=d[value_col], y=label.iloc[::-1], orientation="h", marker_color=PRIMARY,
        customdata=d[["gross_sales", "refunds"]].to_numpy(),
        text=[f"{v:,.0f}" for v in d[value_col]], textposition="outside", cliponaxis=False,
        hovertemplate=hover_name + "<br>Net sales: %{x:,.2f}<br>Gross: %{customdata[0]:,.2f}"
                                   "<br>Refunds: %{customdata[1]:,.2f}<extra></extra>",
    ))
    fig.update_xaxes(gridcolor="#E6E6E6")
    return _style(fig, title, height=max(300, 34 * len(d) + 110))


def products_chart(t) -> go.Figure:
    label = t["product_name"].astype(str).str.slice(0, 32) + " (" + t["product_code"].astype(str) + ")"
    return _hbar(t, label, "net_sales", "Top products by net sales", "%{y}")


def countries_chart(c) -> go.Figure:
    return _hbar(c, c["country"].astype(str), "net_sales", "Top countries by net sales", "%{y}")