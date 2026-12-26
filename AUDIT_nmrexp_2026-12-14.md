# 氢谱题库标注一致性审计（2026-12-14 建立，2026-12-26 更新）

由 `backend/scripts/audit_nmrexp_assignments.py` 自动生成，**只读，不修改数据**。
检查范围包括基础题和导入快照。零告警只说明通过下列规则，逐峰归属与结构唯一性仍需人工复核。

- 在用 1,011 道，其中实验题 971 道、模拟题 40 道，告警 0 条。
- 归档实验题 12 道，告警 6 条。
- 含归档题的统计为 CAT 1 条，INT 2 条，J 3 条。
- 复核 EXP-17 与 EXP-20 后，全部在用实验题均已关联 DOI。10 道频率未注明，EXP-23 还缺溶剂。

检查项说明：

- **J**：裂分类型与列出的 J 值个数不符（如 `dd` 只有 1 个 J）。
- **CPL**：偶合对象不互相对应、两个信号都没有报告 J，或两者都报告了 J 却没有相同的值（±1.0 Hz）。2026-12-16 起偶合对象已依据结构核对（`coupling` 字段），剩下的提示是来源数据 J 值本身不一致或只在一侧报告，逐条说明见 REVIEW 第十六节；学生作答时不计分。
- **INT**：积分无法由分子中各原子上的氢组合得到（CH3 必须整组 3H；CH2、NH2 允许拆成 1H + 1H；旋转受阻与非对映异位已考虑）。出现这条通常说明目标结构与谱图不符，是最需要优先核对的一类。
- 2026-12-14 化学审查已对原先 CAT 提示的 35 道题逐峰归属（`app/data/nmrexp_curation_2026-12-14.json`），并下架 EXP-15、NMR-017。
- **J**：2026-12-16 版本的 9 条 J 提示经 2026-12-17 与 NMRexp 原文逐峰比对，并非来源不完整，而是旧解析器只读到第一个 J（`J = 7.5 Hz, 1.6 Hz`、`J = 5.0, J = 2.9 Hz` 等写法）；解析器已修复，7 道题的 9 个峰已按原文补全（`source_fixes.py`）。
- **CAT**：位移类别需要的结构特征在分子里不存在（如无氧分子标成“连氧 α-位”）。这些类别是导入时按 ppm 阈值生成的，解题后会显示给学生，判分已改为按 ppm 区间，不受影响。

| 题号 | 目标 SMILES | 提示 |
|---|---|---|
| EXP-15（已下架） | `CC(C)(C)CCC(=O)OC(C)(C)C` | INT integrations 2/2/4/2/12 cannot be formed from the molecule's H groups (structure vs. spectrum mismatch?) |
| NMR-017（已下架） | `OC12CC3CC(CC(C3)C1)C2` | CAT H-a δ2.52 labelled 'alpha_carbonyl' but the molecule lacks a C=O / C=N / nitrile or aromatic ring |
| ADV-010（已下架） | `CCOC(=O)c1c(C2CCCCC2)c2ccccc2c2ccccc12` | J  H-i δ2.00 'q' lists 2 J value(s) |
| ADV-107（已下架） | `Clc1ccc2nc(-c3ccccc3)cnc2c1` | J  H-e δ7.69 'dd' lists 1 J value(s) |
| ADV-519（已下架） | `Cn1cc(CCNC(=O)OC(C)(C)C)c2ccccc21` | INT integrations 1/1/1/1/1/1/2/3/2/2/1/6 cannot be formed from the molecule's H groups (structure vs. spectrum mismatch?) |
| ADV-675（已下架） | `CC1(CS(=O)(=O)c2ccccc2F)C(=O)n2c(nc3ccccc32)-c2ccccc21` | J  H-h δ7.08 'td' lists 3 J value(s) |

## ADV 原始记录复核（2026-12-22）

按 DOI 和 RDKit 规范结构匹配 [NMRexp](https://huggingface.co/datasets/structure-epflai/nmrexp) 的 `ml_ready/train`，行号从 0 开始。保留文献实验峰表与教学归属的区别。

- ADV-178（13118）原文 `6.72 (d, J = 3.2 Hz，1H)`，修复全角逗号造成的漏读。
- ADV-719（15557）原文 `7.58 (dt, 2H, J = 8.7 Hz, J = 8.7 Hz, 2.1 Hz)`，重复值只列一次。
- ADV-010（8033）、ADV-107（8571）、ADV-675（15188）的原文与表中异常一致，无法唯一修正，暂时下架。ADV-519 积分不匹配，暂时下架。
- ADV 配对要求两侧 J 值相差不超过 0.35 Hz。含氢重原子图距离为 0 或 1 时允许配对，图距离为 2 时要求对应的两个 J 值都不超过 3 Hz。位移和原子归属仍是教学推断。

## 旧题复核记录（2026-12-17）

2026-12-22 撤下以下前四题中双方没有共同 J 值支持的连线。NMR-173 的差值恰为 1.0 Hz，按原容差保留。所有实验读数保持不变。

- **EXP-01**：原始文献 DOI 10.1002/anie.201201409（500 MHz）峰表与本题逐峰一致；NMRexp 中没有同一化合物的其他记录。HO-CH2 记为 dd (7.3, 4.6 Hz) 而 S-CH2 为 t (6.0 Hz)，两者应互相偶合（³J ≈ 6 Hz）；这是原文的报告方式（HO-CH2 还可能与 OH 偶合），结构与位移无误，数值按原文保留。
- **EXP-23**：原始文献 DOI 10.1002/adsc.201000499（频率、溶剂均未注明）峰表一致；NMRexp 中没有其他记录。对位二取代苯两组 2H 的邻位 J 应相同（约 8.8 Hz），原文 9.0 / 5.7 Hz 不一致，5.7 Hz 很可能是原文笔误；两个 H–F 偶合（CH3-CF 22.8 Hz、CH3-C(=O) ⁴J 5.1 Hz）与结构相符。数值按原文保留。
- **NMR-018**：与原文一致，不是错误：噻吩 H-2 记为 d (3.2 Hz)，未分辨出与 H-4 的 ⁴J ≈ 1.4 Hz（H-4 一侧已报告 1.4 Hz）。
- **NMR-163**：与原文一致，不是错误：H-7 报告了与 H-4 的对位 ⁵J = 0.4 Hz，H-4 一侧未分辨；H-4 与 H-6 的间位 2.3 Hz 两侧一致。
- **NMR-173**：原文 DOI 10.1002/ajoc.201700681（250 MHz）峰表一致；NMRexp 中没有其他记录。对位二取代苯两组 2H 的邻位 J 应相同（约 8.2 Hz），原文 7.3 / 8.3 Hz 不一致，很可能是 250 MHz 下读数误差；位移与结构相符，数值按原文保留。
- **EXP-15、NMR-017**：已下架，恢复前需要核对原始文献。
