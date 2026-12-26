"""
AI Personal Tutor Service.
Provides:
- 4-level progressive hint ladder (never spoils answer on Levels 1-3)
- Personalized post-attempt diagnostic feedback
- Natural-language Q&A aware of student's mastery portrait and error history
"""
from __future__ import annotations

from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Attempt, Case, ErrorRecord, KnowledgePoint, MasteryRecord, Student, TutorConversation
from .error_diagnosis import DiagnosisResult
from .llm_client import llm_client
from .micro_lessons import FIRST_ORDER_RULE, get_micro_lesson
from .carbon_spectra import carbon_spectrum
from .nmrexp_parser import FOLDED_MULTIPLETS, fold_peak_text
from .provenance import practice_title
from .reading_checks import reading_check
from .reading_hints import reading_hint
from .spoiler_guard import guard_reply
from .stereo_grading import review_note


HINT_LEVEL_LABELS = {
    1: "提示 1 · 引导重新观察谱图",
    2: "提示 2 · 提醒核心知识点",
    3: "提示 3 · 明确分析方向",
    4: "提示 4 · 完整解谱讲解",
}


def revealed_case_ids(db: Session, student_id: int, case_ids: set[int]) -> set[int]:
    """Batch server-recorded solves and walkthroughs, independent of the history page."""
    if not case_ids:
        return set()
    solved = db.query(Attempt.case_id).filter(
        Attempt.student_id == student_id,
        Attempt.case_id.in_(case_ids),
        Attempt.is_correct.is_(True),
    )
    level4 = db.query(TutorConversation.case_id).filter(
        TutorConversation.student_id == student_id,
        TutorConversation.case_id.in_(case_ids),
        TutorConversation.role == "tutor",
        TutorConversation.message_type == "hint",
        TutorConversation.hint_level == 4,
    )
    return {cid for cid, in solved.union(level4)}


def case_answer_revealed(db: Session, student_id: int, case_id: int) -> bool:
    return case_id in revealed_case_ids(db, student_id, {case_id})


def served_hint_stats(db: Session, student_id: int, case_id: int) -> tuple[int, int]:
    """Hints the server actually served for this case in the current solving episode.

    The episode starts after the student's last correct attempt on the case (or at the
    beginning), so a re-solve starts from zero while hints taken before a wrong attempt
    still count.  Returns (hints_used, max_hint_level).  Client-reported values are
    never used for grading or mastery.
    """
    last_solved = (
        db.query(func.max(Attempt.created_at))
        .filter(
            Attempt.student_id == student_id,
            Attempt.case_id == case_id,
            Attempt.is_correct == True,  # noqa: E712
        )
        .scalar()
    )
    q = db.query(func.count(TutorConversation.id), func.max(TutorConversation.hint_level)).filter(
        TutorConversation.student_id == student_id,
        TutorConversation.case_id == case_id,
        TutorConversation.role == "tutor",
        TutorConversation.message_type == "hint",
    )
    if last_solved is not None:
        q = q.filter(TutorConversation.created_at > last_solved)
    count, max_level = q.one()
    return int(count or 0), int(max_level or 0)


def _student_context_summary(db: Session, student_id: int) -> str:
    rows = (
        db.query(MasteryRecord, KnowledgePoint)
        .join(KnowledgePoint, MasteryRecord.knowledge_point_id == KnowledgePoint.id)
        .filter(MasteryRecord.student_id == student_id)
        .all()
    )
    weak = [f"{kp.name_zh}({int(r.mastery_score*100)}%)" for r, kp in rows if r.mastery_score < 0.5]
    strong = [f"{kp.name_zh}({int(r.mastery_score*100)}%)" for r, kp in rows if r.mastery_score >= 0.7]
    recent_errors = (
        db.query(ErrorRecord)
        .filter(ErrorRecord.student_id == student_id)
        .order_by(ErrorRecord.created_at.desc())
        .limit(5)
        .all()
    )
    err_summary = "; ".join(f"{e.error_type}({e.severity})" for e in recent_errors) or "暂无近期错误"
    return (
        f"薄弱知识点: {', '.join(weak) or '暂无明显薄弱点'} | "
        f"掌握良好: {', '.join(strong) or '尚在评估'} | "
        f"近期错误模式: {err_summary}"
    )


