"""Separate reference identity, the stereo evidence in an exercise and its learning goals."""
import hashlib
import json
import secrets
import threading
from collections import OrderedDict
from pathlib import Path
from time import monotonic

from ..chemistry import validator
from ..models import Case

# A solvent name alone cannot rule out a chiral reagent, a separate source of
# absolute configuration, or an explicit stereochemical task in the question.
_DATA = Path(__file__).resolve().parents[1] / "data"
_REVIEWED = json.loads((_DATA / "single_center_grading.json").read_text(encoding="utf8"))
_EVIDENCE = json.loads((_DATA / "stereo_review_evidence.json").read_text(encoding="utf8"))

# Rechecked against the actual peak lists, independent of inferred coupled_to
# and atom maps. Each has just one CH=CH with specified geometry and two
# resolved 1H signals. Do not infer geometry from a lone large J (e.g. CH2).
ALKENE_PAIRS = {code: tuple(record["pair"]) for code, record in _EVIDENCE["alkenes"].items()}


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
    "连接方式与参考结构一致，差异只在尚待核实的立体标注。本次不计对错，也不影响掌握度或经验。"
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


def spectrum_fingerprint(case: Case) -> str:
    """Bind a peak-based review to observable data, independent of inferred assignments."""
    peaks = sorted(
        (s.label, float(s.ppm), s.integration, s.multiplicity, s.multiplicity_zh, s.j_values_hz or [])
        for s in case.spectrum.signals
    )
    payload = json.dumps([exercise_fingerprint(case), peaks], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def allows_connectivity_only(case: Case) -> bool:
    """Only explicitly reviewed exercises can offer a separate constitution assessment."""
    record = _EVIDENCE["pending"].get(case.code)
    return bool(
        case.code in _PENDING and record and case.spectrum
        and case.spectrum.data_source_type == "experimental_nmrexp"
        and record["doi"] in case.spectrum.data_source_note
        and spectrum_fingerprint(case) == record["fingerprint"]
    )


# No attempt is recorded while the student decides. A bounded, single-use
# receipt ties the retry to an already checked answer on this Render worker.
# A restart/expiry only requires resubmission, never an incorrect score.
_retries: OrderedDict[str, tuple[float, int, int, bytes]] = OrderedDict()
_retry_lock = threading.Lock()
_RETRY_LIFETIME = 30 * 60
_MAX_RETRIES = 4096


def offer_retry(student_id: int, case: Case, canonical: str) -> str | None:
    if not allows_connectivity_only(case):
        return None
    ticket = secrets.token_hex(16)
    with _retry_lock:
        now = monotonic()
        while _retries and (len(_retries) >= _MAX_RETRIES or next(iter(_retries.values()))[0] <= now):
            _retries.popitem(last=False)
        _retries[ticket] = (now + _RETRY_LIFETIME, student_id, case.id, hashlib.sha256(canonical.encode()).digest())
    return ticket


def consume_retry(ticket: str, student_id: int, case: Case, canonical: str) -> bool:
    with _retry_lock:
        record = _retries.get(ticket)
        if not record or record[0] <= monotonic() or record[1:] != (
            student_id, case.id, hashlib.sha256(canonical.encode()).digest(),
        ):
            return False
        del _retries[ticket]
        return True


def discard_retries(student_id: int) -> None:
    with _retry_lock:
        for ticket in [key for key, record in _retries.items() if record[1] == student_id]:
            del _retries[ticket]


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
    # A lucky match to an unresolved reference is no stronger evidence than
    # the same constitution with an unspecified or different stereo mark.
    if case.code in _PENDING:
        return [kp for kp in topics if kp not in {STEREO_KP, "full_structure_elucidation"}]
    # CASE-25 tests the two diastereotopic CH2 protons, not their neighbour's R/S.
    if case.code != "CASE-25" and case.code in _REVIEWED:
        return [kp for kp in topics if kp != STEREO_KP]
    return topics


def cards_test_geometry(case: Case) -> bool:
    """Selecting a skeleton alone cannot demonstrate an E/Z distinction."""
    target = validator.canonicalize_smiles(case.target_smiles, connectivity_only=True)
    geometries = {
        validator.vinyl_geometry(opt["smiles"])
        for opt in case.candidate_options or []
        if target == validator.canonicalize_smiles(opt["smiles"], connectivity_only=True)
    }
    return {"E", "Z"} <= geometries


def _alkene_evidence(case: Case) -> str | None:
    if spectrum_fingerprint(case) != _EVIDENCE["alkenes"][case.code]["fingerprint"]:
        return None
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
    return (
        case.code in _PENDING
        or (case.code in ALKENE_PAIRS and not _alkene_evidence(case))
        or (case.code in _REVIEWED and not allows_single_center(case))
    )


def review_note(case: Case) -> str | None:
    notes = [STEREO_NOTE] if allows_single_center(case) else []
    if case.code in ALKENE_PAIRS and (evidence := _alkene_evidence(case)):
        notes.append(evidence)
    elif allows_connectivity_only(case):
        record = _EVIDENCE["pending"][case.code]
        if "location" in record:
            source = f"论文补充材料 {record['location']}"
        elif "article" in record:
            source = f"论文正文{record['article']}"
        else:
            source = f"NMRexp 训练集第 {record['row']} 行，从 0 起计"
        notes.append(f"{record['note']}（见{source}）本题只评连接方式，待核的立体标注不计对错。")
    elif pending_stereo(case):
        notes.append("题面或构型证据待复核，单凭这些立体标注差异不计对错。")
    return "".join(notes) or None
