from src.ui.app import display_headers, display_rows


def test_display_rounding_only_changes_presentation():
    raw = [["BSBEV", 6154115.339999997, 3, 2.0]]
    shown = display_rows(raw)
    assert shown == [["BSBEV", 6154115.34, 3, 2]]
    assert raw[0][1] == 6154115.339999997


def test_headers_translated_for_display_only():
    assert display_headers(["CustomerID", "CompanyName", "Revenue", "Orders"]) == [
        "מזהה לקוח", "שם החברה", "הכנסות", "הזמנות"]
    assert display_headers(["total_revenue", "MysteryColumn"]) == ["הכנסות", "MysteryColumn"]
