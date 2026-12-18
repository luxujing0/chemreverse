"""
Foundation (Level 1–2) teaching cases, added 2026-12-14 in the code review.

The original bank had only 2 Level-1 and 4 Level-2 teaching cases, so a
struggling student kept revisiting the same few problems.  These cases use
only singlets (multiplicity is a Level-3 knowledge point) and train chemical
shift, chemical equivalence and integration.

All data are ``simulated_pedagogical``: shifts are standard CDCl3 literature
values rounded to 0.01 ppm, not measured spectra.  Every target and option is
checked by RDKit in the test-suite (formula, total-H integration, same-formula
options).  The chemistry should still be reviewed by the course team before
release (see REVIEW_2026-12-14.md).
"""
from __future__ import annotations

_SIM_NOTE = "教学模拟谱图（400 MHz, CDCl3），基于{name}的标准化学位移参考值构建。"


def _singlet(label, ppm, integration, category, environment, fragment, explanation):
    return {
        "label": label,
        "ppm": ppm,
        "integration": integration,
        "multiplicity": "s",
        "multiplicity_zh": "单峰 (singlet)",
        "j_values_hz": [],
        "coupled_to": [],
        "chemical_environment": environment,
        "assignment_fragment": fragment,
        "shift_category": category,
        "explanation": explanation,
    }


def _opt(oid, name_zh, name_en, smiles, formula):
    return {"id": oid, "name_zh": name_zh, "name_en": name_en, "smiles": smiles, "formula": formula}


def _case(code, title, subtitle, difficulty, formula, ihd, clues, kps, name_zh, name_en, smiles,
          options, fragments, steps, hints, signals):
    return {
        "code": code,
        "title": title,
        "subtitle": subtitle,
        "difficulty": difficulty,
        "is_diagnostic": False,
        "formula": formula,
        "degree_of_unsaturation": ihd,
        "solvent": "CDCl3",
        "frequency_mhz": 400,
        "known_clues": clues,
        "knowledge_point_codes": kps,
        "target_name_zh": name_zh,
        "target_name_en": name_en,
        "target_smiles": smiles,
        "candidate_options": options,
        "expected_fragments": fragments,
        "step_by_step_solution": steps,
        "hints": hints,
        "spectrum": {
            "ppm_min": 0.0,
            "ppm_max": 10.5,
            "data_source_type": "simulated_pedagogical",
            "data_source_note": _SIM_NOTE.format(name=name_zh),
            "signals": signals,
        },
    }


