from src.ui.limits import DemoLimits


def test_off_by_default():
    d = DemoLimits()
    assert all(d.check("a") is None for _ in range(100))


def test_daily_cap_and_reset():
    t = [0.0]
    d = DemoLimits(daily=2, clock=lambda: t[0])
    assert d.check("a") is None and d.check("b") is None
    assert d.check("c") is not None
    t[0] += 86400 * 2
    assert d.check("c") is None


def test_per_ip_hourly():
    t = [1000.0]
    d = DemoLimits(per_ip_hour=1, clock=lambda: t[0])
    assert d.check("a") is None
    assert d.check("a") is not None
    assert d.check("b") is None
    t[0] += 3601
    assert d.check("a") is None


def test_plain_text_handles_gradio6_list_content():
    from src.ui.app import plain_text
    assert plain_text("abc") == "abc"
    assert plain_text([{"type": "text", "text": "שלום"}, {"type": "text", "text": "עולם"}]) == "שלום עולם"
    assert plain_text(None) == ""
