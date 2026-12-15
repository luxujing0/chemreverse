# NMRexp 实验题标注一致性审计（2026-12-14）

由 `backend/scripts/audit_nmrexp_assignments.py` 自动生成，**只读，不修改数据**。
列出的是确定性规则发现的内部不一致，需要化学老师逐条核对原始文献后再改 `nmrexp_imported.json`。

- 实验题总数：229
- 有至少一条提示的题：37
- 按检查项统计：CAT 37 条，INT 1 条，J 9 条

检查项说明：

- **J**：裂分类型与列出的 J 值个数不符（如 `dd` 只有 1 个 J）。
- **CPL**：偶合对象不互相对应，或两者没有相同的 J 值。注意：偶合对象原本就是按 J 值自动推断的，学生作答时不计分。
- **INT**：积分无法由分子中各原子上的氢组合得到（CH3 必须整组 3H；CH2、NH2 允许拆成 1H + 1H；旋转受阻与非对映异位已考虑）。出现这条通常说明目标结构与谱图不符，是最需要优先核对的一类。
- **CAT**：位移类别需要的结构特征在分子里不存在（如无氧分子标成“连氧 α-位”）。这些类别是导入时按 ppm 阈值生成的，解题后会显示给学生，判分已改为按 ppm 区间，不受影响。

| 题号 | 目标 SMILES | 提示 |
|---|---|---|
| EXP-01 | `C=CCSCCO` | CAT H-d δ3.15 labelled 'alpha_carbonyl' but the molecule lacks a C=O / C=N / nitrile or aromatic ring<br>CAT H-e δ2.70 labelled 'alpha_carbonyl' but the molecule lacks a C=O / C=N / nitrile or aromatic ring |
| EXP-04 | `N/C(=C\[N+](=O)[O-])C1CC1` | CAT H-b δ8.45 labelled 'aromatic' but the molecule lacks an aromatic ring<br>CAT H-c δ6.51 labelled 'aromatic' but the molecule lacks an aromatic ring |
| EXP-06 | `C1=CCc2cnccc2C1` | CAT H-f δ3.37 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| EXP-08 | `Cn1ccc2cc(F)ccc21` | CAT H-e δ3.76 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| EXP-10 | `C/C=C/Cc1cccc(Br)c1` | CAT H-e δ3.31 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| EXP-12 | `CC(C)(C)OC1C2C=CC1C=C2` | CAT H-a δ6.64 labelled 'aromatic' but the molecule lacks an aromatic ring<br>CAT H-b δ6.58 labelled 'aromatic' but the molecule lacks an aromatic ring |
| EXP-15 | `CC(C)(C)CCC(=O)OC(C)(C)C` | INT integrations 2/2/4/2/12 cannot be formed from the molecule's H groups (structure vs. spectrum mismatch?) |
| EXP-21 | `Cc1cc2c(cc1C)N(C)CCN2C` | CAT H-b δ3.28 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| NMR-001 | `CC(C)OC(=O)CBr` | CAT H-a δ5.00 labelled 'alkene' but the molecule lacks a C=C or aromatic/hetero C–H |
| NMR-004 | `CCCCC(CC)CCl` | CAT H-a δ3.50 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| NMR-006 | `c1cc(C2SCCS2)cs1` | J  H-b δ7.18 'dd' lists 1 J value(s)<br>CAT H-d δ3.44 labelled 'alpha_oxygen' but the molecule lacks an O atom<br>CAT H-e δ3.33 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| NMR-014 | `CC(=O)NOc1ccccc1` | CAT H-a δ11.66 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-016 | `CC1(c2ccsc2)SCCS1` | J  H-a δ7.34 'dd' lists 1 J value(s)<br>J  H-b δ7.26 'dd' lists 1 J value(s)<br>J  H-c δ7.24 'dd' lists 1 J value(s)<br>CAT H-d δ3.44 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| NMR-017 | `OC12CC3CC(CC(C3)C1)C2` | CAT H-a δ2.52 labelled 'alpha_carbonyl' but the molecule lacks a C=O / C=N / nitrile or aromatic ring |
| NMR-024 | `CC(=O)NOc1cccc(Br)c1` | CAT H-a δ11.76 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-025 | `CC(=O)NOc1ccc(F)cc1` | CAT H-a δ11.71 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-030 | `CC(=O)NOc1cccc(C)c1` | CAT H-a δ11.58 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-031 | `CC(=O)NOc1ccc(C)cc1` | CAT H-a δ11.60 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-032 | `CCCCC#CC(=O)OC(C)C` | CAT H-a δ5.08 labelled 'alkene' but the molecule lacks a C=C or aromatic/hetero C–H |
| NMR-033 | `Cc1ccc2c(=O)[nH]ccc2c1` | CAT H-a δ11.84 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-035 | `CC(=O)NOc1ccccc1C` | CAT H-a δ11.64 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-042 | `CC(=O)NOc1cc(Cl)cc(Cl)c1` | CAT H-a δ11.86 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-048 | `CCOC(=O)/C=C/C(=O)OCCO` | CAT H-a δ6.89 labelled 'aromatic' but the molecule lacks an aromatic ring |
| NMR-055 | `COc1ccc2cc[nH]c(=O)c2c1` | CAT H-a δ11.28 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-074 | `c1ccc2c(c1)CNCc1cnnn1-2` | CAT H-e δ4.03 labelled 'alpha_oxygen' but the molecule lacks an O atom<br>CAT H-f δ3.82 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| NMR-080 | `COC(=O)c1ccc(ONC(C)=O)cc1` | CAT H-a δ11.85 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-081 | `CC(=O)NOc1ccc(C(C)(C)C)cc1` | CAT H-a δ11.61 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-096 | `Brc1ccc2c(c1)CNCc1cnnn1-2` | CAT H-e δ4.06 labelled 'alpha_oxygen' but the molecule lacks an O atom<br>CAT H-f δ3.80 labelled 'alpha_oxygen' but the molecule lacks an O atom |
| NMR-105 | `C=C(c1ccccc1)c1ccccc1O` | J  H-c δ7.13 'dd' lists 1 J value(s) |
| NMR-126 | `C=C(c1ccc(Cl)cc1)c1ccccc1O` | J  H-b δ7.09 'dd' lists 1 J value(s) |
| NMR-131 | `CCC=C(C(=O)OC)c1cc(F)ccc1O` | J  H-c δ6.72 'dd' lists 1 J value(s) |
| NMR-139 | `C=C(c1ccccc1)c1ccc(Br)cc1O` | J  H-c δ7.07 'dd' lists 1 J value(s) |
| NMR-140 | `C=C(c1ccccc1)c1c(O)cccc1Br` | J  H-d δ6.97 'dd' lists 1 J value(s) |
| NMR-149 | `CC(=O)NOc1ccc(-c2ccccc2)cc1` | CAT H-a δ11.75 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-158 | `CC1(c2cnc3ccccc3n2)CCCCC1` | CAT H-a δ8.94 labelled 'formate_aldehyde' but the molecule lacks a C=O or chelated O–H |
| NMR-182 | `O=C(Nc1cccc2cccnc12)c1ccccc1` | CAT H-a δ10.74 labelled 'exchangeable_acid' but the molecule lacks a CO2H / SO3H / enol O–H |
| NMR-189 | `Cn1nc(-c2ccc(Cl)cc2)c(Br)c1-c1ccccc1` | CAT H-e δ3.85 labelled 'alpha_oxygen' but the molecule lacks an O atom |
