"""Curation batch 1 (2026-12-15): first 35 uncurated experimental cases.

Run `python scripts/curation/merge.py` to merge every batch into
app/data/nmrexp_curation_2026-12-14.json, then `python scripts/refine_nmrexp_snapshot.py`.
Assignments are structure-based (AI chemistry review); measured values are never changed.
"""
from _cats import AL, AC, BZ, AX, AO, AN, AS, EA, ED, ALK, AR, FA, YN

BATCH = "2026-12-15 第 1 批"
C = {}
C["EXP-02"] = {
    "H-a": (AO, "呋喃酮环内 O-CH2（与 3-位甲基有 1.4 Hz 的 5 键远程偶合，呈 q）", "-O-CH2-C="),
    "H-b": (AO, "烯醇醚甲氧基 =C-OCH3", "-OCH3"),
    "H-c": (AL, "烯基甲基 CH3-C=（与环 CH2 远程偶合呈 t, J = 1.4 Hz）", "CH3-C="),
}
C["EXP-03"] = {
    "H-a": (AR, "吡啶 N 邻位 H-2/H-6", "Py-H"),
    "H-b": (AR, "吡啶 H-3/H-5", "Py-H"),
    "H-c": (ED, "脒基 -C(=NH)NH2 的 3 个 N-H（快速交换合并为一个宽单峰），遇 D₂O 消失", "-C(=NH)NH2"),
}
C["EXP-05"] = {
    "H-a": (AN, "N-CH2（N-亚硝基的 N–N=O 键旋转受阻，两条 CH2CH2OH 链不等价；此为其中一条，未指认与 O 同侧还是异侧）", "N-CH2-"),
    "H-b": (AN, "另一条链的 N-CH2", "N-CH2-"),
    "H-c": (EA, "一个醇羟基 -OH（两条链不等价，故两个 OH 分别出峰），遇 D₂O 消失", "-OH"),
    "H-d": (AO, "两条链的 CH2-OH（4H 重叠）", "-CH2OH"),
    "H-e": (EA, "另一个醇羟基 -OH，遇 D₂O 消失", "-OH"),
}
C["EXP-07"] = {
    "H-a": (AR, "S-苯基 5H", "C6H5-S-"),
    "H-b": (AX, "碘代乙酰基 I-CH2-C(=O)S-（同时受碘与硫酯羰基去屏蔽）", "ICH2-C(=O)-"),
}
C["EXP-09"] = {
    "H-a": (AR, "苯环邻位 2H（与 C=N 共轭而去屏蔽；文献值约 7.9 ppm，本数据偏高场，待查）", "Ar-H"),
    "H-b": (AR, "苯环对位 1H", "Ar-H"),
    "H-c": (AR, "苯环间位 2H", "Ar-H"),
    "H-d": (AO, "噁唑啉环 O-CH2", "-O-CH2-"),
    "H-e": (AN, "噁唑啉环 N-CH2（与 O-CH2 互相偶合，J = 9.5 Hz）", "=N-CH2-"),
}
C["EXP-11"] = {
    "H-a": (AR, "吡啶 N-氧化物 H-2/H-6（N-O 邻位）", "Py-H"),
    "H-b": (AR, "呋喃 H-5（O 邻位）", "呋喃 C-H"),
    "H-c": (AR, "吡啶 N-氧化物 H-3/H-5", "Py-H"),
    "H-d": (AR, "呋喃 H-3", "呋喃 C-H"),
    "H-e": (AR, "呋喃 H-4（与 H-3、H-5 都偶合）", "呋喃 C-H"),
}
C["EXP-13"] = {
    "H-a": (AR, "S-苯基 5H", "C6H5-S-"),
    "H-b": (AS, "PhS-CH2-C(=O)-：同时连硫和羰基，去屏蔽至 3.78 ppm", "-S-CH2-C(=O)-"),
    "H-c": (AC, "异丙基次甲基 -C(=O)-CH(CH3)2（与 6 个甲基氢偶合呈七重峰，数据记为 p）", "-C(=O)CH(CH3)2"),
    "H-d": (AL, "异丙基两个等价甲基", "-CH(CH3)2"),
}
C["EXP-14"] = {
    "H-a": (AR, "苯亚磺酰基邻位 2H", "Ar-H"),
    "H-b": (AR, "苯亚磺酰基间位 + 对位 3H", "Ar-H"),
    "H-c": (AN, "N3-CH2 中的一个氢：亚砜硫是手性中心，使同一 CH2 的两个氢成为非对映异位氢、分别出峰", "-CH2-N3"),
    "H-d": (AN, "N3-CH2 中的另一个氢（非对映异位）", "-CH2-N3"),
    "H-e": (AS, "亚磺酰基 α-位 S(O)-CH2", "-S(O)-CH2-"),
}
C["EXP-16"] = {
    "H-a": (AR, "4-氟吡唑 H-3/H-5 之一（与 F 的 ³J_HF 偶合呈 d）", "吡唑 C-H"),
    "H-b": (AR, "4-氟吡唑 H-3/H-5 之另一", "吡唑 C-H"),
    "H-c": (ALK, "N-CH= 烯氢（顺式 ³J = 9.4 Hz，烯胺型，被吡唑氮去屏蔽）", "N-CH="),
    "H-d": (ALK, "=CH-CH2 烯氢（顺式 9.4 Hz + 与 CH2 的 7.2 Hz）", "=CH-CH2-"),
    "H-e": (AO, "硫羰酯甲氧基 -C(=S)OCH3", "-OCH3"),
    "H-f": (AC, "硫羰基 α-位且为烯丙位的 CH2：-C(=S)-CH2-CH=（两种去屏蔽叠加）", "-C(=S)CH2-"),
}
C["EXP-17"] = {
    "H-a": (AR, "苄基苯环 5H", "C6H5-"),
    "H-b": (AO, "苄氧基 PhCH2-O-", "PhCH2O-"),
    "H-c": (AO, "醚氧亚甲基 -O-CH2-CH2-", "-OCH2-"),
    "H-d": (AL, "炔丙位亚甲基 -CH2-C≡CH（td：与 CH2 的 7.1 Hz + 与炔氢的 ⁴J = 2.7 Hz）", "-CH2-C≡"),
    "H-e": (YN, "末端炔氢 -C≡C-H（与炔丙位 CH2 的 ⁴J = 2.6 Hz 呈 t）", "-C≡C-H"),
    "H-f": (AL, "中间亚甲基 -CH2-CH2-CH2-", "-CH2-"),
}
C["EXP-18"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"),
    "H-b": (ALK, "溴代烯氢 =CH-Br（与烯丙位 CH2 有 ⁴J = 1.2 Hz）", "=CHBr"),
    "H-c": (AL, "烯丙位亚甲基 =C-CH2-CH（dd：与 CH 的 7.2 Hz + 与烯氢的 1.2 Hz）", "=C-CH2-"),
    "H-d": (AL, "异丁基次甲基 -CH(CH3)2", "-CH(CH3)2"),
    "H-e": (AL, "异丁基甲基：两个甲基化学等价，应为一组 6H 二重峰；数据中 0.86/0.85 两个“单峰”很可能是这组二重峰的两条线", "-CH(CH3)2"),
    "H-f": (AL, "同上（与 H-e 为同一组二重峰的另一条线）", "-CH(CH3)2"),
}
C["EXP-19"] = {
    "H-a": (AR, "磺酰基邻位 2H（强吸电子 -SO2N3 去屏蔽）", "Ar-H"),
    "H-b": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-c": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
}
C["EXP-20"] = {
    "H-a": (AR, "氰基邻位 2H", "Ar-H"),
    "H-b": (AR, "CHF 取代基邻位 2H", "Ar-H"),
    "H-c": (AX, "Ar-CHF-CF3：同碳 F（²J_HF ≈ 45 Hz）、邻位 CF3 和芳环共同去屏蔽至 5.67 ppm", "-CHF-CF3"),
}
C["EXP-22"] = {
    "H-a": (AR, "对位二取代苯环 4H（两组二重峰位移相近而重叠）", "Ar-H"),
    "H-b": (BZ, "苄位 Ar-CH2 与 -CH2-CCl3 两组亚甲基重叠 (4H)：后者受 CCl3 三个氯（β 位）去屏蔽至 ~2.7 ppm", "Ar-CH2- / -CH2CCl3"),
    "H-c": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3"),
    "H-d": (AL, "中间亚甲基 Ar-CH2-CH2-CH2CCl3", "-CH2-"),
}
C["EXP-23"] = {
    "H-a": (AR, "C(F) 取代基邻位 2H", "Ar-H"),
    "H-b": (AR, "甲氧基邻位 2H（数据中 J = 5.7 Hz 与对位二取代苯约 8.8 Hz 的邻位偶合不符，可能为原始记录误差）", "Ar-H"),
    "H-c": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-d": (AC, "乙酰基甲基 CH3-C(=O)-（与相隔 4 键的 F 偶合，⁴J_HF = 5.1 Hz 呈 d）", "CH3-C(=O)-"),
    "H-e": (AL, "连氟季碳上的甲基 CH3-C(F)（³J_HF = 22.8 Hz 呈 d，这是 H–F 偶合而非 H–H 偶合）", "CH3-CF<"),
}
C["EXP-24"] = {
    "H-a": (FA, "5-OH：与 4-位羰基形成六元环分子内氢键（螯合酚羟基），极低场，遇 D₂O 消失", "Ar-OH···O=C"),
    "H-b": (ED, "7-OH：普通酚羟基（丙酮-d6 中出峰较低场），遇 D₂O 消失", "Ar-OH"),
    "H-c": (AR, "色原酮 H-2（O-CH=，受共轭羰基与 3-碘去屏蔽）", "O-CH="),
    "H-d": (AR, "H-8（与 H-6 间位偶合 J = 2.3 Hz；按 5,7-二羟基色原酮的常见顺序推定）", "Ar-H"),
    "H-e": (AR, "H-6（与 H-8 间位偶合 J = 2.3 Hz）", "Ar-H"),
}
C["EXP-25"] = {
    "H-a": (AS, "S-CH：同时连硫、炔基和环己基，dd 分别来自与环己基 CH 及炔氢 (⁴J = 2.6 Hz) 的偶合", "-S-CH(C≡CH)-"),
    "H-b": (AS, "S-甲基 -S-CH3（二硫代碳酸酯）", "-SCH3"),
    "H-c": (YN, "末端炔氢 -C≡C-H（与 S-CH 的 ⁴J = 2.5 Hz 呈 d）", "-C≡C-H"),
    "H-d": (AL, "环己基氢（6H）", "c-C6H11"),
    "H-e": (AL, "环己基氢（5H，含次甲基）", "c-C6H11"),
}
C["EXP-26"] = {
    "H-a": (AR, "苯环间位 2H", "Ar-H"),
    "H-b": (AR, "苯环邻位 + 对位 3H", "Ar-H"),
    "H-c": (AC, "两组 CH2 之一（-C(=O)-CH2- 或 Ph-CH2-，位移相近，仅凭本数据无法区分）", "-CH2CH2-"),
    "H-d": (BZ, "两组 CH2 之另一（与 H-c 可互换）", "-CH2CH2-"),
    "H-e": (AL, "三甲基硅基 -Si(CH3)3（Si 电负性低于 C，屏蔽至 0.18 ppm）", "-Si(CH3)3"),
}
C["EXP-27"] = {
    "H-a": (FA, "醛基氢 -CHO", "-CHO"),
    "H-b": (AR, "醛基邻位的 H-2 与 H-6（重叠）", "Ar-H"),
    "H-c": (AR, "氟邻位 H-5（与 F 的 ³J_HF ≈ 10 Hz）", "Ar-H"),
    "H-d": (ALK, "=CH2 两个氢：数据记为 d (J = 31.4 Hz)，但 31 Hz 对偕偶合太大，实为两个不等价烯氢各自的单峰（约 5.13 与 5.03 ppm）", "=CH2"),
    "H-e": (AO, "芳氧基亚甲基 Ar-O-CH2-C=", "-OCH2-"),
    "H-f": (AL, "烯基甲基 CH3-C=", "CH3-C="),
}
C["EXP-28"] = {
    "H-a": (AR, "氯邻位 2H", "Ar-H"),
    "H-b": (AR, "CH2 取代基邻位 2H", "Ar-H"),
    "H-c": (AO, "CH(OH)-CF3 次甲基（与 CH2、OH、CF3 都偶合，呈多重峰）", "-CH(OH)CF3"),
    "H-d": (BZ, "苄位 CH2 中的一个氢（相邻碳是手性中心，两个氢非对映异位：偕偶 14.4 Hz）", "Ar-CH2-"),
    "H-e": (BZ, "苄位 CH2 中的另一个氢（偕偶 14.3 Hz + 与 CH 的 10.0 Hz）", "Ar-CH2-"),
    "H-f": (EA, "醇羟基 -OH（与 CH 偶合呈 d, J = 5.4 Hz），遇 D₂O 消失", "-OH"),
}
C["EXP-29"] = {
    "H-a": (AR, "苄基苯环 5H", "C6H5-"),
    "H-b": (AO, "苄氧基 PhCH2-O-", "PhCH2O-"),
    "H-c": (AO, "氧杂环丁烷环 O-CH2：每个 CH2 的两个氢分别朝向甲基和 CH2OBn 一侧而不等价，偕偶 5.8 Hz；两个 CH2 由对称面等价", "环 -OCH2-"),
    "H-d": (AO, "氧杂环丁烷环 O-CH2 的另一组氢", "环 -OCH2-"),
    "H-e": (AO, "季碳上的 -CH2-OBn", "-CH2O-"),
    "H-f": (AL, "季碳甲基", "-CH3"),
}
C["NMR-002"] = {
    "H-a": (AO, "炔酸甲酯 -COOCH3", "-OCH3"),
    "H-b": (AL, "炔丙位亚甲基 -CH2-C≡C-（与 CH3 偶合呈 q；它与羰基隔着三键，不是羰基 α-位）", "-CH2-C≡"),
    "H-c": (AL, "乙基甲基", "-CH3"),
}
C["NMR-003"] = {
    "H-a": (ALK, "=CH2 中的一个氢（与 F 偶合）", "=CH2"),
    "H-b": (ALK, "=CH2 中的另一个氢", "=CH2"),
    "H-c": (AO, "Weinreb 酰胺 N-OCH3（结构上无近邻氢可偶合；数据中的 d, J ≈ 13 Hz 原因不明，可能来自酰胺旋转异构或原始记录误差）", "N-OCH3"),
    "H-d": (AN, "Weinreb 酰胺 N-CH3（同上，数据记为 d）", "N-CH3"),
}
C["NMR-005"] = {
    "H-a": (ALK, "=CH2 中与 F 处于反式的氢（³J_HF,trans = 46.7 Hz）", "=CH2"),
    "H-b": (ALK, "=CH2 中与 F 处于顺式的氢（³J_HF,cis = 15.8 Hz）", "=CH2"),
    "H-c": (AN, "氮杂环丁烷 N-CH2（酰胺 C-N 旋转受阻，两个 N-CH2 不等价）", "N-CH2-"),
    "H-d": (AN, "另一个氮杂环丁烷 N-CH2", "N-CH2-"),
    "H-e": (AL, "氮杂环丁烷 3-位 CH2（与两侧 N-CH2 偶合，呈五重峰状多重峰）", "-CH2-"),
}
C["NMR-007"] = {
    "H-a": (AR, "呋喃 H-5（O 邻位）", "呋喃 C-H"),
    "H-b": (AR, "呋喃 H-3（羰基邻位）", "呋喃 C-H"),
    "H-c": (AR, "呋喃 H-4", "呋喃 C-H"),
    "H-d": (AN, "N-CH3 之一（酰胺 C-N 旋转受阻，两个 N-CH3 不等价）", "N-CH3"),
    "H-e": (AN, "N-CH3 之另一", "N-CH3"),
}
C["NMR-008"] = {
    "H-a": (AO, "炔酸甲酯 -COOCH3", "-OCH3"),
    "H-b": (AL, "炔丙位亚甲基 -CH2-C≡C-（不是羰基 α-位）", "-CH2-C≡"),
    "H-c": (AL, "丁基链亚甲基", "-CH2-"),
    "H-d": (AL, "丁基链亚甲基", "-CH2-"),
    "H-e": (AL, "末端甲基", "-CH3"),
}
C["NMR-009"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"),
    "H-b": (AR, "对位 1H", "Ar-H"),
    "H-c": (AR, "间位 2H", "Ar-H"),
    "H-d": (ED, "仲酰胺 N-H（宽峰），遇 D₂O 消失", "-C(=O)NH-"),
    "H-e": (AN, "N-CH3（与 N-H 偶合呈 d, J = 4.4 Hz；D₂O 交换后变为单峰）", "N-CH3"),
}
C["NMR-010"] = {
    "H-a": (AX, "CH2F 中的一个氢（²J_HF ≈ 47 Hz；相邻碳是手性中心，两个氢非对映异位）", "-CH2F"),
    "H-b": (AX, "CH2F 中的另一个氢（²J_HF ≈ 48 Hz）", "-CH2F"),
    "H-c": (AO, "CH(OH) 次甲基（含 ³J_HF ≈ 20 Hz）", "-CH(OH)-"),
    "H-d": (AL, "环己基氢 (6H)；羟基 OH 很可能也并入 1.5–1.7 ppm 一带的多重峰（全谱没有单独的 OH 信号）", "c-C6H11"),
    "H-e": (AL, "环己基次甲基", "c-C6H11"),
    "H-f": (AL, "环己基氢 (5H)", "c-C6H11"),
}
C["NMR-011"] = {
    "H-a": (AR, "H-3 与 H-5（甲氧基间位的两个芳氢，重叠）", "Ar-H"),
    "H-b": (AR, "H-4（甲氧基对位）", "Ar-H"),
    "H-c": (AR, "H-6（甲氧基邻位）", "Ar-H"),
    "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-e": (BZ, "苄位亚甲基 Ar-CH2CH3", "Ar-CH2-"),
    "H-f": (AL, "乙基甲基", "-CH3"),
}
C["NMR-012"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"),
    "H-b": (AN, "N-CH3 之一（酰胺 C-N 旋转受阻，两个 N-CH3 不等价）", "N-CH3"),
    "H-c": (AN, "N-CH3 之另一", "N-CH3"),
}
C["NMR-013"] = {
    "H-a": (AR, "吡啶 N 邻位 H-2/H-6", "Py-H"),
    "H-b": (AR, "吡啶 H-3/H-5", "Py-H"),
    "H-c": (AN, "N-CH3 之一（酰胺 C-N 旋转受阻）", "N-CH3"),
    "H-d": (AN, "N-CH3 之另一", "N-CH3"),
}
C["NMR-015"] = {
    "H-a": (AR, "噻吩 H-3（羰基邻位；按 2-酰基噻吩的典型顺序推定）", "噻吩 C-H"),
    "H-b": (AR, "噻吩 H-5（S 邻位）", "噻吩 C-H"),
    "H-c": (AR, "噻吩 H-4（与 H-3、H-5 都偶合，dd）", "噻吩 C-H"),
    "H-d": (AO, "Weinreb 酰胺 N-OCH3", "N-OCH3"),
    "H-e": (AN, "Weinreb 酰胺 N-CH3", "N-CH3"),
}
C["NMR-018"] = {
    "H-a": (ED, "仲酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"),
    "H-b": (AR, "噻吩 H-2（与 H-5 的 3.1 Hz 偶合）", "噻吩 C-H"),
    "H-c": (AR, "噻吩 H-5（dd：与 H-4 5.1 Hz、与 H-2 3.1 Hz）", "噻吩 C-H"),
    "H-d": (AR, "噻吩 H-4（dd：与 H-5 5.2 Hz、与 H-2 1.4 Hz）", "噻吩 C-H"),
    "H-e": (ALK, "=CH2 中与 F 反式的氢（³J_HF = 47.9 Hz）", "=CH2"),
    "H-f": (ALK, "=CH2 中与 F 顺式的氢（³J_HF = 15.4 Hz）", "=CH2"),
}
C["NMR-019"] = {
    "H-a": (AO, "乙酯 -OCH2CH3", "-OCH2-"),
    "H-b": (AL, "炔丙位亚甲基 -CH2-C≡C-（不是羰基 α-位）", "-CH2-C≡"),
    "H-c": (AL, "丁基链亚甲基", "-CH2-"),
    "H-d": (AL, "丁基链亚甲基", "-CH2-"),
    "H-e": (AL, "乙酯甲基", "-CH3"),
    "H-f": (AL, "丁基末端甲基", "-CH3"),
}
C["NMR-020"] = {
    "H-a": (ED, "内酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"),
    "H-b": (AR, "H-7（羰基邻位，去屏蔽）", "Ar-H"),
    "H-c": (AR, "苯环芳氢", "Ar-H"),
    "H-d": (AR, "苯环芳氢 (2H)", "Ar-H"),
    "H-e": (AN, "C-3 次甲基 N-CH(CH3)-Ar：同时连氮并处于苄位（与 CH3 偶合呈 q）", "N-CH(CH3)-"),
    "H-f": (AL, "C-3 甲基", "-CH3"),
}
