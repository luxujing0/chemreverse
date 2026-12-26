"""Verbatim ¹H records for two FairNMR500 examples matched by peak table.

Read the zero-based rows below from structure-epflai/nmrexp, ml_ready/train, revision
ba668d0ddcbb19f4dc658337e92bbab17813c6de. The raw SMILES differ from FairNMR500's
spelling, and a match for the *carbon* spectrum may cite a different publication.
Recheck e.g. https://datasets-server.huggingface.co/rows?dataset=structure-epflai/nmrexp&config=ml_ready&split=train&offset=1505933&length=1
"""
import json
import re
from pathlib import Path

import pytest
from rdkit import Chem

from app.retired_cases import RETIRED_CODES
from app.seed_data import CASES_SEED
from app.services.nmrexp_parser import parse_hnmr_string
from scripts.curation import source_fixes

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
CASES = {c["code"]: c for c in json.loads((DATA / "nmrexp_imported.json").read_text(encoding="utf-8"))}
PROVENANCE = json.loads((DATA / "nmrexp_curation_2026-12-14.json").read_text(encoding="utf-8"))["provenance"]


@pytest.mark.parametrize(
    "code,fair_id,row,filename,smiles,mhz,text",
    [
        (
            "EXP-17", "fairnmr500_361", 1505933, "10.1021_acs.orglett.3c02838", "C(CCC#C)OCc1ccccc1", 400,
            "7.37-7.27 (m, 5H), 4.52 (s, 2H), 3.58 (t, J = 6.2 Hz, 2H), "
            "2.33 (td, J = 7.1, 2.7 Hz, 2H), 1.94 (t, J = 2.6 Hz, 1H), 1.88-1.80 (m, 2H)",
        ),
        (
            "EXP-20", "fairnmr500_406", 1449763, "10.1039_d3qo00599b", "C(#N)c1ccc(C(F)C(F)(F)F)cc1", 300,
            "7.76 (d, J = 8.0 Hz, 2H), 7.59 (d, J = 8.1 Hz, 2H), 5.77-5.57 (m, 1H)",
        ),
    ],
)
def test_hydrogen_source_is_the_same_structure_and_exact_peak_table(code, fair_id, row, filename, smiles, mhz, text):
    case = CASES[code]
    doi = filename.replace("_", "/", 1)
    assert Chem.CanonSmiles(smiles) == Chem.CanonSmiles(case["target_smiles"]), row
    assert case["solvent"] == "CDCl3"
    records = parse_hnmr_string(text)["signals"]
    for source, stored in zip(records, case["spectrum"]["signals"], strict=True):
        for key in ("ppm", "integration", "multiplicity", "j_values_hz"):
            assert source[key] == stored[key], (code, row, key)
    assert source_fixes.ORIGINAL_DOI[code] == (doi, mhz)
    assert PROVENANCE["original_doi"][code] == {"doi": doi, "frequency_mhz": mhz}
    assert case["frequency_mhz"] == mhz
    assert f"{mhz} MHz" in case["subtitle"]
    note = case["spectrum"]["data_source_note"]
    assert fair_id in note and doi in note and f"{mhz} MHz" in note
    assert doi in case["hints"]["4"] and doi in case["step_by_step_solution"][0]
    assert all(doi not in case["hints"][str(level)] for level in (1, 2, 3))


def test_every_active_experimental_case_attributes_the_doi_and_reports_missing_metadata():
    known_missing = set(PROVENANCE["frequency_not_reported"]) | {
        code for code, orig in PROVENANCE["original_doi"].items() if orig["frequency_mhz"] is None
    }
    for case in [*CASES_SEED, *CASES.values()]:
        code, spectrum = case["code"], case["spectrum"]
        if code in RETIRED_CODES or spectrum["data_source_type"] != "experimental_nmrexp":
            continue
        note = spectrum["data_source_note"]
        assert re.search(r"10\.\d{4,9}/[^\s,，·)）]+", note), code
        assert ("频率未注明" in note) == (code in known_missing), code
        assert ("溶剂未注明" in note) == (case["solvent"] == "未注明"), code
        if code in known_missing:
            assert case["frequency_mhz"] is None, code
        else:
            assert f"{case['frequency_mhz']} MHz" in note, code
