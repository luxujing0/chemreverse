"""Optional, versioned one-question checks for reviewed simulated spectra only.

A learner may solve the structure without answering. The question tests exactly
one skill, so the caller need not infer that skill from a case's topic tags.
"""
import hashlib
import json
from dataclasses import dataclass

from ..models import Case, Signal
from .stereo_grading import spectrum_fingerprint


@dataclass(frozen=True)
class ReadingCheck:
    code: str
    signal_label: str
    knowledge_point_code: str
    prompt: str
    options: tuple[str, ...]
    answer: int  # zero-based, server only
    hint: str
    explanation: str
    count_lines: bool = False

    def public(self) -> dict:
        return {
            "code": self.code,
            "signal_label": self.signal_label,
            "knowledge_point_code": self.knowledge_point_code,
            "prompt": self.prompt,
            "options": list(self.options),
        }


def _review_fingerprint(case: Case) -> str:
    # The stereo fingerprint already binds the stem, structure, conditions, and entire peak list.
    # Reading drills also depend on the formula, skill tags and the simulated partner assignments.
    assignments = sorted((s.label, s.shift_category, sorted(s.coupled_to or [])) for s in case.spectrum.signals)
    data = [spectrum_fingerprint(case), case.formula, sorted(case.knowledge_point_codes or []), assignments]
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


# Reviewed simple aliphatic patterns. Do not generalize to aromatic doublets,
# apparent sextets (CASE-29), unresolved envelopes or experimental assignments.
_COUNTABLE = {
    "CASE-05": {"H-a", "H-b"}, "CASE-06": {"H-a", "H-b"}, "CASE-07": {"H-a", "H-c"},
    "CASE-09": {"H-d", "H-e"}, "CASE-10": {"H-d", "H-e"}, "CASE-11": {"H-a", "H-c"},
    "CASE-12": {"H-a", "H-c"}, "CASE-13": {"H-b", "H-c"}, "CASE-15": {"H-d", "H-e"},
    "CASE-22": {"H-b", "H-c"},
}


def reading_case_codes(topic: str) -> set[str]:
    """Shortlist only. Validate the loaded spectrum with reading_check before use."""
    return {code for code, check in _CHECKS.items() if check.knowledge_point_code == topic}


def reading_check(case: Case) -> ReadingCheck | None:
    check = _CHECKS.get(case.code)
    if not check or not getattr(case, "spectrum", None):
        return None
    if case.spectrum.data_source_type != "simulated_pedagogical":
        return None
    if _review_fingerprint(case) != _REVIEWED.get(case.code):
        return None
    return check


def supports_line_count(case: Case, signal: Signal) -> bool:
    """Use line numbers only for the exact signal in a reviewed teaching spectrum."""
    return (
        signal.label in _COUNTABLE.get(case.code, ())
        and reading_check(case) is not None
        and signal in case.spectrum.signals
    )


