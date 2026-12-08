"""
Источник: https://bo.nalog.gov.ru — открытые JSON-методы сайта:
  /advanced-search/organizations/search?query=<ИНН>  - карточка организации (ОКВЭД, регион)
  /nbo/organizations/{id}/bfo/                       - отчётность по годам:
        gainSum  — выручка, тыс. руб.
        actives  — активы, тыс. руб.
        financialResult.current2400 — чистая прибыль, тыс. руб.
"""
import re
import time
from pathlib import Path

import pandas as pd
import requests

BASE = "https://bo.nalog.gov.ru"
YEARS = ["2023", "2024", "2025"]
session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0 (study project)", "Accept": "application/json"})


def get_json(url, retries=3):
    for i in range(retries):
        try:
            r = session.get(url, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(2 * (i + 1))
    return None


def company(inn: str) -> dict:
    rec = {"inn": inn, "found": False}
    res = get_json(f"{BASE}/advanced-search/organizations/search?query={inn}&page=0") or {}
    org = next((c for c in res.get("content", []) if re.sub(r"<[^>]+>", "", c.get("inn", "")) == inn), None)
    if not org:
        return rec
    rec.update(found=True, name=org.get("shortName"), okved=org.get("okved2"),
               region=org.get("region"), status=org.get("statusCode"))
    reports = get_json(f"{BASE}/nbo/organizations/{org['id']}/bfo/") or []
    for y in YEARS:
        f = next((b for b in reports if b.get("period") == y), None)
        fr = (((f or {}).get("typeCorrections") or [{}])[0].get("correction") or {}).get("financialResult") or {}
        rec[f"rev{y}"] = f.get("gainSum") if f else None
        rec[f"assets{y}"] = f.get("actives") if f else None
        rec[f"profit{y}"] = fr.get("current2400") if f else None
    return rec


def main():
    reg = pd.read_csv("../data/hotels_LO_registry.csv", sep=";", dtype={"inn": str})
    ul = reg[reg["ownerKind"] == "ЮЛ"]
    owners = ul.groupby("inn").agg(nObj=("reg", "count"), rooms=("rooms", "sum"),
                                   types=("type", lambda s: "".join(t[0] for t in s))).reset_index()
    rows = []
    for i, r in owners.iterrows():
        rows.append({**company(r["inn"]), "nObj": r["nObj"], "rooms": r["rooms"], "types": r["types"]})
        time.sleep(0.3)
        if i % 25 == 0:
            print(f"{i}/{len(owners)}")
    df = pd.DataFrame(rows)
    Path("data").mkdir(exist_ok=True)
    df.to_csv("data/hotels_LO_owners_finance.csv", sep=";", index=False, encoding="utf-8-sig")
    print(f"Найдено в ГИР БО: {df['found'].sum()} из {len(df)}")


if __name__ == "__main__":
    main()
