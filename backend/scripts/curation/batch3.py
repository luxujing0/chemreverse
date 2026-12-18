"""Curation batch 3 (2026-12-15): NMR-066 .. NMR-104."""
from _cats import AL, AC, BZ, AX, AO, AN, AS, EA, ED, ALK, AR, FA, YN

BATCH = "2026-12-15 第 3 批"
NH = (ED, "仲酰胺 N-H（宽峰），遇 D₂O 消失", "-C(=O)NH-")
NME_A = (AN, "N-CH3 之一：酰胺 C-N 旋转受阻，两个 N-CH3 不等价", "N-CH3")
NME_B = (AN, "N-CH3 之另一", "N-CH3")
FA_T = (ALK, "=CH2 中与 F 反式的氢（³J_HF,trans ≈ 48 Hz）", "=CH2")
FA_C = (ALK, "=CH2 中与 F 顺式的氢（³J_HF,cis ≈ 15 Hz）", "=CH2")
CHF = (AX, "CHF 次甲基（²J_HF ≈ 49 Hz + 与 CH3 偶合）", "-CHF-")
CHF_ME = (AL, "CHF 上的甲基（dd：³J_HF ≈ 25 Hz，³J_HH = 6.8 Hz）", "CH3-CHF-")


def butyl_ester(o, b, g, m):
    return {o: (AO, "酯氧亚甲基 -C(=O)O-CH2-", "-OCH2-"), b: (AL, "丁基 β-CH2", "-CH2-"),
            g: (AL, "丁基 γ-CH2", "-CH2-"), m: (AL, "丁基末端甲基", "-CH3")}


