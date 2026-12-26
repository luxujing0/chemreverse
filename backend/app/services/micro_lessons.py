"""
Targeted ¹H NMR Micro-Lessons & 2-Question Concept Check Quizzes.
Triggered automatically when Error Diagnosis detects a recurring knowledge gap
or launched directly from the student's Error Notebook.
"""
from __future__ import annotations

FIRST_ORDER_RULE = (
    "一级谱中，若一组氢只与另一组 n 个彼此等价的氢以相同的 J 偶合，信号就裂分为 n+1 条线。"
    "自身积分反映这组氢的相对数量。"
)

MICRO_LESSONS: dict[str, dict] = {
    "chemical_shift": {
        "kp_code": "chemical_shift",
        "title": "微课特训 · 化学位移 δ (ppm) 去屏蔽规律",
        "core_rule": "相似环境下，去屏蔽通常使信号移向低场，ppm 增大。还要考虑磁各向异性、氢键与溶剂，不能单凭位移确定结构。",
        "common_trap": "最常见错误是把酯的烷氧侧 -OCH3 (~3.7–3.9) 与羰基侧 CH3-C(=O)- (~2.0–2.2) 搞混。",
        "questions": [
            {
                "id": "ml_cs_1",
                "prompt": "两个饱和亚甲基的环境相近，只有一个直接连氧。哪一种通常更靠低场？",
                "options": [
                    {"id": "a", "label": "直接连氧的亚甲基"},
                    {"id": "b", "label": "只与碳相连的亚甲基"},
                    {"id": "c", "label": "两者的位移必然相同"}
                ],
                "correct_option": "a",
                "explanation": "氧的吸电子诱导效应通常使直接相连的碳上的氢去屏蔽。"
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
        "core_rule": FIRST_ORDER_RULE,
        "common_trap": "用自身积分代替参与裂分的氢数会算错。多组不同的 J、强偶合或谱线重叠都可能让简单数线法失效。",
        "questions": [
            {
                "id": "ml_mult_1",
                "prompt": "一级谱中，一组氢只与一个可分辨的邻氢偶合。预期几条线？",
                "options": [
                    {"id": "a", "label": "一条"},
                    {"id": "b", "label": "两条"},
                    {"id": "c", "label": "取决于自身积分"}
                ],
                "correct_option": "b",
                "explanation": "参与裂分的氢数为 1，按 n+1 得两条线。"
            },
            {
                "id": "ml_mult_2",
                "prompt": "在适用 n+1 规则的一级谱中，某信号积分 2H 且呈四重峰 (q)。参与裂分的等价邻氢有几个？",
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
        "core_rule": "彼此偶合的两个核共享同一个 J 值。其他核的偶合常数也可能恰好相近，不能仅凭 J 值配对，还要核对裂分、积分和结构中的成键路径。",
        "common_trap": "忽略 J 值只看位移高低，容易把孤立单峰错误配对到邻近峰组。",
        "questions": [
            {
                "id": "ml_sc_1",
                "prompt": "两组信号的线距都约为 6.4 Hz。怎样检验它们是否彼此偶合？",
                "options": [
                    {"id": "a", "label": "只比较峰高"},
                    {"id": "b", "label": "核对积分、裂分规律和可能的成键路径"},
                    {"id": "c", "label": "只看两组信号在横轴上是否相邻"}
                ],
                "correct_option": "b",
                "explanation": "不同核对可能恰好有相近的 J。还需检查结构和两组裂分是否相容。"
            },
            {
                "id": "ml_sc_2",
                "prompt": "仅凭一个信号呈单峰 (s)，能得出什么结论？",
                "options": [
                    {"id": "a", "label": "在当前条件下未分辨出裂分"},
                    {"id": "b", "label": "它一定没有偶合伙伴"},
                    {"id": "c", "label": "它的积分一定是 1H"},
                ],
                "correct_option": "a",
                "explanation": "没有邻氢时常见单峰。即使存在偶合，较小的 J、谱线展宽或快速交换也可能使裂分无法分辨。",
            },
        ],
    },
    "coupling_constant": {
        "kp_code": "coupling_constant",
        "title": "微课特训 · 把线距换算成偶合常数",
        "core_rule": "频率差 Δν(Hz) = Δδ(ppm) × 仪器频率(MHz)。一阶近似下，简单双峰的线距可用来读出 J。复杂峰中不能随意把相邻线的间距当作 J，要先辨认同一次裂分产生的谱线。",
        "common_trap": "同一核对的 J 以 Hz 表示时通常不随磁场强度改变，但对应的 ppm 间距会随仪器频率改变。",
        "questions": [
            {
                "id": "ml_cc_1",
                "prompt": "在 500 MHz 仪器上，一阶双峰的线距为 0.018 ppm。J 是多少？",
                "options": [
                    {"id": "a", "label": "9 Hz"},
                    {"id": "b", "label": "18 Hz"},
                    {"id": "c", "label": "0.9 Hz"}
                ],
                "correct_option": "a",
                "explanation": "0.018 × 500 = 9 Hz。应量同一峰组内两条线的距离。"
            },
            {
                "id": "ml_cc_2",
                "prompt": "一个氢仅与两个不等价氢分别偶合，两个 J 不同。一阶近似下，若四条线完全分开，预期强度比如何？",
                "options": [
                    {"id": "a", "label": "1∶1∶1∶1"},
                    {"id": "b", "label": "1∶3∶3∶1"},
                    {"id": "c", "label": "由积分大小决定"}
                ],
                "correct_option": "a",
                "explanation": "每次裂分都把强度平分。两次裂分的理想双二重峰有四条等强线，重叠时可能看不全。"
            },
        ],
    },
    "aromatic_substitution": {
        "kp_code": "aromatic_substitution",
        "title": "微课特训 · 芳香环取代模式速判",
        "core_rule": "先核对芳氢总数，再按取代基的位置与种类寻找对称关系。两个不同取代基位于苯环对位时，若保留相应对称性，常见两组各 2H 的信号。",
        "common_trap": "二阶效应或重叠会改变表观线形。邻位双取代苯环若有对称性，也可能只有两组芳氢。",
        "questions": [
            {
                "id": "ml_ar_1",
                "prompt": "苯环带两个不同取代基，芳香区有两组各 2H 的表观双峰，优先检验哪种排布？",
                "options": [
                    {"id": "a", "label": "对位"},
                    {"id": "b", "label": "邻位"},
                    {"id": "c", "label": "间位"}
                ],
                "correct_option": "a",
                "explanation": "对位排布常使四个芳氢两两对应。仍需排除偶然重叠并核对其他信号。"
            },
            {
                "id": "ml_ar_2",
                "prompt": "一个苯环带两个相同取代基，芳氢只分两组。仅据组数能否唯一定位？",
                "options": [
                    {"id": "a", "label": "能，只能是对位"},
                    {"id": "b", "label": "不能，还要比较各位置的对称性与裂分"},
                    {"id": "c", "label": "能，只能是间位"}
                ],
                "correct_option": "b",
                "explanation": "相同取代基也可让邻位排布形成两对芳氢。重叠还可能减少可见组数。"
            },
        ],
    },
    "exchangeable_protons": {
        "kp_code": "exchangeable_protons",
        "title": "微课特训 · 活泼氢与 D₂O 重水交换实验",
        "core_rule": "醇、酚、羧酸和胺等的 O–H 或 N–H 可与 D₂O 交换，¹H 信号常会减弱或消失。交换程度受溶剂、温度、酸碱性和时间影响。仅凭峰宽不能判断是否发生交换。",
        "common_trap": "羧酸和形成分子内氢键的酚羟基都可能出现在 10–13 ppm。仅凭低场位移与 D₂O 交换，难以区分二者，还需核对分子式和其他信号。",
        "questions": [
            {
                "id": "ml_ex_1",
                "prompt": "某未知物在 δ 11.4 ppm 出现 1H 宽单峰，室温下加入一滴 D₂O 振摇后该峰消失。下列哪一项最符合这一现象？",
                "options": [
                    {"id": "a", "label": "羧酸基 (-COOH)"},
                    {"id": "b", "label": "醛基 (-CHO)"},
                    {"id": "c", "label": "甲酸酯基 (H-C(=O)O-)"},
                ],
                "correct_option": "a",
                "explanation": "在给出的三个选项中，羧酸 O–H 最符合。醛基与甲酸酯的甲酰氢在常规振摇条件下通常不交换。形成分子内氢键的酚羟基也可能出现类似现象，因此不能仅凭这一观察确认羧酸。",
            },
            {
                "id": "ml_ex_2",
                "prompt": "加入 D₂O 后短时间内宽峰没有明显变化，最合适的下一步是什么？",
                "options": [
                    {"id": "a", "label": "直接排除所有活泼氢"},
                    {"id": "b", "label": "仅按峰宽确认归属"},
                    {"id": "c", "label": "检查混合情况、温度和交换时间"}
                ],
                "correct_option": "c",
                "explanation": "交换可能不充分。短时间内信号仍在，不能排除缓慢交换。"
            },
        ],
    },
    "stereochemical_nmr": {
        "kp_code": "stereochemical_nmr",
        "title": "微课特训 · 立体化学与非对映异构氢 (Diastereotopic)",
        "core_rule": (
            "在常规非手性环境中，一对对映体的 ¹H NMR 通常相同，不能由此确定绝对构型 R/S。"
            "同一分子里，CH₂ 上的两个氢却可能因空间环境不同而给出两组信号。"
            "判断双键 E/Z 时，先确认烯氢是否各在双键一端，再比较它们的邻位偶合常数。"
        ),
        "common_trap": "看到较大的 J 就判反式。同一个 CH₂ 上的两个氢也可能有较大的偕偶合。",
        "questions": [
            {
                "id": "ml_st_1",
                "prompt": "将同一亚甲基的两个氢分别换成氘，所得两种产物互为非对映异构体。原来的两个氢有什么关系？",
                "options": [
                    {"id": "a", "label": "非对映异位"},
                    {"id": "b", "label": "一定化学等价"},
                    {"id": "c", "label": "必定没有偕偶合"}
                ],
                "correct_option": "a",
                "explanation": "替换后得到非对映异构体，说明原来两个氢处在不同的立体环境中，可能给出不同信号。"
            },
            {
                "id": "ml_st_2",
                "prompt": "已确认双键两端各有一个烯氢，二者的 ³J 为 15 Hz。另有一个手性碳。普通非手性溶剂中的这条证据支持哪项判断？",
                "options": [
                    {"id": "a", "label": "手性碳的绝对构型为 R"},
                    {"id": "b", "label": "支持烯氢为反式，不能据此确定手性碳的 R/S"},
                    {"id": "c", "label": "双键必为 Z，手性碳必为 S"},
                ],
                "correct_option": "b",
                "explanation": "这对烯氢的 ³J = 15 Hz 支持反式排列。确定手性碳的绝对构型还需要独立的手性参照等证据。",
            },
        ],
    },
    "integration": {
        "kp_code": "integration",
        "title": "微课特训 · 用积分面积还原氢数",
        "core_rule": "把同一组裂分线的面积加在一起。若所有氢均已计入且积分可靠，用总氢数除以总面积份数，再乘各组份数。",
        "common_trap": "峰高受线宽和裂分影响。重叠、交换或漏峰都可能使面积比失真。",
        "questions": [
            {
                "id": "ml_int_1",
                "prompt": "一张模拟谱的三组面积比为 1∶2∶3，合计 12H。最大的一组对应多少氢？",
                "options": [
                    {"id": "a", "label": "3H"},
                    {"id": "b", "label": "6H"},
                    {"id": "c", "label": "9H"}
                ],
                "correct_option": "b",
                "explanation": "总共 6 份，每份 2H。最大一组占 3 份，对应 6H。"
            },
            {
                "id": "ml_int_2",
                "prompt": "一组信号裂分成多条线。计算这组氢的相对数量时应取哪个量？",
                "options": [
                    {"id": "a", "label": "最高一条线的高度"},
                    {"id": "b", "label": "可见谱线的条数"},
                    {"id": "c", "label": "整组谱线的总面积"}
                ],
                "correct_option": "c",
                "explanation": "裂分把强度分散到多条线上，积分应覆盖整个峰组。"
            }
        ]
    },
    "chemical_equivalence": {
        "kp_code": "chemical_equivalence",
        "title": "微课特训 · 判断哪些氢可以归为一组",
        "core_rule": "先看对称操作能否互换两个氢，再看实验时间尺度上的快速运动是否会平均它们的环境。化学等价的氢具有相同的化学位移。",
        "common_trap": "两组氢也可能偶然重叠。化学等价的氢与其他核的偶合常数也未必一一相同。",
        "questions": [
            {
                "id": "ml_eq_1",
                "prompt": "分子做一次对称旋转后与自身重合，氢甲与氢乙互换。两者的化学位移如何？",
                "options": [
                    {"id": "a", "label": "相同"},
                    {"id": "b", "label": "必然相差一倍"},
                    {"id": "c", "label": "只由积分决定"}
                ],
                "correct_option": "a",
                "explanation": "这次旋转把两处环境完全重合。"
            },
            {
                "id": "ml_eq_2",
                "prompt": "已知两处环境不同，但在当前分辨率下只看见一个峰包。怎样解释？",
                "options": [
                    {"id": "a", "label": "结构一定画错了"},
                    {"id": "b", "label": "两组信号可能重叠"},
                    {"id": "c", "label": "两处氢一定能通过对称操作互换"}
                ],
                "correct_option": "b",
                "explanation": "分辨率有限时，位移很接近的两组氢可能无法分开。"
            }
        ]
    },
    "fragment_recognition": {
        "kp_code": "fragment_recognition",
        "title": "微课特训 · 用多条线索检验结构片段",
        "core_rule": "先由积分和裂分提出局部片段，再核对位移、元素组成和可用的连接位置。每条证据都应能在候选片段中得到解释。",
        "common_trap": "靠近某个典型位移只能提示一种可能。先排除分子式不允许的片段。",
        "questions": [
            {
                "id": "ml_frag_1",
                "prompt": "模拟样品只含碳、氢和氮。哪个片段可以先排除？",
                "options": [
                    {"id": "a", "label": "甲基"},
                    {"id": "b", "label": "亚甲基"},
                    {"id": "c", "label": "甲氧基"}
                ],
                "correct_option": "c",
                "explanation": "甲氧基需要氧原子，超出了元素组成。"
            },
            {
                "id": "ml_frag_2",
                "prompt": "一阶近似下，某 3H 信号只被一组等价邻氢裂分为三条线。优先检验哪种连接？",
                "options": [
                    {"id": "a", "label": "甲基旁是带两个氢的碳"},
                    {"id": "b", "label": "甲基旁是带一个氢的碳"},
                    {"id": "c", "label": "甲基旁是没有氢的碳"}
                ],
                "correct_option": "a",
                "explanation": "按 n+1 反推，为两个等价邻氢。还应寻找能解释这两个氢的信号。"
            }
        ]
    },
    "integrated_analysis": {
        "kp_code": "integrated_analysis",
        "title": "微课特训 · 合并全谱证据",
        "core_rule": "从分子式计算不饱和度，按积分给各组氢分配位置。每接入一个片段，就核对剩余的原子数、不饱和度和未归属信号。",
        "common_trap": "两个片段可能共享同一个原子。拼接时要标记重合位置，避免重复扣除。",
        "questions": [
            {
                "id": "ml_ia_1",
                "prompt": "总不饱和度为 4 的模拟样品，已确定有一个环和一个双键。还剩多少不饱和度？",
                "options": [
                    {"id": "a", "label": "1"},
                    {"id": "b", "label": "2"},
                    {"id": "c", "label": "3"}
                ],
                "correct_option": "b",
                "explanation": "一个环和一个双键各消耗 1，还剩 4 − 1 − 1 = 2。"
            },
            {
                "id": "ml_ia_2",
                "prompt": "总积分可靠且无杂质，分子式共有 14 个氢。两个互不重叠的片段已解释 5H 和 6H，下一步做什么？",
                "options": [
                    {"id": "a", "label": "把剩余面积当作噪声"},
                    {"id": "b", "label": "再给第一个片段加 5H"},
                    {"id": "c", "label": "检查剩余 3H 能否与已有片段相连"}
                ],
                "correct_option": "c",
                "explanation": "14 − 5 − 6 = 3。还要检查剩余原子、价态和信号位置是否允许该连接。"
            }
        ]
    },
    "full_structure_elucidation": {
        "kp_code": "full_structure_elucidation",
        "title": "微课特训 · 在候选结构之间找判据",
        "core_rule": "为每个候选画出完整连接，逐一预测氢环境、积分和裂分。优先检查候选之间预测不同的信号，最后回到全谱验证。",
        "common_trap": "一个结构能解释全谱，并不保证只有它符合。若现有证据不足以区分候选，应说明还需要哪项实验。",
        "questions": [
            {
                "id": "ml_fs_1",
                "prompt": "两个同分子式候选都能解释低场信号，高场区的预测积分比不同。优先核对什么？",
                "options": [
                    {"id": "a", "label": "高场区各组积分"},
                    {"id": "b", "label": "两者相同的分子式"},
                    {"id": "c", "label": "已吻合的低场信号"}
                ],
                "correct_option": "a",
                "explanation": "观察两者预测不同的地方，才能排除不符的候选。"
            },
            {
                "id": "ml_fs_2",
                "prompt": "两个候选都符合现有氢谱，区别在于一处碳骨架的连接。怎样继续验证？",
                "options": [
                    {"id": "a", "label": "按绘图方向选择"},
                    {"id": "b", "label": "比较两者预测的长程氢碳相关，再用 HMBC 检验"},
                    {"id": "c", "label": "选择名字更短的结构"}
                ],
                "correct_option": "b",
                "explanation": "长程氢碳相关可补充连接证据。单个相关峰缺失也可能源于灵敏度或偶合大小，需综合判断。"
            }
        ]
    },
}


def get_micro_lesson(kp_code: str) -> dict:
    return MICRO_LESSONS.get(kp_code, MICRO_LESSONS["chemical_shift"])
