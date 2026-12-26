"""Source integrity checks that run without network, DuckDB or the 131 MB Parquet file."""
import json

import pytest
from rdkit import Chem

from app.retired_cases import RETIRED_CODES
from app.services.nmrexp_parser import parse_hnmr_string
from scripts import import_paired_carbon as importer

CASES = {
    c["code"]: c
    for c in json.loads((importer.DATA / "nmrexp_imported.json").read_text(encoding="utf-8"))
}
SNAPSHOT = json.loads(importer.OUTPUT.read_text(encoding="utf-8"))
PAIRS = SNAPSHOT["cases"]


def test_every_pair_is_traceable_and_matches_the_active_proton_case():
    assert SNAPSHOT["_meta"] == importer.META
    assert PAIRS and not RETIRED_CODES.intersection(PAIRS)
    used = set()
    for code, pair in PAIRS.items():
        case = CASES[code]
        assert case["spectrum"]["data_source_type"] == "experimental_nmrexp"
        assert pair["doi"] in case["spectrum"]["data_source_note"], code
        assert Chem.CanonSmiles(pair["source_smiles"]) == Chem.CanonSmiles(case["target_smiles"]), code
        assert pair["solvent"] == case["solvent"] != "未注明", code
        assert pair["proton_frequency_mhz"] == case["frequency_mhz"] > 0
        assert 0.245 <= pair["frequency_mhz"] / pair["proton_frequency_mhz"] <= 0.26
        for row in (pair["proton_row"], pair["carbon_row"]):
            assert isinstance(row, int) and row >= 0 and row not in used
            used.add(row)
        raw = parse_hnmr_string(pair["proton_source_text"])["signals"]
        for original, stored in zip(raw, case["spectrum"]["signals"], strict=True):
            for key in ("ppm", "integration", "multiplicity", "j_values_hz"):
                assert original[key] == stored[key], (code, key)
        shifts = pair["shifts_ppm"]
        assert shifts == sorted(map(float, pair["source_text"].split(",")), reverse=True)
        assert 0 < min(shifts) <= max(shifts) <= 230
        mol = Chem.MolFromSmiles(case["target_smiles"])
        ranks = Chem.CanonicalRankAtoms(mol, breakTies=False)
        carbon_envs = {ranks[a.GetIdx()] for a in mol.GetAtoms() if a.GetAtomicNum() == 6}
        assert len(shifts) == len(set(shifts)) == len(carbon_envs), code


@pytest.fixture
def source_rows():
    # NMRexp ml_ready/train 8174–8175. A specified stereocentre catches flat matching.
    shared = {
        "Filename": "10.1039_c8cc09949a",
        "SMILES": "CC[C@@]1(CC=C)CCCOC1=O",
        "NMR_solvent": "CDCl3",
        "NMR_note": None,
        "Page_in_file_mol": 3.0,
        "Page_in_file_para": 2,
        "Location_in_page_mol": "[0.20879973 0.484375   0.29785074 0.5296875 ]",
        "Location_in_page_para": "[0.14878709 0.75742188 0.85068606 0.8953125 ]",
    }
    h = dict(
        shared, file_row_number=8174, NMR_type="1H NMR", NMR_frequency="400 MHz",
        Atom_number=16, Atom_number_diff_env=8, Atom_number_abstract=16.0,
        NMR_shift_text="5.84-5.69 (m, 1H), 5.16-5.09 (m, 2H), 4.31-4.28 (m, 2H), "
        "2.54 (dd, J = 13.6, 6.7 Hz, 1H), 2.20 (dd, J = 13.6, 8.1 Hz, 1H), "
        "1.89-1.73 (m, 5H), 1.63-1.49 (m, 1H), 0.93 (t, J = 7.5 Hz, 3H)",
    )
    c = dict(
        shared, file_row_number=8175, NMR_type="13C NMR", NMR_frequency="100 MHz",
        Atom_number=10, Atom_number_diff_env=10, Atom_number_abstract=10.0,
        NMR_shift_text="175.5, 133.6, 118.9, 70.1, 46.3, 43.6, 32.2, 28.6, 21.3, 8.8",
    )
    return h, c


def _extract(rows):
    return importer.build_pairs(dict(importer._targets([CASES["ADV-033"]])), rows)


def test_source_selection_has_no_ambiguous_or_truncated_fallback(source_rows):
    h, c = source_rows
    assert _extract([c, h]) == {"ADV-033": PAIRS["ADV-033"]}
    assert not _extract([h, c, {**c, "file_row_number": 8176}])
    assert not _extract([h])
    assert not _extract([c, {**h, "NMR_frequency": None}])
    assert not _extract([c, {**h, "NMR_shift_text": h["NMR_shift_text"].replace("7.5", "7.1")}])


@pytest.mark.parametrize("field,value", [
    ("NMR_frequency", ""), ("NMR_frequency", "400 MHz"), ("NMR_frequency", "100"),
    ("NMR_solvent", "not_known"), ("NMR_solvent", "C6D6"),
    ("SMILES", "CC[C@]1(CC=C)CCCOC1=O"), ("SMILES", "CCC1(CC=C)CCCOC1=O"),
    ("Filename", "10.1039_other"), ("Page_in_file_para", 5), ("Location_in_page_mol", ""),
    ("NMR_note", "mixture of rotamers"), ("Atom_number_diff_env", 9),
    ("NMR_shift_text", "175.5, 133.6, 118.9, 70.1, 46.3, 43.6, 32.2, 28.6, 21.3, 8.8 (d, J = 90 Hz)"),
    ("NMR_shift_text", "175.5, 133.6, 118.9, 70.1, 46.3, 43.6, 32.2, 28.6, 21.3, 21.3"),
])
def test_unverifiable_carbon_record_is_omitted(source_rows, field, value):
    h, c = source_rows
    assert not _extract([h, {**c, field: value}])


def test_wrong_shard_is_rejected_before_parsing():
    with pytest.raises(ValueError, match="Unexpected NMRexp"):
        list(importer._read_parquet(importer.OUTPUT, set()))
