from src.ui.app import display_rows


def test_display_rounding_only_changes_presentation():
    raw = [["BSBEV", 6154115.339999997, 3, 2.0]]
    shown = display_rows(raw)
    assert shown == [["BSBEV", 6154115.34, 3, 2]]
    assert raw[0][1] == 6154115.339999997