# Recheck the question and the spectrum together before updating a fingerprint.
# Change the question version whenever the prompt, options or key change.
_REVIEWED = {
    "CASE-01": "1f529a491ffab9dbc52ed2ea1e019823ab98534b16dc4d87c1fbb54ab4d9ff2c",
    "CASE-02": "e18db42b1b110852d8bc52705e9a5ed86069b0469b2d959f087d522e4d48ab17",
    "CASE-03": "362fc636fa56ab87ff00412c4e442b190eb8663a969dce8520fcb853f5e0542d",
    "CASE-04": "9953cfae8d7be0b5dec80610d721603fe60e26aaf4fbb3ecd6e518a0419b26b9",
    "CASE-05": "f8fcf667092327e670d03aee1cb6cf7e7e1950c70aa46a1638d88da0e818a046",
    "CASE-06": "b9791c8fce42c63660092aadd96fc34f6b0543ebe31b3724ed119b39c8162161",
    "CASE-07": "03bed3eafcc447cd367300171855a6dd5bcfa7e08973ad28edc77c552efa84d6",
    "CASE-08": "b9327836b8a2b583cc14e518f53a1da3079f412ab01ff0af4ba1a252e4d0e3f1",
    "CASE-09": "ac26f3b3714fc6d1cf8be5a5788406791c78b2689217941bc21a4f296376eebf",
    "CASE-10": "ee82392973f28b9f4cb27a16b8ccfed4d3e495e4837c796846470c2505f4b64d",
    "CASE-11": "f62518fe3e5969ed0633c17ad0d990bd7fb217e9880fde4734d08c2fe7ba9d60",
    "CASE-12": "669a89fa6800a8b8c888af68475d09e69689e5469e30973c8581035a26c5ce86",
    "CASE-13": "9af3aef36f55760059d413100430e17f6f7c227baae500467d47909d23fcce60",
    "CASE-14": "9d3081d383e30d11886af1efd2e4d6e3850bf9c2805ddf3b2b2905d1935afd04",
    "CASE-15": "55ea60c6f8bf4f983d56cf63afdfee6776606db43ebb90d3307e291662863a5e",
    "CASE-16": "a5c3f80e4626b3c0415b717ddffb036fb826319106cfa9daba2bc3246afe9e14",
    "CASE-17": "43d19f55c1e6d6ea662082abc1340349a6921cd57180ce6b5d8dac4fd11e93dd",
    "CASE-18": "a276042ca84e180fad3d5d5b3550415a5996a937b3e580f2e8e89444c8154b37",
    "CASE-19": "07d516a5e09f335c71b9b0e5e0cf5f0ee8aabb4760f3f86df091195f97c9218f",
    "CASE-20": "49cd630f2c1fc51788a923e2aa1dfa14486c4e4a679bf232af4b501d0c9b61f0",
    "CASE-21": "1476cabbef41ae0572eb81a76a917da5ca0dd1f741d4308cdbe9360642d83b9d",
    "CASE-22": "7cfdbff139b1e01e9e7d09baf4be517b911dc67e755a43157721e81d4be5d57b",
    "CASE-23": "589a3a2434afec3d7746058478cb1657013338bba683ad3b45bd11e0600aeff8",
    "CASE-24": "69720c85839b9725b64649ec67f2620b58daa40a351aa949b711f9bd0b649651",
    "CASE-25": "6160847287d149d645c5a02dbd86c0f4355fdacf07b9b1ed91266d652883632e",
    "CASE-26": "9427a85bc2040d8f6413c0a476e495122e4cf29342b78a8986dd078657b01fb5",
    "CASE-27": "592d080d4d70ce259d00f9d49f177d0b93da5dda82c9910f6dfb46a7989ad099",
    "CASE-28": "da163b886c3822bb30f0cf49488f870a99d58cd6d63a20cb2e875ea1589fd13b",
    "CASE-29": "31480823f0ebcd967636d630f491dbf395ff933de06dd7033901a2d23f0e8d6c",
    "CASE-30": "ebf314662622d372c8bb7dcd4811edf0171c2fde4e4b85100b529fe77996d115",
    "CASE-35": "49a82c66b990a97478cd0a4738d6359b8a4c9df5798f3b6b1dc7d1218f87beb1",
    "CASE-36": "da7fbab6f1f96ab4c3301c410e0f96839a23c20e7068e577ce3011b5047c3198",
    "CASE-37": "1cf1e9fbd6f604a96b695d398be2e4bd336af1f6a3c78b572ca31184e8cb5d6f",
    "CASE-38": "405daac6f07c14316319b75ff22b998ede4be62a676d08c2808911147fe90221",
    "CASE-39": "872214ddeb8f8c2f1f3eba88fa92e9ac0f106a4689fdde534f602d113ebc3bb2",
    "CASE-40": "5969a3357202084d117bc6b3f00cb4bf324ff868190ce4772fe8045abacaa918",
    "CASE-41": "195e468c0fad2bd9110f4cbeae716791cc7855b1366388c7b025c7f07d6be5f2",
    "CASE-42": "4f1390fc0f292afaffef18c546f56a80337326e163d862a395334cd9f63a2070",
    "CASE-43": "88604dccc31091e38ee1e2419a87c31e0e5458077ffd67a5ed86c5eeb479bc3a",
    "CASE-44": "c95d41ac34c16baf2b569e5522b8c218ac27066ac85f22623959011f0924b584"
}