def _signal_description(case: Case, *, revealed: bool) -> str:
    rows = []
    for s in case.spectrum.signals if case.spectrum else []:
        mult = "br s" if s.multiplicity == "s" and "宽单峰" in s.multiplicity_zh else s.multiplicity
        if not revealed and mult in FOLDED_MULTIPLETS:
            mult = "m"
        js = f", J={s.j_values_hz}" if s.j_values_hz and (revealed or mult != "m") else ""
        rows.append(f"{s.label}: δ {s.ppm:.2f} ppm ({s.integration}H, {mult}{js})")
    return "; ".join(rows)


def generate_progressive_hint(
    db: Session,
    student: Student,
    case: Case,
    hint_level: int,
    current_analysis: dict,
    reasoning_text: str = "",
) -> TutorConversation:
    level_key = str(hint_level)
    base_hint = (case.hints or {}).get(level_key, "请先观察各信号的化学位移、积分比与裂分多重性。")
    level_title = HINT_LEVEL_LABELS.get(hint_level, f"提示 {hint_level}")

    student_ctx = _student_context_summary(db, student.id)
    signal_desc = _signal_description(case, revealed=hint_level == 4)

    carbon = carbon_spectrum(case, revealed=False)
    if carbon and hint_level >= 2:
        shifts = carbon["shifts_ppm"]
        signal_desc += f"；¹³C 实测位移（ppm）{shifts}"
        if hint_level == 2:
            base_hint += (
                f" 另有 {len(shifts)} 个实测碳位移。比较各候选的碳环境数，"
                "考虑对称与重叠，不要把碳谱线高当作积分。"
            )

    if hint_level < 4:
        if check := reading_check(case):
            base_hint = reading_hint(case.code, check, hint_level)
        base_hint = fold_peak_text(base_hint)
        spoiler_rule = (
            "不得透露目标分子名称、SMILES、文献 DOI 或指定信号间的偶合配对。"
            "只按指定层级引导思考，不要替学生完成读谱小题或说出复杂多重峰的精确裂分。"
        )
    else:
        spoiler_rule = "现在学生请求第 4 级完整讲解，请清晰给出完整推导步骤、分子结构及每个信号的归属。"
        if note := review_note(case):
            base_hint += f"\n{note}"
            spoiler_rule += "请区分参考图与谱图能确定的立体信息，不要声称能从这些谱峰判定绝对构型。"

    system_prompt = (
        "你是 ChemReverse 的大学有机化学 ¹H NMR AI 私人导师。"
        "你的使命是帮助学生学会独立解谱，而不是替学生直接做题。"
        "语气专业、严谨、耐心、鼓励，使用中文并适度保留英文术语。"
        f"{spoiler_rule}"
    )
    user_prompt = (
        f"【学生画像】{student_ctx}\n"
        f"【当前案件】{case.code} {practice_title(case.code, case.title)} | 分子式 {case.formula} | IHD={case.degree_of_unsaturation}\n"
        f"【谱图信号】{signal_desc}\n"
        f"【学生当前思路】{reasoning_text or '尚未填写'}\n"
        f"【请求层级】{level_title}\n"
        f"【教学参考底稿】{base_hint}\n"
        "请结合学生薄弱点与当前思路，输出 120–220 字的高质量引导提示。"
    )

    fallback = f"【{level_title}】\n{base_hint}"
    if hint_level == 4 and case.step_by_step_solution:
        steps_str = "\n".join(f"{i+1}. {s}" for i, s in enumerate(case.step_by_step_solution))
        fallback = f"【{level_title}】\n{base_hint}\n\n完整推导步骤：\n{steps_str}"

    content, model_used = llm_client.generate(system_prompt, user_prompt, fallback, rate_key=f"student:{student.id}")
    if hint_level < 4:
        # Deterministic check: the prompt alone cannot guarantee a spoiler-free reply.
        content, model_used = guard_reply(content, case, fallback, model_used)

    msg = TutorConversation(
        student_id=student.id,
        case_id=case.id,
        role="tutor",
        message_type="hint",
        hint_level=hint_level,
        content=content,
        model_used=model_used,
    )
    db.add(msg)
    db.flush()
    return msg


