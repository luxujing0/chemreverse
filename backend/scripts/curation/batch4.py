"""Curation batch 4 (2026-12-15): NMR-106 .. NMR-154 (NMR-129, NMR-130 retired instead)."""
from _cats import AL, AC, BZ, AX, AO, AN, AS, EA, ED, ALK, AR, FA, YN

BATCH = "2026-12-15 第 4 批"
NH = (ED, "仲酰胺 N-H（宽峰），遇 D₂O 消失", "-C(=O)NH-")
FA_T = (ALK, "=CH2 中与 F 反式的氢（³J_HF,trans ≈ 48 Hz）", "=CH2")
FA_C = (ALK, "=CH2 中与 F 顺式的氢（³J_HF,cis ≈ 15 Hz）", "=CH2")
CHF = (AX, "CHF 次甲基（²J_HF ≈ 49 Hz + 与 CH3 偶合）", "-CHF-")
CHF_ME = (AL, "CHF 上的甲基（dd：³J_HF ≈ 25 Hz，³J_HH = 6.8 Hz）", "CH3-CHF-")
PHENOL = (ED, "酚羟基 -OH（单峰，遇 D₂O 消失；与同类 2-(1-芳基乙烯基)苯酚的 5.1–5.2 ppm 一致）", "Ar-OH")
CH2A = (ALK, "=CH2 中的一个氢（偕偶约 1 Hz）", "=CH2")
CH2B = (ALK, "=CH2 中的另一个氢", "=CH2")


def bzx(h4, h5, h6, oc, ch2, me, ring_notes):
    d = {oc: (AO, "乙酯 -OCH2CH3", "-OCH2-"),
         ch2: (AC, "夹在酯羰基与噁唑 C=N 之间的 CH2", "-C(=O)-CH2-C=N"),
         me: (AL, "乙酯甲基（C6D6 中偏高场）" if "C6D6" in ring_notes.get("_", "") else "乙酯甲基", "-CH3")}
    for lbl, txt in ((h4, ring_notes[h4]), (h5, ring_notes[h5]), (h6, ring_notes[h6])):
        d[lbl] = (AR, txt, "Ar-H")
    return d


C = {}
C["NMR-106"] = {
    "H-a": (AR, "喹啉 H-8（N 一侧）", "Ar-H"), "H-b": (AR, "喹啉 H-5", "Ar-H"), "H-c": (AR, "喹啉 H-7", "Ar-H"),
    "H-d": (AR, "喹啉 H-6", "Ar-H"), "H-e": (AR, "喹啉 H-3（两侧无邻位氢，单峰）", "Ar-H"),
    "H-f": (BZ, "4-位甲基（杂芳环上的甲基；peri 位 H-5 使其略偏低场）", "Ar-CH3"),
    "H-g": (AL, "叔丁基", "-C(CH3)3"),
}
C["NMR-107"] = {"H-a": (AR, "羰基邻位 2H", "Ar-H"), "H-b": (AR, "CF3 邻位 2H", "Ar-H"),
                "H-c": (AO, "Weinreb 酰胺 N-OCH3", "N-OCH3"), "H-d": (AN, "Weinreb 酰胺 N-CH3", "N-CH3")}
