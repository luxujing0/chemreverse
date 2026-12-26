"""Check the pre-solve observation tasks against the teaching data without a database."""
import re

from app.models import Case, Signal, Spectrum
from app.seed_data import CASES_SEED
from app.services.practice_stems import STEMS
from app.services.provenance import public_case_texts
from app.services.reading_checks import reading_check
from app.services.reading_hints import reading_hint
from app.services.spoiler_guard import guard_reply


def test_stems_match_exactly_the_reviewed_simulations():
    reviewed = set()
    for data in CASES_SEED:
        spec = data["spectrum"]
        case = Case(**{k: v for k, v in data.items() if k != "spectrum"})
        case.spectrum = Spectrum(
            nucleus="1H", solvent=case.solvent, frequency_mhz=case.frequency_mhz,
            data_source_type=spec["data_source_type"], data_source_note=spec["data_source_note"],
            signals=[Signal(**s) for s in spec["signals"]],
        )
        check = reading_check(case)
        if not check:
            continue
        reviewed.add(case.code)
        assert spec["data_source_type"] == "simulated_pedagogical"
        title, task = STEMS[case.code]
        text = f"{title}。{task}"
        public = public_case_texts(case, revealed=False)
        assert public["title"] == title and public["known_clues"] == [task]
        assert public_case_texts(case, revealed=True)["known_clues"] == case.known_clues
        assert 8 <= len(title) <= 16 and task.endswith(("。", "？")), case.code
        assert guard_reply(text, case, "", "test") == (text, "test"), case.code
        assert check.options[check.answer] not in text, case.code
        assert not re.search(r"对位|非对映|化学等价|重峰|[Jj]\s*=|(?<!M)Hz|\b(?:s|d|t|q|m|dd|dt|td|ddd|sept)\b", text)
        peaks = {s.ppm for s in case.spectrum.signals}
        hints = [reading_hint(case.code, check, level) for level in (1, 2, 3)]
        assert len(set(hints)) == 3 and check.signal_label in hints[0]
        for hint in hints:
            assert guard_reply(hint, case, "", "test") == (hint, "test"), case.code
            assert not re.search(r"七重峰|六重峰|五重峰|\b(?:sept|sext|quint|dt|td|ddd|dq)\b", hint)
        # The stems and hints refer to both signal positions and empty spectral
        # ranges. A conversion such as "1 ppm 对应多少 Hz" isn't a signal.
        observations = "\n".join([text, *hints])
        for start, end, peak in re.findall(r"(?:(\d+\.\d+) 至 (\d+(?:\.\d+)?)|(\d+\.\d+)) ppm", observations):
            if start:
                assert not any(float(start) <= ppm <= float(end) for ppm in peaks), case.code
            else:
                assert float(peak) in peaks, case.code
        for value in re.findall(r"(\d+) MHz", observations):
            assert int(value) == case.frequency_mhz, case.code
    assert reviewed == set(STEMS) and len(reviewed) == 40
    assert len({title for title, _ in STEMS.values()}) == len(STEMS)


def test_stems_preserve_observations_and_geometry_instructions():
    for code in ("CASE-17", "CASE-19"):
        assert "双键构型" in STEMS[code][1] and "400 MHz" in STEMS[code][1]
    for code in ("CASE-11", "CASE-23", "CASE-26", "CASE-42", "CASE-44"):
        assert "D₂O" in STEMS[code][1]
    assert "D₂O" not in STEMS["CASE-30"][1]  # The learner must choose the control.
