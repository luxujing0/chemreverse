"""Curation batch 5 (2026-12-15): NMR-155 .. NMR-200 (NMR-193 retired instead)."""
from _cats import AL, AC, BZ, AX, AO, AN, AS, EA, ED, ALK, AR, FA, YN

BATCH = "2026-12-15 第 5 批"
NH = (ED, "仲酰胺 N-H（宽峰），遇 D₂O 消失", "-C(=O)NH-")
NH_F = (ED, "仲酰胺 N-H（数据为 d，可能来自与 F 的远程偶合），遇 D₂O 消失", "-C(=O)NH-")
FA_T = (ALK, "=CH2 中与 F 反式的氢（³J_HF,trans ≈ 48 Hz）", "=CH2")
FA_C = (ALK, "=CH2 中与 F 顺式的氢（³J_HF,cis ≈ 15 Hz）", "=CH2")
CHF = (AX, "CHF 次甲基（²J_HF ≈ 49 Hz + 邻位偶合）", "-CHF-")
CHF_ME = (AL, "CHF 上的甲基（dd：³J_HF ≈ 25 Hz，³J_HH = 6.8 Hz）", "CH3-CHF-")
PHENOL = (ED, "酚羟基 -OH（单峰，与同类 2-(1-芳基乙烯基)苯酚的 5.1–5.2 ppm 一致），遇 D₂O 消失", "Ar-OH")
CH2A = (ALK, "=CH2 中的一个氢", "=CH2")
CH2B = (ALK, "=CH2 中的另一个氢", "=CH2")


def bzx(c, ch2_lbl, oc, me, ring, c6d6=True):
    d = {oc: (AO, "乙酯 -OCH2CH3", "-OCH2-"),
         ch2_lbl: (AC, "夹在酯羰基与噁唑 C=N 之间的 CH2", "-C(=O)-CH2-C=N"),
         me: (AL, "乙酯甲基（C6D6 中偏高场）" if c6d6 else "乙酯甲基", "-CH3")}
    d.update({k: (AR, v, "Ar-H") for k, v in ring.items()})
    C[c] = d


def tbu_fluoro(code, ring_b, ring_c):
    C[code] = {"H-a": NH_F, "H-b": (AR, ring_b, "Ar-H"), "H-c": (AR, ring_c, "Ar-H"), "H-d": CHF,
               "H-e": (AL, "CH2 中的一个氢（邻碳 CHF 是手性中心，两个氢非对映异位；它是羰基 β 位，不是 α 位）", "-CH2-tBu"),
               "H-f": (AL, "CH2 中的另一个氢", "-CH2-tBu"), "H-g": (AL, "叔丁基", "-C(CH3)3")}


def aryl_ketone(code, lbls, ring, extra=None):
    a, b, ch2, ch, mid, me = lbls
    C[code] = {a: (AR, ring[0], "Ar-H"), b: (AR, ring[1], "Ar-H"),
               ch2: (AC, "羰基 α-亚甲基 -C(=O)-CH2-CH（与 CH 偶合呈 d）", "-C(=O)CH2-"),
               ch: (AL, "支链次甲基（羰基 β 位，不是 α 位）", "-CH<"),
               mid: (AL, "链上 CH2", "-CH2-"), me: (AL, "两个甲基 (6H)", "-CH3")}
    if extra:
        C[code].update(extra)


