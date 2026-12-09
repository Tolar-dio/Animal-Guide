"""Amphibian species list from the Catalogue of Life (ITIS sector) via ChecklistBank.

Source: Catalogue of Life base checklist, class Amphibia (taxon id PH). The amphibian
names in COL come from ITIS (CC0), distributed by COL under CC BY 4.0. Accepted species
only; order, family and genus come from each record's classification.

Why not Amphibian Species of the World directly: ASW publishes no open bulk file, and
AmphibiaWeb's bulk data is CC BY-NC and needs permission (see DATA_SOURCES.yaml).

Writes data/species/amphibians.parquet and data/species/amphibians_release.json.
"""
from __future__ import annotations

import pandas as pd

from common import DATA, Http, slugify, write_json

COL_BASE = 317052  # resolved to the newest COL base checklist; bump when COL publishes
SEARCH = f"https://api.checklistbank.org/dataset/{COL_BASE}/nameusage/search"
PAGE = 500


def year_of(auth: str | None) -> int | None:
    if not auth:
        return None
    digits = [t.strip("(),") for t in auth.replace(",", " ").split() if t.strip("(),").isdigit()]
    return int(digits[-1]) if digits else None


def main() -> None:
    http = Http(min_interval=0.5)
    meta = http.get(f"https://api.checklistbank.org/dataset/{COL_BASE}").json()
    rows, offset, total = [], 0, None
    while total is None or offset < total:
        d = http.get(SEARCH, params={"taxonId": "PH", "rank": "species", "status": "accepted",
                                     "limit": PAGE, "offset": offset}).json()
        total = d["total"]
        for r in d["result"]:
            u = r["usage"]
            lin = {c["rank"]: c["name"] for c in r.get("classification", [])}
            name = u["name"]["scientificName"]
            auth = u["name"].get("authorship")
            sci = name.removesuffix(" " + auth).strip() if auth and name.endswith(auth) else name
            rows.append({
                "key": "a-" + u["id"], "col_id": u["id"], "sciName": sci,
                "authority": auth, "authorityYear": year_of(auth),
                "order": lin.get("order"), "suborder": lin.get("suborder"),
                "superfamily": lin.get("superfamily"), "family": lin.get("family"),
                "subfamily": lin.get("subfamily"),
                "genus": lin.get("genus") or sci.split(" ")[0],
                "extinct": bool(u.get("extinct")),
            })
        offset += PAGE
        print(f"  {min(offset, total)}/{total}")

    out = pd.DataFrame(rows)
    out["authorityYear"] = out["authorityYear"].astype("Int64")
    out["slug"] = out["sciName"].map(slugify)
    out = out.drop_duplicates("slug")
    out = out.sort_values(["order", "family", "sciName"]).reset_index(drop=True)
    out["phylosort"] = range(len(out))
    out.to_parquet(DATA / "species" / "amphibians.parquet", index=False)
    write_json(DATA / "species" / "amphibians_release.json", {
        "name": "Catalogue of Life (ITIS amphibian sector)", "version": str(meta.get("version")),
        "issued": str(meta.get("issued")), "doi": meta.get("doi"),
        "license": "CC BY 4.0", "url": "https://www.catalogueoflife.org/",
        "species": int(len(out)), "orders": int(out["order"].nunique()),
        "families": int(out["family"].nunique()), "genera": int(out["genus"].nunique()),
    })
    print(f"Amphibians (COL {meta.get('version')}): {len(out)} species, {out['order'].nunique()} orders, "
          f"{out['family'].nunique()} families; missing order: {out['order'].isna().sum()}, "
          f"family: {out['family'].isna().sum()}, extinct: {int(out['extinct'].sum())}")


if __name__ == "__main__":
    main()