C = {}
C["NMR-066"] = {
    "H-a": (AR, "甲基邻位 2H", "Ar-H"), "H-b": (AR, "芳氧基邻位 2H", "Ar-H"),
    "H-c": (AO, "芳氧基亚甲基 Ar-O-CH2-", "-OCH2-"),
    "H-d": (BZ, "芳环甲基 Ar-CH3 (3H) 与 -CH2-CBr (2H) 重叠", "Ar-CH3 / -CH2-"),
    "H-e": (AL, "C(CH3)2Br 两个等价甲基（溴在相邻碳上，β 位去屏蔽）", "-C(CH3)2Br"),
}
C["NMR-067"] = {"H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "甲氧基邻位 2H", "Ar-H"),
                "H-d": FA_T, "H-e": FA_C, "H-f": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3")}
C["NMR-068"] = {"H-a": NH, "H-b": (AR, "H-2/H-6（酰胺基邻位）", "Ar-H"), "H-c": (AR, "H-4（两个甲基之间）", "Ar-H"),
                "H-d": FA_T, "H-e": FA_C, "H-f": (BZ, "两个等价的 Ar-CH3", "Ar-CH3")}
C["NMR-069"] = {"H-a": (AR, "酯基邻位 2H", "Ar-H"), "H-b": (AR, "溴邻位 2H", "Ar-H"), **butyl_ester("H-c", "H-d", "H-e", "H-f")}
C["NMR-070"] = {
    "H-a": (AO, "丁烯酸内酯环 O-CH2（同时为烯丙位）", "环 -OCH2-C="),
    "H-b": (AX, "连溴亚甲基 -CH2Br", "-CH2Br"),
    "H-c": (AL, "炔丙位 -C≡C-CH2-（β 位的溴使其去屏蔽至 3.06 ppm；不是羰基 α-位）", "-C≡C-CH2-"),
    "H-d": (AL, "丙基的烯丙位 CH2（连在内酯 C-3 上）", "=C-CH2-"),
    "H-e": (AL, "丙基中间 CH2", "-CH2-"), "H-f": (AL, "丙基甲基", "-CH3"),
}
C["NMR-071"] = {"H-a": (AR, "酯基邻位 2H", "Ar-H"), "H-b": (AR, "氯邻位 2H", "Ar-H"), **butyl_ester("H-c", "H-d", "H-e", "H-f")}
C["NMR-072"] = {"H-a": NH, "H-b": (AR, "H-2/H-6（仅间位偶合）", "Ar-H"), "H-c": (AR, "H-4（两个甲基之间）", "Ar-H"),
                "H-d": CHF, "H-e": (BZ, "两个等价的 Ar-CH3", "Ar-CH3"), "H-f": CHF_ME}
C["NMR-073"] = {
    "H-a": (AR, "萘环芳氢 (4H)", "Ar-H"), "H-b": (AR, "萘环芳氢 (3H)", "Ar-H"),
    "H-c": (AO, "苄位 CH(OH)：同时连氧并处于苄位（含 ³J_HF = 13.8 Hz）", "Ar-CH(OH)-"),
    "H-d": (AX, "CH2F 中的一个氢（²J_HF = 46.8 Hz；邻碳为手性中心，两个氢非对映异位）", "-CH2F"),
    "H-e": (AX, "CH2F 中的另一个氢（²J_HF = 48.4 Hz）", "-CH2F"),
    "H-f": (EA, "醇羟基 -OH，遇 D₂O 消失", "-OH"),
}
C["NMR-075"] = {
    "H-a": (AO, "丁烯酸内酯环 O-CH2", "环 -OCH2-C="),
    "H-b": (AO, "连羟基亚甲基 -CH2-OH（与 CH2 及 OH 都偶合，表观呈 q）", "-CH2OH"),
    "H-c": (AL, "炔丙位 -C≡C-CH2-", "-C≡C-CH2-"),
    "H-d": (EA, "醇羟基 -OH（与 CH2 偶合呈 t），遇 D₂O 消失", "-OH"),
    "H-e": (AL, "丙基的烯丙位 CH2", "=C-CH2-"), "H-f": (AL, "丙基中间 CH2", "-CH2-"), "H-g": (AL, "丙基甲基", "-CH3"),
}
C["NMR-076"] = {"H-a": (AR, "酯基邻位 2H", "Ar-H"), "H-b": (AR, "甲基邻位 2H", "Ar-H"), "H-d": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3"),
                **butyl_ester("H-c", "H-e", "H-f", "H-g")}
C["NMR-077"] = {"H-a": (AR, "H-2 与 H-6（酯基邻位）", "Ar-H"), "H-b": (AR, "H-4 与 H-5", "Ar-H"), "H-d": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3"),
                **butyl_ester("H-c", "H-e", "H-f", "H-g")}
C["NMR-078"] = {"H-a": (AR, "CF3 邻位 2H", "Ar-H"), "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": NME_A, "H-d": NME_B}
C["NMR-079"] = {
    "H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-e": (AL, "CBrF 上的甲基：同碳带 Br、F 和羰基而去屏蔽；³J_HF = 20.7 Hz 呈 d（H–F 偶合）", "CH3-CBrF-"),
}
C["NMR-082"] = {"H-a": (AR, "萘环 H-1（酰胺基邻位，仅远程小偶合）", "Ar-H"), "H-b": (AR, "萘环芳氢 (3H)", "Ar-H"),
                "H-c": (AR, "萘环芳氢 (3H)", "Ar-H"), "H-d": NME_A, "H-e": NME_B}
C["NMR-083"] = {"H-a": (AR, "H-2（CF3 与酰胺基之间）", "Ar-H"), "H-b": (AR, "H-4 或 H-6", "Ar-H"),
                "H-c": (AR, "H-6 或 H-4", "Ar-H"), "H-d": (AR, "H-5（两个邻位氢，三重峰）", "Ar-H"), "H-e": NME_A, "H-f": NME_B}
C["NMR-084"] = {
    "H-a": (ED, "仲酰胺 N-H，遇 D₂O 消失（数据记为 d, J = 20.6 Hz；N-H 与 F 的远程偶合通常只有几 Hz，此值待查）", "-C(=O)NH-"),
    "H-b": (AR, "酰胺基邻位 2H", "Ar-H"),
    "H-c": (AR, "二甲氨基邻位 2H（强给电子，屏蔽至 6.70 ppm）", "Ar-H"),
    "H-d": FA_T, "H-e": FA_C,
    "H-f": (AN, "芳胺 N(CH3)2（应为单峰；数据记为 d, J = 2.5 Hz，待查）", "Ar-N(CH3)2"),
}
C["NMR-085"] = {
    "H-a": (AR, "N 取代基邻位 2H", "Ar-H"), "H-b": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-c": CHF, "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-e": (AN, "酰胺 N-CH3（叔酰胺，无 N-H）", "N-CH3"),
    "H-f": (AL, "CHF 上的甲基（比仲酰胺类似物 1.66 ppm 偏高场，与 N-芳基叔酰胺的构象有关）", "CH3-CHF-"),
}
C["NMR-086"] = {"H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "二甲氨基邻位 2H", "Ar-H"),
                "H-d": CHF, "H-e": (AN, "芳胺 N(CH3)2", "Ar-N(CH3)2"), "H-f": CHF_ME}
C["NMR-087"] = {
    "H-a": ("exchangeable_acid", "羧酸 -COOH，遇 D₂O 消失", "-COOH"),
    "H-b": (AR, "H-5（两个邻位氢，三重峰）", "Ar-H"), "H-c": (AR, "其余 3 个芳氢", "Ar-H"),
    "H-d": (ALK, "联烯末端 =C=CH2（与相隔 5 键的 Ar-CH2 远程偶合，⁵J = 2.1 Hz 呈 t）", "=C=CH2"),
    "H-e": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-f": (BZ, "Ar-CH2-C=：既是苄位又是烯丙位（不连氧）", "Ar-CH2-"),
}
C["NMR-088"] = {"H-a": (AR, "酯基邻位 2H", "Ar-H"), "H-b": (AR, "氰基邻位 2H", "Ar-H"), **butyl_ester("H-c", "H-d", "H-e", "H-f")}
C["NMR-089"] = {"H-a": NH, "H-b": (AR, "H-2/H-6", "Ar-H"), "H-c": FA_T, "H-d": FA_C,
                "H-e": (BZ, "3,5-位两个等价 Ar-CH3", "Ar-CH3"), "H-f": (BZ, "4-位 Ar-CH3", "Ar-CH3")}
C["NMR-090"] = {"H-a": (ED, "仲酰胺 N-H（可能与 F 有远程偶合，数据记为 d, J = 6.7 Hz），遇 D₂O 消失", "-C(=O)NH-"),
                "H-b": (AR, "H-2/H-6", "Ar-H"), "H-c": CHF,
                "H-d": (BZ, "3,5-位两个等价 Ar-CH3", "Ar-CH3"), "H-e": (BZ, "4-位 Ar-CH3", "Ar-CH3"), "H-f": CHF_ME}
C["NMR-091"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "苯甲酰基对位 1H", "Ar-H"), "H-c": (AR, "苯甲酰基间位 2H", "Ar-H"),
    "H-d": (AR, "苯氧基间位 2H", "Ar-H"), "H-e": (AR, "苯氧基对位 1H", "Ar-H"), "H-f": (AR, "苯氧基邻位 2H", "Ar-H"),
}
C["NMR-092"] = {
    "H-a": NH, "H-b": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-c": (AR, "N-苯基邻位 2H", "Ar-H"),
    "H-d": (AR, "苯甲酰基对位 1H", "Ar-H"),
    "H-e": (AR, "间位芳氢 2H（苯甲酰基或 N-苯基之一）", "Ar-H"),
    "H-f": (AR, "另一组间位 2H 与 N-苯基对位 1H（与 H-e 的对应不能仅凭本数据确定；本谱整体比文献值偏高场约 0.1–0.4 ppm，待查）", "Ar-H"),
}
C["NMR-093"] = {
    "H-a": (AR, "吡啶 H-3/H-5", "Py-H"),
    "H-b": (BZ, "吡啶 2,6-位两个等价甲基（杂芳环上的甲基，与苄位甲基同类）", "Py-CH3"),
    "H-c": (AL, "环己基 CH2", "-CH2-"), "H-d": (AL, "环己基 CH2", "-CH2-"), "H-e": (AL, "环己基 CH2", "-CH2-"),
    "H-f": (AL, "季碳甲基", "-CH3"),
}
C["NMR-094"] = {
    "H-a": NH, "H-b": (AR, "H-4（N 取代基与 O 之间，仅间位偶合）", "Ar-H"),
    "H-c": (AR, "H-6（dd：邻位 8.4 Hz + 间位 2.1 Hz）", "Ar-H"), "H-d": (AR, "H-7（O 邻位）", "Ar-H"),
    "H-e": (AO, "亚甲二氧基 O-CH2-O：一个碳连两个氧，去屏蔽至 ~5.9 ppm（不是烯氢）", "-OCH2O-"),
    "H-f": CHF, "H-g": CHF_ME,
}
C["NMR-095"] = {
    "H-a": NH, "H-b": (AR, "H-4（仅间位偶合）", "Ar-H"),
    "H-c": (AR, "H-6（dd）", "Ar-H"), "H-d": (AR, "H-7（O 邻位）", "Ar-H"),
    "H-e": (AO, "亚甲二氧基 O-CH2-O（不是烯氢）", "-OCH2O-"), "H-f": FA_T, "H-g": FA_C,
}
C["NMR-097"] = {
    "H-a": (AR, "苯并噻唑 H-4（N 一侧）", "Ar-H"), "H-b": (AR, "苯并噻唑 H-7（S 一侧）", "Ar-H"),
    "H-c": (AR, "苯并噻唑 H-5/H-6 之一", "Ar-H"), "H-d": (AR, "苯并噻唑 H-5/H-6 之另一", "Ar-H"),
    "H-e": (AO, "乙酯 -OCH2CH3", "-OCH2-"),
    "H-f": (AC, "夹在酯羰基与噻唑 C=N 之间的 CH2", "-C(=O)-CH2-C=N"),
    "H-g": (AL, "乙酯甲基（C6D6 溶剂中位移偏高场）", "-CH3"),
}
C["NMR-098"] = {
    "H-a": (AR, "H-8（C(OH) 取代碳的邻位）", "Ar-H"), "H-b": (AR, "芳氢 (2H)", "Ar-H"), "H-c": (AR, "H-5", "Ar-H"),
    "H-d": (BZ, "4-位苄位 CH2", "Ar-CH2-"),
    "H-e": (EA, "叔醇 -OH（无炔氢的溴代类似物 NMR-122 中 OH 在 2.93 ppm，据此推定），遇 D₂O 消失", "-OH"),
    "H-f": (YN, "末端炔氢 -C≡C-H（按 NMR-122 类比推定）", "-C≡C-H"),
    "H-g": (AL, "3-位 CH2（与 CF2 相邻，受两个 F 去屏蔽并与之偶合）", "-CH2-CF2-"),
}
C["NMR-099"] = {
    "H-a": (AR, "1 个芳氢与烯氢 =CH-CH3 重叠 (2H)；烯氢与 CH3 偶合应为 q（按同类结构 NMR-131 的 7.12 ppm 类推）", "Ar-H / =CH-"),
    "H-b": (AR, "苯酚环芳氢", "Ar-H"), "H-c": (AR, "苯酚环芳氢 (2H)", "Ar-H"),
    "H-d": (ED, "酚羟基 -OH（单峰；烯氢与 CH3 偶合不会是单峰，故此峰归为 OH），遇 D₂O 消失", "Ar-OH"),
    "H-e": (AO, "乙酯 -OCH2CH3", "-OCH2-"),
    "H-f": (AL, "烯丙位甲基 CH3-CH=（与烯氢偶合呈 d）", "CH3-CH="),
    "H-g": (AL, "乙酯甲基", "-CH3"),
}
C["NMR-100"] = {
    "H-a": (AO, "丁烯酸内酯环 O-CH2", "环 -OCH2-C="),
    "H-b": (AX, "连氯亚甲基 -CH2Cl", "-CH2Cl"),
    "H-c": (AL, "炔丙位 -C≡C-CH2-（不是羰基 α-位）", "-C≡C-CH2-"),
    "H-d": (AL, "丙基的烯丙位 CH2", "=C-CH2-"),
    "H-e": (AL, "-CH2-CH2-CH2Cl 中间 CH2", "-CH2-"),
    "H-f": (AL, "丙基中间 CH2", "-CH2-"), "H-g": (AL, "丙基甲基", "-CH3"),
}
C["NMR-101"] = {"H-a": (AR, "酯基邻位 2H", "Ar-H"), "H-b": (AR, "甲氧基邻位 2H", "Ar-H"), "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
                **butyl_ester("H-c", "H-e", "H-f", "H-g")}
