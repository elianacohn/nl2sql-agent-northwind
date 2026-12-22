"""How a query result is shown. The agent steps and the CSV keep the raw names and values."""
from __future__ import annotations

import re

# Columns of the database and the names the models usually give to computed columns.
HEBREW_HEADERS = {
    "customerid": "קוד לקוח", "companyname": "שם החברה", "customername": "שם הלקוח", "customer": "לקוח",
    "contactname": "איש קשר", "city": "עיר", "region": "אזור", "country": "מדינה", "phone": "טלפון",
    "orderid": "מספר הזמנה", "orderdate": "תאריך הזמנה", "shippeddate": "תאריך משלוח",
    "requireddate": "תאריך נדרש", "lastorderdate": "הזמנה אחרונה", "lastorder": "הזמנה אחרונה",
    "firstorderdate": "הזמנה ראשונה", "firstorder": "הזמנה ראשונה", "freight": "דמי משלוח",
    "shipcountry": "מדינת יעד", "shipcity": "עיר יעד",
    "productid": "קוד מוצר", "productname": "שם המוצר", "product": "מוצר", "unitprice": "מחיר ליחידה",
    "quantity": "כמות", "discount": "הנחה", "unitsinstock": "יחידות במלאי", "unitsonorder": "יחידות בהזמנה",
    "reorderlevel": "סף להזמנה חוזרת", "quantityperunit": "כמות באריזה",
    "categoryid": "קוד קטגוריה", "categoryname": "קטגוריה", "category": "קטגוריה",
    "supplierid": "קוד ספק", "suppliername": "שם הספק", "supplier": "ספק",
    "employeeid": "קוד עובד", "employeename": "שם העובד", "employee": "עובד",
    "firstname": "שם פרטי", "lastname": "שם משפחה", "fullname": "שם מלא",
    "shipperid": "קוד משלח", "shippername": "שם המשלח", "shipper": "משלח", "shipvia": "קוד משלח",
    "revenue": "הכנסות", "totalrevenue": "סך הכנסות", "rev": "הכנסות", "sales": "מכירות",
    "totalsales": "סך מכירות", "totalquantity": "כמות כוללת", "totalqty": "כמות כוללת",
    "quantitysold": "כמות שנמכרה", "totalquantitysold": "כמות שנמכרה", "unitssold": "יחידות שנמכרו",
    "ordercount": "מספר הזמנות", "orderscount": "מספר הזמנות", "numorders": "מספר הזמנות",
    "numberoforders": "מספר הזמנות", "totalorders": "מספר הזמנות", "orders": "מספר הזמנות",
    "customercount": "מספר לקוחות", "numcustomers": "מספר לקוחות", "productcount": "מספר מוצרים",
    "numproducts": "מספר מוצרים", "averageordervalue": "ממוצע להזמנה", "avgordervalue": "ממוצע להזמנה",
    "avgprice": "מחיר ממוצע", "averageprice": "מחיר ממוצע", "year": "שנה", "month": "חודש",
    "quarter": "רבעון", "count": "כמות", "cnt": "כמות", "total": "סך הכול", "percentage": "אחוז", "percent": "אחוז",
}


def hebrew_headers(columns: list) -> list[str]:
    """Known column names in Hebrew. A name that is not in the list stays as it is.

    If two columns would get the same Hebrew title, both keep their original names.
    """
    shown = [HEBREW_HEADERS.get(re.sub(r"[^a-z]", "", str(c).lower()), str(c)) for c in columns]
    return [str(c) if shown.count(h) > 1 else h for c, h in zip(columns, shown)]


_TABLE = re.compile(r"(?:^[ \t]*\|.*\|[ \t]*(?:\n|$)){2,}", re.MULTILINE)
_SEPARATOR = re.compile(r"^[\s|:\-]+$")


def without_repeated_table(answer: str, row_count: int) -> str:
    """Remove a Markdown table from the chat bubble when the results table shows the same rows.

    Only a table with exactly as many rows as the result is removed, and only if some
    text is left, so no information that appears nowhere else can disappear.
    """
    def drop(match: re.Match) -> str:
        lines = [line for line in match.group(0).splitlines() if line.strip()]
        rows = [line for line in lines[1:] if not _SEPARATOR.match(line)]
        return "" if row_count and len(rows) == row_count else match.group(0)

    short = re.sub(r"\n{3,}", "\n\n", _TABLE.sub(drop, answer or "")).strip()
    return short or answer
