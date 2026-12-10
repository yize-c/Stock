"""Why a stock is blocked on the published site: prints its failed data checks.

Reads ``data/stocks/<code>.json`` from the published site (``portfolio.site_url``), which
already holds only what the export publishes, and prints the status, the problem and every
failed check with its detail. Usage: ``python scripts/probe_site_stock.py <site_url> <code>...``.
Standard library only, no tokens.
"""

from __future__ import annotations

import json
import sys
import urllib.request


def main(site: str, codes: list[str]) -> None:
    for code in codes:
        url = f"{site.rstrip('/')}/data/stocks/{code}.json"
        with urllib.request.urlopen(url, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
        status = body.get("status", "ok")
        print(f"== {code} {body.get('name', '')}: {status} as of {body.get('as_of')}")
        if body.get("problem"):
            print("  problem:", body["problem"])
        for check in (body.get("health") or {}).get("checks", []):
            if not check.get("passed"):
                print(f"  failed {check.get('name')}: {check.get('detail')}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
