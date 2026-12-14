"""
Targeted ¹H NMR Micro-Lessons & 2-Question Concept Check Quizzes.
Triggered automatically when Error Diagnosis detects a recurring knowledge gap
or launched directly from the student's Error Notebook.
"""
from __future__ import annotations

MICRO_LESSONS: dict[str, dict] = {
    "chemical_shift": {
        "kp_code": "chemical_shift",
        "title": "微课特训 · 化学位移 δ (ppm) 去屏蔽规律",
        "core_rule": "电负性越强或共轭吸电子效应越强的基团，会抽走氢原子周围电子云（去屏蔽），使化学位移向低场（左、大 ppm）移动：-OCH3 (~3.8) > CH3-C=O (~2.1) > R-CH3 (~1.0)。",
        "common_trap": "最常见错误是把酯的烷氧侧 -OCH3 (~3.7–3.9) 与羰基侧 CH3-C(=O)- (~2.0–2.2) 搞混。",
        "questions": [
            {
                "id": "ml_cs_1",
                "prompt": "在乙酸乙酯 (CH3-C(=O)-O-CH2-CH3) 中，δ 4.12 ppm (2H, q) 属于哪一组亚甲基？",
                "options": [
                    {"id": "a", "label": "直接连在酯氧原子上的 -O-CH2-"},
                    {"id": "b", "label": "连在羰基碳上的 -C(=O)-CH2-"},
                    {"id": "c", "label": "末端甲基 -CH3"},
                ],
                "correct_option": "a",
                "explanation": "直接连在强电负性氧原子上的亚甲基 (-OCH2-) 去屏蔽最强，出现在 4.0–4.4 ppm；而羰基 α-亚甲基仅在 2.2–2.5 ppm。",
            },
            {
                "id": "ml_cs_2",
                "prompt": "以下哪个基团的质子最可能出现在 δ 9.8 ppm 附近？",
                "options": [
                    {"id": "a", "label": "苯环上的芳香氢"},
                    {"id": "b", "label": "醛基氢 (-CHO)"},
                    {"id": "c", "label": "烯烃氢 (C=C-H)"},
                ],
                "correct_option": "b",
                "explanation": "醛基氢 (-CHO) 同时受羰基吸电子诱导与磁各向异性去屏蔽，特征区为 δ 9.5–10.2 ppm。",
            },
        ],
    },
    "multiplicity": {
        "kp_code": "multiplicity",
        "title": "微课特训 · 峰裂分与 n+1 规则避坑",
        "core_rule": "一级谱中，某组信号的裂分峰数 = 相邻碳上非等价氢原子数 n + 1。记住口诀：「积分看自己，裂分看邻居」！",
        "common_trap": "最常见误区是看到积分 2H 就误以为裂分为 2+1=3 重峰——其实 -CH2-CH3 中 2H 的邻居是 3 个甲基氢，所以裂分为 3+1=4 重峰 (q)！",
        "questions": [
            {
                "id": "ml_mult_1",
                "prompt": "在异丙基片段 -CH(CH3)2 中，积分 6H 的两个等价甲基应当裂分为几重峰？",
                "options": [
                    {"id": "a", "label": "七重峰 (sept)，因为自身有 6 个氢"},
                    {"id": "b", "label": "二重峰 (d)，因为相邻碳上只有 1 个次甲基氢 (1+1=2)"},
                    {"id": "c", "label": "单峰 (s)，因为两个甲基对称"},
                ],
                "correct_option": "b",
                "explanation": "裂分看邻居！6H 甲基的相邻碳上仅有 1 个氢 (-CH-)，因此按 n+1 规则裂分为 1+1=2 重峰 (d)。",
            },
            {
                "id": "ml_mult_2",
                "prompt": "某信号积分 2H 且呈四重峰 (q)，这说明它的相邻碳上连接了几个等价氢？",
                "options": [
                    {"id": "a", "label": "2 个氢"},
                    {"id": "b", "label": "3 个氢 (如 -CH3)"},
                    {"id": "c", "label": "4 个氢"},
                ],
                "correct_option": "b",
                "explanation": "四重峰意味着 n+1 = 4，即邻居有 n = 3 个等价氢（最常见就是相邻的甲基 -CH3）。",
            },
        ],
    },
    "spin_coupling": {
        "kp_code": "spin_coupling",
        "title": "微课特训 · 自旋偶合配对与 J 值追踪",
        "core_rule": "相互偶合的两组信号必定拥有完全相等的偶合常数 J (Hz)。找到 J 值相同的两组峰，就等于在碳骨架上连起了一条相邻 C-C 键！",
        "common_trap": "忽略 J 值只看位移高低，容易把孤立单峰错误配对到邻近峰组。",
        "questions": [
            {
                "id": "ml_sc_1",
                "prompt": "谱图中有 A (δ 4.12, q, J=7.1 Hz)、B (δ 2.05, s) 和 C (δ 1.26, t, J=7.1 Hz)，哪两组信号属于同一自旋偶合体系？",
                "options": [
                    {"id": "a", "label": "A 与 B"},
                    {"id": "b", "label": "A 与 C"},
                    {"id": "c", "label": "B 与 C"},
                ],
                "correct_option": "b",
                "explanation": "A 与 C 的偶合常数均为 7.1 Hz，且四重峰与三重峰互补，确证二者互偶合构成乙基。",
            },
            {
                "id": "ml_sc_2",
                "prompt": "为什么单峰 (s) 不存在偶合伙伴？",
                "options": [
                    {"id": "a", "label": "相邻碳上没有非等价氢原子（或隔着氧/羰基/季碳）"},
                    {"id": "b", "label": "因为仪器分辨率不够"},
                    {"id": "c", "label": "因为积分一定是 1H"},
                ],
                "correct_option": "a",
                "explanation": "当相邻碳为季碳、羰基碳或隔着杂原子 O 时，n = 0，因此不发生邻位偶合，呈单峰。",
            },
        ],
    },
    "coupling_constant": {
        "kp_code": "coupling_constant",
        "title": "微课特训 · 偶合常数 ³J 与烯烃/dd 偶合树",
        "core_rule": "反式烯烃 ³J_trans = 12–18 Hz，顺式烯烃 ³J_cis = 6–12 Hz；当一个氢同时与两个不等价氢偶合（J1 ≠ J2），裂分为 4 条等高谱线的双二重峰 (dd)。",
        "common_trap": "把 4 条线的 dd (1:1:1:1) 与四重峰 q (1:3:3:1) 混淆。",
        "questions": [
            {
                "id": "ml_cc_1",
                "prompt": "某烯烃双键两个质子的偶合常数 ³J = 16.0 Hz，该双键的立体构型是？",
                "options": [
                    {"id": "a", "label": "反式 (trans / E)"},
                    {"id": "b", "label": "顺式 (cis / Z)"},
                    {"id": "c", "label": "无法判断"},
                ],
                "correct_option": "a",
                "explanation": "³J = 16.0 Hz 明确落入反式烯烃 12–18 Hz 的特征区间（顺式一般不超过 12 Hz）。",
            },
            {
                "id": "ml_cc_2",
                "prompt": "双二重峰 (dd) 与四重峰 (q) 虽然都有 4 条谱线，最直观的区别是？",
                "options": [
                    {"id": "a", "label": "dd 为 1:1:1:1 等高四线且有两个不同间距；q 为 1:3:3:1 且等间距"},
                    {"id": "b", "label": "dd 只出现在烷烃区"},
                    {"id": "c", "label": "q 的积分一定大于 dd"},
                ],
                "correct_option": "a",
                "explanation": "q 由 3 个等价邻氢产生（帕斯卡比 1:3:3:1，等间距）；dd 由 2 个不等价邻氢连续两次裂分产生（1:1:1:1）。",
            },
        ],
    },
    "aromatic_substitution": {
        "kp_code": "aromatic_substitution",
        "title": "微课特训 · 芳香环取代模式速判",
        "core_rule": "对位双取代 (para) 具有对称面 → 两组清晰的 2H 二重峰 (J ≈ 8–9 Hz)；单取代苯环 → 总积分 5H；邻位双取代 (ortho) → 4 组各 1H 非等价信号。",
        "common_trap": "看到芳香区有二重峰就以为是单取代，未核对芳香区总积分是 4H 还是 5H。",
        "questions": [
            {
                "id": "ml_ar_1",
                "prompt": "芳香区仅出现 δ 7.83 (2H, d, J=8.8 Hz) 与 δ 7.00 (2H, d, J=8.8 Hz)，这代表哪种取代模式？",
                "options": [
                    {"id": "a", "label": "对位双取代苯环 (para)"},
                    {"id": "b", "label": "邻位双取代苯环 (ortho)"},
                    {"id": "c", "label": "单取代苯环"},
                ],
                "correct_option": "a",
                "explanation": "两个不同取代基处于对位时，4 个芳香氢因对称性分为两组各 2H 的对称二重峰。",
            },
            {
                "id": "ml_ar_2",
                "prompt": "苯环连有强吸电子基（如 -NO2 或 -C=O）时，哪一位置芳香氢会最明显向低场 (~7.9–8.2 ppm) 移动？",
                "options": [
                    {"id": "a", "label": "吸电子基的邻位氢 (ortho)"},
                    {"id": "b", "label": "吸电子基的间位氢 (meta)"},
                    {"id": "c", "label": "所有氢向高场移动"},
                ],
                "correct_option": "a",
                "explanation": "吸电子基的诱导与共轭效应对其邻位 2H 的去屏蔽作用最显著，常移至 7.8–8.2 ppm。",
            },
        ],
    },
    "exchangeable_protons": {
        "kp_code": "exchangeable_protons",
        "title": "微课特训 · 活泼氢与 D₂O 重水交换实验",
        "core_rule": "连在 O 或 N 上的活泼氢（醇 -OH、酚 -OH、羧酸 -COOH、胺 -NH2）容易发生氢键与快速质子交换，常呈宽单峰 (br s)，加入 D₂O 振摇后会迅速交换为 -OD/-ND 而在 ¹H NMR 中消失！",
        "common_trap": "忘记羧酸 -COOH (10.5–13.0 ppm) 与分子内氢键酚羟基 (10.5–12.0 ppm) 也会出现在极低场，误当成醛基 -CHO (9.5–10.2 ppm，不与 D₂O 交换！)。",
        "questions": [
            {
                "id": "ml_ex_1",
                "prompt": "某未知物在 δ 11.4 ppm 出现 1H 宽单峰，加入一滴 D₂O 振摇后该峰完全消失，这最确凿地证明存在哪种官能团？",
                "options": [
                    {"id": "a", "label": "羧酸基 (-COOH)"},
                    {"id": "b", "label": "醛基 (-CHO)"},
                    {"id": "c", "label": "甲酸酯基 (H-C(=O)O-)"},
                ],
                "correct_option": "a",
                "explanation": "醛基与甲酸酯的 C-H 键不发生重水交换；只有羧酸 -COOH 同时满足 10.5–13 ppm 超低场与 D₂O 振摇消失两大判据。",
            },
            {
                "id": "ml_ex_2",
                "prompt": "为什么对甲苯胺中 -NH2 的邻位芳香氢会移动到 6.60 ppm（比普通苯环 7.26 ppm 明显偏高场）？",
                "options": [
                    {"id": "a", "label": "氨基氮原子的孤对电子产生强共轭给电子效应，增大邻/对位电子云密度（屏蔽）"},
                    {"id": "b", "label": "氨基是强吸电子基"},
                    {"id": "c", "label": "氮原子具有磁各向异性去屏蔽"},
                ],
                "correct_option": "a",
                "explanation": "-NH2 与 -OCH3 均为强共轭给电子基，使苯环邻/对位电子云密度升高，产生明显高场屏蔽。",
            },
        ],
    },
    "stereochemical_nmr": {
        "kp_code": "stereochemical_nmr",
        "title": "微课特训 · 立体化学与非对映异构氢 (Diastereotopic)",
        "core_rule": "当 -CH2- 紧邻手性中心或处于刚性环中，其两个氢原子处于不同的立体化学环境（非对映异构氢），因此化学不等价、位移不同，还会互相发生偕偶合 (²J_gem)！",
        "common_trap": "误以为同一个碳上的两个氢 (-CH2-) 永远是化学等价的。",
        "questions": [
            {
                "id": "ml_st_1",
                "prompt": "在环氧苯乙烷（含一个手性碳的刚性三元环）中，环氧基 -CH2- 的两个氢为何分别在 3.14 ppm 和 2.80 ppm 给出两组 1H dd？",
                "options": [
                    {"id": "a", "label": "一个与苯环顺式、一个与苯环反式，二者为非对映异构氢，化学不等价且发生偕偶合"},
                    {"id": "b", "label": "因为仪器磁场不均匀导致峰裂开"},
                    {"id": "c", "label": "因为环氧基碳是 sp² 杂化"},
                ],
                "correct_option": "a",
                "explanation": "刚性环 + 手性中心使 -CH2- 两个氢空间环境永久不同（非对映异构氢），彼此互不等价并产生 ²J_gem = 5.5 Hz 偕偶合。",
            },
            {
                "id": "ml_st_2",
                "prompt": "为什么末端炔烃 -C≡C-H（sp 杂化）反而出现在 δ 2–3 ppm，比烯烃氢 (5–6.5 ppm) 更偏高场？",
                "options": [
                    {"id": "a", "label": "末端炔氢正好位于三键 π 电子环流感应磁场的磁各向异性屏蔽锥内"},
                    {"id": "b", "label": "因为 sp 碳的电负性比 sp³ 碳小"},
                    {"id": "c", "label": "因为炔氢会发生 D₂O 交换"},
                ],
                "correct_option": "a",
                "explanation": "三键圆柱形 π 电子云在外磁场下产生环流感应磁场，使轴向的末端炔氢处于强屏蔽区，从而抵消电负性效应并移至高场 2–3 ppm。",
            },
        ],
    },
}


def get_micro_lesson(kp_code: str) -> dict:
    if kp_code in MICRO_LESSONS:
        return MICRO_LESSONS[kp_code]
    # Sensible default fallback mapped to closest core concept
    mapping = {
        "chemical_equivalence": "aromatic_substitution",
        "integration": "multiplicity",
        "fragment_recognition": "chemical_shift",
        "integrated_analysis": "chemical_shift",
        "full_structure_elucidation": "aromatic_substitution",
    }
    return MICRO_LESSONS[mapping.get(kp_code, "chemical_shift")]