def generate_attempt_feedback(
    db: Session,
    student: Student,
    case: Case,
    diagnosis: DiagnosisResult,
    is_correct: bool,
    reasoning_text: str,
    *,
    stereo_note: Optional[str] = None,
    connectivity_only: bool = False,
) -> tuple[str, str]:
    student_ctx = _student_context_summary(db, student.id)

    correct_lines = "\n".join(f"- {c}" for c in diagnosis.correct_judgments) or "- 暂无可确认的判断"
    error_lines = (
        "\n".join(
            f"- [{e.knowledge_point_code} | {'持续薄弱点' if e.severity == 'recurring_gap' else '偶发失误'}] {e.detail}"
            for e in diagnosis.errors
        )
        or "- 无明显错误"
    )

    # Keep the offline tutor action-oriented. The verdict page already
    # displays the complete, deterministic list of findings and changes.
    if connectivity_only:
        verdict = "连接方式通过，立体标注未评分。请对照参考图查看判分依据。"
    elif is_correct and stereo_note:
        verdict = "结构判定通过。对照参考结构，区分谱图能支持的构型和文献中的标注。"
    elif is_correct:
        verdict = "结构正确。"
    else:
        verdict = "结构还需要核对。"

    peak_error = next((e for e in diagnosis.errors if e.signal_label), None)
    if peak_error:
        if peak_error.count_lines:
            next_step = f"回看 {peak_error.signal_label} 的局部放大图，先逐条数线，再用一阶裂分规则检验邻氢数。"
        else:
            next_step = f"先回看 {peak_error.signal_label}，把实际读数和你的判断逐项对照。"
    elif diagnosis.errors:
        next_step = diagnosis.errors[0].detail
    elif not diagnosis.kp_outcomes:
        next_step = "试着挑一组最能区分候选结构的峰，说明它排除了哪种连接方式。下题可以用逐峰笔记记录判断。"
    else:
        next_step = "换一张谱，试着先读出最有辨识度的一组信号，再用其他峰检验你的判断。"
    if any(e.severity == "recurring_gap" for e in diagnosis.errors):
        next_step += "最近有同类失误，可以先做一次专项微课。"
    fallback = verdict + next_step

    spoiler_guard = (
        "学生已答对，可以完整总结目标分子的结构特征。"
        if is_correct
        else "学生本次未答对，切勿直接公布最终答案分子名或 SMILES！请只指出正确的部分、出错的知识点原因与改进方向。"
    )
    if connectivity_only:
        spoiler_guard = "本次只通过连接方式，立体标注未评分。请明确说明这一点，不得宣称完整结构或构型正确。"
    if is_correct and stereo_note:
        spoiler_guard += stereo_note + "请尊重 RDKit 判分，不要声称学生确定了绝对构型或把一对对映体称为同一化合物。"
    system_prompt = (
        "你是 ChemReverse 的 ¹H NMR AI 私人导师。请基于结构化诊断结果给出清晰的个性化反馈。"
        f"{spoiler_guard}"
    )
    user_prompt = (
        f"【学生画像】{student_ctx}\n"
        f"【案件】{case.code} {practice_title(case.code, case.title)} ({case.formula}, IHD={case.degree_of_unsaturation})\n"
        f"【判分结果】{'仅连接方式通过' if connectivity_only else '正确' if is_correct else '错误'} | 过程得分 {diagnosis.process_score}\n"
        f"【学生推理说明】{reasoning_text or '未填写'}\n"
        f"【正确判断】\n{correct_lines}\n"
        f"【诊断错误】\n{error_lines}\n"
        "给出一条可在谱图上执行的下一步建议。只评价学生实际提交的判断，"
        "不要把结构正确解释为所有知识点已掌握。未解出时不要给出读谱小题答案。"
    )

    content, model_used = llm_client.generate(system_prompt, user_prompt, fallback, rate_key=f"student:{student.id}")
    if not is_correct:
        content, model_used = guard_reply(content, case, fallback, model_used)

    db.add(
        TutorConversation(
            student_id=student.id,
            case_id=case.id,
            role="tutor",
            message_type="diagnosis",
            content=content,
            model_used=model_used,
        )
    )
    db.flush()
    return content, model_used