C = {}
tbu_fluoro("NMR-155", "酰胺基邻位 2H", "氯邻位 2H")
tbu_fluoro("NMR-156", "酰胺基邻位 2H", "氟邻位 2H")
C["NMR-157"] = {
    "H-a": (FA, "醛基氢 -CHO（与 CH2 小偶合呈 t）", "-CHO"), "H-b": (AR, "茚二酮芳氢 (2H)", "Ar-H"), "H-c": (AR, "茚二酮芳氢 (2H)", "Ar-H"),
    "H-d": (AC, "-CH2-CHO（醛羰基 α-位）", "-CH2-CHO"),
    "H-e": (AL, "连在季碳上的 CH2（醛基 β 位；季碳带两个酮羰基）", "-CH2-"),
    "H-f": (AL, "乙基 CH2", "-CH2CH3"), "H-g": (AL, "乙基甲基", "-CH3"),
}
C["NMR-159"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "苯甲酰基对位 1H", "Ar-H"), "H-c": (AR, "苯甲酰基间位 2H", "Ar-H"),
    "H-d": (AR, "对乙基苯基 4H", "Ar-H"),
    "H-e": (AC, "Ar-CH2-C(=O)-：既是羰基 α-位又是苄位（不连氧）", "Ar-CH2-C(=O)-"),
    "H-f": (BZ, "苄位 Ar-CH2CH3", "Ar-CH2-"), "H-g": (AL, "乙基甲基", "-CH3"),
}
C["NMR-160"] = {"H-a": (AR, "苯酚环芳氢", "Ar-H"), "H-b": (AR, "苯酚环芳氢", "Ar-H"), "H-c": (AR, "其余 5 个芳氢", "Ar-H"),
                "H-d": CH2A, "H-e": CH2B, "H-f": PHENOL, "H-g": (BZ, "两个等价的 Ar-CH3", "Ar-CH3")}
aryl_ketone("NMR-161", ("H-a", "H-b", "H-c", "H-e", "H-f", "H-g"), ("羰基邻位 2H", "甲基邻位 2H"),
            {"H-d": (BZ, "芳环甲基 Ar-CH3（不是羰基 α-位）", "Ar-CH3")})
C["NMR-162"] = {"H-a": (AR, "酯羰基邻位 2H", "Ar-H"), "H-b": (AR, "乙基邻位 2H", "Ar-H"), "H-c": (AR, "4-氟苯氧基 4H", "Ar-H"),
                "H-d": (BZ, "苄位 Ar-CH2CH3", "Ar-CH2-"), "H-e": (AL, "乙基甲基", "-CH3")}
bzx("NMR-163", "H-e", "H-d", "H-f", {"H-a": "H-4（硝基与噁唑 N 之间，只有间位偶合）", "H-b": "H-6（dd：邻位 8.9 Hz + 间位 2.3 Hz）", "H-c": "H-7（O 一侧）"})
bzx("NMR-164", "H-e", "H-d", "H-f", {"H-a": "H-7（硝基与 O 之间，只有间位偶合）", "H-b": "H-5（dd：邻位 8.7 Hz + 间位 2.2 Hz）", "H-c": "H-4"})
C["NMR-165"] = {"H-a": NH, "H-b": (AR, "H-2/H-6", "Ar-H"), "H-c": FA_T, "H-d": FA_C,
                "H-e": (AO, "3,5-位两个等价 Ar-OCH3", "-OCH3"), "H-f": (AO, "4-位 Ar-OCH3", "-OCH3")}
C["NMR-166"] = {"H-a": NH_F, "H-b": (AR, "H-2/H-6", "Ar-H"), "H-c": CHF,
                "H-d": (AO, "3,5-位两个等价 Ar-OCH3", "-OCH3"), "H-e": (AO, "4-位 Ar-OCH3", "-OCH3"), "H-f": CHF_ME}
