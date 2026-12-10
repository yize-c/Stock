"""The TWSE/TPEx open-data responses the daily exports cached (restored from the export cache).

For each cached read of the two daily closes and the two ex-rights endpoints this prints when it
was fetched (Taipei time) and the distinct dates it held, so the exchanges' update times and the
days the dates disagreed can be read off. Every tpex_exright_daily row whose date is not in the
ROC form is printed in full (open data). Usage: ``python scripts/probe_open_data_cache.py
<cache.sqlite>``. Standard library only, no tokens, no network.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

TAIPEI = ZoneInfo("Asia/Taipei")
ENDPOINTS = (
    "STOCK_DAY_ALL",
    "tpex_mainboard_daily_close_quotes",
    "TWT48U_ALL",
    "tpex_exright_daily",
)
ROC = re.compile(r"\d{6,7}")


def main(path: str) -> None:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    for name in ENDPOINTS:
        rows = conn.execute(
            "SELECT fetched_at, payload FROM raw_responses WHERE endpoint LIKE ? "
            "ORDER BY fetched_at",
            (f"%/{name}",),
        ).fetchall()
        print(f"\n== {name}: {len(rows)} cached reads")
        for fetched_at, payload in rows:
            local = datetime.fromisoformat(fetched_at).astimezone(TAIPEI)
            try:
                body = json.loads(payload)
            except ValueError:
                print(f"  {local:%m-%d %a %H:%M} not JSON: {payload[:80]!r}")
                continue
            if not isinstance(body, list):
                print(f"  {local:%m-%d %a %H:%M} not a list: {str(body)[:80]}")
                continue
            dates = Counter(str(r.get("Date", "")).strip() for r in body)
            print(f"  {local:%m-%d %a %H:%M} rows {len(body)} dates {dict(sorted(dates.items()))}")
            if name == "tpex_exright_daily":
                for row in body:
                    if not ROC.fullmatch(str(row.get("Date", "")).strip()):
                        print("    non-ROC row", json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
