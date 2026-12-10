"""Why the daily export has failed since 2026-11-27: the TWSE/TPEx open data it reads.

Two failures repeat in the export logs: TPEx ``tpex_exright_daily`` sent a Gregorian date
(``"20261208"``) where the fetcher expects ROC (``"1151208"``), and the TWSE and TPEx daily closes
were on different days. This prints, for each open-data endpoint the export reads, the HTTP
headers that say when it changed, the row count, the field names and the distinct dates. For
the ex-rights endpoint it prints each row's date, code, kind and which fields are empty (no
prices). With POLL_MINUTES > 0 it then re-reads the two daily closes every 5 minutes and prints
their dates. Standard library only, no tokens.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

TWSE = "https://openapi.twse.com.tw/v1/exchangeReport"
TPEX = "https://www.tpex.org.tw/openapi/v1"
TAIPEI = ZoneInfo("Asia/Taipei")
HEADERS = ("Date", "Last-Modified", "ETag", "Cache-Control", "Age", "Expires")


def now() -> str:
    moment = datetime.now(UTC)
    return f"{moment:%Y-%m-%dT%H:%M:%SZ} (Taipei {moment.astimezone(TAIPEI):%m-%d %H:%M})"


def read(url: str) -> tuple[int, dict[str, str], object]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        headers = {name: response.headers.get(name, "") for name in HEADERS}
        return response.status, headers, json.loads(response.read().decode("utf-8-sig"))


def describe(name: str, url: str, date_field: str) -> list[dict]:
    print(f"\n== {name} at {now()}")
    try:
        status, headers, rows = read(url)
    except Exception as exc:  # noqa: BLE001 - a probe reports every failure and goes on
        print("  failed:", type(exc).__name__, str(exc)[:200])
        return []
    print("  status", status, {k: v for k, v in headers.items() if v})
    if not isinstance(rows, list):
        print("  not a list:", type(rows).__name__, str(rows)[:200])
        return []
    print("  rows", len(rows))
    if rows:
        print("  fields", list(rows[0]))
        dates = Counter(str(r.get(date_field)) for r in rows)
        print(f"  {date_field} values", dict(sorted(dates.items())[-8:]))
    return rows


def closes_days() -> str:
    days = []
    for url, field in (
        (f"{TWSE}/STOCK_DAY_ALL", "Date"),
        (f"{TPEX}/tpex_mainboard_daily_close_quotes", "Date"),
    ):
        try:
            _, headers, rows = read(url)
            values = sorted({str(r.get(field)) for r in rows}) if isinstance(rows, list) else []
            days.append(f"{values} (Last-Modified {headers['Last-Modified'] or '-'})")
        except Exception as exc:  # noqa: BLE001
            days.append(f"failed {type(exc).__name__}")
    return f"TWSE {days[0]}  TPEx {days[1]}"


def main() -> None:
    describe("TWSE STOCK_DAY_ALL", f"{TWSE}/STOCK_DAY_ALL", "Date")
    describe("TPEx daily close quotes", f"{TPEX}/tpex_mainboard_daily_close_quotes", "Date")
    describe("TWSE TWT48U_ALL (ex-rights preview)", f"{TWSE}/TWT48U_ALL", "Date")
    rows = describe("TPEx tpex_exright_daily", f"{TPEX}/tpex_exright_daily", "Date")
    for row in rows:
        empty = [k for k, v in row.items() if str(v).strip() in ("", "--", "---")]
        code = str(row.get("SecuritiesCompanyCode", "")).strip()
        kind = str(row.get("ExRightsDiviend", "")).strip()
        print("   ", repr(row.get("Date")), repr(code), repr(kind), "empty:", empty)
    describe("TPEx listed companies", f"{TPEX}/mopsfin_t187ap03_O", "Date")
    describe("TPEx total return index", f"{TPEX}/tpex_reward_index", "Date")
    describe("TPEx index", f"{TPEX}/tpex_index", "Date")

    minutes = int(os.environ.get("POLL_MINUTES", "0"))
    if minutes:
        print(f"\n== daily closes every 5 minutes for {minutes} minutes")
        end = time.monotonic() + minutes * 60
        while True:
            print(" ", now(), closes_days(), flush=True)
            if time.monotonic() + 300 > end:
                break
            time.sleep(300)


if __name__ == "__main__":
    main()