FOUNDATION_CASES = [
    # ---------------------------------------------------------------- Level 1
    _case(
        "CASE-35", "十二个氢，只有一个峰", "Level 1 · 高度对称烷烃与饱和烷基区",
        1, "C5H12", 0.0,
        [
            "分子式 C5H12，不饱和度 IHD = 0（饱和烷烃，无环无双键）。",
            "全谱只有 1 组单峰，积分对应全部 12 个氢。",
            "提示：三个候选同分异构体中，哪一个能让所有氢都处于完全相同的环境？",
        ],
        ["chemical_shift", "chemical_equivalence"],
        "新戊烷", "Neopentane", "CC(C)(C)C",
        [
            _opt("opt_npentane", "正戊烷", "Pentane", "CCCCC", "C5H12"),
            _opt("opt_isopentane", "异戊烷", "Isopentane", "CCC(C)C", "C5H12"),
            _opt("opt_neopentane", "新戊烷", "Neopentane", "CC(C)(C)C", "C5H12"),
        ],
        ["-C(CH3)3"],
        [
            "IHD = (2×5 + 2 − 12)/2 = 0，为饱和链状烷烃。",
            "全部 12 个氢只给出 1 组信号，说明它们完全化学等价，即 4 个等价甲基连在同一个季碳上。",
            "δ 0.94 ppm 位于饱和烷基区且为单峰（甲基所连的季碳上没有氢），故为新戊烷 C(CH3)4。",
        ],
        {
            "1": "数一数谱图中有几组信号。12 个氢只出现一组峰，对分子的对称性意味着什么？",
            "2": "复习【化学等价性】：只有处于对称等价位置的氢才会重合成同一组信号。0.94 ppm 属于哪一类化学环境？",
            "3": "要让 12 个氢全部等价，它们只能分布在 4 个完全相同的甲基上，而且这 4 个甲基必须连在同一个碳原子上。",
            "4": "完整解析：C5H12 (IHD=0) 仅有 δ 0.94 (12H, s)，四个等价甲基连在同一季碳上，目标分子为新戊烷 (CC(C)(C)C)。",
        },
        [
            _singlet("H-a", 0.94, 12, "aliphatic", "四个等价甲基 C(CH3)4", "-C(CH3)3",
                     "甲基连在不带氢的季碳上，没有邻位氢可偶合，且附近无电负性原子，故在高场 δ 0.94 ppm 出现尖锐单峰。"),
        ],
    ),
    _case(
        "CASE-36", "八个氢，一个峰", "Level 1 · 对称环醚与连氧亚甲基位移",
        1, "C4H8O2", 1.0,
        [
            "分子式 C4H8O2，不饱和度 IHD = 1（一个双键或一个环）。",
            "全谱只有 1 组单峰，积分对应全部 8 个氢。",
            "谱图中没有 2.0–2.5 ppm 的乙酰基信号，也没有 10–12 ppm 的羧基信号。",
        ],
        ["chemical_shift", "chemical_equivalence"],
        "1,4-二氧六环", "1,4-Dioxane", "C1COCCO1",
        [
            _opt("opt_etoac", "乙酸乙酯", "Ethyl acetate", "CCOC(C)=O", "C4H8O2"),
            _opt("opt_butyric", "丁酸", "Butanoic acid", "CCCC(=O)O", "C4H8O2"),
            _opt("opt_13dioxane", "1,3-二氧六环", "1,3-Dioxane", "C1COCOC1", "C4H8O2"),
            _opt("opt_14dioxane", "1,4-二氧六环", "1,4-Dioxane", "C1COCCO1", "C4H8O2"),
        ],
        ["-OCH2CH2O-"],
        [
            "IHD = 1。全谱只有 3.71 ppm 一组信号：没有醛基氢 (9–10 ppm)、羧基氢 (10–12 ppm)，也没有羰基 α-氢 (2.0–2.6 ppm)；而 8 个氢全部等价，任何含 C=O 的 C4H8O2 异构体都做不到这一点，因此不饱和度来自一个环。",
            "8 个氢全部等价，说明 4 个 CH2 处在完全对称的位置。",
            "δ 3.71 ppm 落在连氧 α-位区间，每个 CH2 都直接连在氧上；两个氧位于六元环的对位，构成 1,4-二氧六环。",
        ],
        {
            "1": "IHD = 1 可以是 C=O，也可以是一个环。8 个氢只有一组峰：含羰基的同分异构体能让所有氢都等价吗？",
            "2": "复习【化学位移】：3.3–4.5 ppm 是直接连在氧原子上的 C–H。8 个氢只出现一组峰，说明所有 CH2 都处于相同的环境。",
            "3": "每个 CH2 都必须同时连着一个氧和一个 CH2，环上才不会出现第二种 CH2 环境。请比较两个二氧六环选项，看哪一个满足这一点。",
            "4": "完整解析：C4H8O2 仅有 δ 3.71 (8H, s)，四个等价的 -OCH2- 组成对称六元环，两个氧处于 1,4-位，目标分子为 1,4-二氧六环 (C1COCCO1)。",
        },
        [
            _singlet("H-a", 3.71, 8, "alpha_oxygen", "四个对称等价的环内 -OCH2-", "-OCH2CH2O-",
                     "每个亚甲基都直接连在电负性氧原子上，去屏蔽至 δ 3.71 ppm；分子高度对称，相邻 CH2 等价，不显示裂分。"),
        ],
    ),
    _case(
        "CASE-37", "含氯的九氢单峰", "Level 1 · 叔丁基与卤代烷的位移",
        1, "C4H9Cl", 0.0,
        [
            "分子式 C4H9Cl，不饱和度 IHD = 0。",
            "全谱只有 1 组单峰，积分 9H。",
            "谱图中 3–4.5 ppm 区间没有任何信号。",
        ],
        ["chemical_shift", "chemical_equivalence"],
        "叔丁基氯", "tert-Butyl chloride", "CC(C)(C)Cl",
        [
            _opt("opt_1clbutane", "1-氯丁烷", "1-Chlorobutane", "CCCCCl", "C4H9Cl"),
            _opt("opt_2clbutane", "2-氯丁烷", "2-Chlorobutane", "CCC(C)Cl", "C4H9Cl"),
            _opt("opt_isobutylcl", "1-氯-2-甲基丙烷", "1-Chloro-2-methylpropane", "CC(C)CCl", "C4H9Cl"),
            _opt("opt_tbucl", "叔丁基氯", "tert-Butyl chloride", "CC(C)(C)Cl", "C4H9Cl"),
        ],
        ["-C(CH3)3"],
        [
            "IHD = 0，为饱和一氯代烷。",
            "9 个氢只给出一组单峰，说明三个甲基等价并连在同一个季碳上（叔丁基）。",
            "3–4.5 ppm 没有信号（连氯碳上的 C–H 应在约 3.4–4.1 ppm），说明没有 C–H 直接连在氯所在的碳上；氯只能连在叔丁基的季碳上，故为叔丁基氯。",
        ],
        {
            "1": "如果氯原子所在的碳上还带有氢，这些氢应出现在什么位移区间？谱图里有这类信号吗？",
            "2": "复习【化学等价性】：9 个等价氢最常见于哪一种烷基片段？",
            "3": "三个等价甲基连在同一个碳上，这个碳剩下的一个价键只能连谁？",
            "4": "完整解析：C4H9Cl 仅有 δ 1.61 (9H, s)，为叔丁基；连氯的碳上没有氢，因此 3–4.5 ppm 无信号，目标分子为叔丁基氯 (CC(C)(C)Cl)。",
        },
        [
            _singlet("H-a", 1.61, 9, "aliphatic", "叔丁基 -C(CH3)3（β 位连氯）", "-C(CH3)3",
                     "甲基氢与氯隔着一个季碳（β 位），只受较弱的诱导去屏蔽，出现在 δ 1.61 ppm，比普通烷基甲基略偏低场。"),
        ],
    ),
    _case(
        "CASE-38", "两个氧，一个峰", "Level 1 · 羰基 α-甲基与酯类位移对比",
        1, "C4H6O2", 2.0,
        [
            "分子式 C4H6O2，不饱和度 IHD = 2。",
            "全谱只有 1 组单峰，积分 6H。",
            "谱图中 4.5–7 ppm 没有烯烃氢信号，3.3–4.5 ppm 也没有连氧 C–H 信号。",
        ],
        ["chemical_shift", "chemical_equivalence"],
        "2,3-丁二酮", "2,3-Butanedione (diacetyl)", "CC(=O)C(C)=O",
        [
            _opt("opt_methacrylate", "丙烯酸甲酯", "Methyl acrylate", "C=CC(=O)OC", "C4H6O2"),
            _opt("opt_vinylacetate", "乙酸乙烯酯", "Vinyl acetate", "C=COC(C)=O", "C4H6O2"),
            _opt("opt_gbl", "γ-丁内酯", "γ-Butyrolactone", "O=C1CCCO1", "C4H6O2"),
            _opt("opt_diacetyl", "2,3-丁二酮", "2,3-Butanedione", "CC(=O)C(C)=O", "C4H6O2"),
        ],
        ["CH3-C(=O)-"],
        [
            "IHD = 2，没有烯烃氢，说明两个不饱和度来自两个 C=O（或环 + C=O）。",
            "没有连氧 C–H 信号，排除酯（-OCH3、-OCH2-、乙烯基氧）与内酯。",
            "δ 2.32 ppm (6H, s) 是两个等价的羰基 α-甲基，两个乙酰基直接相连，故为 2,3-丁二酮。",
        ],
        {
            "1": "IHD = 2 可能来自 C=C 或 C=O。谱图中有没有烯烃氢？有没有连氧的 C–H？",
            "2": "复习【化学位移】：2.0–2.6 ppm 的甲基单峰通常连在什么基团上？",
            "3": "6 个氢分成两个等价甲基，各自连在一个羰基上，而分子式中恰好有两个氧。两个 CH3-C(=O)- 还能怎样连接？",
            "4": "完整解析：C4H6O2 仅有 δ 2.32 (6H, s)，两个等价的乙酰基 CH3-C(=O)- 直接相连，目标分子为 2,3-丁二酮 (CC(=O)C(C)=O)。",
        },
        [
            _singlet("H-a", 2.32, 6, "alpha_carbonyl", "两个等价的乙酰基甲基 CH3-C(=O)-", "CH3-C(=O)-",
                     "甲基直接连在羰基碳上，受羰基吸电子与各向异性去屏蔽至 δ 2.32 ppm；两个甲基对称等价且无邻位氢，呈单峰。"),
        ],
    ),
    _case(
        "CASE-39", "两组单峰的芳香烃", "Level 1 · 芳香区与苄位甲基",
        1, "C8H10", 4.0,
        [
            "分子式 C8H10，不饱和度 IHD = 4（一个苯环）。",
            "芳香区只有 1 组 4H 单峰，脂肪区只有 1 组 6H 单峰。",
        ],
        ["chemical_shift", "chemical_equivalence"],
        "对二甲苯", "p-Xylene", "Cc1ccc(C)cc1",
        [
            _opt("opt_ethylbenzene", "乙苯", "Ethylbenzene", "CCc1ccccc1", "C8H10"),
            _opt("opt_oxylene", "邻二甲苯", "o-Xylene", "Cc1ccccc1C", "C8H10"),
            _opt("opt_mxylene", "间二甲苯", "m-Xylene", "Cc1cccc(C)c1", "C8H10"),
            _opt("opt_pxylene", "对二甲苯", "p-Xylene", "Cc1ccc(C)cc1", "C8H10"),
        ],
        ["para-C6H4-", "-CH3"],
        [
            "IHD = 4，对应一个苯环；8 个碳中 6 个在环上，剩下 2 个碳。",
            "脂肪区为 6H 单峰（δ 2.30 ppm，苄位），说明是两个等价的 Ar-CH3，而不是乙基（乙基会给出四重峰 + 三重峰）。",
            "芳香区 4 个氢全部等价（δ 7.05 ppm, 4H, s），只有两个甲基处于对位时才可能，故为对二甲苯。",
        ],
        {
            "1": "脂肪区的 6H 是一个片段还是两个等价片段？如果是乙基，应该看到什么峰形？",
            "2": "复习【化学等价性】：苯环上剩下的 4 个氢只出现一组峰，说明它们处于完全相同的环境。",
            "3": "两个甲基处于邻、间、对位时，环上剩余的 4 个氢各分成几种环境？只有一种排列能让它们全部等价。",
            "4": "完整解析：C8H10 有 δ 7.05 (4H, s) 与 δ 2.30 (6H, s)，两个等价 Ar-CH3 处于对位使 4 个芳氢全部等价，目标分子为对二甲苯 (Cc1ccc(C)cc1)。",
        },
        [
            _singlet("H-a", 7.05, 4, "aromatic", "对位二取代苯环上 4 个等价芳氢", "para-C6H4-",
                     "苯环电流使芳氢位于 δ 7.05 ppm；两个甲基处于对位，4 个芳氢由分子对称性完全等价，因此不显示裂分。"),
            _singlet("H-b", 2.30, 6, "benzylic", "两个等价的苄位甲基 Ar-CH3", "-CH3",
                     "直接连在苯环上的甲基受环电流去屏蔽至 δ 2.30 ppm（苄位）；相邻芳环碳上没有氢，呈单峰。"),
        ],
    ),
    # ---------------------------------------------------------------- Level 2
    _case(
        "CASE-40", "1 : 3 积分比的芳香烃", "Level 2 · 积分换算与高对称芳环",
        2, "C9H12", 4.0,
        [
            "分子式 C9H12，不饱和度 IHD = 4（一个苯环）。",
            "全谱只有 2 组单峰，积分比为 1 : 3。",
        ],
        ["chemical_equivalence", "integration", "chemical_shift"],
        "均三甲苯", "Mesitylene (1,3,5-trimethylbenzene)", "Cc1cc(C)cc(C)c1",
        [
            _opt("opt_propylbenzene", "正丙苯", "Propylbenzene", "CCCc1ccccc1", "C9H12"),
            _opt("opt_cumene", "异丙苯", "Cumene", "CC(C)c1ccccc1", "C9H12"),
            _opt("opt_124tmb", "1,2,4-三甲苯", "1,2,4-Trimethylbenzene", "Cc1ccc(C)c(C)c1", "C9H12"),
            _opt("opt_mesitylene", "均三甲苯", "Mesitylene", "Cc1cc(C)cc(C)c1", "C9H12"),
        ],
        ["-CH3"],
        [
            "总氢 12，积分比 1 : 3 → 3H 与 9H。",
            "δ 6.78 ppm (3H, s) 为 3 个等价芳氢；δ 2.28 ppm (9H, s) 为 3 个等价的苄位 Ar-CH3。",
            "苯环上 3 个甲基与 3 个氢全部各自等价，只能是 1,3,5-交替排列，故为均三甲苯。",
        ],
        {
            "1": "把 1 : 3 的积分比换算成实际氢数（总氢 12）。每组各有几个氢？",
            "2": "复习【积分】与【化学等价性】：9 个等价的苄位氢说明有几个相同的 Ar-CH3？3 个等价芳氢又说明什么？",
            "3": "苯环上有 3 个甲基和 3 个氢，而且两类各自全部等价，它们在环上必须怎样排列？",
            "4": "完整解析：C9H12 有 δ 6.78 (3H, s) 与 δ 2.28 (9H, s)，三个等价甲基与三个等价芳氢在苯环上交替排列，目标分子为均三甲苯 (Cc1cc(C)cc(C)c1)。",
        },
        [
            _singlet("H-a", 6.78, 3, "aromatic", "3 个等价芳氢（两侧均为甲基）", "Ar-H",
                     "每个芳氢两侧都是给电子甲基，屏蔽略增，位于 δ 6.78 ppm；三个芳氢互为间位且由对称性等价，呈单峰。"),
            _singlet("H-b", 2.28, 9, "benzylic", "3 个等价的苄位甲基 Ar-CH3", "-CH3",
                     "直接连在苯环上的甲基位于 δ 2.28 ppm；三个甲基等价且无邻位氢，呈单峰。"),
        ],
    ),
    _case(
        "CASE-41", "1 : 3 积分比的酯", "Level 2 · 积分换算与 β-氧烷基位移",
        2, "C6H12O2", 1.0,
        [
            "分子式 C6H12O2，不饱和度 IHD = 1。",
            "全谱只有 2 组单峰，积分比为 1 : 3。",
            "谱图中 3.3–4.5 ppm 区间没有信号。",
        ],
        ["chemical_equivalence", "integration", "chemical_shift"],
        "乙酸叔丁酯", "tert-Butyl acetate", "CC(=O)OC(C)(C)C",
        [
            _opt("opt_mepiv", "新戊酸甲酯", "Methyl pivalate", "COC(=O)C(C)(C)C", "C6H12O2"),
            _opt("opt_etbutyrate", "丁酸乙酯", "Ethyl butanoate", "CCCC(=O)OCC", "C6H12O2"),
            _opt("opt_hexanoic", "己酸", "Hexanoic acid", "CCCCCC(=O)O", "C6H12O2"),
            _opt("opt_tbuoac", "乙酸叔丁酯", "tert-Butyl acetate", "CC(=O)OC(C)(C)C", "C6H12O2"),
        ],
        ["CH3-C(=O)-", "-C(CH3)3"],
        [
            "总氢 12，积分比 1 : 3 → 3H 与 9H；两组都是单峰。",
            "δ 1.97 ppm (3H, s) 为乙酰基 CH3-C(=O)-；δ 1.45 ppm (9H, s) 为叔丁基。",
            "3.3–4.5 ppm 无信号，说明没有 C–H 直接连在酯氧上；叔丁基只能通过其季碳连在酯氧上，故为乙酸叔丁酯。",
        ],
        {
            "1": "把 1 : 3 的积分比换算成实际氢数（总氢 12）。两组分别对应什么常见片段？",
            "2": "复习【化学位移】：-OCH3 应在 3.6 ppm 左右，CH3-C(=O)- 在 2.0–2.2 ppm 左右。谱图中两组峰各落在哪个区间？",
            "3": "两个候选酯都含 3H 单峰 + 9H 单峰。关键在于 3H 甲基连在羰基上还是氧上；3.3–4.5 ppm 没有信号说明了什么？",
            "4": "完整解析：C6H12O2 有 δ 1.97 (3H, s) 乙酰基与 δ 1.45 (9H, s) 叔丁基，酯氧连在叔丁基季碳上（故无 3.3–4.5 ppm 信号），目标分子为乙酸叔丁酯 (CC(=O)OC(C)(C)C)。",
        },
        [
            _singlet("H-a", 1.97, 3, "alpha_carbonyl", "乙酰基甲基 CH3-C(=O)O-", "CH3-C(=O)-",
                     "甲基连在酯羰基碳上，位于 δ 1.97 ppm；无邻位氢，呈单峰。"),
            _singlet("H-b", 1.45, 9, "aliphatic", "叔丁氧基中的 3 个等价甲基 -OC(CH3)3", "-C(CH3)3",
                     "甲基与氧隔着季碳（β 位），只轻微去屏蔽至 δ 1.45 ppm，仍在饱和烷基区；与新戊酸甲酯的 -OCH3 (约 3.66 ppm) 形成鲜明对比。"),
        ],
    ),
    _case(
        "CASE-42", "两组 6H 单峰", "Level 2 · 等价基团计数与缩酮位移",
        2, "C5H12O2", 0.0,
        [
            "分子式 C5H12O2，不饱和度 IHD = 0（饱和醚 / 醇）。",
            "全谱只有 2 组单峰，积分比为 1 : 1。",
            "无 D2O 可交换的活泼氢信号。",
        ],
        ["chemical_equivalence", "integration", "chemical_shift"],
        "2,2-二甲氧基丙烷", "2,2-Dimethoxypropane", "COC(C)(C)OC",
        [
            _opt("opt_11dmp", "1,1-二甲氧基丙烷", "1,1-Dimethoxypropane", "CCC(OC)OC", "C5H12O2"),
            _opt("opt_dem", "二乙氧基甲烷", "Diethoxymethane", "CCOCOCC", "C5H12O2"),
            _opt("opt_12dmp", "1,2-二甲氧基丙烷", "1,2-Dimethoxypropane", "COCC(C)OC", "C5H12O2"),
            _opt("opt_22dmp", "2,2-二甲氧基丙烷", "2,2-Dimethoxypropane", "COC(C)(C)OC", "C5H12O2"),
        ],
        ["-OCH3", "-CH3"],
        [
            "总氢 12，积分比 1 : 1 → 两组各 6H。",
            "δ 3.20 ppm (6H, s) 为两个等价 -OCH3；δ 1.34 ppm (6H, s) 为两个等价的饱和甲基。",
            "两个 -OCH3 与两个 -CH3 都连在同一个不带氢的中心碳上（所以全为单峰），故为 2,2-二甲氧基丙烷。",
        ],
        {
            "1": "积分比 1 : 1、总氢 12，每组各几个氢？分别是一个片段还是两个等价片段？",
            "2": "复习【化学位移】：3.2 ppm 的单峰属于哪类连氧基团？1.3 ppm 的单峰又属于哪类？",
            "3": "所有信号都是单峰，说明各甲基所连的碳上没有氢。四个甲基（两个连氧、两个连碳）怎样连在同一个中心碳上？",
            "4": "完整解析：C5H12O2 有 δ 3.20 (6H, s) 两个 -OCH3 与 δ 1.34 (6H, s) 两个 C-CH3，四者共连一个季碳，目标分子为 2,2-二甲氧基丙烷 (COC(C)(C)OC)。",
        },
        [
            _singlet("H-a", 3.20, 6, "alpha_oxygen", "两个等价的甲氧基 -OCH3", "-OCH3",
                     "甲基直接连在氧上，去屏蔽至 δ 3.20 ppm；两个甲氧基由对称性等价，无邻位氢，呈单峰。"),
            _singlet("H-b", 1.34, 6, "aliphatic", "两个等价的 C-CH3（连在缩酮碳上）", "-CH3",
                     "甲基连在带两个氧的季碳上（β 位），位于 δ 1.34 ppm；无邻位氢，呈单峰。"),
        ],
    ),
    _case(
        "CASE-43", "3H 与 9H 的酮", "Level 2 · 积分换算与羰基 α-位",
        2, "C6H12O", 1.0,
        [
            "分子式 C6H12O，不饱和度 IHD = 1。",
            "全谱只有 2 组单峰，积分比为 1 : 3。",
            "9.5–10 ppm 没有醛基氢信号。",
        ],
        ["chemical_equivalence", "integration", "chemical_shift"],
        "频哪酮 (3,3-二甲基-2-丁酮)", "Pinacolone (3,3-dimethyl-2-butanone)", "CC(=O)C(C)(C)C",
        [
            _opt("opt_33dmbutanal", "3,3-二甲基丁醛", "3,3-Dimethylbutanal", "CC(C)(C)CC=O", "C6H12O"),
            _opt("opt_2hexanone", "2-己酮", "2-Hexanone", "CCCCC(C)=O", "C6H12O"),
            _opt("opt_cyclohexanol", "环己醇", "Cyclohexanol", "OC1CCCCC1", "C6H12O"),
            _opt("opt_pinacolone", "3,3-二甲基-2-丁酮", "3,3-Dimethyl-2-butanone", "CC(=O)C(C)(C)C", "C6H12O"),
        ],
        ["CH3-C(=O)-", "-C(CH3)3"],
        [
            "总氢 12，积分比 1 : 3 → 3H 与 9H；无醛基氢，IHD = 1 来自酮羰基。",
            "δ 2.14 ppm (3H, s) 为乙酰基甲基 CH3-C(=O)-；δ 1.14 ppm (9H, s) 为叔丁基。",
            "乙酰基与叔丁基共用一个羰基：CH3-C(=O)-C(CH3)3，即 3,3-二甲基-2-丁酮（频哪酮）。",
        ],
        {
            "1": "把 1 : 3 的积分比换算成实际氢数。9H 单峰最常见于哪种片段？",
            "2": "复习【化学位移】：2.1 ppm 的 3H 单峰提示什么基团？没有 9.5–10 ppm 信号又排除了什么？",
            "3": "两组信号都是单峰，说明两个片段之间没有 CH 或 CH2。两个片段可以通过什么原子直接相连？",
            "4": "完整解析：C6H12O 有 δ 2.14 (3H, s) 乙酰基与 δ 1.14 (9H, s) 叔丁基，二者连在同一羰基两侧，目标分子为 3,3-二甲基-2-丁酮 (CC(=O)C(C)(C)C)。",
        },
        [
            _singlet("H-a", 2.14, 3, "alpha_carbonyl", "乙酰基甲基 CH3-C(=O)-", "CH3-C(=O)-",
                     "甲基直接连在酮羰基上，去屏蔽至 δ 2.14 ppm；羰基另一侧为季碳，无邻位氢，呈单峰。"),
            _singlet("H-b", 1.14, 9, "aliphatic", "羰基 β 位的叔丁基 -C(CH3)3", "-C(CH3)3",
                     "叔丁基甲基与羰基隔着季碳（β 位），仅轻微去屏蔽至 δ 1.14 ppm，呈 9H 单峰。"),
        ],
    ),
    _case(
        "CASE-44", "4H 与 6H 都在连氧区", "Level 2 · 积分换算与对称二醚",
        2, "C4H10O2", 0.0,
        [
            "分子式 C4H10O2，不饱和度 IHD = 0。",
            "全谱只有 2 组单峰，积分比为 2 : 3，两组都在 3.3–3.6 ppm。",
            "无 D2O 可交换的活泼氢信号。",
        ],
        ["chemical_equivalence", "integration", "chemical_shift"],
        "1,2-二甲氧基乙烷", "1,2-Dimethoxyethane (DME)", "COCCOC",
        [
            _opt("opt_11dme", "1,1-二甲氧基乙烷", "1,1-Dimethoxyethane", "CC(OC)OC", "C4H10O2"),
            _opt("opt_ethoxyethanol", "2-乙氧基乙醇", "2-Ethoxyethanol", "CCOCCO", "C4H10O2"),
            _opt("opt_14butanediol", "1,4-丁二醇", "1,4-Butanediol", "OCCCCO", "C4H10O2"),
            _opt("opt_12dme", "1,2-二甲氧基乙烷", "1,2-Dimethoxyethane", "COCCOC", "C4H10O2"),
        ],
        ["-OCH3"],
        [
            "总氢 10，积分比 2 : 3 → 4H 与 6H；没有活泼氢，排除醇。",
            "δ 3.39 ppm (6H, s) 为两个等价 -OCH3；δ 3.55 ppm (4H, s) 为两个等价的 -OCH2-。",
            "两个 CH2 彼此等价，因此即使相邻也不显示裂分；结构为对称的 CH3O-CH2CH2-OCH3。",
        ],
        {
            "1": "积分比 2 : 3、总氢 10，换算后每组各几个氢？两组都在连氧区说明了什么？",
            "2": "复习【化学等价性】：两个相邻的 CH2 如果彼此完全等价，会互相裂分吗？",
            "3": "4H 与 6H 都直接连在氧上：两个 -OCH3 与两个 -OCH2- 怎样排列才能保持完全对称？",
            "4": "完整解析：C4H10O2 有 δ 3.55 (4H, s) 与 δ 3.39 (6H, s)，对称的 CH3O-CH2CH2-OCH3 中两个 CH2 等价故不裂分，目标分子为 1,2-二甲氧基乙烷 (COCCOC)。",
        },
        [
            _singlet("H-a", 3.55, 4, "alpha_oxygen", "两个等价的 -OCH2-（相邻且等价）", "-OCH2CH2O-",
                     "亚甲基直接连在氧上，位于 δ 3.55 ppm；两个 CH2 由对称性完全等价，等价氢之间的偶合不显示裂分，故为单峰。"),
            _singlet("H-b", 3.39, 6, "alpha_oxygen", "两个等价的甲氧基 -OCH3", "-OCH3",
                     "甲氧基直接连在氧上，位于 δ 3.39 ppm；无邻位氢，呈单峰。"),
        ],
    ),
]
