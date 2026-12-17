"""Download the Northwind SQLite database (MIT license, jpwhite3/northwind-SQLite3).

The .db file is NOT committed to git (see .gitignore); run this once.
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db"
DEST = Path(__file__).resolve().parent / "northwind.db"


def main() -> None:
    if DEST.exists():
        print(f"already exists: {DEST}")
        return
    print(f"downloading {URL}")
    urllib.request.urlretrieve(URL, DEST)
    print(f"saved to {DEST}")


if __name__ == "__main__":
    main()
