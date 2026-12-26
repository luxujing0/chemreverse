"""Separate reference identity, the stereo evidence in an exercise and its learning goals."""
import hashlib
import json
from pathlib import Path

from ..chemistry import validator
from ..models import Case

# A solvent name alone cannot rule out a chiral reagent, a separate source of
# absolute configuration, or an explicit stereochemical task in the question.
_DATA = Path(__file__).resolve().parents[1] / "data"
_REVIEWED = json.loads((_DATA / "single_center_grading.json").read_text(encoding="utf8"))

# Rechecked against the actual peak lists, independent of inferred coupled_to
# and atom maps. Each has just one CH=CH with specified geometry and two
# resolved 1H signals. Do not infer geometry from a lone large J (e.g. CH2).
ALKENE_PAIRS = {
    "CASE-17": ("H-c", "H-d"), "CASE-19": ("H-a", "H-b"),
    "EXP-16": ("H-c", "H-d"), "NMR-038": ("H-b", "H-c"),
    "ADV-090": ("H-f", "H-g"), "ADV-261": ("H-b", "H-e"),
    "ADV-264": ("H-c", "H-g"), "ADV-269": ("H-d", "H-h"),
    "ADV-271": ("H-d", "H-e"), "ADV-273": ("H-c", "H-d"),
    "ADV-279": ("H-d", "H-g"), "ADV-281": ("H-c", "H-d"),
    "ADV-283": ("H-a", "H-d"), "ADV-287": ("H-c", "H-d"),
    "ADV-288": ("H-c", "H-d"), "ADV-666": ("H-b", "H-e"),
    "ADV-667": ("H-b", "H-e"), "ADV-668": ("H-a", "H-d"),
    "ADV-669": ("H-a", "H-d"),
}


def _pending_cases() -> set[str]:
    flags = json.loads((_DATA / "answer_audit.json").read_text(encoding="utf8"))["review"]
    geometry = {"ez_no_vicinal_hh", "unassigned_double_bond", "ez_unverified"}
    return {
        code for code, issues in flags.items()
        if code not in ALKENE_PAIRS and (
            geometry.intersection(issues)
            or (code not in _REVIEWED and "unassigned_center" in issues)
        )
    }


_PENDING = _pending_cases()
STEREO_KP = "stereochemical_nmr"
RETRY_MESSAGE = (
    "连接方式与参考结构一致。两者只差尚待核实的立体标注，本次不计对错，也不影响掌握度或经验。"
    "可以按连接方式选择候选卡，或在导师页查看四级讲解。"
)

STEREO_NOTE = (
    "本题没有提供手性参照。在常规非手性环境中，¹H NMR 通常无法区分一对对映体。"
    "图中为参考结构，单个手性中心的绝对构型可不标注，也可画出任一对映体。"
)


def exercise_fingerprint(case: Case) -> str:
    """Bind a review to the structure, conditions, provenance and pre-solve text."""
    spec = case.spectrum
    fields = [
        case.code, case.target_smiles, case.title, case.subtitle, case.known_clues,
        [(case.hints or {}).get(str(level)) for level in (1, 2, 3)],
        case.solvent, case.frequency_mhz, spec.nucleus, spec.solvent, spec.frequency_mhz,
        spec.data_source_type, spec.data_source_note,
    ]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def allows_single_center(case: Case) -> bool:
    return bool(
        validator.RDKIT_AVAILABLE and case.code in _REVIEWED and case.spectrum
        and exercise_fingerprint(case) == _REVIEWED[case.code]
        and validator.single_center_forms(case.target_smiles)
    )


def assessed_topics(case) -> list[str]:
    """Also works on the small code + topic projections used in list queries."""
    topics = case.knowledge_point_codes or []
    if case.code in ALKENE_PAIRS:
        return topics if STEREO_KP in topics else [*topics, STEREO_KP]
    # CASE-25 tests the two diastereotopic CH2 protons, not their neighbour's R/S.
    if case.code != "CASE-25" and (case.code in _REVIEWED or case.code in _PENDING):
        return [kp for kp in topics if kp != STEREO_KP]
    return topics


def _alkene_evidence(case: Case) -> str | None:
    peaks = {s.label: s for s in case.spectrum.signals}
    a, b = (peaks.get(label) for label in ALKENE_PAIRS[case.code])
    if not a or not b or a.integration != 1 or b.integration != 1:
        return None
    geometry = validator.vinyl_geometry(case.target_smiles)
    if not geometry:
        return None
    low, high = (14, 18) if geometry == "E" else (6, 11)
    for x in a.j_values_hz or []:
        for y in b.j_values_hz or []:
            if low <= x <= high and low <= y <= high and abs(x - y) <= 0.35 + 1e-9:
                return (
                    f"δ {a.ppm:.2f} 和 {b.ppm:.2f} ppm 的两个烯氢分别给出 {x:g} 和 {y:g} Hz 的偶合常数，"
                    f"支持参考结构的 {geometry} 构型。本题需要标明双键构型。"
                )
    return None


def pending_stereo(case: Case) -> bool:
    """A discrepancy under review earns neither a solve nor a recorded mistake."""
    return case.code in _PENDING or (case.code in ALKENE_PAIRS and not _alkene_evidence(case))


def review_note(case: Case) -> str | None:
    notes = [STEREO_NOTE] if allows_single_center(case) else []
    if case.code in ALKENE_PAIRS and (evidence := _alkene_evidence(case)):
        notes.append(evidence)
    elif case.code in _PENDING or case.code in ALKENE_PAIRS:
        notes.append("参考图保留题库原有的立体标注。部分构型依据仍待核对，单凭这些差异不计对错。")
    return "".join(notes) or None
