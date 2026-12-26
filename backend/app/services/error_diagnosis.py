"""
Process-level Error Diagnosis Engine for ¹H NMR problem solving.
Analyzes signal-by-signal judgments, fragment selection, reasoning text,
and RDKit structure verification, distinguishing single slips from recurring gaps.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from sqlalchemy.orm import Session

from ..chemistry.validator import StructureVerificationResult, canonicalize_smiles, get_molecular_formula
from ..models import Attempt, Case, ErrorRecord, Signal
from ..schemas import ReadingAnswer, ReadingFeedback, ReviewField, SignalAnalysisInput
from .reading_checks import ReadingCheck, supports_line_count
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


# These constraints can rule an assignment out, never confirm an assignment.
_REQUIRED_ELEMENTS = {
    "alpha_oxygen": {"O"}, "alpha_carbonyl": {"O"}, "alpha_nitrogen": {"N"},
    "alpha_sulfur": {"S"}, "alpha_halogen": {"F", "Cl", "Br", "I"},
    "exchangeable_amine": {"N", "O"}, "exchangeable_amide": {"N", "O"},
    "imine": {"N"}, "exchangeable_acid": {"O"}, "formate_aldehyde": {"O"},
}


def _experimental_shift_note(formula: str, sig: Signal, guess: str) -> str:
    elements = set(re.findall(r"[A-Z][a-z]?", formula))
    required = _REQUIRED_ELEMENTS.get(guess)
    window = SHIFT_CATEGORY_PPM.get(guess)
    if required and elements.isdisjoint(required):
        message = f"分子式 {formula} 不含该环境需要的元素（{' 或 '.join(sorted(required))}）。请先检查元素组成。"
    elif sig.shift_category == "overlap":
        message = "此处有信号重叠，不能把整组峰归为一种环境。"
    elif window and not window[0] <= sig.ppm <= window[1]:
        message = "这组峰偏离所选环境的常见范围。请结合取代基、溶剂及其他峰交叉核对。"
    else:
        message = "仅凭位移区间不能确定归属，请结合积分和局部化学环境核对。"
    return f"{sig.label} 位移笔记暂不计分。{message}"


@dataclass
class DiagnosedError:
    knowledge_point_code: str
    error_type: str
    severity: str  # slip | recurring_gap
    detail: str
    signal_label: str | None = None
    review_field: ReviewField | None = None
    count_lines: bool = False


@dataclass
class DiagnosisResult:
    correct_judgments: list[str]
    errors: list[DiagnosedError]
    process_score: float  # 0..100
    observations: dict[str, dict[str, bool]]  # skill -> specific prompt or peak -> passed
    observation_notes: list[str]
    reading_feedback: ReadingFeedback | None = None

    @property
    def kp_outcomes(self) -> dict[str, bool]:
        return {kp: all(items.values()) for kp, items in self.observations.items()}


# Only errors from the student's most recent attempts count towards a
# "recurring gap"; an old mistake that has since been practised away must not
# label the student as persistently weak forever.
RECURRING_WINDOW = 5


def _classify_severity(db: Session, student_id: int, case_id: int, kp_code: str, error_type: str) -> str:
    """Distinguish a one-off slip from a recurring knowledge gap.

    Recurring = the same (knowledge point, error type) was already made within
    the last RECURRING_WINDOW attempts, and the student has not since completed
    an attempt that exercised this knowledge point without repeating the error.
    """
    recent = (
        db.query(Attempt.id, Attempt.case_id, Attempt.diagnosis_summary, Case.knowledge_point_codes)
        .join(Case, Attempt.case_id == Case.id)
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
        summary = att.diagnosis_summary or {}
        assessment = summary.get("assessment")
        if att.case_id != case_id and assessment:
            # Repeated mistakes can guide the current exercise. Only counted
            # observations and real corrections carry over to a new exercise.
            if assessment["kind"] in {"walkthrough", "review"}:
                continue
            if kp_code in assessment["corrected"]:
                return "slip"
            if kp_code not in assessment["counted"]:
                continue
        if att.id in errored_ids:
            return "recurring_gap"
        if kp_code in summary.get("assessed_kps", att.knowledge_point_codes or []):
            return "slip"
    return "slip"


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
    check: ReadingCheck | None = None,
    answer: ReadingAnswer | None = None,
    revealed: bool = False,
) -> DiagnosisResult:
    correct_judgments: list[str] = []
    errors: list[DiagnosedError] = []
    topics = assessed_topics(case)
    # Topic tags describe opportunities. Only observed answers supply evidence.
    observations: dict[str, dict[str, bool]] = {}
    observation_notes: list[str] = []
    reading_feedback = None

    def observe(kp: str, key: str, passed: bool) -> bool:
        values = observations.setdefault(kp, {})
        values[key] = passed and values.get(key, True)
        return passed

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

        if item.shift_category and experimental:
            observation_notes.append(_experimental_shift_note(case.formula, sig, item.shift_category))
        elif item.shift_category:
            total_checks += 1
            if observe("chemical_shift", sig.label, item.shift_category == sig.shift_category):
                passed_checks += 1
                correct_judgments.append(
                    f"信号 {sig.label} (δ {sig.ppm:.2f} ppm) 的化学位移环境判断合理。"
                )
            else:
                sev = _classify_severity(db, student_id, case.id, "chemical_shift", "shift_error")
                expected_label = SHIFT_CATEGORY_LABELS.get(sig.shift_category, sig.shift_category)
                given_label = SHIFT_CATEGORY_LABELS.get(item.shift_category, "其他环境")
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="chemical_shift",
                        error_type="shift_error",
                        signal_label=sig.label,
                        review_field="shift_category",
                        severity=sev,
                        detail=f"信号 {sig.label} (δ {sig.ppm:.2f} ppm) 选了「{given_label}」。请检查邻近基团的去屏蔽作用。"
                               + (f"本题设定为「{expected_label}」。" if revealed or verification.accepted else ""),
                    )
                )

        # Integration check
        if item.integration_guess is not None:
            total_checks += 1
            if observe("integration", sig.label, item.integration_guess == sig.integration):
                passed_checks += 1
                correct_judgments.append(f"信号 {sig.label} 的氢原子积分判断正确（{sig.integration}H）。")
            else:
                sev = _classify_severity(db, student_id, case.id, "integration", "integration_error")
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="integration",
                        error_type="integration_error",
                        signal_label=sig.label,
                        review_field="integration_guess",
                        severity=sev,
                        detail=f"信号 {sig.label} 填了 {item.integration_guess}H。请将峰面积比按分子式 {case.formula} 的总氢数归一化。"
                               + (f"本组积分为 {sig.integration}H。" if revealed or verification.accepted else ""),
                    )
                )

        # Leave a coarse "m" observation unscored without skipping other notes.
        coarse_m = (
            normalize_multiplicity(item.multiplicity_guess or "") == "m"
            and normalize_multiplicity(sig.multiplicity) in FOLDED_MULTIPLETS
        )
        if item.multiplicity_guess and not coarse_m:
            total_checks += 1
            if observe("multiplicity", sig.label, multiplicity_matches(item.multiplicity_guess, sig)):
                passed_checks += 1
                correct_judgments.append(f"信号 {sig.label} 的多重性识别正确（{sig.multiplicity_zh}）。")
            else:
                sev = _classify_severity(db, student_id, case.id, "multiplicity", "multiplicity_error")
                # Detect classic n+1 vs self-integration confusion
                count_lines = supports_line_count(case, sig)
                self_count = (item.multiplicity_guess, sig.integration, sig.multiplicity) in {
                    ("t", 2, "q"), ("q", 3, "t"),
                }
                extra_diag = " " + FIRST_ORDER_RULE if count_lines and self_count else ""
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="multiplicity",
                        error_type="multiplicity_error",
                        signal_label=sig.label,
                        review_field="multiplicity_guess",
                        count_lines=count_lines,
                        severity=sev,
                        detail=f"信号 {sig.label} (δ {sig.ppm:.2f} ppm) 的裂分还需核对。"
                               + (f"本组为{sig.multiplicity_zh}。" if revealed or verification.accepted
                                  else "放大观察各条线的间距和相对峰高。") + extra_diag,
                    )
                )

        # A missing key on an unresolved envelope is not evidence of zero coupling.
        if not (item.coupled_to_guess or item.no_resolved_partner):
            continue
        if experimental:
            observation_notes.append(
                f"{sig.label} 的偶合配对已记录。实验题的配对属于教学推断，暂不计分。请结合 J、裂分和成键路径核对。"
            )
        elif len(signals) < 2 or (not sig.coupled_to and sig.multiplicity != "s"):
            observation_notes.append(f"{sig.label} 没有可单独核对的偶合配对，本项仅保留笔记，暂不计分。")
        else:
            total_checks += 1
            expected_set = set(sig.coupled_to)
            given_set = set(item.coupled_to_guess)
            if observe("spin_coupling", sig.label, given_set == expected_set):
                passed_checks += 1
                pairing = f"与 {', '.join(sig.coupled_to)} 偶合" if expected_set else "未分辨出与其他峰组的偶合"
                correct_judgments.append(f"信号 {sig.label} 的自旋偶合配对判断准确（{pairing}）。")
            else:
                sev = _classify_severity(db, student_id, case.id, "spin_coupling", "coupling_error")
                if sig.j_values_hz:
                    values = "、".join(map(str, sig.j_values_hz))
                    j_hint = f"该峰的 J 为 {values} Hz。仅凭相近的 J 不能确定偶合伙伴。"
                else:
                    j_hint = "该峰未报告 J 值，不能据此排除偶合。"
                errors.append(
                    DiagnosedError(
                        knowledge_point_code="spin_coupling",
                        error_type="coupling_error",
                        signal_label=sig.label,
                        review_field="coupled_to_guess",
                        severity=sev,
                        detail=f"信号 {sig.label} 的偶合对象还需核对。你选择了「{', '.join(sorted(given_set)) or '未分辨出偶合伙伴'}」。{j_hint}请核对裂分、积分与成键路径。",
                    )
                )

    # An optional interpretation is one check, even if it and a note address
    # the same skill. Any conflicting observation calls for a second look.
    if check and answer:
        total_checks += 1
        passed = answer.choice == check.answer
        kp = check.knowledge_point_code
        observe(kp, check.code, passed)
        if passed:
            passed_checks += 1
            correct_judgments.append(f"信号 {check.signal_label} 的读谱练习回答正确。")
        else:
            errors.append(DiagnosedError(
                knowledge_point_code=kp, error_type="reading_error",
                severity=_classify_severity(db, student_id, case.id, kp, "reading_error"),
                detail=f"{check.signal_label} 读谱练习。{check.hint}", signal_label=check.signal_label,
                review_field="reading_answer",
                count_lines=check.count_lines,
            ))
        reading_feedback = ReadingFeedback(
            code=check.code, choice=answer.choice, passed=passed, count_lines=check.count_lines,
            message=check.explanation if verification.accepted or revealed else
                    ("这一步判断正确。再检查其他峰和分子式。" if passed else check.hint),
        )

    # 2. Fragment recognition checks
    if selected_fragments and not case.expected_fragments:
        # No curated fragment key (e.g. experimental NMRexp cases): never grade against nothing
        observation_notes.append("已保存片段笔记。本题没有经核实的片段答案，暂不计分。")
    # ADV stores a shared palette, not a curated key. The attempt retains
    # the notes without presenting a student's guesses as correct judgments.
    elif selected_fragments and not case.code.startswith("ADV-"):
        expected_frags = set(case.expected_fragments)
        given_frags = set(selected_fragments)
        matched = expected_frags & given_frags
        missing = expected_frags - given_frags
        extra = given_frags - expected_frags
        total_checks += 1
        if observe("fragment_recognition", "fragments", matched == expected_frags and not extra):
            passed_checks += 1
            correct_judgments.append(f"核心结构片段识别完全准确：{', '.join(sorted(matched))}。")
        else:
            if matched:
                correct_judgments.append(f"已正确识别部分结构片段：{', '.join(sorted(matched))}。")
            sev = _classify_severity(db, student_id, case.id, "fragment_recognition", "fragment_error")
            parts = []
            if missing:
                parts.append(f"遗漏关键片段：{', '.join(sorted(missing))}" if revealed or verification.accepted
                             else "仍有峰组需要用其他片段解释")
            if extra:
                parts.append("所选片段中有些与本题设定不符")
            errors.append(
                DiagnosedError(
                    knowledge_point_code="fragment_recognition",
                    error_type="fragment_error",
                    severity=sev,
                    detail="；".join(parts) + "。建议结合位移区间与积分/裂分重新核对碎片。",
                )
            )

    # 3. A text heuristic can suggest a lesson, never override a graded observation.
    if reasoning_text.strip():
        # Require an explicit causal claim. A correct explanation can mention both
        # 自身 and 裂分, or infer a triplet from two *neighboring* protons.
        rt = "".join(reasoning_text.lower().split())
        if re.search(
            r"自身(?:有|含|积分(?:为|是)?)?\d+(?:个?氢|h)[，,]?"
            r"(?:所以|因此|故)(?:会|应)?(?:裂分|[二三四五六七]重峰)",
            rt,
        ):
            sev = _classify_severity(db, student_id, case.id, "multiplicity", "concept_error")
            errors.append(
                DiagnosedError(
                    knowledge_point_code="multiplicity",
                    error_type="concept_error",
                    severity=sev,
                    detail="请区分自身积分和参与裂分的氢数。" + FIRST_ORDER_RULE,
                )
            )

    # 4. Final chemical structure verification (RDKit)
    total_checks += 2  # structure carries higher weight
    geometry = case.code in ALKENE_PAIRS and not pending_stereo(case)
    # One comprehensive outcome. Card selection tests discrimination only
    # when at least one alternative is a distinct constitutional isomer.
    structure_kp = None
    if verification.formula_match and not verification.stereo_only_mismatch:
        if not from_card and "full_structure_elucidation" in topics:
            structure_kp = "full_structure_elucidation"
        elif "integrated_analysis" in topics:
            if not from_card:
                structure_kp = "integrated_analysis"
            else:
                target = canonicalize_smiles(case.target_smiles, connectivity_only=True)
                if any(get_molecular_formula(o["smiles"]) == verification.target_formula and
                       canonicalize_smiles(o["smiles"], connectivity_only=True) != target
                       for o in case.candidate_options or []):
                    structure_kp = "integrated_analysis"
    if structure_kp:
        observe(structure_kp, "structure", verification.accepted)
    if verification.accepted:
        passed_checks += 2
        correct_judgments.append(verification.message)
        if geometry:
            if not from_card or cards_test_geometry(case):
                observe(STEREO_KP, "geometry", True)
            else:
                correct_judgments.append("候选卡中没有同一连接方式的两种双键构型，本次不计入 E/Z 掌握度。")
    else:
        # An incorrect isomer does not identify which observations were wrong.
        # A geometry mismatch on a verified pair is the one specific exception.
        primary_kp = structure_kp or "integrated_analysis"
        if verification.stereo_only_mismatch and geometry:
            primary_kp = STEREO_KP
            observe(STEREO_KP, "geometry", False)
            detail = verification.message
        elif not verification.formula_match and verification.valid_smiles:
            detail = f"{verification.message} 先核对分子式 {case.formula} 中每种元素及其原子数。"
        elif verification.formula_match:
            detail = f"{verification.message} 分子式相符。比较两种连接方式预期的信号组数和积分，再逐组排除。"
        else:
            detail = verification.message
        errors.append(DiagnosedError(
            knowledge_point_code=primary_kp, error_type="structure_error",
            severity=_classify_severity(db, student_id, case.id, primary_kp, "structure_error"),
            detail=detail,
        ))

    process_score = round((passed_checks / max(total_checks, 1)) * 100.0, 1)
    return DiagnosisResult(
        correct_judgments=correct_judgments,
        errors=errors,
        process_score=process_score,
        observations=observations,
        observation_notes=observation_notes,
        reading_feedback=reading_feedback,
    )