C["NMR-167"] = {
    "H-a": (AR, "芳氢", "Ar-H"), "H-b": (AR, "芳氢 (3H)", "Ar-H"),
    "H-c": (AO, "缩酮甲氧基之一（与 CF2 的 F 有小的远程偶合，呈 d）", "-OCH3"),
    "H-d": (AO, "缩酮甲氧基之另一", "-OCH3"),
    "H-e": (EA, "叔醇 -OH（按同类 NMR-098/122 推定），遇 D₂O 消失", "-OH"),
    "H-f": (YN, "末端炔氢 -C≡C-H", "-C≡C-H"),
}
C["NMR-168"] = {
    "H-a": (AR, "酯氧邻位 2H", "Ar-H"), "H-b": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-c": CHF, "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-e": (AL, "CHF 与叔丁基之间的 CH2", "-CH2-"), "H-f": (AL, "叔丁基", "-C(CH3)3"),
}
aryl_ketone("NMR-169", ("H-a", "H-b", "H-c", "H-d", "H-e", "H-f"), ("羰基邻位 2H", "氰基邻位 2H"))
C["NMR-170"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "苯甲酰基对位 1H", "Ar-H"), "H-c": (AR, "苯甲酰基间位 2H", "Ar-H"),
    "H-d": (AR, "二甲氧基苯环 H-4（dd）", "Ar-H"), "H-e": (AR, "二甲氧基苯环 H-3 与 H-6", "Ar-H"),
    "H-f": (AO, "5-位 Ar-OCH3（应为单峰；数据记为 d, J = 3.4 Hz，原因不明）", "-OCH3"),
    "H-g": (AO, "2-位 Ar-OCH3（羰基邻位；同样记为 d）", "-OCH3"),
}
C["NMR-171"] = {
    "H-a": (AR, "酯羰基邻位 2H", "Ar-H"), "H-b": (AR, "氟邻位 2H", "Ar-H"),
    "H-c": (AO, "酯氧亚甲基 -C(=O)O-CH2-", "-OCH2-"),
    "H-d": (AL, "O-CH2-CH2 与环己基 CH2 (6H)", "-CH2-"), "H-e": (AL, "环己基次甲基", "-CH<"),
    "H-f": (AL, "环己基 CH2 (4H)", "-CH2-"), "H-g": (AL, "环己基 CH2 (2H)", "-CH2-"),
}
C["NMR-172"] = {
    "H-a": (AR, "萘环芳氢 (3H)", "Ar-H"), "H-b": (AR, "萘环 H-1（单峰）", "Ar-H"), "H-c": (AR, "萘环芳氢 (2H)", "Ar-H"),
    "H-d": (AR, "萘环 H-3（dd）", "Ar-H"), "H-e": (AO, "炔酸甲酯 -COOCH3", "-OCH3"),
    "H-f": (BZ, "苄位 Ar-CH2-", "Ar-CH2-"), "H-g": (AL, "炔丙位 -CH2-C≡C-（不是羰基 α-位）", "-CH2-C≡"),
}
C["NMR-173"] = {
    "H-a": (AR, "酯羰基邻位 2H", "Ar-H"), "H-b": (AR, "乙基邻位 2H", "Ar-H"),
    "H-c": (AR, "邻甲苯氧基芳氢 (2H)", "Ar-H"), "H-d": (AR, "邻甲苯氧基芳氢 (2H)", "Ar-H"),
    "H-e": (BZ, "苄位 Ar-CH2CH3", "Ar-CH2-"), "H-f": (BZ, "邻甲苯基 Ar-CH3（不是羰基 α-位）", "Ar-CH3"),
    "H-g": (AL, "乙基甲基", "-CH3"),
}
C["NMR-174"] = {
    "H-a": (AR, "苯甲酰基芳氢 (2H)", "Ar-H"), "H-b": (AR, "苯甲酰基芳氢 (3H)", "Ar-H"),
    "H-c": (AR, "N-芳基芳氢 (2H)", "Ar-H"), "H-d": (AR, "N-芳基芳氢 (2H)；顺式排列的两个苯环互相屏蔽，芳氢整体偏高场", "Ar-H"),
    "H-e": (AN, "酰胺 N-CH3", "N-CH3"), "H-f": (BZ, "苄位 Ar-CH2CH3", "Ar-CH2-"), "H-g": (AL, "乙基甲基", "-CH3"),
}
C["NMR-175"] = {
    "H-a": (AR, "羰基邻位 2H", "Ar-H"), "H-b": (AR, "苄基苯环 5H", "C6H5-"), "H-c": (AR, "乙基邻位 2H", "Ar-H"),
    "H-d": (ED, "仲酰胺 N-H，遇 D₂O 消失", "-C(=O)NH-"),
    "H-e": (AN, "N-CH2-Ph（与 N-H 偶合呈 d）", "-NH-CH2-Ph"),
    "H-f": (BZ, "苄位 Ar-CH2CH3", "Ar-CH2-"), "H-g": (AL, "乙基甲基", "-CH3"),
}
C["NMR-176"] = {
    "H-a": (AR, "萘环 H-1（酯基邻位，单峰）", "Ar-H"), "H-b": (AR, "萘环 H-3", "Ar-H"), "H-c": (AR, "萘环芳氢", "Ar-H"),
    "H-d": (AR, "萘环芳氢 (2H)", "Ar-H"), "H-e": (AR, "萘环芳氢 (2H)", "Ar-H"),
    "H-f": (AO, "新戊酯 -C(=O)O-CH2-C(CH3)3（相邻季碳无氢，呈单峰）", "-OCH2-"),
    "H-g": (AL, "叔丁基", "-C(CH3)3"),
}
aryl_ketone("NMR-177", ("H-a", "H-b", "H-d", "H-e", "H-f", "H-g"), ("羰基邻位 2H", "甲氧基邻位 2H"),
            {"H-c": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3")})
bzx("NMR-178", "H-d", "H-c", "H-e", {"H-a": "H-6（氯与硝基之间；按硝基邻位更低场推定）", "H-b": "H-4（与 H-6 间位偶合 2.0 Hz）"})
C["NMR-179"] = {
    "H-a": (AR, "呋喃 α-H（O 邻位）", "呋喃 C-H"),
    "H-b": (AR, "呋喃 β-H（不是烯氢；呋喃 β-H 典型位移约 6.3 ppm）", "呋喃 C-H"),
    "H-c": (AS, "大致归属：二噻烷 S-CH2 的一部分", "-S-CH2-"),
    "H-d": (AS, "大致归属：二噻烷 S-CH2 与呋喃环上的 Ar-CH2、环戊酮 α-CH2 部分重叠 (6H)", "-S-CH2- / -CH2-"),
    "H-e": (AC, "大致归属：环戊酮 α-CH2 与其他环 CH2 (7H)", "-CH2-C(=O)-"),
    "H-f": (AL, "大致归属：二噻烷 5-位 CH2 中的一个氢", "-CH2-"),
}
bzx("NMR-180", "H-f", "H-e", "H-g", {"H-a": "萘并噁唑 H-4/H-9 之一（单峰）", "H-b": "萘环芳氢 (2H)", "H-c": "萘并噁唑 H-4/H-9 之另一（单峰）",
                                    "H-d": "萘环芳氢 (2H)"}, c6d6=False)
C["NMR-181"] = {
    "H-a": (AR, "香豆素 H-5", "Ar-H"), "H-b": (AR, "香豆素 H-6 与 H-8", "Ar-H"),
    "H-c": (ALK, "香豆素 H-3（α,β-不饱和内酯的 α-烯氢，与 4-CH3 远程偶合）", "=CH-C(=O)O-"),
    "H-d": (AO, "芳氧基亚甲基 Ar-O-CH2-", "-OCH2-"),
    "H-e": (BZ, "4-位甲基：连在与苯环共轭的 C=C 上（与 H-3 有 ⁴J = 1.2 Hz）", "CH3-C="),
    "H-f": (AL, "-CH2-CBr（不是羰基 α-位）", "-CH2-"), "H-g": (AL, "C(CH3)2Br 两个等价甲基", "-C(CH3)2Br"),
}
C["NMR-183"] = {
    "H-a": (AR, "炔基邻位 2H", "Ar-H"), "H-b": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-c": (AO, "丁烯酸内酯环 O-CH2（不是烯氢）", "环 -OCH2-C="), "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-e": (AL, "丙基的烯丙位 CH2（不是羰基 α-位）", "=C-CH2-"), "H-f": (AL, "丙基中间 CH2", "-CH2-"), "H-g": (AL, "丙基甲基", "-CH3"),
}
C["NMR-184"] = {
    "H-a": (AR, "H-2/H-6（芳氧基邻位）", "Ar-H"), "H-b": (AO, "芳氧基亚甲基 Ar-O-CH2-", "-OCH2-"),
    "H-c": (BZ, "两个等价的 Ar-CH3", "Ar-CH3"), "H-d": (AL, "O-CH2-CH2 与 CH2-CBr (4H)", "-CH2-"),
    "H-e": (AL, "C(CH3)2Br 两个等价甲基", "-C(CH3)2Br"), "H-f": (AL, "链上 CH2", "-CH2-"), "H-g": (AL, "链上 CH2", "-CH2-"),
}
C["NMR-185"] = {
    "H-a": (AR, "苯甲酰基邻位 2H", "Ar-H"), "H-b": (AR, "苯甲酰基对位 1H", "Ar-H"),
    "H-c": (AR, "苯甲酰基间位 2H 与 1 个芳氢重叠", "Ar-H"), "H-d": (AR, "三取代苯环芳氢 (2H)", "Ar-H"),
    "H-e": (AO, "芳香甲氧基 Ar-OCH3（夹在两个取代基之间，扭出共轭面，略偏高场）", "-OCH3"),
    "H-f": (BZ, "异丙基次甲基 Ar-CH(CH3)2：苄位，邻位甲氧基使其进一步去屏蔽（不连氧）", "Ar-CH(CH3)2"),
    "H-g": (AL, "异丙基两个等价甲基", "-CH(CH3)2"),
}
C["NMR-186"] = {
    "H-a": (AR, "联苯：苯氧环 H-3/H-5 与末端苯环邻位 2H 重叠 (4H)", "Ar-H"), "H-b": (AR, "末端苯环间位 2H", "Ar-H"),
    "H-c": (AR, "末端苯环对位 1H", "Ar-H"), "H-d": (AR, "苯氧环 H-2/H-6（O 邻位）", "Ar-H"),
    "H-e": (AO, "芳氧基亚甲基 Ar-O-CH2-", "-OCH2-"),
    "H-f": (AL, "-CH2-CBr（不是羰基 α-位）", "-CH2-"), "H-g": (AL, "C(CH3)2Br 两个等价甲基", "-C(CH3)2Br"),
}
C["NMR-187"] = {
    "H-a": (AR, "酯羰基邻位 2H", "Ar-H"), "H-b": (AR, "乙基邻位 2H", "Ar-H"),
    "H-c": (AO, "仲烷基酯 -C(=O)O-CH(CH3)-（不是烯氢）", "-OCH<"),
    "H-d": (BZ, "苄位 Ar-CH2CH3", "Ar-CH2-"), "H-e": (AL, "O-CH 相邻的 CH2", "-CH2-"),
    "H-f": (AL, "O-CH(CH3) 甲基、4 个 CH2 与乙基甲基重叠 (14H)", "-CH2- / -CH3"), "H-g": (AL, "己基末端甲基", "-CH3"),
}
aryl_ketone("NMR-188", ("H-a", "H-b", "H-d", "H-e", "H-f", "H-g"), ("羰基邻位 2H", "异丙基邻位 2H"),
            {"H-c": (BZ, "异丙基次甲基 Ar-CH(CH3)2", "Ar-CH<"),
             "H-f": (AL, "异丙基两个甲基 (6H) 与 4 个 CH2 (8H) 重叠", "-CH3 / -CH2-")})
C["NMR-190"] = {
    "H-a": NH, "H-b": (AR, "苯基邻位 2H", "Ar-H"),
    "H-c": (AR, "N-芳基邻位 2H 与苯基间位 + 对位 3H 重叠 (5H)", "Ar-H"),
    "H-d": (AR, "甲氧基邻位 2H 与烯氢 =CH-Ph 重叠（烯氢应为 d，³J_HF 约 35–40 Hz）", "Ar-H / =CH-"),
    "H-e": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
}
C["NMR-191"] = {
    "H-a": (AR, "酯羰基邻位 2H", "Ar-H"), "H-b": (AR, "氟邻位 2H", "Ar-H"),
    "H-c": (AR, "苯并二氧戊环芳氢", "Ar-H"), "H-d": (AR, "苯并二氧戊环芳氢 (2H)", "Ar-H"),
    "H-e": (AO, "亚甲二氧基 O-CH2-O（不是烯氢）", "-OCH2O-"),
    "H-f": (AO, "苄酯 -C(=O)O-CH2-Ar（不是烯氢）", "-OCH2Ar"),
}
C["NMR-192"] = {
    "H-a": NH, "H-b": (AR, "酰胺基邻位 2H", "Ar-H"), "H-c": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-d": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-e": (AL, "烯丙位 CH2（连在 C=CF2 上，与 F 远程偶合；不是羰基 α-位）", "=C-CH2-"),
    "H-f": (AL, "叔丁基", "-C(CH3)3"),
}
C["NMR-194"] = {
    "H-a": (AR, "萘环 H-1（偶氮基邻位，单峰）", "Ar-H"), "H-b": (AR, "芳氢 (2H)", "Ar-H"), "H-c": (AR, "芳氢 (2H)", "Ar-H"),
    "H-d": (AR, "芳氢 (2H)", "Ar-H"), "H-e": (AR, "芳氢 (3H)", "Ar-H"), "H-f": (AR, "苯甲酰基间位 2H", "Ar-H"),
}
C["NMR-195"] = {"H-a": NH, "H-b": (AR, "H-2/H-6（间位偶合）", "Ar-H"), "H-c": (AR, "H-4（两个叔丁基之间）", "Ar-H"),
                "H-d": FA_T, "H-e": FA_C, "H-f": (AL, "两个等价叔丁基 (18H)", "-C(CH3)3")}
C["NMR-196"] = {"H-a": NH_F, "H-b": (AR, "H-2/H-6（间位偶合）", "Ar-H"), "H-c": (AR, "H-4（两个叔丁基之间）", "Ar-H"),
                "H-d": CHF, "H-e": CHF_ME, "H-f": (AL, "两个等价叔丁基 (18H)", "-C(CH3)3")}
C["NMR-197"] = {
    "H-a": (AR, "磺酰基邻位 2H", "Ar-H"), "H-b": (AR, "甲基邻位 2H", "Ar-H"),
    "H-c": (AO, "磺酸酯 -SO2-O-CH2-", "-OCH2-"), "H-d": (BZ, "对甲苯磺酰基 Ar-CH3（不是羰基 α-位）", "Ar-CH3"),
    "H-e": (AL, "C(CH3)2Br 两个甲基 (6H) 与 2 个 CH2 (4H) 重叠", "-CH3 / -CH2-"),
    "H-f": (AL, "链上 CH2", "-CH2-"), "H-g": (AL, "链上 CH2", "-CH2-"),
}
C["NMR-198"] = {
    "H-a": NH, "H-b": (AR, "苄基苯环 5H 与 N-芳基邻位 2H 重叠 (7H)", "Ar-H"), "H-c": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-d": CHF, "H-e": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-f": (BZ, "苄位 CH2 中的一个氢（邻碳 CHF 是手性中心，两个氢非对映异位；不连氧）", "Ph-CH2-"),
    "H-g": (BZ, "苄位 CH2 中的另一个氢", "Ph-CH2-"),
}
C["NMR-199"] = {
    "H-a": (AR, "芳氢", "Ar-H"), "H-b": (AR, "芳氢 (5H)", "Ar-H"), "H-c": (AR, "芳氢（d, J = 8.5 Hz）", "Ar-H"),
    "H-d": (ALK, "三取代烯氢 Ar-CH=C(CH3)2", "Ar-CH="),
    "H-e": (AL, "三组甲基之一：烯基上的两个甲基（处于双键顺/反位而不等价）与丙炔基甲基，具体对应不能仅凭本数据确定", "-CH3"),
    "H-f": (AL, "三组甲基之一（同上）", "-CH3"), "H-g": (AL, "三组甲基之一（同上）", "-CH3"),
}
C["NMR-200"] = {
    "H-a": (AR, "炔基邻位芳氢", "Ar-H"), "H-b": (AR, "芳氢 (4H)", "Ar-H"), "H-c": (AR, "甲氧基邻位 2H", "Ar-H"),
    "H-d": (ALK, "三取代烯氢 Ar-CH=C(CH3)2", "Ar-CH="), "H-e": (AO, "芳香甲氧基 Ar-OCH3", "-OCH3"),
    "H-f": (YN, "芳基末端炔氢 Ar-C≡C-H（不是羰基 α-位）", "-C≡C-H"),
    "H-g": (AL, "烯基上的两个甲基 (6H，重叠)", "=C(CH3)2"),
}
