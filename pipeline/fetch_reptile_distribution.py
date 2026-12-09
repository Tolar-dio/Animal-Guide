"""Distribution text for each reptile, from The Reptile Database via ChecklistBank.

Source: ChecklistBank dataset 1008 (The Reptile Database, CC BY 4.0). The bulk export carries
no distribution records, so this reads each species' /distribution endpoint, four at a time.
Resumable: results are cached under cache/rdb_dist/ and the parquet is rewritten at the end.
Run it occasionally (the upstream list changes a few times a year); it is not in the weekly refresh.

Writes data/text/reptiles_distribution.parquet (key, distribution).
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from common import CACHE, CONFIG, DATA

URL = "https://api.checklistbank.org/dataset/1008/taxon/{id}/distribution"


def one(col_id: str) -> list[str]:
    path = CACHE / "rdb_dist" / f"{col_id}.json"
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(4):
        try:
            r = requests.get(URL.format(id=col_id), headers={"User-Agent": CONFIG["user_agent"]}, timeout=60)
            r.raise_for_status()
            areas = [d["area"]["name"].strip() for d in r.json() if d.get("area", {}).get("name")]
            path.write_text(json.dumps(areas))
            return areas
        except requests.RequestException:
            if attempt == 3:
                raise
    return []


def main() -> None:
    (CACHE / "rdb_dist").mkdir(parents=True, exist_ok=True)
    sp = pd.read_parquet(DATA / "species" / "reptiles.parquet")[["key", "col_id"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = []
        for n, areas in enumerate(pool.map(one, sp["col_id"]), 1):
            results.append(areas)
            if n % 1000 == 0:
                print(f"  {n}/{len(sp)}", flush=True)
    sp["distribution"] = ["; ".join(dict.fromkeys(a)) or None for a in results]
    out = sp.dropna(subset=["distribution"])[["key", "distribution"]]
    (DATA / "text").mkdir(parents=True, exist_ok=True)
    out.to_parquet(DATA / "text" / "reptiles_distribution.parquet", index=False)
    print(f"Reptile Database distributions: {len(out)}/{len(sp)} species")


if __name__ == "__main__":
    main()
