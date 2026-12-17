"""Curation batch 6 (2026-12-17): assignments revised after the dropped J values were
restored from the source text (see source_fixes.py).  Overrides earlier entries."""
from _cats import AR

BATCH = "2026-12-17 第 6 批（J 补全后复核）"
C = {
    # 3-substituted thiophene: J45 ≈ 5, J25 ≈ 3, J24 ≈ 1.3 Hz, so each dd identifies its proton.
    "NMR-006": {
        "H-a": (AR, "噻吩 H-2 与 H-5（2H 重叠）", "噻吩 C-H"),
        "H-b": (AR, "噻吩 H-4（dd：与 H-5 的 ³J = 4.8 Hz、与 H-2 的 ⁴J = 1.4 Hz）", "噻吩 C-H"),
        "H-c": ("alpha_sulfur", "1,3-二硫戊环 C-2 次甲基 S-CH(Ar)-S：两个硫与芳环共同去屏蔽至 5.72 ppm", "-S-CH-S-"),
        "H-d": ("alpha_sulfur", "二硫戊环 S-CH2-CH2-S（一侧）", "-S-CH2-"),
        "H-e": ("alpha_sulfur", "二硫戊环 S-CH2-CH2-S（另一侧）", "-S-CH2-"),
    },
    "NMR-016": {
        "H-a": (AR, "噻吩 H-2（dd：与 H-5 的 3.0 Hz、与 H-4 的 1.5 Hz，无 5 Hz 邻位偶合）", "噻吩 C-H"),
        "H-b": (AR, "噻吩 H-5（dd：与 H-4 的 5.0 Hz、与 H-2 的 2.9 Hz）", "噻吩 C-H"),
        "H-c": (AR, "噻吩 H-4（dd：与 H-5 的 5.0 Hz、与 H-2 的 1.5 Hz）", "噻吩 C-H"),
        "H-d": ("alpha_sulfur", "二硫戊环 S-CH2-CH2-S (4H)", "-S-CH2-"),
        "H-e": ("aliphatic", "季碳上的甲基：所连碳带两个硫和芳环（β 位），去屏蔽至 2.14 ppm", "-C(S)2-CH3"),
    },
    # Same ring pattern and shifts as NMR-105 (7.13 dd / 6.94 m 2H).
    "NMR-126": {
        "H-a": (AR, "4-氯苯基 4H 与苯酚环上羟基间位、烯基对位的芳氢重叠 (5H)", "Ar-H"),
        "H-b": (AR, "苯酚环上烯基邻位的芳氢（dd：邻位 7.5 Hz + 间位 1.3 Hz，与同系物 NMR-105 的 7.13 ppm 对应）", "Ar-H"),
        "H-c": (AR, "苯酚环上羟基邻位与羟基对位的两个芳氢（重叠）", "Ar-H"),
        "H-d": ("alkene", "末端 =CH2 的一个氢", "=CH2"),
        "H-e": ("alkene", "=CH2 的另一个氢", "=CH2"),
        "H-f": ("exchangeable_amide", "酚羟基 -OH（与同系物 NMR-105 的 5.16 ppm 对应），遇 D₂O 消失", "Ar-OH"),
    },
    # 4-fluoro-2-substituted phenol ring: the H between F and the alkenyl group shows
    # ³J_HF ≈ 9 Hz plus a meta H–H coupling of ≈ 3 Hz and no ortho H–H coupling.
    "NMR-131": {
        "H-a": ("alkene", "三取代烯氢 =CH-CH2CH3：与相邻 CH2 偶合呈三重峰 (J = 7.6 Hz)", "=CH-CH2-"),
        "H-b": (AR, "苯酚环上羟基邻位的芳氢与氟邻位、羟基间位的芳氢（重叠）", "Ar-H"),
        "H-c": (AR, "夹在氟与烯基之间的芳氢（dd：³J_HF = 8.8 Hz + 间位 ⁴J_HH = 3.0 Hz，没有邻位氢）", "Ar-H"),
        "H-d": ("exchangeable_amide", "酚羟基 -OH，遇 D₂O 消失", "Ar-OH"),
        "H-e": ("alpha_oxygen", "α,β-不饱和酯甲氧基 -COOCH3", "-OCH3"),
        "H-f": ("aliphatic", "烯丙位亚甲基 =CH-CH2-CH3：两侧共 4 个邻位氢，呈五重峰", "=CH-CH2-"),
        "H-g": ("aliphatic", "乙基末端甲基", "-CH3"),
    },
    "NMR-140": {
        "H-a": (AR, "苯基 5H", "C6H5-"),
        "H-b": (AR, "苯酚环芳氢（最可能为溴邻位氢）", "Ar-H"),
        "H-c": (AR, "苯酚环中间的芳氢（两个邻位氢，三重峰）", "Ar-H"),
        "H-d": (AR, "苯酚环芳氢（dd：邻位 8.1 Hz + 间位 1.0 Hz；按位移最可能为羟基邻位氢）", "Ar-H"),
        "H-e": ("alkene", "三个单峰之一：=CH2 两个氢与酚羟基不能仅凭本数据一一指认；按位移最可能为 =CH2 的一个氢", "=CH2"),
        "H-f": ("alkene", "三个单峰之一：=CH2 的另一个氢或酚羟基（与 H-g 可互换）", "=CH2"),
        "H-g": ("exchangeable_amide", "三个单峰之一：酚羟基或 =CH2 的另一个氢（与 H-f 可互换）", "Ar-OH"),
    },
}

# Peak lists replaced from cleaner records (source_fixes.RECORD_SWAP).
C["EXP-09"] = {
    "H-a": (AR, "苯环邻位 2H（与 C=N 共轭而去屏蔽）", "Ar-H"),
    "H-b": (AR, "苯环对位 1H", "Ar-H"),
    "H-c": (AR, "苯环间位 2H", "Ar-H"),
    "H-d": ("alpha_oxygen", "噁唑啉环 O-CH2", "-O-CH2-"),
    "H-e": ("alpha_nitrogen", "噁唑啉环 N-CH2（与 O-CH2 互相偶合，J = 9.5 Hz）", "=N-CH2-"),
}
C["NMR-015"] = {
    "H-a": (AR, "噻吩 H-3（dd：³J₃₄ = 3.8 Hz、⁴J₃₅ = 1.3 Hz；羰基邻位去屏蔽）", "噻吩 C-H"),
    "H-b": (AR, "噻吩 H-5（dd：³J₄₅ = 5.1 Hz、⁴J₃₅ = 1.3 Hz；S 邻位）", "噻吩 C-H"),
    "H-c": (AR, "噻吩 H-4（dd：与 H-5 的 5.1 Hz、与 H-3 的 3.8 Hz）", "噻吩 C-H"),
    "H-d": ("alpha_oxygen", "Weinreb 酰胺 N-OCH3", "N-OCH3"),
    "H-e": ("alpha_nitrogen", "Weinreb 酰胺 N-CH3", "N-CH3"),
}
