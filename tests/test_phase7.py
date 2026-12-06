import ast
from pathlib import Path

import pandas as pd

from src.metrics import week_comparison
from src.ui import md_escape

SRC = Path(__file__).resolve().parents[1] / "src"


def test_md_escape_neutralises_dollar_signs_links_and_emphasis():
    out = md_escape("Mug $5 and $10 [click](http://example.com) *bold* _it_ `code` <b>")
    assert "\\$5" in out and "\\$10" in out
    assert "\\[click\\]" in out
    assert "\\*bold\\*" in out and "\\_it\\_" in out
    assert "\\`code\\`" in out and "\\<b\\>" in out


def test_md_escape_leaves_plain_text_alone_and_accepts_non_strings():
    assert md_escape("Top product: WHITE HEART (85123A) 12.5%") == "Top product: WHITE HEART (85123A) 12.5%"
    assert md_escape(ValueError("bad $ value")) == "bad \\$ value"


def test_week_comparison_gives_no_percentage_when_previous_value_is_negative():
    w = pd.DataFrame({
        "week_start": pd.to_datetime(["2010-02-01", "2010-02-08"]),
        "gross_sales": [100.0, 200.0], "net_sales": [-50.0, 100.0], "orders": [1, 2],
        "avg_order_value": [100.0, 100.0], "units_sold": [5.0, 10.0]})
    t = week_comparison(w)["table"].set_index("metric")
    assert t.loc["net_sales", "change"] == 150.0
    assert pd.isna(t.loc["net_sales", "pct_change"])
    assert t.loc["gross_sales", "pct_change"] == 100.0


def test_no_function_or_class_is_defined_twice_in_a_module():
    for f in sorted(SRC.glob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8-sig"))
        names = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
        assert len(names) == len(set(names)), f"{f.name} defines twice: {sorted({n for n in names if names.count(n) > 1})}"