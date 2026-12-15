# NMRexp 实验题标注一致性审计（2026-12-14）

由 `backend/scripts/audit_nmrexp_assignments.py` 自动生成，**只读，不修改数据**。
列出的是确定性规则发现的内部不一致，需要化学老师逐条核对原始文献后再改 `nmrexp_imported.json`。

- 实验题总数：229
- 有至少一条提示的题：9
- 按检查项统计：CAT 1 条，INT 1 条，J 9 条

检查项说明：

- **J**：裂分类型与列出的 J 值个数不符（如 `dd` 只有 1 个 J）。
- **CPL**：偶合对象不互相对应，或两者没有相同的 J 值。注意：偶合对象原本就是按 J 值自动推断的，学生作答时不计分。
- **INT**：积分无法由分子中各原子上的氢组合得到（CH3 必须整组 3H；CH2、NH2 允许拆成 1H + 1H；旋转受阻与非对映异位已考虑）。出现这条通常说明目标结构与谱图不符，是最需要优先核对的一类。
- 2026-12-14 化学审查已对原先 CAT 提示的 35 道题逐峰归属（`app/data/nmrexp_curation_2026-12-14.json`），并下架 EXP-15、NMR-017。
- **J** 项为原始数据只列出部分 J 值（如 dd 只给 1 个），属于来源数据的不完整，审查未改动实验数值。
- **CAT**：位移类别需要的结构特征在分子里不存在（如无氧分子标成“连氧 α-位”）。这些类别是导入时按 ppm 阈值生成的，解题后会显示给学生，判分已改为按 ppm 区间，不受影响。

| 题号 | 目标 SMILES | 提示 |
|---|---|---|
| EXP-15（已下架） | `CC(C)(C)CCC(=O)OC(C)(C)C` | INT integrations 2/2/4/2/12 cannot be formed from the molecule's H groups (structure vs. spectrum mismatch?) |
| NMR-006 | `c1cc(C2SCCS2)cs1` | J  H-b δ7.18 'dd' lists 1 J value(s) |
| NMR-016 | `CC1(c2ccsc2)SCCS1` | J  H-a δ7.34 'dd' lists 1 J value(s)<br>J  H-b δ7.26 'dd' lists 1 J value(s)<br>J  H-c δ7.24 'dd' lists 1 J value(s) |
| NMR-017（已下架） | `OC12CC3CC(CC(C3)C1)C2` | CAT H-a δ2.52 labelled 'alpha_carbonyl' but the molecule lacks a C=O / C=N / nitrile or aromatic ring |
| NMR-105 | `C=C(c1ccccc1)c1ccccc1O` | J  H-c δ7.13 'dd' lists 1 J value(s) |
| NMR-126 | `C=C(c1ccc(Cl)cc1)c1ccccc1O` | J  H-b δ7.09 'dd' lists 1 J value(s) |
| NMR-131 | `CCC=C(C(=O)OC)c1cc(F)ccc1O` | J  H-c δ6.72 'dd' lists 1 J value(s) |
| NMR-139 | `C=C(c1ccccc1)c1ccc(Br)cc1O` | J  H-c δ7.07 'dd' lists 1 J value(s) |
| NMR-140 | `C=C(c1ccccc1)c1c(O)cccc1Br` | J  H-d δ6.97 'dd' lists 1 J value(s) |
