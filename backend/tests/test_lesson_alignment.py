"""Each diagnosed knowledge point opens its own two-question concept check."""
import json
from types import SimpleNamespace

from app.seed_data import CASES_SEED, KNOWLEDGE_POINTS_SEED
from app.services.micro_lessons import FIRST_ORDER_RULE, MICRO_LESSONS, get_micro_lesson
from app.services.spoiler_guard import guard_reply


def test_every_topic_has_a_distinct_lesson_and_two_gradable_checks():
    topics = {row["code"] for row in KNOWLEDGE_POINTS_SEED}
    assert set(MICRO_LESSONS) == topics and len(topics) == 12
    ids = set()
    for code in topics:
        lesson = get_micro_lesson(code)
        assert lesson["kp_code"] == code
        assert all(lesson[field] for field in ("title", "core_rule", "common_trap"))
        assert len(lesson["questions"]) == 2
        for q in lesson["questions"]:
            assert q["id"] not in ids and q["prompt"] and q["explanation"]
            ids.add(q["id"])
            assert [o["id"] for o in q["options"]] == ["a", "b", "c"]
            assert len({o["label"] for o in q["options"]}) == 3
            assert q["correct_option"] in {"a", "b", "c"}
    assert get_micro_lesson("unknown") == MICRO_LESSONS["chemical_shift"]


def test_clinics_do_not_disclose_a_teaching_target():
    text = json.dumps(MICRO_LESSONS, ensure_ascii=False)
    for data in CASES_SEED:
        case = SimpleNamespace(**data)
        assert guard_reply(text, case, "", "lesson")[1] == "lesson", case.code


def test_lesson_boundaries_and_example_arithmetic():
    assert get_micro_lesson("multiplicity")["core_rule"] == FIRST_ORDER_RULE
    assert "重叠" in get_micro_lesson("chemical_equivalence")["common_trap"]
    assert "面积" in get_micro_lesson("integration")["core_rule"]
    conversion = get_micro_lesson("coupling_constant")["core_rule"]
    assert "Δν(Hz) = Δδ(ppm) × 仪器频率(MHz)" in conversion
    assert all(term in conversion for term in ("一阶", "不能", "相邻线"))
    assert "二阶" in get_micro_lesson("aromatic_substitution")["common_trap"]
    for code, expected in (("integration", "6H"), ("coupling_constant", "9 Hz")):
        q = get_micro_lesson(code)["questions"][0]
        assert next(o["label"] for o in q["options"] if o["id"] == q["correct_option"]) == expected
