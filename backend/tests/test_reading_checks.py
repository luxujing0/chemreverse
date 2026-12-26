"""The optional reading prompt is public. Its key and coaching stay server-side."""
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import joinedload

from app.database import SessionLocal
from app.main import app
from app.models import Case, Signal, Spectrum
from app.services.reading_checks import reading_check, supports_line_count
from app.services.spoiler_guard import guard_reply


@pytest.fixture(scope="module")
def bank():
    with TestClient(app), SessionLocal() as db:
        cases = db.query(Case).options(joinedload(Case.spectrum).selectinload(Spectrum.signals)).all()
        db.expunge_all()  # The detail-page data alone must suffice, even without an active session.
    return {c.code: c for c in cases}


def test_only_reviewed_simulations_offer_a_versioned_question(bank):
    seen = set()
    topics = set()
    for code, case in bank.items():
        check = reading_check(case)
        if case.spectrum.data_source_type != "simulated_pedagogical":
            assert check is None, code
            assert not any(supports_line_count(case, s) for s in case.spectrum.signals), code
            continue
        assert check and check.code.endswith("-v1") and check.code not in seen, code
        seen.add(check.code)
        assert check.knowledge_point_code in case.knowledge_point_codes, code
        topics.add(check.knowledge_point_code)
        peak = next(s for s in case.spectrum.signals if s.label == check.signal_label)
        assert not check.count_lines or supports_line_count(case, peak)
        assert 0 <= check.answer < len(check.options) == len(set(check.options))
        assert check.hint.endswith("？") and check.explanation
        payload = check.public()
        assert payload == {
            "code": check.code, "signal_label": check.signal_label,
            "knowledge_point_code": check.knowledge_point_code,
            "prompt": check.prompt, "options": list(check.options),
        }
        text = "。".join([check.prompt, *check.options, check.hint, check.explanation])
        assert guard_reply(text, case, "", "test")[1] == "test", code
    assert len(seen) == 40
    assert topics == {
        "chemical_equivalence", "chemical_shift", "integration", "multiplicity", "spin_coupling",
        "coupling_constant", "exchangeable_protons", "fragment_recognition", "aromatic_substitution",
        "stereochemical_nmr",
    }


def test_quartet_and_doublet_are_scored_by_neighbours_not_self_integration(bank):
    for code, label, index, integral in (("CASE-05", "H-a", 2, 2), ("CASE-06", "H-b", 0, 6)):
        case = bank[code]
        check = reading_check(case)
        assert check.knowledge_point_code == "multiplicity" and check.count_lines
        assert check.signal_label == label
        assert "一阶" in check.prompt and "等价邻氢" in check.prompt
        assert check.answer == index and check.options[index] == f"{index + 1} 个"
        assert f"{integral} 个" in check.options
        assert "积分" in check.hint and "n + 1" in check.explanation
        with pytest.raises(FrozenInstanceError):
            check.answer = 0
        check.public()["options"].clear()
        assert len(reading_check(case).options) == 4


def test_reading_math_matches_the_simulated_peaks_and_frequency(bank):
    lines = {"d": 2, "t": 3, "q": 4, "sept": 7}
    for code in ("CASE-05", "CASE-06", "CASE-11", "CASE-13"):
        case = bank[code]
        check = reading_check(case)
        signals = {s.label: s for s in case.spectrum.signals}
        peak = signals[check.signal_label]
        partner, = peak.coupled_to
        neighbours = lines[peak.multiplicity] - 1
        assert check.count_lines and signals[partner].integration == neighbours
        assert check.options[check.answer] == f"{neighbours} 个"
    for code, spacing in (("CASE-14", 0.020), ("CASE-19", 0.030), ("CASE-28", 0.005)):
        case = bank[code]
        check = reading_check(case)
        assert "假设" in check.prompt and f"{spacing:.3f} ppm" in check.prompt
        assert check.options[check.answer] == f"{spacing * case.spectrum.frequency_mhz:g} Hz"


def test_stereo_concepts_are_distinct_from_guessing_a_molecular_structure(bank):
    for code, concept in (("CASE-25", "非对映异位"), ("CASE-27", "旋转")):
        check = reading_check(bank[code])
        assert check.knowledge_point_code == "stereochemical_nmr"
        assert concept in check.explanation
        assert "R/S" not in check.prompt and "E/Z" not in check.prompt


def test_line_numbering_is_limited_to_the_reviewed_simple_peak_groups(bank):
    expected = {
        "CASE-05": "ab", "CASE-06": "ab", "CASE-07": "ac", "CASE-09": "de", "CASE-10": "de",
        "CASE-11": "ac", "CASE-12": "ac", "CASE-13": "bc", "CASE-15": "de", "CASE-22": "bc",
    }
    for code, case in bank.items():
        labelled = {s.label for s in case.spectrum.signals if supports_line_count(case, s)}
        assert labelled == {"H-" + suffix for suffix in expected.get(code, "")}, code
    # A label from the wrong spectrum, an isolated look-alike, and unreviewed projections.
    assert not supports_line_count(bank["CASE-05"], bank["CASE-06"].spectrum.signals[0])
    assert not supports_line_count(bank["CASE-05"], Signal(label="H-a", ppm=3.43, multiplicity="q"))
    assert reading_check(SimpleNamespace(code="ADV-001")) is None
    assert reading_check(SimpleNamespace(code="CASE-05")) is None


def test_changed_conditions_structure_text_or_peaks_disable_stale_questions(bank, monkeypatch):
    case = bank["CASE-05"]
    spec = case.spectrum
    a, b = spec.signals
    for obj, field, replacement in (
        (case, "code", "CASE-99"), (case, "formula", "C2H5Cl"), (case, "target_smiles", "CCCl"),
        (case, "knowledge_point_codes", ["integration"]), (case, "title", "new wording"),
        (spec, "data_source_type", "experimental_nmrexp"), (spec, "frequency_mhz", 600),
        (a, "ppm", 3.42), (a, "integration", 1), (a, "multiplicity", "m"),
        (a, "multiplicity_zh", "宽单峰"), (a, "j_values_hz", []), (b, "coupled_to", []),
        (b, "j_values_hz", [7.1]), (b, "label", "H-x"),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(obj, field, replacement)
            assert reading_check(case) is None, field
            assert not supports_line_count(case, a), field
    assert reading_check(case) and supports_line_count(case, a)
