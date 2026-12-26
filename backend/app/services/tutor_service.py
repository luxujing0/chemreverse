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
from .provenance import redact_source_ids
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
        base_hint = fold_peak_text(base_hint)
        spoiler_rule = "不得透露目标分子名称、SMILES、文献 DOI 或指定信号间的偶合配对。只按指定层级引导思考。"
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
        f"【当前案件】{case.code} {redact_source_ids(case.title)} | 分子式 {case.formula} | IHD={case.degree_of_unsaturation}\n"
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

    correct_lines = "\n".join(f"- {c}" for c in diagnosis.correct_judgments) or "- 尚未提交分步信号分析"
    error_lines = (
        "\n".join(
            f"- [{e.knowledge_point_code} | {'持续薄弱点' if e.severity == 'recurring_gap' else '偶发失误'}] {e.detail}"
            for e in diagnosis.errors
        )
        or "- 无明显错误"
    )

    if is_correct:
        if connectivity_only:
            verdict = "连接方式通过，立体标注未评分。请对照参考图查看判分依据。"
        elif stereo_note:
            verdict = "解谱成功！结构判定通过。复盘展示参考结构和本题的立体判分依据。"
        else:
            verdict = f"解谱成功！你正确推断出 {case.target_name_zh} ({case.target_name_en})。"
        fallback = (
            f"{verdict}过程得分 {diagnosis.process_score} 分。\n\n"
            f"做得好的地方：\n{correct_lines}\n\n"
            f"复习建议：可以把每个信号的位移区间和裂分原因再口头复述一遍，巩固迁移能力。"
        )
    else:
        recurring = [e for e in diagnosis.errors if e.severity == "recurring_gap"]
        rec_note = (
            f"\n\n⚠️ 导师特别提醒：系统注意到你在「{recurring[0].knowledge_point_code}」上连续出现同类错误，这属于持续性知识漏洞而非偶然笔误。建议先点击【提示 2】复习概念，再重新观察谱图。"
            if recurring
            else "\n\n下一步建议：不要急于看答案，先针对上述错误点点击谱图信号放大核对，或使用【提示 1 / 提示 2】逐步修正。"
        )
        fallback = (
            f"本次提交尚未完全匹配目标结构（过程得分 {diagnosis.process_score} 分）。\n\n"
            f"你判断正确的部分：\n{correct_lines}\n\n"
            f"需要修正的诊断点：\n{error_lines}"
            f"{rec_note}"
        )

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
        f"【案件】{case.code} {redact_source_ids(case.title)} ({case.formula}, IHD={case.degree_of_unsaturation})\n"
        f"【判分结果】{'仅连接方式通过' if connectivity_only else '正确' if is_correct else '错误'} | 过程得分 {diagnosis.process_score}\n"
        f"【学生推理说明】{reasoning_text or '未填写'}\n"
        f"【正确判断】\n{correct_lines}\n"
        f"【诊断错误】\n{error_lines}\n"
        "请分点输出：1) 肯定正确判断；2) 剖析错误原因与涉及知识点；3) 给出下一步改进建议（150-260字）。"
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
        case_ctx = f"{case.code} {redact_source_ids(case.title)} | 分子式 {case.formula} | IHD={case.degree_of_unsaturation} | 信号: {sig_text}"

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
            "关于【峰裂分与 n+1 规则】：\n"
            f"1. {FIRST_ORDER_RULE}\n"
            "2. 经典例子：乙基 `-CH2-CH3` 中，`-CH2-` 自身是 2H，但邻碳有 3 个氢，所以裂分为 3+1=4 重峰 (q)；`-CH3` 自身是 3H，邻碳有 2 个氢，所以裂分为 2+1=3 重峰 (t)。\n"
            "3. 相近的 J 值不能单独证明偶合，还要核对积分、裂分和结构。"
        )
    elif any(k in q for k in ["偶合", "耦合", "j 值", "j值", "coupling"]):
        fallback = get_micro_lesson("spin_coupling")["core_rule"]
    elif any(k in q for k in ["位移", "ppm", "去屏蔽", "屏蔽", "shift"]):
        fallback = (
            "关于【化学位移 δ (ppm) 速记框架】：\n"
            "• 0.8–1.8 ppm：饱和烷烃 (R-CH3, R-CH2-R)\n"
            "• 2.0–2.8 ppm：羰基 α-位 (CH3-C=O) 或苄位 (Ar-CH2-)\n"
            "• 3.2–4.4 ppm：直接连在强电负性原子 (O, Br, Cl) 上的 α-氢，如 `-OCH3`、`-OCH2-`\n"
            "• 6.5–8.5 ppm：芳香环氢 (Ar-H)，吸电子基邻位向低场移动 (~7.8-8.0)，给电子基邻位向高场移动 (~6.8-7.1)\n"
            "• 9.5–10.2 ppm：醛基氢 (`-CHO`)。"
        )
    elif any(k in q for k in ["积分", "integration", "几个氢", "面积"]):
        fallback = (
            "关于【积分 (Integration)】：\n"
            "谱图中各组信号的峰面积之比等于对应化学等价氢原子的数量比。\n"
            "实战步骤：先将最简整数比相加，再与分子式中的总氢原子数对照（必要时同乘整数倍）。例如 C5H12O 中 1:3 的积分比即对应 3H 与 9H。"
        )
    elif any(k in q for k in ["芳香", "苯环", "对位", "邻位", "间位", "aromatic"]):
        fallback = (
            "关于【芳香环取代模式】：\n"
            "• 对位双取代 (para，两个不同取代基)：分子具有对称面，4 个芳香氢分成两组各 2H 的清晰二重峰 (J ≈ 8–9 Hz)，非常对称。\n"
            "• 单取代苯环：芳香区总积分 5H；若连强吸电子羰基 (Ph-C=O)，邻位 2H 常单独去屏蔽至 ~7.9–8.0 ppm。"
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
