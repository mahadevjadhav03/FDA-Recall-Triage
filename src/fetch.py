"""openFDA enforcement data ko month-wise download karke raw JSON cache karta hai."""
import calendar
import json
import time
from pathlib import Path

import requests

BASE = "https://api.fda.gov/{kind}/enforcement.json"
RAW = Path("data/raw/full")
START_YEAR = 2012
LIMIT = 1000   # ek month window mein itne rows nahi hone chahiye
PAUSE = 0.4    # requests ke beech chhota gap


# ----------------------------------------------------------------------------
# 1. Download (month windows -> paging ki zaroorat nahi, skip limit ka issue nahi)
# ----------------------------------------------------------------------------
def fetch_month(kind: str, year: int, month: int) -> list:

    out = RAW / f"{kind}_{year}{month:02d}.json"

    # Already downloaded data reuse karo
    if out.exists():
        return json.loads(
            out.read_text(encoding="utf-8")
        )

    last_day = calendar.monthrange(year, month)[1]

    search = (
        f"report_date:[{year}{month:02d}01 "
        f"TO {year}{month:02d}{last_day}]"
    )

    params = {
        "search": search,
        "limit": LIMIT
    }

    for attempt in range(1, 4):

        try:
            r = requests.get(
                BASE.format(kind=kind),
                params=params,
                timeout=60
            )

            # No matching records
            if r.status_code == 404:
                rows = []

                out.write_text(
                    json.dumps(rows),
                    encoding="utf-8"
                )

                return rows

            r.raise_for_status()

            payload = r.json()

            rows = payload.get("results", [])

            total = payload.get(
                "meta", {}
            ).get(
                "results", {}
            ).get(
                "total", len(rows)
            )

            if total > len(rows):
                print(
                    f"WARNING {kind} {year}-{month:02d}: "
                    f"total={total}, fetched={len(rows)}"
                )

            # Save only after successful response
            out.write_text(
                json.dumps(rows),
                encoding="utf-8"
            )

            time.sleep(PAUSE)

            return rows

        except (
            requests.RequestException,
            ValueError
        ) as error:

            print(
                f"{kind} {year}-{month:02d}: "
                f"attempt {attempt}/3 failed: {error}"
            )

            if attempt == 3:
                raise

            time.sleep(2 ** attempt)

    return []

