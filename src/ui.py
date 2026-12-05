"""Visual components: CSS and small HTML builders. No business logic here."""
from __future__ import annotations

import html

import streamlit as st

CSS = """<style>
.block-container{padding-top:2rem;max-width:1200px}
.sw-title{font-size:2rem;font-weight:700;color:#1F4E79;letter-spacing:-0.02em;line-height:1.1}
.sw-sub{color:#5F6B7A;font-size:1.02rem;margin:.25rem 0 1.1rem}
.sw-strip{display:flex;flex-wrap:wrap;gap:.5rem 1.6rem;padding:.8rem 1rem;background:#F6F8FA;
border:1px solid #E3E8EE;border-radius:10px;margin-bottom:.7rem}
.sw-item{font-size:.82rem;color:#5F6B7A}.sw-item b{display:block;font-size:.92rem;color:#1B2733;font-weight:600}
.sw-steps{font-size:.82rem;color:#2E7D32;margin-bottom:1.3rem}.sw-steps span{margin-right:1.1rem}
.sw-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px;margin:.4rem 0 1rem}
.sw-card{background:#fff;border:1px solid #E3E8EE;border-radius:12px;padding:1.1rem 1.2rem;
box-shadow:0 1px 3px rgba(16,24,40,.06)}
.sw-label{font-size:.85rem;color:#5F6B7A;font-weight:600}
.sw-value{font-size:2rem;font-weight:700;color:#1B2733;margin:.15rem 0;letter-spacing:-0.02em}
.sw-delta{font-size:.9rem;font-weight:600;margin:.1rem 0 .25rem}
.sw-up{color:#2E7D32}.sw-down{color:#C62828}.sw-flat{color:#5F6B7A}
.sw-subline{font-size:.82rem;color:#5F6B7A}
.sw-section{font-size:1.2rem;font-weight:700;color:#1B2733;margin:1.6rem 0 .4rem}
.sw-summary{max-width:640px}.sw-sum-row{display:flex;justify-content:space-between;gap:1rem;padding:.45rem 0;border-bottom:1px solid #EEF1F4;font-size:.92rem;color:#5F6B7A}.sw-sum-row b{color:#1B2733;text-align:right}
.sw-summary{max-width:640px}.sw-sum-row{display:flex;justify-content:space-between;gap:1rem;padding:.45rem 0;border-bottom:1px solid #EEF1F4;font-size:.92rem;color:#5F6B7A}.sw-sum-row b{color:#1B2733;text-align:right}
</style>"""

_TONES = {"up": "sw-up", "down": "sw-down", "flat": "sw-flat"}


def delta_text(ch: dict | None, decimals: int = 0) -> tuple[str, str]:
    """Plain-language change line and tone for a KPI card."""
    if not ch or ch.get("change") is None:
        return "No earlier period in the data to compare", "flat"
    c, pct = ch["change"], ch.get("pct")
    arrow, tone = ("▲", "up") if c > 0 else ("▼", "down") if c < 0 else ("■", "flat")
    if pct is None:
        return f"{arrow} {c:+,.{decimals}f} vs previous period (no % available)", tone
    return f"{arrow} {abs(pct):.1f}% vs previous period", tone


def card_html(label: str, value: str, sub: str = "", help_text: str = "", delta: str = "", tone: str = "") -> str:
    e = html.escape
    tip = f' title="{e(help_text, quote=True)}"' if help_text else ""
    d = f'<div class="sw-delta {_TONES.get(tone, "sw-flat")}">{e(delta)}</div>' if delta else ""
    return (f'<div class="sw-card"{tip}><div class="sw-label">{e(label)}</div>'
            f'<div class="sw-value">{e(value)}</div>{d}<div class="sw-subline">{e(sub)}</div></div>')


def kpi_grid_html(cards: list[tuple]) -> str:
    return '<div class="sw-grid">' + "".join(card_html(*c) for c in cards) + "</div>"


def status_html(items: list[tuple[str, str]], steps: list[str]) -> str:
    e = html.escape
    strip = "".join(f'<div class="sw-item">{e(k)}<b>{e(v)}</b></div>' for k, v in items)
    done = "".join(f"<span>✓ {e(s)}</span>" for s in steps)
    return f'<div class="sw-strip">{strip}</div><div class="sw-steps">{done}</div>'


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header() -> None:
    st.markdown('<div class="sw-title">Sales Weekly</div>'
                '<div class="sw-sub">Turn your sales spreadsheet into a clear weekly business report.</div>',
                unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="sw-section">{html.escape(title)}</div>', unsafe_allow_html=True)


def render_status(items, steps) -> None:
    st.markdown(status_html(items, steps), unsafe_allow_html=True)


def render_kpis(cards) -> None:
    st.markdown(kpi_grid_html(cards), unsafe_allow_html=True)

def summary_card_html(rows: list[tuple[str, str]]) -> str:
    e = html.escape
    body = "".join(f'<div class="sw-sum-row"><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in rows)
    return f'<div class="sw-card sw-summary"><div class="sw-label">WEEKLY SALES SUMMARY</div>{body}</div>'


def render_summary(rows) -> None:
    st.markdown(summary_card_html(rows), unsafe_allow_html=True)

def summary_card_html(rows: list[tuple[str, str]]) -> str:
    e = html.escape
    body = "".join(f'<div class="sw-sum-row"><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in rows)
    return f'<div class="sw-card sw-summary"><div class="sw-label">WEEKLY SALES SUMMARY</div>{body}</div>'


def render_summary(rows) -> None:
    st.markdown(summary_card_html(rows), unsafe_allow_html=True)