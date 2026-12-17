"""Look up names for the experimental (NMRexp / FairNMR500) target molecules in PubChem.

The snapshot carries no compound names: an experimental target is shown as
"实验分子 C5H10OS (...)".  This script computes each target's standard InChIKey with
RDKit, asks PubChem PUG REST for the compound with that InChIKey, and keeps a name only
when PubChem's own InChIKey for that CID equals ours (same constitution, stereo and
isotopes).  Targets PubChem does not know keep their placeholder.

Output: app/data/compound_names_pubchem.json (code -> record), read by seed_data.py.
Only public structure identifiers (InChIKeys) are sent to PubChem.

    python scripts/fetch_pubchem_names.py            # fetch missing entries
    python scripts/fetch_pubchem_names.py --refresh  # fetch everything again
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

from rdkit import Chem

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "app" / "data" / "nmrexp_imported.json"
OUT = ROOT / "app" / "data" / "compound_names_pubchem.json"
PUG = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
UA = "chemreverse-name-lookup/1.0"

# PubChem's IUPAC name is computed from the structure, so it is unambiguous; the "Title"
# (most common synonym) is often a vendor code ("SCHEMBL4578777"), oddly capitalised or
# vague ("Methylphenoxy acetamide"), so it is only a fallback.
_CODE_LIKE = re.compile(
    r"^(?:CID\s*\d+|[A-Z]{2,}[-_ ]?\d[\w-]*|\d+-\d+-\d+|SCHEMBL\d+|DTXSID\d+|ZINC\d+|CHEMBL\d+)$",
    re.IGNORECASE,
)
MAX_NAME = 110  # Case.target_name_zh is VARCHAR(120)


def _get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (429, 503) and attempt < 3:
                time.sleep(2 + 3 * attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt < 3:
                time.sleep(2 + 3 * attempt)
                continue
            raise
    return None


def pick_name(title: str | None, iupac: str | None) -> str | None:
    title = (title or "").strip()
    iupac = (iupac or "").strip()
    if iupac and len(iupac) <= MAX_NAME:
        return iupac
    if title and not _CODE_LIKE.match(title) and len(title) <= MAX_NAME:
        return title
    return None


def lookup(inchikey: str) -> dict:
    time.sleep(0.8)
    data = _get(f"{PUG}/compound/inchikey/{urllib.parse.quote(inchikey)}/property/Title,IUPACName,InChIKey/JSON")
    if not data:
        return {"status": "not_in_pubchem"}
    props = data.get("PropertyTable", {}).get("Properties", [])
    exact = [p for p in props if p.get("InChIKey") == inchikey]
    if not exact:
        return {"status": "no_exact_match"}
    p = min(exact, key=lambda x: x["CID"])  # several CIDs: the lowest is the parent record
    name = pick_name(p.get("Title"), p.get("IUPACName"))
    if not name:
        return {"status": "no_name", "cid": p["CID"]}
    return {
        "status": "ok",
        "cid": p["CID"],
        "name": name,
        "title": p.get("Title"),
        "iupac_name": p.get("IUPACName"),
    }


def _record(code: str, smiles: str, today: str) -> tuple[str, dict]:
    mol = Chem.MolFromSmiles(smiles)
    key = Chem.MolToInchiKey(mol) if mol else None
    rec = {"inchikey": key, "smiles": smiles, "retrieved": today}
    rec.update(lookup(key) if key else {"status": "rdkit_failed"})
    return code, rec


def _save(out: dict) -> None:
    OUT.write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    refresh = "--refresh" in sys.argv
    cases = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    out = {} if refresh or not OUT.exists() else json.loads(OUT.read_text(encoding="utf-8"))
    today = date.today().isoformat()
    todo = [c for c in cases if refresh or c["code"] not in out]
    # Four requests in flight, each worker pausing between calls, stays under PubChem's
    # limit of 5 requests per second.  Progress is saved as it goes.
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_record, c["code"], c["target_smiles"], today) for c in todo]
        for i, fut in enumerate(as_completed(futures), 1):
            code, rec = fut.result()
            out[code] = rec
            print(code, rec["status"], rec.get("name", ""), flush=True)
            if i % 20 == 0:
                _save(out)
    # Re-derive names from the stored PubChem fields, so a change to pick_name() needs
    # no new queries.
    for rec in out.values():
        if rec.get("status") in ("ok", "no_name") and rec.get("cid"):
            name = pick_name(rec.get("title"), rec.get("iupac_name"))
            rec["status"] = "ok" if name else "no_name"
            if name:
                rec["name"] = name
            else:
                rec.pop("name", None)
    _save(out)
    ok = sum(1 for r in out.values() if r["status"] == "ok")
    print(f"{ok}/{len(out)} named")


if __name__ == "__main__":
    main()