def chat_with_tutor(
    db: Session,
    student: Student,
    message: str,
    case: Optional[Case] = None,
    current_analysis: Optional[dict] = None,
) -> tuple[TutorConversation, TutorConversation]:
    user_msg = TutorConversation(
        student_id=student.id,
        case_id=case.id if case else None,
        role="student",
        message_type="chat",
        content=message,
        model_used="user",
    )
    db.add(user_msg)
    db.flush()

    student_ctx = _student_context_summary(db, student.id)
    case_ctx = "无特定案件（综合概念答疑）"
    revealed = case is not None and case_answer_revealed(db, student.id, case.id)
    if case:
        sig_text = _signal_description(case, revealed=revealed)
        case_ctx = f"{case.code} {practice_title(case.code, case.title)} | 分子式 {case.formula} | IHD={case.degree_of_unsaturation} | 信号: {sig_text}"

    # Smart deterministic pedagogical fallback based on question keywords
    q = message.lower()
    if any(k in q for k in ("构型", "手性", "对映", "顺反", "立体化学", "e/z", "r/s", "stereo", "enantiomer")):
        lesson = get_micro_lesson("stereochemical_nmr")
        fallback = lesson["core_rule"] + "\n\n常见误区是" + lesson["common_trap"]
    elif "单峰" in q or "singlet" in q:
        fallback = (
            "单峰表示当前条件下未分辨出裂分。除了缺少邻氢，小 J、谱线展宽或快速交换也可能造成这种现象。"
            "请结合积分和结构检查可能的偶合路径。"
        )
    elif any(k in q for k in ["裂分", "n+1", "多重", "四重", "三重", "七重", "multiplicity"]):
        fallback = (
            FIRST_ORDER_RULE + "先放大峰组，把谱线数和积分氢数分两行写下。"
            "再判断能否用同一组等价邻氢解释这些谱线。相近的 J 值不能单独证明偶合。"
        )
    elif any(k in q for k in ["等价", "对称", "equivalence"]):
        fallback = get_micro_lesson("chemical_equivalence")["core_rule"]
    elif any(k in q for k in ["交换", "重水", "d2o", "d₂o", "exchange"]):
        fallback = get_micro_lesson("exchangeable_protons")["core_rule"]
    elif any(k in q for k in ["换算", "mhz", "线距", "频率差", "场强"]):
        fallback = get_micro_lesson("coupling_constant")["core_rule"]
    elif any(k in q for k in ["偶合", "耦合", "j 值", "j值", "coupling"]):
        fallback = get_micro_lesson("spin_coupling")["core_rule"]
    elif any(k in q for k in ["积分", "integration", "几个氢", "面积"]):
        fallback = get_micro_lesson("integration")["core_rule"]
    elif any(k in q for k in ["芳香", "苯环", "对位", "邻位", "间位", "aromatic"]):
        fallback = get_micro_lesson("aromatic_substitution")["core_rule"]
    elif any(k in q for k in ["位移", "ppm", "去屏蔽", "屏蔽", "shift"]):
        fallback = (
            "关于【化学位移 δ (ppm) 速记框架】：\n"
            "• 0.8–1.8 ppm：饱和烷烃 (R-CH3, R-CH2-R)\n"
            "• 2.0–2.8 ppm：羰基 α-位 (CH3-C=O) 或苄位 (Ar-CH2-)\n"
            "• 3.2–4.4 ppm：直接连在强电负性原子 (O, Br, Cl) 上的 α-氢，如 `-OCH3`、`-OCH2-`\n"
            "• 6.5–8.5 ppm：芳香环氢 (Ar-H)，吸电子基邻位向低场移动 (~7.8-8.0)，给电子基邻位向高场移动 (~6.8-7.1)\n"
            "• 9.5–10.2 ppm：醛基氢 (`-CHO`)。"
        )
    else:
        fallback = (
            f"我已结合你的学习画像为你分析（{student_ctx}）。\n\n"
            "推荐的标准 ¹H NMR 五步解谱法：\n"
            "1. 算不饱和度 IHD（判断有无双键/羰基/苯环）；\n"
            "2. 数信号组数与积分（判断对称性与每组氢数）；\n"
            "3. 看化学位移区间（锁定官能团，如 -CHO、Ar-H、-OCH3、-COCH3）；\n"
            "4. 查裂分与 J 值配对（拼出乙基、异丙基等自旋偶合片段）；\n"
            "5. 拼合碎片并用全谱信号回代验证。你可以告诉我你卡在具体哪个信号上！"
        )

    system_prompt = (
        "你是 ChemReverse 的大学化学 ¹H NMR AI 私人导师。"
        "你了解该学生的知识掌握情况和薄弱点。请用循序渐进的苏格拉底式教学回答学生问题。"
        "如果学生在做当前案件，不要直接替他报出最终答案分子，而是引导他自己推理出来。"
    )
    user_prompt = (
        f"【学生画像】{student_ctx}\n"
        f"【当前案件上下文】{case_ctx}\n"
        f"【学生提问】{message}\n"
        "请给出结构清晰、面向大学化学专业学生的个性化解答（150-300字）。"
    )

    content, model_used = llm_client.generate(system_prompt, user_prompt, fallback, rate_key=f"student:{student.id}")
    if case is not None and not revealed:
        content, model_used = guard_reply(content, case, fallback, model_used)
    reply_msg = TutorConversation(
        student_id=student.id,
        case_id=case.id if case else None,
        role="tutor",
        message_type="chat",
        content=content,
        model_used=model_used,
    )
    db.add(reply_msg)
    db.flush()
    return user_msg, reply_msg
