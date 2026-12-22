from src.ui.display import hebrew_headers, without_repeated_table

TABLE = "| CustomerID | OrderCount |\n|---|---|\n| BSBEV | 210 |\n| HUNGC | 198 |"


def test_known_headers_are_hebrew_and_unknown_stay():
    assert hebrew_headers(["CustomerID", "Order_Count", "SomethingElse"]) == ["קוד לקוח", "מספר הזמנות", "SomethingElse"]


def test_two_columns_never_get_the_same_title():
    assert hebrew_headers(["Revenue", "rev", "City"]) == ["Revenue", "rev", "עיר"]


def test_repeated_table_is_removed_and_text_stays():
    assert without_repeated_table(f"מספר ההזמנות:\n\n{TABLE}\n\nההנחה: כל השנים.", 2) == "מספר ההזמנות:\n\nההנחה: כל השנים."


def test_table_stays_when_it_is_not_the_displayed_result():
    text = f"מספר ההזמנות:\n\n{TABLE}"
    assert without_repeated_table(text, 5) == text
    assert without_repeated_table(text, 0) == text


def test_answer_is_never_emptied():
    assert without_repeated_table(TABLE, 2) == TABLE
