"""Merge curation batches into app/data/nmrexp_curation_2026-12-14.json (idempotent).

The JSON is the source of truth for cases curated before batches existed; each
batchN.py adds or overrides cases.  Usage:  python scripts/curation/merge.py
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "app" / "data" / "nmrexp_curation_2026-12-14.json"
sys.path.insert(0, str(HERE))


def main() -> None:
    data = json.loads(OUT.read_text(encoding="utf-8"))
    batches = data["_meta"].setdefault("batches", {})
    for path in sorted(HERE.glob("batch*.py")):
        mod = importlib.import_module(path.stem)
        batches[mod.BATCH] = sorted(mod.C)
        for code, sigs in mod.C.items():
            data["cases"][code] = {
                lbl: {"shift_category": v[0], "chemical_environment": v[1], "assignment_fragment": v[2]}
                for lbl, v in sigs.items()
            }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(data['cases'])} curated cases")


if __name__ == "__main__":
    main()
