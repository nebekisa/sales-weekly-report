from src.ui import card_html, kpi_grid_html, status_html


def test_card_escapes_html_in_text():
    h = card_html("<b>x</b>", "<script>1</script>", 'a"b', 'tip"<')
    assert "<script>" not in h and "&lt;script&gt;" in h
    assert "<b>x</b>" not in h
    assert 'title="tip&quot;&lt;"' in h


def test_grid_contains_every_card():
    h = kpi_grid_html([("Net sales", "10.00", "Gross 12.00"), ("Orders", "3", "")])
    assert h.count('class="sw-card"') == 2 and "Net sales" in h and "Orders" in h


def test_status_strip_shows_items_and_steps():
    h = status_html([("Data source", "Demo"), ("Rows analysed", "13,842")], ["File received", "Report ready"])
    assert "Demo" in h and "13,842" in h and "✓ File received" in h and "✓ Report ready" in h


def test_status_strip_escapes_file_names():
    assert "&lt;img" in status_html([("Data source", "<img src=x>")], [])