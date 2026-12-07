"""Download IIMA Indian Fama-French-Momentum factors (survivorship-bias adjusted).
Source: Agarwalla, Jacob & Varma, IIM Ahmedabad:
https://faculty.iima.ac.in/iffm/Indian-Fama-French-Momentum/"""
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "factors"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://faculty.iima.ac.in/iffm/Indian-Fama-French-Momentum/DATA/"
FILES = {"iima_4f_monthly.csv": "2025-12_FourFactors_and_Market_Returns_Monthly_SurvivorshipBiasAdjusted.csv",
         "iima_4f_daily.csv": "2025-12_FourFactors_and_Market_Returns_Daily_SurvivorshipBiasAdjusted.csv"}

for local, remote in FILES.items():
    r = requests.get(BASE + remote, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    r.raise_for_status()
    (OUT / local).write_bytes(r.content)
    print("saved", local)
