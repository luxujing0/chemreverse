"""
Process-level Error Diagnosis Engine for ¹H NMR problem solving.
Analyzes signal-by-signal judgments, fragment selection, reasoning text,
and RDKit structure verification, distinguishing single slips from recurring gaps.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from sqlalchemy.orm import Session

from ..chemistry.validator import StructureVerificationResult
from ..models import Attempt, Case, ErrorRecord, Signal
from ..schemas import SignalAnalysisInput
from .micro_lessons import FIRST_ORDER_RULE
from .nmrexp_parser import FOLDED_MULTIPLETS, is_broad_singlet
from .stereo_grading import ALKENE_PAIRS, STEREO_KP, assessed_topics, cards_test_geometry, pending_stereo


SHIFT_CATEGORY_LABELS = {
    "aliphatic": "饱和 C-H 区 (0.8–1.8 ppm；烯丙位/炔丙位或邻近吸电子基的 β-H 约 1.6–2.5，多重去屏蔽时更高)",
    "alpha_carbonyl": "羰基 α-位 (1.9–3.1 ppm)",
    "benzylic": "苄位 Ar-CH₂-/Ar-CH₃ (2.2–2.9 ppm；兼为烯丙位时可达 ~3.4)",
    "alkyne": "末端炔烃屏蔽区 -C≡C-H (1.8–3.2 ppm)",
    "alpha_halogen": "连卤素 α-位 (3.0–4.5 ppm)",
    "alpha_oxygen": "连氧 α-位 -OCH₃/-OCH₂- (3.2–4.5 ppm；环氧环 2.5–3.2，酯 O-CH、苄氧位可达 ~5.3，O-CH₂-O 约 5.9)",
    "alpha_nitrogen": "连氮 α-位 N-CH₃ / N-CH₂- (2.2–4.4 ppm)",
    "alpha_sulfur": "连硫 α-位 S-CH₃/S-CH₂- (2.0–3.5 ppm；二硫缩醛 S-CH-S 约 4.5–6)",
    "exchangeable_amine": "活泼胺基/醇羟基区 (1.0–5.0 ppm, D₂O 交换)",
    "alkene": "烯烃区 C=C-H (4.8–7.6 ppm)",
    "imine": "亚胺或腙的 H–C=N（约 6.0–9.5 ppm）",
    "aromatic": "芳香/杂芳区 Ar-H (6.5–8.8 ppm；呋喃、吡咯 β-H 可低至 ~5.7，含氮杂环 N 邻位可达 ~9.3)",
    "formate_aldehyde": "醛基 / 甲酸酯 / 螯合酚羟基 (8.0–11.5 ppm；与羰基螯合的酚羟基可达 ~13)",
    "exchangeable_acid": "羧酸超低场活泼氢 -COOH (10.5–13.0 ppm, D₂O 交换)",
    "exchangeable_amide": "低场活泼 N-H / O-H：酰胺、内酰胺、脒、吡咯、酚 (4.5–12.5 ppm, D₂O 交换)",
}


# Generous ppm windows behind each category label (used for experimental cases, whose
# stored category was assigned by a ppm threshold, not by a curated assignment).
SHIFT_CATEGORY_PPM = {
    "aliphatic": (0.0, 2.0),
    "alpha_carbonyl": (1.9, 3.2),
    "benzylic": (2.1, 3.0),
    "alkyne": (1.7, 3.3),
    "alpha_halogen": (2.9, 4.6),
    "alpha_oxygen": (3.0, 4.7),
    "alpha_nitrogen": (2.1, 4.7),
    "alpha_sulfur": (1.9, 3.6),
    "exchangeable_amine": (0.5, 5.5),
    "alkene": (4.5, 7.7),
    "imine": (6.0, 9.5),
    "aromatic": (6.2, 9.3),
    "formate_aldehyde": (7.9, 11.6),
    "exchangeable_acid": (9.5, 14.5),
    "exchangeable_amide": (4.5, 13.0),
}

_MULT_ALIASES = {
    "p": "quint",
    "pent": "quint",
    "quintet": "quint",
    "sextet": "sext",
    "septet": "sept",
    "hept": "sept",
}


def normalize_multiplicity(code: str) -> str:
    c = (code or "").strip().lower()
    if is_broad_singlet(c):
        return "br"
    return _MULT_ALIASES.get(c, c)


def multiplicity_matches(guess: str, sig) -> bool:
    g = normalize_multiplicity(guess)
    expected = normalize_multiplicity(sig.multiplicity)
    if g == expected:
        return True
    # A broad singlet is recorded as "s" with a 宽单峰 label: accept "br" as well
    is_broad = "宽" in (sig.multiplicity_zh or "") or expected == "br"
    if is_broad and g in ("br", "s"):
        return True
    return False


def shift_category_acceptable(given: str, sig, experimental: bool) -> bool:
    if given == sig.shift_category:
        return True
    if not experimental:
        return False
    lo, hi = SHIFT_CATEGORY_PPM.get(given, (None, None))
    return lo is not None and lo <= sig.ppm <= hi


@dataclass
class DiagnosedError:
    knowledge_point_code: str
    error_type: str
    severity: str  # slip | recurring_gap
    detail: str


@dataclass
class DiagnosisResult:
    correct_judgments: list[str]
    errors: list[DiagnosedError]
    process_score: float  # 0..100
    kp_outcomes: dict[str, bool]  # kp_code -> passed in this attempt


# Only errors from the student's most recent attempts count towards a
# "recurring gap"; an old mistake that has since been practised away must not
# label the student as persistently weak forever.
RECURRING_WINDOW = 5


def _classify_severity(db: Session, student_id: int, kp_code: str, error_type: str) -> str:
    """Distinguish a one-off slip from a recurring knowledge gap.

    Recurring = the same (knowledge point, error type) was already made within
    the last RECURRING_WINDOW attempts, and the student has not since completed
    an attempt that exercised this knowledge point without repeating the error.
    """
    recent = (
        db.query(Attempt)
        .filter(Attempt.student_id == student_id)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .limit(RECURRING_WINDOW)
        .all()
    )
    if not recent:
        return "slip"
    recent_ids = [a.id for a in recent]
    errored_ids = {
        row[0]
        for row in db.query(ErrorRecord.attempt_id)
        .filter(
            ErrorRecord.student_id == student_id,
            ErrorRecord.knowledge_point_code == kp_code,
            ErrorRecord.error_type == error_type,
            ErrorRecord.attempt_id.in_(recent_ids),
        )
        .all()
    }
    if not errored_ids:
        return "slip"
    # recent is newest-first: attempts before the latest matching error are
    # the ones that came *after* it in time.
    for att in recent:
        if att.id in errored_ids:
            break
        case_kps = (att.diagnosis_summary or {}).get("assessed_kps")
        if case_kps is None:  # Older records predate per-attempt evidence.
            case_kps = assessed_topics(att.case) if att.case else []
        if kp_code in case_kps:
            return "slip"  # practised this KP cleanly since the last such error
    return "recurring_gap"


def diagnose_attempt(
    db: Session,
    student_id: int,
    case: Case,
    signals: list[Signal],
    signal_analyses: list[SignalAnalysisInput],
    selected_fragments: list[str],
    reasoning_text: str,
    verification: StructureVerificationResult,
    *,
    from_card: bool = False,
) -> DiagnosisResult:
    correct_judgments: list[str] = []
    errors: list[DiagnosedError] = []
    topics = assessed_topics(case)
    # A different skeleton does not demonstrate a mistake on a particular
    # double bond. Do not reset an earlier geometry error on that basis either.
    if case.code in ALKENE_PAIRS:
        if not verification.accepted or pending_stereo(case):
            topics = [kp for kp in topics if kp != STEREO_KP]
        elif from_card and not cards_test_geometry(case):
            topics = [kp for kp in topics if kp != STEREO_KP]
            correct_judgments.append("候选卡中没有同一连接方式的两种双键构型，本次不计入 E/Z 掌握度。")
    kp_outcomes: dict[str, bool] = {kp: True for kp in topics}
    # KPs for which this attempt produced direct, graded sub-skill evidence
    evidenced_kps: set[str] = set()

    signal_map = {s.label: s for s in signals}
    experimental = bool(
        case.spectrum is not None and case.spectrum.data_source_type == "experimental_nmrexp"
    )
    total_checks = 0
    passed_checks = 0

    # 1. Per-signal analysis checks
    for item in signal_analyses:
        sig = signal_map.get(item.signal_label)
        if not sig:
            continue

        # Chemical shift category
        # A mixed envelope cannot be graded as a single chemical environment.
        if item.shift_category and not (experimental and sig.shift_category == "overlap"):
            total_checks += 1
            evidenced_kps.add("chemical_shift")
            if shift_category_acceptable(item.shift_category, sig, experimental):
                passed_checks += 1
                shown = item.shift_category if experimental else sig.shift_category
                note = "（实验题按位移区间兼容性判定）" if experimental else ""
                correct_judgments.append(
                    f"信号 {sig.label} (δ {sig.ppm:.2f} ppm) 的化学位移环境判断合理（{SHIFT_CATEGORY_LABELS.get(shown, shown)}）{note}。"
                )
            else:
                sev = _classify_severity(db, student_id, "chemical_shift", "shift_error")
                expected_label = SHIFT_CATEGORY_LABELS.get(sig.shift_category, sig.shift_category)
                given_label = SHIFT_CATEGORY_LABELS.get(item.shift_category, item.shift_category)
                if experimental:
                    expected_label = f"与 δ {sig.ppm:.2f} ppm 相容的区间（如 {expected_label}）"
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="chemical_shift",
                        error_type="shift_error",
                        severity=sev,
                        detail=f"信号 {sig.label} (δ {sig.ppm:.2f} ppm) 被归类为「{given_label}」，但实际属于「{expected_label}」。注意区分不同电负性/共轭基团的去屏蔽强弱。",
                    )
                )
                kp_outcomes["chemical_shift"] = False

        # Integration check
        if item.integration_guess is not None:
            total_checks += 1
            evidenced_kps.add("integration")
            if item.integration_guess == sig.integration:
                passed_checks += 1
                correct_judgments.append(f"信号 {sig.label} 的氢原子积分判断正确（{sig.integration}H）。")
            else:
                sev = _classify_severity(db, student_id, "integration", "integration_error")
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="integration",
                        error_type="integration_error",
                        severity=sev,
                        detail=f"信号 {sig.label} 积分填写为 {item.integration_guess}H，实际应为 {sig.integration}H。请结合分子式 {case.formula} 的总氢数核对积分归一化。",
                    )
                )
                kp_outcomes["integration"] = False

        # Leave a coarse "m" observation unscored without skipping other notes.
        coarse_m = (
            normalize_multiplicity(item.multiplicity_guess or "") == "m"
            and normalize_multiplicity(sig.multiplicity) in FOLDED_MULTIPLETS
        )
        if item.multiplicity_guess and not coarse_m:
            total_checks += 1
            evidenced_kps.add("multiplicity")
            if multiplicity_matches(item.multiplicity_guess, sig):
                passed_checks += 1
                correct_judgments.append(f"信号 {sig.label} 的多重性识别正确（{sig.multiplicity_zh}）。")
            else:
                sev = _classify_severity(db, student_id, "multiplicity", "multiplicity_error")
                # Detect classic n+1 vs self-integration confusion
                extra_diag = ""
                if (
                    item.multiplicity_guess == "t"
                    and sig.integration == 2
                    and sig.multiplicity == "q"
                ) or (
                    item.multiplicity_guess == "q"
                    and sig.integration == 3
                    and sig.multiplicity == "t"
                ):
                    extra_diag = " " + FIRST_ORDER_RULE
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="multiplicity",
                        error_type="multiplicity_error",
                        severity=sev,
                        detail=f"信号 {sig.label} (δ {sig.ppm:.2f} ppm) 多重性选为 {item.multiplicity_guess}，实际为 {sig.multiplicity_zh}。{extra_diag}",
                    )
                )
                kp_outcomes["multiplicity"] = False

        # Coupling partner check. Experimental partners are structure-based AI curation
        # still awaiting human review, so they are recorded but not graded as right/wrong.
        if item.coupled_to_guess and experimental:
            correct_judgments.append(
                f"信号 {sig.label} 的偶合配对已记录（实验题的偶合对象由 AI 依据结构核对、尚待人工复核，暂不计分；请结合 J 值、裂分与成键路径核对）。"
            )
        elif item.coupled_to_guess:
            total_checks += 1
            evidenced_kps.update({"spin_coupling", "coupling_constant"})
            expected_set = set(sig.coupled_to)
            given_set = set(item.coupled_to_guess)
            if given_set == expected_set:
                passed_checks += 1
                correct_judgments.append(f"信号 {sig.label} 的自旋偶合配对判断准确（与 {', '.join(sig.coupled_to) or '无'} 偶合）。")
            else:
                sev = _classify_severity(db, student_id, "spin_coupling", "coupling_error")
                if sig.j_values_hz:
                    values = "、".join(map(str, sig.j_values_hz))
                    j_hint = f"该峰的 J 为 {values} Hz。仅凭相近的 J 不能确定偶合伙伴。"
                else:
                    j_hint = "该峰未报告 J 值，不能据此排除偶合。"
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="spin_coupling",
                        error_type="coupling_error",
                        severity=sev,
                        detail=f"信号 {sig.label} 的偶合对象判断有偏差：你选择了 {', '.join(sorted(given_set))}。{j_hint}请核对裂分、积分与成键路径。",
                    )
                )
                kp_outcomes["spin_coupling"] = False
                if "coupling_constant" in case.knowledge_point_codes:
                    kp_outcomes["coupling_constant"] = False

    # 2. Fragment recognition checks
    if selected_fragments and not case.expected_fragments:
        # No curated fragment key (e.g. experimental NMRexp cases): never grade against nothing
        correct_judgments.append(
            f"已记录你选择的结构片段：{', '.join(selected_fragments)}（本题无人工片段标准答案，不计分）。"
        )
    # ADV stores a shared palette, not a curated key. The attempt retains
    # the notes without presenting a student's guesses as correct judgments.
    elif selected_fragments and not case.code.startswith("ADV-"):
        expected_frags = set(case.expected_fragments)
        given_frags = set(selected_fragments)
        matched = expected_frags & given_frags
        missing = expected_frags - given_frags
        extra = given_frags - expected_frags
        total_checks += 1
        evidenced_kps.add("fragment_recognition")
        if matched == expected_frags and not extra:
            passed_checks += 1
            correct_judgments.append(f"核心结构片段识别完全准确：{', '.join(sorted(matched))}。")
        else:
            if matched:
                correct_judgments.append(f"已正确识别部分结构片段：{', '.join(sorted(matched))}。")
            sev = _classify_severity(db, student_id, "fragment_recognition", "fragment_error")
            parts = []
            if missing:
                parts.append(f"遗漏关键片段：{', '.join(sorted(missing))}")
            if extra:
                parts.append(f"存在与谱图矛盾的片段：{', '.join(sorted(extra))}")
            errors.append(
                DiagnosedError(
                    knowledge_point_code="fragment_recognition",
                    error_type="fragment_error",
                    severity=sev,
                    detail="；".join(parts) + "。建议结合位移区间与积分/裂分重新核对碎片。",
                )
            )
            kp_outcomes["fragment_recognition"] = False

    # 3. Natural-language reasoning misconception heuristic check
    if reasoning_text.strip():
        # Require an explicit causal claim. A correct explanation can mention both
        # 自身 and 裂分, or infer a triplet from two *neighboring* protons.
        rt = "".join(reasoning_text.lower().split())
        if re.search(
            r"自身(?:有|含|积分(?:为|是)?)?\d+(?:个?氢|h)[，,]?"
            r"(?:所以|因此|故)(?:会|应)?(?:裂分|[二三四五六七]重峰)",
            rt,
        ):
            sev = _classify_severity(db, student_id, "multiplicity", "concept_error")
            errors.append(
                DiagnosedError(
                    knowledge_point_code="multiplicity",
                    error_type="concept_error",
                    severity=sev,
                    detail="请区分自身积分和参与裂分的氢数。" + FIRST_ORDER_RULE,
                )
            )
            kp_outcomes["multiplicity"] = False

    # 4. Final chemical structure verification (RDKit)
    total_checks += 2  # structure carries higher weight
    if verification.accepted:
        passed_checks += 2
        correct_judgments.append(verification.message)
    else:
        # Attribute the structure failure to a KP the student has NOT already demonstrated
        # through graded sub-skill checks in this attempt.
        primary_kp = next(
            (kp for kp in topics if kp not in evidenced_kps),
            topics[0] if topics else "full_structure_elucidation",
        )
        err_type = "structure_error"
        if not verification.formula_match and verification.valid_smiles:
            detail = f"{verification.message} 请先确认所有信号积分之和与分子式 {case.formula} 一致。"
        elif verification.stereo_only_mismatch:
            primary_kp = STEREO_KP
            detail = verification.message
        elif verification.formula_match:
            detail = f"{verification.message} 你的分子式正确，说明主要差距在于官能团连接位置、对称性或取代模式判断。"
            if "aromatic_substitution" in case.knowledge_point_codes:
                primary_kp = "aromatic_substitution"
            elif "chemical_equivalence" in case.knowledge_point_codes:
                primary_kp = "chemical_equivalence"
                err_type = "equivalence_error"
        else:
            detail = verification.message

        sev = _classify_severity(db, student_id, primary_kp, err_type)
        errors.append(
            DiagnosedError(
                knowledge_point_code=primary_kp,
                error_type=err_type,
                severity=sev,
                detail=detail,
            )
        )
        # Only knowledge points without independent sub-skill evidence fail with the final
        # structure. Sub-skills the student demonstrably got right (e.g. every multiplicity
        # correct) keep their own outcome instead of being penalised for the final answer.
        if verification.stereo_only_mismatch:
            # Matching connectivity rules out a general structure failure.
            # Preserve separately assessed notes without grading unrelated topics.
            kp_outcomes = {kp: passed for kp, passed in kp_outcomes.items() if kp in evidenced_kps or not passed}
            kp_outcomes[primary_kp] = False
        else:
            for kp in topics:
                if kp not in evidenced_kps or kp == primary_kp:
                    kp_outcomes[kp] = False

    process_score = round((passed_checks / max(total_checks, 1)) * 100.0, 1)
    return DiagnosisResult(
        correct_judgments=correct_judgments,
        errors=errors,
        process_score=process_score,
        kp_outcomes=kp_outcomes,
    )
