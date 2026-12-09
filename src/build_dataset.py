import re
from datetime import date

import pandas as pd

from src.fetch import fetch_month, RAW, START_YEAR

def load_all() -> pd.DataFrame:
    RAW.mkdir(parents=True, exist_ok=True)
    today = date.today()
    frames = []
    for kind in ("drug", "food"):
        for y in range(START_YEAR, today.year + 1):
             for m in range(1, 13):

            # Current month aur future months skip karo
                if (y, m) >= (today.year, today.month):
                        break

                rows = fetch_month(kind, y, m)

                if rows:
                   frames.append(
                       pd.DataFrame(rows).assign(source=kind)
                    )
        print(f"{kind}: download done")
    df = pd.concat(frames, ignore_index=True)
    n0 = len(df)
    df = df.drop_duplicates(subset=["source", "recall_number"])
    print(f"rows: {n0} -> {len(df)} after dedupe on recall_number")
    return df


# ----------------------------------------------------------------------------
# 2. Prep
# ----------------------------------------------------------------------------
def norm_firm(name):
    """Basic firm-name cleaning. Top firms ka mapping baad mein manually check kar."""
    if not isinstance(name, str):
        return None
    s = re.split(r"\bdba\b", name.lower())[0]
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|pvt|private|lp|llp)\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def prep(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["report_date"] = pd.to_datetime(df["report_date"], format="%Y%m%d", errors="coerce")
    df["year"] = df["report_date"].dt.year
    df["firm"] = df["recalling_firm"].map(norm_firm)
    return df
