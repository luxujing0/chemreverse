"""
Regression tests for the 2026-12-17 source cross-check of the experimental cases:
- the ¹H NMR string parser keeps every J value however the source writes the list
- J values the old parser dropped are restored, each tied to its verbatim source text
- provenance: original-paper DOI / frequency for FairNMR500 cases, "未注明" where the
  source gives no frequency or solvent, unresolvable DOI flagged, two replaced peak lists
- none of this leaks a DOI into the pre-solve texts
- a database seeded before the fix picks the corrected values up at startup
"""
import json
import os
import re
import tempfile
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_source_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services.nmrexp_parser import parse_hnmr_string  # noqa: E402
from app.services.provenance import redact_source_ids  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
CASES = {c["code"]: c for c in json.loads((DATA / "nmrexp_imported.json").read_text(encoding="utf-8"))}
CURATION = json.loads((DATA / "nmrexp_curation_2026-12-14.json").read_text(encoding="utf-8"))
PROV = CURATION["provenance"]


def _sig(code, label):
    return next(s for s in CASES[code]["spectrum"]["signals"] if s["label"] == label)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("7.83 (d, J = 8.8 Hz, 2H)", [8.8]),
        ("7.73 (dd, J = 8.9, 2.3 Hz, 1H)", [8.9, 2.3]),
        ("7.13 (dd, J = 7.5 Hz, 1.6 Hz, 1H)", [7.5, 1.6]),
        ("7.26 (dd, J = 5.0, J = 2.9 Hz, 1H)", [5.0, 2.9]),
        ("7.34 (dd, J = 3.0 Hz, J = 1.5 Hz, 1H)", [3.0, 1.5]),
        ("4.88 (t, 3J = 6.04 Hz, 1H, OH)", [6.0]),
        ("7.96 (2H, dd, J = 8.25 and 1.25 Hz)", [8.2, 1.2]),
        ("3.82 (q, J = 7.1 Hz, 2H, OCH2)", [7.1]),
        ("1.76 (d, JHF = 22.8 Hz, 3H)", [22.8]),
        ("3.81 (s, 3H)", []),
    ],
)
def test_parser_keeps_every_j_value(text, expected):
    (sig,) = parse_hnmr_string("δ " + text)["signals"]
    assert sig["j_values_hz"] == expected


@pytest.mark.parametrize("token", ["bs", "brs", "br s", "br. s", "br. s.", "BR.  S."])
def test_broad_singlet_in_text_and_structured_imports(token):
    from types import SimpleNamespace

    from app.services.error_diagnosis import multiplicity_matches
    from app.services.nmrexp_parser import validate_nmrexp_entry

    structured = validate_nmrexp_entry("C", structured_peaks=[
        {"delta_ppm": 1.2, "multiplicity": token, "n_hydrogens": 4},
    ])
    for sig in (structured["signals"][0], parse_hnmr_string(f"1.20 ({token}, 4H)")["signals"][0],
                parse_hnmr_string(f"1.20 (4H, {token})")["signals"][0]):
        assert sig["multiplicity"] == "s" and "宽单峰" in sig["multiplicity_zh"]
        assert sig["integration"] == 4 and sig["j_values_hz"] == []
        peak = SimpleNamespace(**sig)
        assert all(multiplicity_matches(m, peak) for m in ("s", "br", token))
        assert not multiplicity_matches("m", peak)


def test_singlet_width_requires_source_evidence():
    for text, kind in [("1.21 (s, 1H)", "s"), ("1.21 (m, 1H)", "m"), ("1.21 (br. d, J = 8 Hz, 1H)", "d")]:
        sig, = parse_hnmr_string(text)["signals"]
        assert sig["multiplicity"] == kind and "宽单峰" not in sig["multiplicity_zh"]


def test_restored_broad_singlets_match_quoted_source_and_hints():
    records = CURATION["source_broad_singlets"]
    assert len(records) == 23 and sum(len(r["peaks"]) for r in records.values()) == 29
    for code, record in records.items():
        assert isinstance(record["row"], int)
        for label, text in record["peaks"].items():
            raw, = parse_hnmr_string(text)["signals"]
            stored = _sig(code, label)
            assert all(raw[k] == stored[k] for k in (
                "ppm", "integration", "multiplicity", "multiplicity_zh", "j_values_hz",
            )), (code, label)
            assert "宽单峰" in stored["multiplicity_zh"] and "宽单峰" in stored["explanation"]
            assert f"δ {raw['ppm']:.2f} ({raw['integration']}H, br s)" in CASES[code]["hints"]["1"]
            assert any(f"信号 {label}：" in step and "宽单峰" in step for step in CASES[code]["step_by_step_solution"])