C["NMR-108"] = {
    "H-a": (AR, "吡啶 N 邻位 H-2/H-6", "Py-H"), "H-b": (AR, "二溴苯环 H-4（两个溴之间，只有间位偶合）", "Ar-H"),
    "H-c": (AR, "二溴苯环 H-2/H-6", "Ar-H"), "H-d": (AR, "吡啶 H-3/H-5", "Py-H"),
}
C["NMR-109"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "苯甲酰基对位 1H", "Ar-H"),
    "H-c": (AR, "苯甲酰基间位 2H 与苄基苯环 5H 重叠 (7H)", "Ar-H"),
    "H-d": (AO, "苄酯 -C(=O)O-CH2-Ph：同时连氧并处于苄位（不是烯氢）", "-OCH2Ph"),
}
C["NMR-110"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "其余 8 个芳氢", "Ar-H"),
    "H-c": (ED, "仲酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"),
    "H-d": (AN, "N-CH2-Ph：连氮且在苄位（与 N-H 偶合呈 d, J = 5.5 Hz）", "-NH-CH2-Ph"),
}
C["NMR-111"] = {
    "H-a": (AC, "羰基两侧的 α-H：环己基 C-1 的 CH 与 -C(=O)-CH2- 重叠 (3H)", "-CH-C(=O)-CH2-"),
    "H-b": (AL, "环己基 CH2 与支链 CH (6H)", "-CH2- / -CH<"),
    "H-c": (AL, "其余 CH2 (13H)", "-CH2-"), "H-d": (AL, "两个甲基 (6H)", "-CH3"),
}
C["NMR-112"] = {"H-a": NH, "H-b": (AR, "CF3 邻位或酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "另一组 2H", "Ar-H"), "H-d": FA_T, "H-e": FA_C}
C["NMR-113"] = {
    "H-a": (ED, "仲酰胺 N-H（数据为 d, J = 6.1 Hz，可能来自与 F 的远程偶合），遇 D₂O 消失", "-C(=O)NH-"),
    "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-e": (AL, "烯基甲基 CH3-C=CF2（与两个 F 的 ⁴J_HF = 3.4 Hz 偶合呈 t）", "CH3-C=CF2"),
}
C["NMR-114"] = {
    "H-a": (AR, "芳氢 (2H)", "Ar-H"), "H-b": (AR, "芳氢 (3H)", "Ar-H"), "H-c": (AR, "芳氢 (3H)", "Ar-H"),
    "H-d": (AR, "芳氢 (2H)：N-甲基-N-苯基苯甲酰胺中两个苯环处于顺式、互相屏蔽，芳氢整体偏高场", "Ar-H"),
    "H-e": (AN, "酰胺 N-CH3", "N-CH3"),
}
C["NMR-115"] = {
    "H-a": NH, "H-b": (AR, "苯甲酰基邻位 2H", "Ar-H"),
    "H-c": (AR, "苯甲酰基间位 + 对位 3H 与 N-芳基邻位 2H 重叠 (5H)", "Ar-H"),
    "H-d": (AR, "甲基邻位 2H", "Ar-H"), "H-e": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3"),
}
C["NMR-116"] = {
    "H-a": (AR, "苯基 5H 与苯酚环 1 个芳氢重叠 (6H)", "Ar-H"), "H-b": (AR, "苯酚环芳氢 (3H)", "Ar-H"),
    "H-c": (ALK, "三取代烯氢 =CH-CH3（与 CH3 偶合呈 q）", "=CH-CH3"),
    "H-d": PHENOL, "H-e": (AL, "烯丙位甲基 CH3-CH=", "CH3-CH="),
}
C["NMR-117"] = bzx("H-a", "H-b", "H-c", "H-d", "H-e", "H-f", {
    "H-a": "苯并噁唑 H-4（N 一侧；按苯并噁唑的典型顺序推定）", "H-b": "H-6（溴邻位）", "H-c": "H-5（两个邻位氢，三重峰）"})
C["NMR-118"] = bzx("H-a", "H-b", "H-c", "H-d", "H-e", "H-f", {
    "_": "C6D6", "H-a": "H-4（与 H-5 邻位偶合 8.5 Hz）", "H-b": "H-7（氯与 O 之间，只有间位偶合 2.0 Hz）", "H-c": "H-5（dd：邻位 8.4 Hz + 间位 2.0 Hz）"})
C["NMR-119"] = bzx("H-a", "H-b", "H-c", "H-d", "H-e", "H-f", {
    "_": "C6D6", "H-a": "H-4（dd：与 H-5 的 8.7 Hz + 与 F 的 ⁴J_HF 4.9 Hz）", "H-b": "H-7（dd：³J_HF 7.9 Hz + 间位 2.4 Hz）",
    "H-c": "H-5（ddd：³J_HF 9.7 Hz + 邻位 8.7 Hz + 间位 2.5 Hz）"})
C["NMR-120"] = {
    "H-a": NH, "H-b": (AR, "H-2/H-6（间位偶合 2.2 Hz）", "Ar-H"),
    "H-c": (AR, "H-4（两个甲氧基之间，被强烈屏蔽至 6.28 ppm；仍是芳氢，不是烯氢）", "Ar-H"),
    "H-d": FA_T, "H-e": FA_C, "H-f": (AO, "两个等价的 Ar-OCH3", "-OCH3"),
}
C["NMR-121"] = {
    "H-a": NH, "H-b": (AR, "H-2/H-6（间位偶合 2.3 Hz）", "Ar-H"),
    "H-c": (AR, "H-4（两个甲氧基之间，屏蔽至 6.26 ppm；仍是芳氢）", "Ar-H"),
    "H-d": CHF, "H-e": (AO, "两个等价的 Ar-OCH3", "-OCH3"), "H-f": CHF_ME,
}
C["NMR-122"] = {
    "H-a": (AR, "H-8（C(OH) 取代碳的邻位）", "Ar-H"), "H-b": (AR, "芳氢 (2H)", "Ar-H"), "H-c": (AR, "H-5", "Ar-H"),
    "H-d": (BZ, "4-位苄位 CH2", "Ar-CH2-"),
    "H-e": (EA, "叔醇 -OH（溴代炔没有炔氢，所以这里唯一的 1H 单峰就是 OH），遇 D₂O 消失", "-OH"),
    "H-f": (AL, "3-位 CH2（与 CF2 相邻）", "-CH2-CF2-"),
}
C["NMR-123"] = {
    "H-a": (FA, "醛基氢 -CHO", "-CHO"), "H-b": (AR, "茚二酮苯环芳氢 (2H)", "Ar-H"), "H-c": (AR, "茚二酮苯环芳氢 (2H)", "Ar-H"),
    "H-d": (AC, "-CH2-CHO：醛羰基 α-位（所连季碳又带两个酮羰基）", "-CH2-CHO"),
    "H-e": (AL, "乙基 CH2（连在季碳上，羰基 β 位）", "-CH2CH3"), "H-f": (AL, "乙基甲基", "-CH3"),
}
C["NMR-124"] = {"H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "叔丁基邻位 2H", "Ar-H"),
                "H-d": FA_T, "H-e": FA_C, "H-f": (AL, "叔丁基", "-C(CH3)3")}
C["NMR-125"] = {"H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "叔丁基邻位 2H", "Ar-H"),
                "H-d": CHF, "H-e": CHF_ME, "H-f": (AL, "叔丁基", "-C(CH3)3")}
C["NMR-127"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"), "H-b": (AR, "苯酚环芳氢", "Ar-H"), "H-c": (AR, "苯酚环芳氢 (2H)", "Ar-H"),
    "H-d": CH2A, "H-e": CH2B, "H-f": PHENOL,
}
C["NMR-128"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "苯甲酰基对位 1H", "Ar-H"), "H-c": (AR, "苯甲酰基间位 2H", "Ar-H"),
    "H-d": (AR, "另一苯基 5H", "C6H5-"),
    "H-e": (AC, "Ph-CH(CH3)-C(=O)-：既是羰基 α-位又是苄位，两种去屏蔽叠加至 4.72 ppm（不是烯氢）", "-CH(CH3)-C(=O)-"),
    "H-f": (AL, "甲基（与 CH 偶合呈 d）", "-CH3"),
}
C["NMR-132"] = bzx("H-a", "H-b", "H-c", "H-d", "H-e", "H-g", {
    "_": "C6D6", "H-a": "H-4（与 H-5 邻位偶合 8.1 Hz）", "H-b": "H-7（甲基与 O 之间）", "H-c": "H-5"})
C["NMR-132"]["H-f"] = (BZ, "6-位芳环甲基 Ar-CH3", "Ar-CH3")
C["NMR-133"] = bzx("H-a", "H-b", "H-c", "H-d", "H-e", "H-g", {
    "_": "C6D6", "H-a": "H-4（N 一侧）", "H-b": "H-5（三重峰）", "H-c": "H-6（甲基邻位）"})
C["NMR-133"]["H-f"] = (BZ, "7-位芳环甲基 Ar-CH3", "Ar-CH3")
C["NMR-134"] = bzx("H-a", "H-b", "H-c", "H-d", "H-e", "H-g", {
    "_": "C6D6", "H-a": "H-7（O 一侧，d；按位移推定）", "H-b": "H-6（三重峰）", "H-c": "H-5（甲基邻位）"})
C["NMR-134"]["H-f"] = (BZ, "4-位芳环甲基（靠近噁唑 N，比 6-/7-甲基类似物偏低场）", "Ar-CH3")
C["NMR-135"] = {
    "H-a": (AR, "H-8（夹在 C(OH) 取代碳与溴之间，无邻位氢）", "Ar-H"),
    "H-b": (AR, "H-6（溴邻位，与 H-5 邻位偶合）", "Ar-H"), "H-c": (AR, "H-5", "Ar-H"),
    "H-d": (EA, "叔醇 -OH（按无炔氢的同类物 NMR-122 推定），遇 D₂O 消失", "-OH"),
    "H-e": (BZ, "4-位苄位 CH2", "Ar-CH2-"),
    "H-f": (YN, "末端炔氢 -C≡C-H", "-C≡C-H"),
    "H-g": (AL, "3-位 CH2（与 CF2 相邻）", "-CH2-CF2-"),
}
C["NMR-136"] = {
    "H-a": NH, "H-b": (AR, "萘环 H-2（酰胺基邻位）", "Ar-H"), "H-c": (AR, "萘环芳氢 (2H，含 peri 位 H-8)", "Ar-H"),
    "H-d": (AR, "萘环芳氢", "Ar-H"), "H-e": (AR, "萘环芳氢 (3H)", "Ar-H"), "H-f": CHF, "H-g": CHF_ME,
}
C["NMR-137"] = {
    "H-a": (AR, "羰基邻位 2H（与 F 有 ⁴J_HF 偶合）", "Ar-H"), "H-b": (AR, "氟邻位 2H", "Ar-H"),
    "H-c": (ED, "仲酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"), "H-d": (AN, "N-CH 次甲基（环己基 C-1）", "N-CH<"),
    "H-e": (AL, "环己基 C-2/C-6 的平伏氢（不是羰基 α-位）", "-CH2-"),
    "H-f": (AL, "环己基氢 (3H)", "-CH2-"), "H-g": (AL, "环己基氢 (5H)", "-CH2-"),
}
C["NMR-138"] = {
    "H-a": (AR, "烯氢 =CH-CH2（t，按同类 NMR-131 的 7.12 ppm 推定）与 1 个芳氢重叠 (2H)", "=CH- / Ar-H"),
    "H-b": (AR, "苯酚环芳氢 (2H)", "Ar-H"),
    "H-c": (ED, "酚羟基 -OH（单峰），遇 D₂O 消失", "Ar-OH"),
    "H-d": (AO, "甲酯 -COOCH3", "-OCH3"), "H-e": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3"),
    "H-f": (AL, "烯丙位 CH2（不是羰基 α-位）", "=CH-CH2-"), "H-g": (AL, "乙基甲基", "-CH3"),
}
for code, me_txt in (("NMR-141", "间甲苯基 Ar-CH3"), ("NMR-142", "对甲苯基 Ar-CH3")):
    C[code] = {"H-a": (AR, "芳氢", "Ar-H"), "H-b": (AR, "芳氢", "Ar-H"), "H-c": (AR, "苯酚环上羟基邻位、对位芳氢 (2H)", "Ar-H"),
               "H-d": CH2A, "H-e": CH2B, "H-f": PHENOL, "H-g": (BZ, me_txt, "Ar-CH3")}
C["NMR-143"] = {
    "H-a": (AR, "苯基 5H", "C6H5-"), "H-b": (AR, "苯酚环 H-3（烯基邻位，与 H-4 邻位偶合）", "Ar-H"),
    "H-c": (AR, "苯酚环 H-4 与 H-6（重叠）", "Ar-H"), "H-d": CH2A, "H-e": CH2B, "H-f": PHENOL,
    "H-g": (BZ, "芳环甲基 Ar-CH3", "Ar-CH3"),
}
C["NMR-144"] = {
    "H-a": (AO, "草酸甲酯 -C(=O)OCH3", "-OCH3"),
    "H-b": (AL, "金刚烷 3 个桥头 CH（不是羰基 α-位）", "金刚烷 CH"),
    "H-c": (AL, "金刚烷与 C-O 相邻的 3 个 CH2 (6H)", "金刚烷 CH2"),
    "H-d": (AL, "金刚烷另 3 个 CH2 (6H)", "金刚烷 CH2"),
}
C["NMR-145"] = {
    "H-a": ("exchangeable_acid", "羧酸 -COOH（宽峰；羧酸 OH 位移随浓度、氢键变化很大，本谱偏高场），遇 D₂O 消失", "-COOH"),
    "H-b": (AR, "CF3 邻位 2H", "Ar-H"), "H-c": (AR, "CH2 取代基邻位 2H", "Ar-H"),
    "H-d": (ALK, "联烯末端 =C=CH2（⁵J = 2.4 Hz 呈 t）", "=C=CH2"),
    "H-e": (BZ, "Ar-CH2-C=：苄位且烯丙位（不连氧）", "Ar-CH2-"),
}
C["NMR-146"] = {
    "H-a": (AR, "羰基邻位 2H（与邻位 H 和 F 都偶合，表观 t）", "Ar-H"), "H-b": (AR, "苄基苯环 5H", "C6H5-"),
    "H-c": (AR, "氟邻位 2H（³J_HH ≈ ³J_HF，表观 t）", "Ar-H"),
    "H-d": (ED, "仲酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"),
    "H-e": (AN, "N-CH2-Ph（与 N-H 偶合呈 d）", "-NH-CH2-Ph"),
}
C["NMR-147"] = {
    "H-a": (AR, "羰基邻位 2H 与伯酰胺的一个 N-H 重叠 (3H)", "Ar-H / -NH2"),
    "H-b": (AR, "苄基苯环 5H", "C6H5-"),
    "H-c": (ED, "伯酰胺 -C(=O)NH2 的另一个 N-H（C-N 旋转受阻，两个 N-H 不等价），遇 D₂O 消失", "-C(=O)NH2"),
    "H-d": (AR, "苄氧基邻位 2H", "Ar-H"),
    "H-e": (AO, "苄氧基 Ar-O-CH2-Ph（不是烯氢）", "-OCH2Ph"),
}
C["NMR-148"] = {"H-a": (AR, "酯基邻位 2H", "Ar-H"), "H-b": (AR, "CF3 邻位 2H", "Ar-H"),
                "H-c": (AO, "酯氧亚甲基 -C(=O)O-CH2-", "-OCH2-"), "H-d": (AL, "丁基 β-CH2", "-CH2-"),
                "H-e": (AL, "丁基 γ-CH2", "-CH2-"), "H-f": (AL, "丁基末端甲基", "-CH3")}
C["NMR-150"] = {
    "H-a": NH, "H-b": (AR, "苯甲酰基邻位 2H", "Ar-H"),
    "H-c": (AR, "苯甲酰基间位 + 对位 3H 与 N-芳基邻位 2H 重叠 (5H)", "Ar-H"),
    "H-d": (AR, "乙基邻位 2H", "Ar-H"), "H-e": (BZ, "苄位 Ar-CH2CH3", "Ar-CH2-"), "H-f": (AL, "乙基甲基", "-CH3"),
}
C["NMR-151"] = {
    "H-a": (AR, "苯基 5H 与苯酚环 1 个芳氢重叠 (6H)", "Ar-H"), "H-b": (AR, "苯酚环芳氢 (3H)", "Ar-H"),
    "H-c": (ALK, "三取代烯氢 =CH-CH2（与 CH2 偶合呈 t）", "=CH-CH2-"), "H-d": PHENOL,
    "H-e": (AL, "烯丙位 CH2（不是羰基 α-位）", "=CH-CH2-"), "H-f": (AL, "乙基甲基", "-CH3"),
}
C["NMR-152"] = {
    "H-a": (ALK, "三取代烯氢 =CH-CH2（与 CH2 偶合呈 t, J = 7.6 Hz；不是芳氢）", "=CH-CH2-"),
    "H-b": (AR, "两个氯之间的芳氢（只有间位偶合 1.9 Hz）", "Ar-H"),
    "H-c": (AR, "羟基与氯之间的芳氢（只有间位偶合 1.9 Hz）", "Ar-H"),
    "H-d": (ED, "酚羟基 -OH（单峰），遇 D₂O 消失", "Ar-OH"),
    "H-e": (AO, "甲酯 -COOCH3", "-OCH3"),
    "H-f": (AL, "烯丙位 CH2（不是羰基 α-位）", "=CH-CH2-"), "H-g": (AL, "乙基甲基", "-CH3"),
}
C["NMR-153"] = {
    "H-a": (AR, "吡啶 H-2（N 与 CH2 取代碳之间）", "Py-H"), "H-b": (AR, "吡啶 H-6（N 邻位）", "Py-H"),
    "H-c": (AR, "苯甲酰基邻位 2H（数据为 8.50 ppm，比 4-氟苯甲酸酯的典型值约 8.07 ppm 偏低场约 0.4 ppm，待查）", "Ar-H"),
    "H-d": (AR, "吡啶 H-4", "Py-H"), "H-e": (AR, "吡啶 H-5（dd：与 H-4 7.7 Hz、与 H-6 4.9 Hz）", "Py-H"),
    "H-f": (AR, "氟邻位 2H", "Ar-H"),
    "H-g": (AO, "酯氧亚甲基 -C(=O)O-CH2-Py：连氧且在杂芳环苄位（不是烯氢）", "-OCH2-Ar"),
}
C["NMR-154"] = {
    "H-a": (AR, "H-2（两个酯基之间）", "Ar-H"), "H-b": (AR, "H-4 与 H-6（酯基邻位）", "Ar-H"), "H-c": (AR, "H-5（三重峰）", "Ar-H"),
    "H-d": (AO, "炔丙酯 -C(=O)O-CH2-C≡CH：连氧且在炔丙位（不是烯氢）", "-OCH2C≡"),
    "H-e": (AO, "乙酯 -OCH2CH3", "-OCH2-"),
    "H-f": (YN, "末端炔氢 -C≡C-H（不是羰基 α-位）", "-C≡C-H"),
    "H-g": (AL, "乙酯甲基", "-CH3"),
}
