"""Why 2345's 2026-12-04 ex-rights event has no matching declaration (2026-12-11 export).

Prints, for one stock: FinMind's ex-rights/dividend events (date, label and the computed
before/reference ratio, no prices), FinMind's dividend declarations (dates and the names of the
non-zero fields, no values) and the TWSE ex-rights preview rows (open data) that the daily
exports cached. Usage: ``python scripts/probe_ex_rights.py <code> <cache.sqlite>``. Needs
FINMIND_TOKEN; a few FinMind requests, no FinMind cache.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from datetime import date
from pathlib import Path

from stock_research.config import Secrets, load_config
from stock_research.data.cache import Cache
from stock_research.data.market_data import MarketData

DATES = ("AnnouncementDate", "CashExDividendTradingDate", "StockExDividendTradingDate")


def main(code: str, export_cache: str) -> None:
    config = load_config()
    with tempfile.TemporaryDirectory() as tmp, Cache(Path(tmp) / "cache.sqlite") as cache:
        client = MarketData.open(config, Secrets(None), cache)._finmind._client
        events = client.dataset(
            "TaiwanStockDividendResult", data_id=code, start_date=date(2024, 1, 1), allow_empty=True
        )
        print(f"== {code} TaiwanStockDividendResult since 2024")
        for row in events.to_dict("records"):
            ratio = float(row["before_price"]) / float(row["reference_price"])
            print(" ", row["date"], repr(row["stock_or_cache_dividend"]), f"ratio {ratio:.5f}")
        declared = client.dataset(
            "TaiwanStockDividend", data_id=code, start_date=date(2024, 1, 1), allow_empty=True
        )
        print(f"== {code} TaiwanStockDividend since 2024")
        for row in declared.to_dict("records"):
            nonzero = sorted(
                k for k, v in row.items() if isinstance(v, int | float) and v and k != "year"
            )
            dates = {k: row.get(k) for k in DATES}
            print(" ", repr(row.get("year")), row.get("date"), dates, "non-zero:", nonzero)
    conn = sqlite3.connect(f"file:{export_cache}?mode=ro", uri=True)
    print(f"== {code} in cached TWSE TWT48U_ALL reads")
    seen = set()
    for fetched_at, payload in conn.execute(
        "SELECT fetched_at, payload FROM raw_responses WHERE endpoint LIKE '%/TWT48U_ALL' "
        "ORDER BY fetched_at"
    ):
        for row in json.loads(payload):
            if str(row.get("Code")).strip() == code:
                text = json.dumps(row, ensure_ascii=False)
                if text not in seen:
                    seen.add(text)
                    print(" ", fetched_at[:16], text)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