_CHECKS = {
    "CASE-01": ReadingCheck(
        "read-01-v1", "H-a", "chemical_equivalence",
        "不考虑偶然重叠，为什么 6H 只给出一组信号？",
        ("六个氢在同一个碳上", "六个氢的化学环境等价", "每个氢都没有邻氢"), 1,
        "信号的组数和一组信号内的谱线条数，各描述什么？",
        "在这张模拟谱中，六个氢化学等价。同一组信号也可能来自多个碳上的氢。",
    ),
    "CASE-02": ReadingCheck(
        "read-02-v1", "H-a", "integration",
        "低场与高场的面积比为 1∶3。低场信号占总积分的多少？",
        ("25%", "33%", "50%", "75%"), 0,
        "总共分成了几份？低场占其中几份？",
        "两组面积共 4 份，低场占 1 份。它占总积分的 1/4，即 25%。",
    ),
    "CASE-03": ReadingCheck(
        "read-03-v1", "H-b", "integration",
        "两组信号的面积比为 1∶3。若把较小一组的积分标尺设为 2.0，较大一组应读作多少？",
        ("1.5", "3.0", "9.0", "6.0"), 3,
        "改变归一化标尺会改变两组面积之比吗？",
        "较大一组的面积是较小一组的三倍，读数为 2.0 × 3 = 6.0。换标尺不会改变实际氢数。",
    ),
    "CASE-04": ReadingCheck(
        "read-04-v1", "H-a", "chemical_shift",
        "两组信号的积分都为 3H，哪一组的氢去屏蔽更明显？",
        ("2.05 ppm", "两组相同", "3.67 ppm"), 2,
        "积分相等是否意味着化学位移也相等？",
        "在相同参考标准下，3.67 ppm 更靠低场，去屏蔽更明显。积分反映氢数。",
    ),
    "CASE-05": ReadingCheck(
        "read-05-v1", "H-a", "multiplicity",
        "在一阶近似下，只有一组彼此等价邻氢参与 3.43 ppm 处的裂分。共有几个等价邻氢？",
        ("1 个", "2 个", "3 个", "4 个"), 2,
        "积分 2H 描述的是哪一组氢？放大后能分辨出几条谱线？",
        "四条谱线满足 n + 1 = 4，得到 3 个等价邻氢。积分 2H 是产生这组信号的氢数。",
        count_lines=True,
    ),
    "CASE-06": ReadingCheck(
        "read-06-v1", "H-b", "multiplicity",
        "在一阶近似下，只有一组彼此等价邻氢参与 1.71 ppm 处的裂分。共有几个等价邻氢？",
        ("1 个", "2 个", "3 个", "6 个"), 0,
        "积分 6H 与谱线条数表示同一件事吗？这组峰有几个峰顶？",
        "两条谱线满足 n + 1 = 2，得到 1 个邻氢。积分 6H 来自两个等价的甲基。",
        count_lines=True,
    ),
    "CASE-07": ReadingCheck(
        "read-07-v1", "H-a", "chemical_shift",
        "在酯类候选中，4.12 ppm 的 2H 信号更支持哪种局部环境？",
        ("远离杂原子的饱和亚甲基", "与酯氧直接相连的亚甲基", "仅与羰基碳相邻的亚甲基"), 1,
        "比较不同连接方式，哪一种会使亚甲基更明显地去屏蔽？",
        "与酯氧直接相连的亚甲基常出现在约 4 ppm。仅邻近羰基碳的亚甲基通常更靠高场。",
    ),
    "CASE-08": ReadingCheck(
        "read-08-v1", "H-b", "aromatic_substitution",
        "苯环上有两个不同的取代基。芳香区呈两组各 2H 的表观双峰，优先考虑哪种排布？",
        ("邻位", "间位", "对位"), 2,
        "怎样排布能让四个芳氢两两等价？",
        "对位排布可使四个芳氢形成两组各 2H 的信号。实际线型还会受到高阶效应影响。",
    ),
    "CASE-09": ReadingCheck(
        "read-09-v1", "H-d", "fragment_recognition",
        "脂肪区有一组 2H 四重峰和一组 3H 三重峰，两组各自的相邻谱线间距相近。优先检验哪一片段？",
        ("乙基", "两个孤立甲基", "异丙基"), 0,
        "哪一片段既符合两组积分，又能在一阶近似下解释两组裂分？",
        "乙基中的两组氢可分别给出四重峰和三重峰。还需用化学位移和可行的连接关系检验，不能只凭 J 值相近配对。",
    ),
    "CASE-10": ReadingCheck(
        "read-10-v1", "H-a", "aromatic_substitution",
        "苯环上两个取代基不同。若呈对位排布且无意外重叠，四个芳氢应如何分组？",
        ("四组各 1H", "两组各 2H", "一组 4H"), 1,
        "沿着两个取代基所在的轴观察，哪些位置能互相对应？",
        "对位双取代苯环的两对芳氢分别化学等价。取代基不同，两对芳氢通常彼此可区分。",
    ),
    "CASE-11": ReadingCheck(
        "read-11-v1", "H-c", "multiplicity",
        "按本题的一阶模型，只有一组等价邻氢导致 1.25 ppm 信号裂分。有几个邻氢？",
        ("1 个", "2 个", "3 个", "4 个"), 1,
        "先数局部谱线，再看积分。哪一个量能用来反推邻氢数？",
        "三条谱线满足 n + 1 = 3，得到 2 个等价邻氢。此处自身积分为 3H。",
        count_lines=True,
    ),
    "CASE-12": ReadingCheck(
        "read-12-v1", "H-a", "spin_coupling",
        "哪种证据更适合检验 2.45 ppm 这组信号的偶合伙伴？",
        ("只看哪一组离它最近", "只比较两组峰高", "结合 J、裂分、积分及成键路径"), 2,
        "两组氢的位移相近，能保证它们在分子中也相邻吗？",
        "查找相符的 J，再核对裂分、积分和合理的成键路径。仅有相近的位移或 J 都不足以确定伙伴。",
    ),
    "CASE-13": ReadingCheck(
        "read-13-v1", "H-b", "multiplicity",
        "在一阶近似下，2.91 ppm 的信号只受一组等价邻氢影响。参与裂分的邻氢有几个？",
        ("1 个", "3 个", "6 个", "7 个"), 2,
        "放大后能数出多少条谱线？最外侧的弱线有没有漏掉？",
        "七条谱线满足 n + 1 = 7，得到 6 个等价邻氢。1H 是本组的积分。",
        count_lines=True,
    ),
    "CASE-14": ReadingCheck(
        "read-14-v1", "H-a", "coupling_constant",
        "用本谱的 400 MHz 标尺练习换算。假设两线相距 0.020 ppm，频率差是多少？",
        ("8 Hz", "0.8 Hz", "20 Hz", "80 Hz"), 0,
        "在 400 MHz 的氢谱上，1 ppm 对应多少 Hz？",
        "频率差为 0.020 × 400 = 8 Hz。这里用的是假设间距，实际测 J 时还要辨认对应的裂分谱线。",
    ),
    "CASE-15": ReadingCheck(
        "read-15-v1", "H-d", "chemical_shift",
        "在酯类候选中，4.38 ppm 的 2H 信号更符合哪种连接？",
        ("亚甲基仅邻羰基碳", "亚甲基远离杂原子和芳环", "亚甲基直接连酯氧"), 2,
        "怎样用去屏蔽强弱区分酯键的两侧？",
        "直接连酯氧的亚甲基通常显著去屏蔽。4.38 ppm 支持这种连接，还可结合芳环信号交叉验证。",
    ),
    "CASE-16": ReadingCheck(
        "read-16-v1", "H-a", "aromatic_substitution",
        "苯环带两个不同的取代基，芳氢分成两组各 2H。最值得优先检验哪种位置关系？",
        ("对位", "邻位", "间位"), 0,
        "哪一种位置关系能让苯环两侧的氢分别对应？",
        "对位排布能形成两对化学等价的芳氢。这是判断取代位置的一条线索，还要排除意外重叠。",
    ),
    "CASE-17": ReadingCheck(
        "read-17-v1", "H-c", "coupling_constant",
        "同一样品改用 800 MHz 仪器观察，若一阶近似仍成立，同一个 J 以 Hz 表示会怎样变化？",
        ("约增至两倍", "基本不变", "约减至一半"), 1,
        "换仪器后，以 Hz 和以 ppm 表示的间距会一起变吗？",
        "同一样品的标量偶合常数以 Hz 表示时基本不随场强改变。仪器频率翻倍，换算为 ppm 的间隔约减半。",
    ),
    "CASE-18": ReadingCheck(
        "read-18-v1", "H-b", "multiplicity",
        "一阶近似下，一组氢被两组各 1H 的邻氢分别裂分，两个 J 不同且谱线不重叠，预期哪种线型？",
        ("三重峰", "四重峰，峰强比为 1∶3∶3∶1", "双二重峰"), 2,
        "如果先由一个氢裂分，再让第二个氢作用于每一条线，会得到怎样的排列？",
        "两次二重裂分产生双二重峰。四条线并不一定是由三个等价邻氢产生的四重峰。",
    ),
    "CASE-19": ReadingCheck(
        "read-19-v1", "H-b", "coupling_constant",
        "按 400 MHz 标尺换算，假设一阶双峰的线间距为 0.030 ppm，对应的 J 是多少？",
        ("3 Hz", "12 Hz", "30 Hz", "120 Hz"), 1,
        "应怎样把 ppm 表示的间隔换算成 Hz？",
        "在 400 MHz 下，0.030 ppm 对应 12 Hz。假设间距只用于换算练习，不代表这道模拟题的原始设定。",
    ),
    "CASE-20": ReadingCheck(
        "read-20-v1", "H-b", "coupling_constant",
        "芳香区出现一大一小两种裂分间距。若分别来自苯环邻位和间位氢，哪种通常更大？",
        ("邻位偶合", "间位偶合", "二者一定相同"), 0,
        "两种偶合分别沿多少根化学键传递？",
        "在常见芳香氢谱中，邻位三键偶合通常大于间位四键偶合。具体归属仍需看取代模式与峰形。",
    ),
    "CASE-21": ReadingCheck(
        "read-21-v1", "H-c", "chemical_shift",
        "3.07 ppm 的信号比芳香区更靠高场。末端炔氢出现在这个区域，哪种解释更合理？",
        ("炔氢的积分更小", "三键轴向的磁各向异性产生屏蔽", "所有不饱和氢都出现在同一区域"), 1,
        "沿着三键轴线，π 电子产生的感应磁场会怎样影响屏蔽？",
        "末端炔氢位于三键轴向的屏蔽区，常比烯氢或芳氢更靠高场。积分大小不能决定化学位移。",
    ),
    "CASE-22": ReadingCheck(
        "read-22-v1", "H-a", "exchangeable_protons",
        "若 11.45 ppm 的宽峰在充分 D₂O 交换后消失，直接支持什么结论？",
        ("原来没有邻氢", "样品中没有氧", "这组氢可发生交换"), 2,
        "仅看峰宽能确定交换性吗？加入重水后还观察到了什么？",
        "充分交换后，氢被氘取代，相应的氢谱信号会减弱或消失。单凭宽峰不能证明可交换。",
    ),
    "CASE-23": ReadingCheck(
        "read-23-v1", "H-c", "exchangeable_protons",
        "3.52 ppm 的信号在 D₂O 交换后明显减弱，最合理的解释是什么？",
        ("部分氢被氘取代", "所有碳氢键均断裂", "峰面积只由仪器频率决定"), 0,
        "氢谱测的是哪种原子核？换成氘后原信号会怎样？",
        "可交换氢被氘取代后，原位置的 ¹H 信号会减弱。这种变化可帮助识别活泼氢。",
    ),
    "CASE-24": ReadingCheck(
        "read-24-v1", "H-b", "aromatic_substitution",
        "若一个苯环上的氢两侧都是取代基，它最可能缺少哪种明显裂分？",
        ("芳环间位氢的远程裂分", "芳环邻位氢的裂分", "所有远程偶合"), 1,
        "看这个氢所在碳的左右两个相邻碳，它们还带氢吗？",
        "它没有邻位芳氢，常缺少明显的邻位裂分。较小的间位或对位偶合仍可能存在。",
    ),
    "CASE-25": ReadingCheck(
        "read-25-v1", "H-c", "stereochemical_nmr",
        "在邻近手性中心的同一个 CH₂ 上，两个氢各给出一组 1H 信号。哪种情况能解释这种差异？",
        ("两个氢一定完全等价", "一个氢被计算了两次", "两个氢处在非对映异位的环境中"), 2,
        "把两个氢分别换成氘，得到的两个产物具有什么立体关系？",
        "分别替换两个氢若得到非对映异构体，原来两个氢就属于非对映异位氢。它们可以有不同的化学位移。",
    ),
    "CASE-26": ReadingCheck(
        "read-26-v1", "H-a", "aromatic_substitution",
        "若六元单氮芳环只另带一个取代基，且四个环氢按对称性分为两组各 2H，取代基最可能在哪一位？",
        ("4 位（对位）", "2 位（邻位）", "3 位（间位）"), 0,
        "以环氮为 1 位，哪个取代位置能保留两对彼此对应的环氢？",
        "4 位取代时，2、6 位可互相对应，3、5 位也可互相对应。因此能形成两组各 2H 的信号。",
    ),
    "CASE-27": ReadingCheck(
        "read-27-v1", "H-b", "stereochemical_nmr",
        "两个与同一酰胺氮相连的甲基各给出一个单峰。若升温使它们的环境交换足够快，会观察到什么？",
        ("两个峰的总积分变为 3H", "两组信号平均成一组 6H 信号", "两个峰必定各裂成三重峰"), 1,
        "在核磁共振的时间尺度上，快速互换的两个环境还能被分开观察吗？",
        "酰胺 C–N 键有部分双键性质，旋转受阻。若交换相对于频率差足够快，两种环境会给出一个平均信号，总积分仍为 6H。",
    ),
    "CASE-28": ReadingCheck(
        "read-28-v1", "H-b", "coupling_constant",
        "沿用本题 400 MHz 标尺，假设局部两条线只相隔 0.005 ppm，频率差是多少？",
        ("0.2 Hz", "2 Hz", "5 Hz", "20 Hz"), 1,
        "仪器频率与 ppm 间距相乘后，对应什么单位？",
        "0.005 × 400 = 2 Hz。换算的是这段假设的频率差，复杂峰的相邻线间距不一定都等于 J。",
    ),
    "CASE-29": ReadingCheck(
        "read-29-v1", "H-b", "spin_coupling",
        "若中间这组氢分别与两侧的 2 个和 3 个氢偶合，为什么看到的谱线可能少于一阶模型预测的 3 × 4 条？",
        ("两侧的 J 很接近，部分谱线重叠", "五个氢必须处于完全相同的化学环境", "两侧都没有可分辨的偶合"), 0,
        "两组不等价氢的 J 若恰好相近，裂分产生的部分线会不会落在一起？",
        "两侧氢可以彼此不等价。两组 J 相近时，原本不同的裂分线可能重叠成表观六重峰，不能据此断言五个氢等价。",
    ),
    "CASE-30": ReadingCheck(
        "read-30-v1", "H-a", "exchangeable_protons",
        "若要检验 11.15 ppm 的峰是否来自可交换氢，最直接的对照是什么？",
        ("只看信号是不是单峰", "只把谱图放大两倍", "比较充分 D₂O 交换前后的信号"), 2,
        "有什么办法能用不同的同位素替换易交换的氢？",
        "用 D₂O 充分交换，观察相应 ¹H 信号是否减弱或消失。低场位置与宽度只能提供线索。",
    ),
    "CASE-35": ReadingCheck(
        "read-35-v1", "H-a", "chemical_equivalence",
        "若这 12H 来自四个甲基，且没有意外重叠，只有一组信号说明什么？",
        ("四个甲基在化学上等价", "四个甲基各有不同的化学位移", "12 个氢都连在同一个碳上"), 0,
        "积分能告诉你氢数，信号组数又告诉你什么？",
        "四个甲基共给出 12H。无意外重叠时，单一信号组支持四个甲基在观察条件下化学等价。",
    ),
    "CASE-36": ReadingCheck(
        "read-36-v1", "H-a", "chemical_shift",
        "3.71 ppm 的饱和碳上氢，相比普通烷基氢明显偏向低场。哪种局部环境更相符？",
        ("远离杂原子的甲基", "仅邻近饱和碳的亚甲基", "直接连氧的碳上的氢"), 2,
        "哪种相邻原子更容易吸引电子、降低氢周围的屏蔽？",
        "氧的吸电子作用使相连碳上的氢去屏蔽，常见于 3 至 4 ppm 附近。",
    ),
    "CASE-37": ReadingCheck(
        "read-37-v1", "H-a", "chemical_equivalence",
        "三个甲基共给出一组 9H 信号，已排除意外重叠。怎样用对称性解释？",
        ("每个甲基处在不同环境中", "三个甲基的位置能通过对称操作互换", "任何三个甲基都必定等价"), 1,
        "互换这三个位置后，局部化学环境有没有变化？",
        "若三个位置由分子对称性联系，在通常条件下三个甲基可以化学等价，合计给出一组 9H 信号。",
    ),
    "CASE-38": ReadingCheck(
        "read-38-v1", "H-a", "chemical_shift",
        "本题 2.32 ppm 的甲基信号更符合下列哪种去屏蔽环境？",
        ("甲基碳直接邻接羰基碳", "甲基直接与氧相连", "甲基远离所有官能团"), 0,
        "分别比较普通烷基、邻羰基的甲基和直接连氧的甲基，它们谁更靠低场？",
        "邻近羰基的甲基常出现在约 2 ppm，直接连氧的甲基通常更靠低场。",
    ),
    "CASE-39": ReadingCheck(
        "read-39-v1", "H-a", "chemical_equivalence",
        "若 7.05 ppm 的 4H 来自同一苯环且没有意外重叠，这一组信号支持什么？",
        ("四个芳氢各处于一种不同环境", "芳环上只有一个氢", "四个芳氢在本题条件下化学等价"), 2,
        "信号有几组？每一组又代表几个氢？",
        "积分 4H 说明有四个氢贡献这组信号。题设排除了意外重叠，支持四个芳氢化学等价。",
    ),
    "CASE-40": ReadingCheck(
        "read-40-v1", "H-b", "integration",
        "总氢数为 12，两个峰组面积之比为 1∶3。大峰组占总积分的多少？",
        ("25%", "75%", "33%", "50%"), 1,
        "把两组面积相加后，一共有几份？",
        "大峰组占 3/(1 + 3) = 75%，对应 9H。",
    ),
    "CASE-41": ReadingCheck(
        "read-41-v1", "H-a", "integration",
        "若积分仪把这两组分别标为 1.5 和 4.5，合计 12H，读数都应乘以几才能换成氢数？",
        ("0.5", "1", "2", "3"), 2,
        "先算两组的读数之和，再想一想总氢数是它的几倍？",
        "两组读数合计 6，12 ÷ 6 = 2。乘以相同倍数后得到 3H 和 9H。",
    ),
    "CASE-42": ReadingCheck(
        "read-42-v1", "H-a", "chemical_shift",
        "3.20 与 1.34 ppm 的两组信号积分相同。哪组更支持甲基直接连氧？",
        ("3.20 ppm", "1.34 ppm", "仅凭积分就能确定两组都连氧"), 0,
        "氧的吸电子作用通常使相连碳上的氢移向高场还是低场？",
        "氧使相连碳上的氢去屏蔽，3.20 ppm 比 1.34 ppm 更符合这种环境。",
    ),
    "CASE-43": ReadingCheck(
        "read-43-v1", "H-b", "integration",
        "若 1.14 ppm 的 9H 全部来自化学等价的甲基，这里合并了几个甲基的信号？",
        ("1 个", "2 个", "9 个", "3 个"), 3,
        "每个甲基贡献多少个氢？等价甲基的信号如何叠加？",
        "三个化学等价的甲基能在同一位置给出总积分 9H 的信号。",
    ),
    "CASE-44": ReadingCheck(
        "read-44-v1", "H-a", "integration",
        "低场与高场信号的面积比为 2∶3。低场一组占总积分的多少？",
        ("20%", "40%", "60%", "约 67%"), 1,
        "总积分分成几份？低场一组占其中几份？",
        "两组面积一共 5 份，低场占 2 份。2 ÷ 5 = 40%，换算为本题的氢数就是 4H。",
    ),
}
