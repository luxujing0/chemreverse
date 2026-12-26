"""Extract high-confidence ¹H/¹³C peak-table pairs from the pinned NMRexp shard.

Run from backend/ with a separate, offline DuckDB Python tool on PYTHONPATH
(tested with duckdb 2.0.1, not needed by the app, pytest or the deployed image):

    python scripts/import_paired_carbon.py --source-url
    python scripts/import_paired_carbon.py --parquet path/to/train-00000-of-00004.parquet --check
    python scripts/import_paired_carbon.py --parquet path/to/train-00000-of-00004.parquet

This is a conservative subset, not evidence of unique structure or of atom assignments.
Only reported chemical shifts are reproduced. No heights, DEPT phases or unreported
instrument settings are inferred. Row numbers are zero-based within the first shard.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from rdkit import Chem

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.retired_cases import RETIRED_CODES  # noqa: E402
from app.services.nmrexp_parser import parse_hnmr_string  # noqa: E402

DATA = BACKEND / "app" / "data"
OUTPUT = DATA / "paired_carbon.json"
REVISION = "ba668d0ddcbb19f4dc658337e92bbab17813c6de"
SOURCE_URL = (
    f"https://huggingface.co/datasets/structure-epflai/nmrexp/resolve/{REVISION}"
    "/ml_ready/train-00000-of-00004.parquet"
)
SOURCE_SHA256 = "affbde5ed0484abc8dc8455330cb8021dd3f5ce78be8ac349a2a3d9ef701a142"
META = {
    "dataset": "NMRexp: A database of 3.37 million experimental NMR spectra",
    "authors": "Wang, Jun-Jie & Zhu, Rong (2025)",
    "dataset_doi": "10.5281/zenodo.17296666",
    "license": "CC BY 4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "source_url": SOURCE_URL,
    "sha256": SOURCE_SHA256,
    "row_index": "zero-based, ml_ready/train, shard 0",
    "changes": "Selected paired records and sorted reported carbon shifts in descending ppm order.",
}
DOI = re.compile(r"10\.\d{4,9}/[^\s,，·)）]+")
# No partial number extraction: e.g. the 250 in "(d, J = 250 Hz)" is not a shift.
PLAIN_LIST = re.compile(r"\d+(?:\.\d+)?(?:\s*,\s*\d+(?:\.\d+)?)*")
LOCATORS = ("Page_in_file_mol", "Page_in_file_para", "Location_in_page_mol", "Location_in_page_para")


def _mhz(value):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*MHz", (value or "").strip(), re.I)
    return float(match[1]) if match else None


def _peak_signature(signals):
    return [(s["ppm"], s["integration"], s["multiplicity"], s["j_values_hz"]) for s in signals]


def _pair(case, proton, carbon):
    if proton["file_row_number"] == carbon["file_row_number"]:
        return None
    if any(not proton[k] or proton[k] != carbon[k] for k in LOCATORS):
        return None
    if any(row["NMR_note"] not in (None, "none", "") for row in (proton, carbon)):
        return None
    if not (proton["NMR_solvent"] == carbon["NMR_solvent"] == case["solvent"]):
        return None
    h_mhz, c_mhz = _mhz(proton["NMR_frequency"]), _mhz(carbon["NMR_frequency"])
    # Restrict this set to compatible fields. Never compute a missing frequency.
    if not h_mhz or not c_mhz or h_mhz != case["frequency_mhz"] or not 0.245 <= c_mhz / h_mhz <= 0.26:
        return None
    text = carbon["NMR_shift_text"]
    if not text or not PLAIN_LIST.fullmatch(text.strip()) or not proton["NMR_shift_text"]:
        return None
    h_signals = parse_hnmr_string(proton["NMR_shift_text"])["signals"]
    if _peak_signature(h_signals) != _peak_signature(case["spectrum"]["signals"]):
        return None
    h_count = sum(s["integration"] for s in h_signals)
    if not h_count == proton["Atom_number"] == proton["Atom_number_abstract"]:
        return None
    shifts = sorted(map(float, text.split(",")), reverse=True)
    if shifts[0] > 230 or shifts[-1] <= 0 or len(set(shifts)) != len(shifts):
        return None
    mol = Chem.MolFromSmiles(case["target_smiles"])
    ranks = Chem.CanonicalRankAtoms(mol, breakTies=False)
    carbons = [ranks[a.GetIdx()] for a in mol.GetAtoms() if a.GetAtomicNum() == 6]
    # Require agreement of independent structural and text-derived counts. This
    # intentionally excludes overlapping signals and non-equivalent rotamers.
    if len(carbons) != carbon["Atom_number"] or not (
        len(set(carbons)) == len(shifts) == carbon["Atom_number_diff_env"] == carbon["Atom_number_abstract"]
    ):
        return None
    return {
        "doi": carbon["Filename"].replace("_", "/", 1),
        "solvent": carbon["NMR_solvent"],
        "frequency_mhz": c_mhz,
        "shifts_ppm": shifts,
        "proton_row": proton["file_row_number"],
        "carbon_row": carbon["file_row_number"],
        "source_text": text,
        "source_smiles": carbon["SMILES"],
        "proton_frequency_mhz": h_mhz,
        "proton_source_text": proton["NMR_shift_text"],
    }


def _targets(cases):
    for case in cases:
        spec = case["spectrum"]
        note = spec["data_source_note"]
        if case["code"] in RETIRED_CODES or spec["data_source_type"] != "experimental_nmrexp":
            continue
        if not case["solvent"] or "未注明" in note or case["solvent"] == "未注明":
            continue
        if spec.get("solvent", case["solvent"]) != case["solvent"]:
            continue
        if spec.get("frequency_mhz", case["frequency_mhz"]) != case["frequency_mhz"]:
            continue
        dois = DOI.findall(note)
        if len(dois) != 1:
            continue
        mol = Chem.MolFromSmiles(case["target_smiles"])
        # Omit C–F / C–P systems whose heteronuclear splittings a stick list
        # would not represent faithfully.
        if mol is None or any(a.GetAtomicNum() in (9, 15) for a in mol.GetAtoms()):
            continue
        yield (dois[0].lower().replace("/", "_", 1), Chem.MolToSmiles(mol, isomericSmiles=True)), case


def build_pairs(targets, rows):
    matches = defaultdict(lambda: defaultdict(list))
    for row in rows:
        mol = Chem.MolFromSmiles(row["SMILES"] or "")
        if not mol:
            continue
        key = (row["Filename"].lower(), Chem.MolToSmiles(mol, isomericSmiles=True))
        if key in targets:
            matches[key][row["NMR_type"]].append(row)
    pairs = {}
    for key, nuclei in matches.items():
        if len(nuclei["1H NMR"]) != 1 or len(nuclei["13C NMR"]) != 1:
            continue  # ambiguous source: do not choose whichever row happened to come first
        case = targets[key]
        pair = _pair(case, nuclei["1H NMR"][0], nuclei["13C NMR"][0])
        if pair:
            pairs[case["code"]] = pair
    return dict(sorted(pairs.items()))


def _read_parquet(path, filenames):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SOURCE_SHA256:
            raise ValueError("Unexpected NMRexp file. Use the exact shard printed by --source-url.")
    import duckdb  # Offline reader only. No dependency in the app or tests.

    with duckdb.connect() as db:
        result = db.execute(
            """
            SELECT file_row_number, Filename, SMILES, NMR_type, NMR_frequency, NMR_solvent,
                   NMR_shift_text, NMR_note, Atom_number, Atom_number_diff_env, Atom_number_abstract,
                   Page_in_file_mol, Page_in_file_para, Location_in_page_mol, Location_in_page_para
              FROM read_parquet(?, file_row_number=true)
             WHERE lower(Filename) IN (SELECT unnest(?)) AND NMR_type IN ('1H NMR', '13C NMR')
            """,
            [str(path), sorted(filenames)],
        )
        columns = [column[0] for column in result.description]
        for row in result.fetchall():
            yield dict(zip(columns, row, strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-url", action="store_true")
    parser.add_argument("--parquet", type=Path)
    parser.add_argument("--check", action="store_true", help="Verify the committed snapshot without writing.")
    args = parser.parse_args()
    if args.source_url:
        print(SOURCE_URL)
        return
    if not args.parquet:
        parser.error("--parquet is required")
    cases = json.loads((DATA / "nmrexp_imported.json").read_text(encoding="utf-8"))
    targets = dict(_targets(cases))
    pairs = build_pairs(targets, _read_parquet(args.parquet, {key[0] for key in targets}))
    if not pairs:
        raise SystemExit("No verified pairs. Refusing to replace the carbon snapshot.")
    snapshot = {"_meta": META, "cases": pairs}
    if args.check:
        if json.loads(OUTPUT.read_text(encoding="utf-8")) != snapshot:
            raise SystemExit("Paired NMRexp snapshot differs from its source")
    else:
        OUTPUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(pairs)} paired ¹H/¹³C spectra from the pinned first NMRexp shard.")


if __name__ == "__main__":
    main()
