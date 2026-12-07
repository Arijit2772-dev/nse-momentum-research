"""Download NSE equity bhavcopies (every listed stock, every day) 2009 -> today.

Bhavcopies contain *all* traded securities on each date, including stocks that
were later delisted, so they allow a survivorship-bias-free universe.
"""
import concurrent.futures as cf
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "bhav"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
NEW_FMT_FROM = pd.Timestamp("2024-07-08")


def urls(d: pd.Timestamp):
    old = (f"https://nsearchives.nseindia.com/content/historical/EQUITIES/{d.year}/"
           f"{d.strftime('%b').upper()}/cm{d.strftime('%d%b%Y').upper()}bhav.csv.zip")
    new = f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    return [new, old] if d >= NEW_FMT_FROM else [old, new]


def get(d):
    out = OUT / f"{d:%Y%m%d}.zip"
    miss = OUT / f"{d:%Y%m%d}.none"
    if out.exists() or miss.exists():
        return "cached"
    for u in urls(d):
        for attempt in range(3):
            try:
                resp = requests.get(u, headers=UA, timeout=30)
                if resp.status_code == 200 and resp.content[:2] == b"PK":
                    out.write_bytes(resp.content)
                    return "ok"
                if resp.status_code == 404:
                    break
            except requests.RequestException:
                pass
            time.sleep(2 * (attempt + 1))
    miss.touch()  # holiday / not available
    return "none"


def main():
    days = pd.bdate_range("2009-01-01", pd.Timestamp.today().normalize())
    stats = {"ok": 0, "none": 0, "cached": 0}
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        for i, res in enumerate(ex.map(get, days)):
            stats[res] += 1
            if i % 250 == 0:
                print(i, len(days), stats, flush=True)
    print("done", stats)


if __name__ == "__main__":
    main()