C["NMR-102"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "间位 + 对位 3H", "Ar-H"),
    "H-c": (ED, "仲酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"),
    "H-d": (AN, "N-CH 次甲基（环己基 C-1）", "N-CH<"),
    "H-e": (AL, "环己基 CH2", "-CH2-"), "H-f": (AL, "环己基 CH2", "-CH2-"), "H-g": (AL, "环己基 CH2 (6H)", "-CH2-"),
}
C["NMR-103"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "间位 + 对位 3H", "Ar-H"),
    "H-c": (ED, "仲酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"),
    "H-d": (AL, "两个乙基 CH2 中各一个氢：两个乙基等价，但同一 CH2 的两个氢是非对映异位氢，分两组出峰", "-CH2CH3"),
    "H-e": (AL, "两个乙基 CH2 中的另一个氢", "-CH2CH3"),
    "H-f": (AL, "季碳甲基（β 位连 N）", "-CH3"), "H-g": (AL, "两个乙基甲基", "-CH3"),
}
C["NMR-104"] = {
    "H-a": (AR, "噻吩 H-3（羰基邻位）", "噻吩 C-H"), "H-b": (AR, "噻吩 H-5（S 邻位）", "噻吩 C-H"), "H-c": (AR, "噻吩 H-4", "噻吩 C-H"),
    "H-d": (AC, "羰基 α-亚甲基 -C(=O)-CH2-CH（与 CH 偶合呈 d）", "-C(=O)CH2-"),
    "H-e": (AL, "支链次甲基（羰基 β 位，不是 α 位）", "-CH<"),
    "H-f": (AL, "4 个 CH2 (8H)", "-CH2-"), "H-g": (AL, "两个甲基 (6H)", "-CH3"),
}