def test_restored_j_values_match_the_verbatim_source_text():
    restored = CURATION["source_j"]
    assert len(restored) == 7 and sum(len(v) for v in restored.values()) == 9
    for code, sigs in restored.items():
        for label, fix in sigs.items():
            stored = _sig(code, label)
            (parsed,) = parse_hnmr_string("δ " + fix["source_text"])["signals"]
            assert stored["j_values_hz"] == fix["j_values_hz"] == parsed["j_values_hz"], (code, label)
            assert len(stored["j_values_hz"]) >= 2
            assert stored["ppm"] == parsed["ppm"] and stored["integration"] == parsed["integration"]
    # The ¹H–¹H J values that now pair up (3-substituted thiophene: J45, J25, J24).
    assert [_sig("NMR-016", lbl)["j_values_hz"] for lbl in ("H-a", "H-b", "H-c")] == [[3.0, 1.5], [5.0, 2.9], [5.0, 1.5]]


def test_fairnmr_cases_carry_the_original_doi_and_frequency():
    for code, orig in PROV["original_doi"].items():
        case = CASES[code]
        note = case["spectrum"]["data_source_note"]
        assert f"文献来源 DOI: {orig['doi']}" in note, code
        assert f"fairnmr500_" in note, code  # the dataset id is kept as well
        if orig["frequency_mhz"]:
            assert case["frequency_mhz"] == orig["frequency_mhz"], code
            assert f"{orig['frequency_mhz']} MHz" in case["subtitle"], code
        else:
            assert "频率未注明" in note and "频率未注明" in case["subtitle"], code
    assert CASES["EXP-01"]["frequency_mhz"] == 500


def test_unreported_frequency_and_solvent_are_not_filled_in():
    for code in PROV["frequency_not_reported"]:
        case = CASES[code]
        assert "频率未注明" in case["spectrum"]["data_source_note"], code
        assert "400 MHz ·" not in case["subtitle"] and "(400 MHz)" not in " ".join(case["known_clues"]), code
    for code in PROV["solvent_not_reported"]:
        case = CASES[code]
        assert case["solvent"] == "未注明", code
        assert "CDCl3" not in case["spectrum"]["data_source_note"] and "not_known" not in json.dumps(case, ensure_ascii=False), code
    for code in PROV["doi_unresolved"]:
        assert "无法在 doi.org 解析" in CASES[code]["spectrum"]["data_source_note"], code


def test_untraceable_cases_are_withdrawn():
    from app.retired_cases import RETIRED_CODES

    assert set(PROV["doi_unresolved"]) == {"NMR-074", "NMR-096"}
    assert set(PROV["doi_unresolved"]) <= RETIRED_CODES


def test_replaced_peak_lists_match_their_new_record():
    for code, swap in PROV["record_swap"].items():
        case = CASES[code]
        parsed = parse_hnmr_string("δ " + swap["text"])["signals"]
        stored = case["spectrum"]["signals"]
        assert [(s["ppm"], s["integration"], s["multiplicity"], s["j_values_hz"]) for s in stored] == [
            (p["ppm"], p["integration"], p["multiplicity"], p["j_values_hz"]) for p in parsed
        ], code
        assert case["frequency_mhz"] == swap["freq"]
        assert swap["doi"] in case["spectrum"]["data_source_note"]
        assert all(swap["doi"] in s["explanation"] for s in stored)
        assert "峰表更换说明" in case["hints"]["4"]
    assert _sig("EXP-09", "H-a")["ppm"] == 7.96  # was 7.62, the midpoint of a mistyped "7.95-7.30"
    assert "10.1021/acs.orglett.4c02314" not in CASES["NMR-015"]["subtitle"]


def test_pre_solve_texts_show_no_doi_after_the_provenance_fixes():
    codes = set(PROV["original_doi"]) | set(PROV["record_swap"]) | set(PROV["frequency_not_reported"])
    for code in codes:
        case = CASES[code]
        for text in [case["title"], case["subtitle"], case["spectrum"]["data_source_note"], *case["known_clues"]]:
            shown = redact_source_ids(text)
            assert not re.search(r"10\.\d{4,9}/", shown), (code, shown)
            assert "（）" not in shown and "()" not in shown, (code, shown)


def test_reseed_updates_measured_values_and_provenance_on_existing_database():
    """A database seeded before the source cross-check picks up the corrected data at startup."""
    from app.database import SessionLocal
    from app.models import Case
    from app.seed_data import seed_database

    with TestClient(app):
        pass  # make sure the schema and seed data exist
    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.code == "NMR-016").one()
        sig = next(s for s in case.spectrum.signals if s.label == "H-b")
        sig.j_values_hz = [2.9]  # what the old parser stored
        exp01 = db.query(Case).filter(Case.code == "EXP-01").one()
        exp01.frequency_mhz = exp01.spectrum.frequency_mhz = 400
        exp01.spectrum.data_source_note = "真实实验谱图 · 来源：NMRexp / FairNMR500 (ID: fairnmr500_051, CDCl3)"
        db.commit()
        seed_database(db)
        db.refresh(sig)
        db.refresh(exp01)
        db.refresh(exp01.spectrum)
        assert sig.j_values_hz == [5.0, 2.9]
        assert exp01.frequency_mhz == exp01.spectrum.frequency_mhz == 500
        assert "10.1002/anie.201201409" in exp01.spectrum.data_source_note
    finally:
        db.close()
