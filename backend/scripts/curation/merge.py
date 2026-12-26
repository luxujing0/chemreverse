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
    # Coupling partners (couplingN.py): code -> sorted ["H-a|H-c", ...] pairs.
    cbatches = data["_meta"].setdefault("coupling_batches", {})
    coupling = data.setdefault("coupling", {})
    for path in sorted(HERE.glob("coupling*.py")):
        mod = importlib.import_module(path.stem)
        cbatches[mod.BATCH] = sorted(mod.P)
        for code, spec in mod.P.items():
            pairs = set()
            for tok in spec.split():
                x, y = sorted(tok.split("-"))
                assert x != y, f"{code}: self pair {tok}"
                pairs.add(f"H-{x}|H-{y}")
            coupling[code] = sorted(pairs)
    # Keep the snapshot order: the ADV block follows the original curation batches.
    # J values the importer dropped, restored verbatim from the source (source_fixes.py).
    import source_fixes
    data["_meta"]["source_fixes"] = {source_fixes.BATCH: sorted(source_fixes.S)}
    data["source_j"] = {
        code: {lbl: {"j_values_hz": j, "source_text": text} for lbl, (j, text) in sigs.items()}
        for code, sigs in sorted(source_fixes.S.items())
    }
    data["provenance"] = {
        "original_doi": {k: {"doi": d, "frequency_mhz": f} for k, (d, f) in sorted(source_fixes.ORIGINAL_DOI.items())},
        "frequency_not_reported": sorted(source_fixes.FREQ_NOT_REPORTED),
        "solvent_not_reported": sorted(source_fixes.SOLVENT_NOT_REPORTED),
        "doi_unresolved": sorted(source_fixes.DOI_UNRESOLVED),
        "record_swap": dict(sorted(source_fixes.RECORD_SWAP.items())),
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(data['cases'])} curated cases; coupling partners for {len(data['coupling'])} cases")


if __name__ == "__main__":
    main()
