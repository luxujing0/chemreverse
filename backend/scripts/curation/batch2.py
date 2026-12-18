"""Curation batch 2 (2026-12-15): NMR-021 .. NMR-065 (NMR-029 retired instead)."""
from _cats import AL, AC, BZ, AX, AO, AN, AS, EA, ED, ALK, AR, FA, YN

BATCH = "2026-12-15 第 2 批"


def nme2(extra_note=""):
    return (
        (AN, f"N-CH3 之一：酰胺 C-N 键有部分双键性质、旋转受阻，两个 N-CH3 分处羰基氧的顺/反侧而不等价{extra_note}", "N-CH3"),
        (AN, "N-CH3 之另一", "N-CH3"),
    )


def fluoroacryl(h_trans, h_cis):
    return {
        h_trans: (ALK, "=CH2 中与 F 反式的氢（³J_HF,trans ≈ 43–48 Hz，另有 ²J_HH ≈ 3.4 Hz 偕偶）", "=CH2"),
        h_cis: (ALK, "=CH2 中与 F 顺式的氢（³J_HF,cis ≈ 13–16 Hz）", "=CH2"),
    }


NH = (ED, "仲酰胺 N-H（宽峰），遇 D₂O 消失", "-C(=O)NH-")
C = {}
a, b = nme2()
C["NMR-021"] = {"H-a": (AR, "对氯苯基 4H（两组二重峰位移相近而重叠）", "Ar-H"), "H-b": a, "H-c": b}
C["NMR-022"] = {"H-a": (AR, "间甲苯基 4H（重叠）", "Ar-H"), "H-b": a, "H-c": b, "H-d": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3")}
C["NMR-023"] = {"H-a": (AR, "邻甲苯基 4H（重叠）", "Ar-H"), "H-b": a, "H-c": b,
                "H-d": (BZ, "芳环甲基 Ar-CH3（邻位酰胺使两个 N-CH3 的位移差拉大到 0.3 ppm）", "Ar-CH3")}
C["NMR-026"] = {"H-a": (AR, "溴邻位 2H", "Ar-H"), "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": a, "H-d": b}
C["NMR-027"] = {"H-a": (AR, "酰胺基邻位 2H", "Ar-H"), "H-b": (AR, "甲基邻位 2H", "Ar-H"), "H-c": a, "H-d": b,
                "H-e": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3")}
C["NMR-028"] = {
    "H-a": (FA, "醛基氢 -CHO（连在季碳上，无邻位氢，呈单峰）", "-CHO"),
    "H-b": (AR, "苯基邻位 2H", "Ar-H"), "H-c": (AR, "苯基间位 + 对位 3H", "Ar-H"),
    "H-d": (EA, "叔醇羟基 -OH（羟基所连碳上没有氢，所以 4.30 ppm 不是 CH-O 信号），遇 D₂O 消失", "-OH"),
    "H-e": (YN, "末端炔氢 -C≡C-H", "-C≡C-H"),
}
C["NMR-034"] = {
    "H-a": NH, "H-b": (AR, "N-苯基邻位 2H", "Ar-H"), "H-c": (AR, "N-苯基间位 2H", "Ar-H"), "H-d": (AR, "N-苯基对位 1H", "Ar-H"),
    "H-e": (AX, "CHF 次甲基：同碳 F 的 ²J_HF ≈ 49 Hz，再与 CH3 偶合，呈 dq", "-CHF-"),
    "H-f": (AL, "CHF 上的甲基（dd：³J_HF = 24.9 Hz，³J_HH = 6.8 Hz）", "CH3-CHF-"),
}
C["NMR-036"] = {
    "H-a": (AO, "Weinreb 酰胺 N-OCH3", "N-OCH3"), "H-b": (AN, "Weinreb 酰胺 N-CH3", "N-CH3"),
    "H-c": (AC, "环己基次甲基 -CH-C(=O)-（羰基 α-位）", "-CH-C(=O)-"),
    "H-d": (AL, "环己基亚甲基", "-CH2-"), "H-e": (AL, "环己基亚甲基", "-CH2-"), "H-f": (AL, "环己基亚甲基", "-CH2-"),
}
C["NMR-037"] = {"H-a": NH, "H-b": (AR, "N-苯基邻位 2H", "Ar-H"), "H-c": (AR, "N-苯基间位 2H", "Ar-H"),
                "H-d": (AR, "N-苯基对位 1H", "Ar-H"), **fluoroacryl("H-e", "H-f")}
C["NMR-038"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"),
    "H-b": (ALK, "反式烯氢 Ph-CH=（³J_trans = 16.2 Hz）", "Ph-CH="),
    "H-c": (ALK, "反式烯氢 =CH-CH(OH)（16.0 Hz + 与 CH 的 6.0 Hz）", "=CH-CH(OH)-"),
    "H-d": (AO, "烯丙位 CH(OH) 次甲基", "-CH(OH)-"),
    "H-e": (AX, "CH2F 中的一个氢（²J_HF = 47.0 Hz；邻碳为手性中心，两个氢非对映异位）", "-CH2F"),
    "H-f": (AX, "CH2F 中的另一个氢（²J_HF = 47.4 Hz）", "-CH2F"),
    "H-g": (EA, "醇羟基 -OH，遇 D₂O 消失", "-OH"),
}
C["NMR-039"] = {
    "H-a": (AR, "呋喃 H-5（O 邻位）", "呋喃 C-H"), "H-b": (AR, "呋喃 H-3（羰基邻位）", "呋喃 C-H"), "H-c": (AR, "呋喃 H-4", "呋喃 C-H"),
    "H-d": (AO, "酯氧亚甲基 -C(=O)O-CH2-", "-OCH2-"), "H-e": (AL, "丁基 β-CH2", "-CH2-"),
    "H-f": (AL, "丁基 γ-CH2", "-CH2-"), "H-g": (AL, "丁基末端甲基", "-CH3"),
}
C["NMR-040"] = {"H-a": (AR, "氰基邻位 2H", "Ar-H"), "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": a, "H-d": b}
C["NMR-041"] = {
    "H-a": (AR, "酰胺基邻位 2H", "Ar-H"), "H-b": (AR, "甲氧基邻位 2H", "Ar-H"), "H-c": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-d": (AN, "两个 N-CH3 合并为一个 6H 宽峰：对甲氧基的给电子共轭削弱了 C-N 部分双键性质，旋转加快", "N(CH3)2"),
}
C["NMR-043"] = {
    "H-a": (AR, "羰基邻位 2H", "Ar-H"), "H-b": (AR, "甲基邻位 2H", "Ar-H"),
    "H-c": (AO, "Weinreb 酰胺 N-OCH3", "N-OCH3"), "H-d": (AN, "Weinreb 酰胺 N-CH3", "N-CH3"),
    "H-e": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3"),
}
C["NMR-044"] = {
    "H-a": (AR, "苯基邻位 2H", "Ar-H"), "H-b": (AR, "苯基间位 + 对位 3H", "Ar-H"),
    "H-c": (EA, "伯胺 -NH2，遇 D₂O 消失（游离 α-氨基酯的 NH2 通常约 1.9 ppm，5.42 ppm 明显偏低场，可能与样品状态有关，待查）", "-NH2"),
    "H-d": (AO, "甲酯 -COOCH3", "-OCH3"),
    "H-e": (AL, "季碳甲基（该碳同时连 NH2、苯基和酯基）", "-CH3"),
}
C["NMR-045"] = {
    "H-a": (AR, "苯基间位 2H", "Ar-H"), "H-b": (AR, "苯基邻位 + 对位 3H", "Ar-H"),
    "H-c": (AN, "一个 N-CH3 (3H) 与苄位 Ph-CH2 (2H) 重叠", "N-CH3 / Ph-CH2"),
    "H-d": (AN, "另一个 N-CH3（酰胺旋转受阻）", "N-CH3"),
    "H-e": (AC, "羰基 α-亚甲基 -CH2-C(=O)N", "-CH2-C(=O)-"),
}
C["NMR-046"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"),
    "H-b": (AN, "N-CH2 之一：酰胺旋转受阻，两个乙基不等价（宽峰）", "N-CH2-"),
    "H-c": (AN, "N-CH2 之另一", "N-CH2-"),
    "H-d": (AL, "乙基甲基之一（同理不等价；本应为 t，数据记为 s，宽峰下未分辨）", "-CH3"),
    "H-e": (AL, "乙基甲基之另一", "-CH3"),
}
C["NMR-047"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "对位 1H", "Ar-H"), "H-c": (AR, "间位 2H", "Ar-H"),
    "H-d": (AR, "吡咯 α-H (H-2/H-5)：N-酰基吸电子使其去屏蔽", "吡咯 C-H"),
    "H-e": (AR, "吡咯 β-H (H-3/H-4)", "吡咯 C-H"),
}
C["NMR-049"] = {"H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "氯邻位 2H", "Ar-H"), **fluoroacryl("H-d", "H-e")}
C["NMR-050"] = {"H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"),
                "H-c": (AR, "氟邻位 2H（与 F 偶合）", "Ar-H"), **fluoroacryl("H-d", "H-e")}
for code, x in (("NMR-051", ("酰胺基邻位 2H", "氯邻位 2H")), ("NMR-052", ("酰胺基邻位 2H", "氟邻位 2H（与 F 偶合）"))):
    C[code] = {"H-a": NH, "H-b": (AR, x[0], "Ar-H"), "H-c": (AR, x[1], "Ar-H"),
               "H-d": (AX, "CHF 次甲基（²J_HF ≈ 49 Hz + 与 CH3 偶合）", "-CHF-"),
               "H-e": (AL, "CHF 上的甲基（dd：³J_HF = 24.9 Hz，³J_HH = 6.8 Hz）", "CH3-CHF-")}
C["NMR-053"] = {
    "H-a": (AR, "吡啶 N 邻位 H-2/H-6", "Py-H"), "H-b": (AR, "吡啶 H-3/H-5（酯基邻位）", "Py-H"),
    "H-c": (AO, "酯氧亚甲基 -C(=O)O-CH2-", "-OCH2-"), "H-d": (AL, "丁基 β-CH2", "-CH2-"),
    "H-e": (AL, "丁基 γ-CH2", "-CH2-"), "H-f": (AL, "丁基末端甲基", "-CH3"),
}
C["NMR-054"] = {
    "H-a": (AO, "Weinreb 酰胺 N-OCH3", "N-OCH3"), "H-b": (AN, "Weinreb 酰胺 N-CH3", "N-CH3"),
    "H-c": (AC, "羰基 α-亚甲基 -CH2-C(=O)-", "-CH2-C(=O)-"), "H-d": (AL, "羰基 β-CH2", "-CH2-"),
    "H-e": (AL, "链中 4 个 CH2 (8H)", "-(CH2)4-"), "H-f": (AL, "末端甲基", "-CH3"),
}
C["NMR-056"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "间位 + 对位 3H", "Ar-H"),
    "H-c": (AN, "吡咯烷 N-CH2 之一（酰胺旋转受阻，两个 N-CH2 不等价）", "N-CH2-"),
    "H-d": (AN, "吡咯烷 N-CH2 之另一", "N-CH2-"),
    "H-e": (AL, "吡咯烷 3-位 CH2 之一", "-CH2-"), "H-f": (AL, "吡咯烷 3-位 CH2 之另一", "-CH2-"),
}
C["NMR-057"] = {
    "H-a": (ED, "酚羟基 -OH（单峰，遇 D₂O 消失；芳氢已有 4 个，此峰不是芳氢）", "Ar-OH"),
    "H-b": (AR, "苯酚环上羟基间位、丙烯酸酯基对位的芳氢", "Ar-H"),
    "H-c": (AR, "丙烯酸酯基邻位芳氢", "Ar-H"),
    "H-d": (AR, "羟基邻位与羟基对位两个芳氢（重叠）", "Ar-H"),
    "H-e": (ALK, "=CH2 中的一个氢（与酯羰基共轭，较低场；偕偶 1.2 Hz）", "=CH2"),
    "H-f": (ALK, "=CH2 中的另一个氢", "=CH2"),
    "H-g": (AO, "甲酯 -COOCH3", "-OCH3"),
}
C["NMR-058"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "对位 1H", "Ar-H"), "H-c": (AR, "间位 2H", "Ar-H"),
    "H-d": (AO, "酯氧亚甲基 -C(=O)O-CH2-", "-OCH2-"), "H-e": (AL, "丁基 β-CH2", "-CH2-"),
    "H-f": (AL, "丁基 γ-CH2", "-CH2-"), "H-g": (AL, "丁基末端甲基", "-CH3"),
}
C["NMR-059"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"),
    "H-b": (AO, "吗啉环 4 个 CH2（O-CH2 与 N-CH2 共 8H，因酰胺旋转受阻而展宽、重叠）", "-OCH2- / N-CH2-"),
}
C["NMR-060"] = {
    "H-a": (AR, "苯环 4H（两个磺酰基吸电子，整体去屏蔽）", "Ar-H"),
    "H-b": (AX, "CHF：夹在两个 SO2 之间并连 F，²J_HF = 51.4 Hz 呈 d", "-SO2-CHF-SO2-"),
}
C["NMR-061"] = {
    "H-a": (AR, "羰基邻位 2H", "Ar-H"), "H-b": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-c": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"), "H-d": (AO, "Weinreb 酰胺 N-OCH3", "N-OCH3"),
    "H-e": (AN, "Weinreb 酰胺 N-CH3", "N-CH3"),
}
C["NMR-062"] = {
    "H-a": (AR, "酯氧邻位 2H", "Ar-H"), "H-b": (AR, "甲氧基邻位 2H", "Ar-H"),
    **fluoroacryl("H-c", "H-d"), "H-e": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
}
C["NMR-063"] = {
    "H-a": (AR, "苯并噁唑 H-4（N 一侧）", "Ar-H"), "H-b": (AR, "苯并噁唑 H-7（O 一侧）", "Ar-H"),
    "H-c": (AR, "苯并噁唑 H-5/H-6", "Ar-H"),
    "H-d": (AC, "夹在酯羰基与噁唑 C=N 之间的 CH2：两个吸电子基叠加，去屏蔽至 4.03 ppm", "-C(=O)-CH2-C=N"),
    "H-e": (AO, "甲酯 -COOCH3", "-OCH3"),
}
C["NMR-064"] = {
    "H-a": (AR, "苯基间位 2H", "Ar-H"), "H-b": (AR, "苯基邻位 + 对位 3H", "Ar-H"),
    "H-c": (AO, "炔酸甲酯 -COOCH3", "-OCH3"),
    "H-d": (BZ, "苄位 Ph-CH2-", "Ph-CH2-"),
    "H-e": (AL, "炔丙位 -CH2-C≡C-（不是羰基 α-位）", "-CH2-C≡"),
}
C["NMR-065"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"),
    "H-b": (AN, "哌啶 N-CH2 之一（酰胺旋转受阻，宽峰）", "N-CH2-"),
    "H-c": (AN, "哌啶 N-CH2 之另一", "N-CH2-"),
    "H-d": (AL, "哌啶 3,5-位 CH2 (4H)", "-CH2-"), "H-e": (AL, "哌啶 4-位 CH2", "-CH2-"),
}
