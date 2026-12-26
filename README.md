# ChemReverse（氢语者）· AI 个性化核磁共振氢谱（¹H NMR）学习平台

> **在线体验（Live Demo）**：👉 **https://chemreverse.onrender.com**
>
> 服务运行在 Render 免费容器上，数据保存在 Neon PostgreSQL。长时间无人访问后，首次加载可能需要等待容器唤醒。

ChemReverse 是一个面向大学化学及相关专业学生的 **¹H NMR 自适应学习与交互解谱平台**。它将 **确定性化学规则验证（RDKit）**、**量子自旋哈密顿裂分模拟**、**过程级错误诊断**、**前置依赖感知的自适应出题引擎** 与 **AI 私人导师（支持 Gemini / DeepSeek / 通义千问等 OpenAI 兼容模型）** 整合进完整的学习闭环中。

---

## 核心特性

1. **1,010 道在用题，含 970 道文献实验题与 40 道教学模拟题**
   - 实验谱按 NMRexp 文献峰表重绘。可在复盘时查看 DOI。10 道旧题的来源未注明频率，其中 EXP-23 还缺溶剂。页面标出缺失信息，绘图参考频率仅用于可视化。
   - 405 道实验题可对照同一来源记录的 ¹³C 位移棒图。等高竖线只表示位置，不能用来读积分或相对强度。
   - 745 道在用 ADV 题各有 3 个经 RDKit 校验的同分子式结构异构体干扰项。推断偶合时，两侧 J 差不得超过 0.35 Hz，含氢重原子间图距离最多为 2。距离为 2 时，两个 J 都须不超过 3 Hz。
   - [标注一致性审计](AUDIT_nmrexp_2026-12-14.md)覆盖所有在用题。通过自动检查仍可能存在不同的合理归属，单靠氢谱也未必能唯一确定立体构型。复盘时可标记整题或单个峰组存疑。
   - 通过 [fetch_pubchem_names.py](backend/scripts/fetch_pubchem_names.py) 按精确 InChIKey 同步 PubChem IUPAC 正式命名与 CID（解谱前严格隐藏防剧透，解出后展示并附 PubChem 链接）。

2. **左图右题双栏式交互解谱 + 量子哈密顿精细裂分**
   - 桌面端左侧常驻交互谱图，高 ppm 在左，支持滚轮、框选、双指缩放和积分曲线。可用的 D₂O 交换演示只隐藏标注明确的整组信号，不模拟邻峰的裂分变化。右侧支持匿名候选结构卡片、JSME 手绘和 SMILES 输入。
   - **量子哈密顿裂分与实战盲看**：主谱接入精确自旋哈密顿对角化求解器（AB / ABX 屋顶效应）与 **高分辨局部裂分放大窗（裂分镜）**；默认隐藏谱图上的文字裂分与 J 值。复盘前，五重及以上和复杂裂分显示为 `m`。普通练习可按需展开这类峰的 J 值，无尽盲解只显示谱线。
   - 解出本题或查看四级讲解后，点击含氢原子可联动谱峰、归属说明与裂分树。同一原子对应多组信号时可重复点击或使用回车、空格键切换。实验峰表与教学推断分开展示。

3. **AI 私人导师与自适应出题引擎**
   - [普通练习的计分与订正](PRACTICE.md)分开记录结构是否通过和学生实际展示的技能。只靠分子式选对卡片也能过关，同一道题的同一知识点最多计入掌握度一次。查看完整讲解或解锁答案后仍能订正，掌握度保持不变。
   - 40 道教学模拟谱各有一道可跳过的读谱小题。点「回看」能定位到对应峰组及笔记栏。只有核对过的一阶模拟峰会辅助数线。实验题的位移环境和偶合伙伴推断只作笔记。12 个知识点各配一门微课和两道自测。
   - **4 级防剧透提示阶梯**（观察谱图 → 核心知识点 → 分析方向 → 完整讲解），前 3 级严禁泄露答案与来源信息。
   - **6 题分级初始诊断** + **12 项本科 ¹H NMR 知识点画像**，区分偶发失误 (`slip`) 与持续性漏洞 (`recurring_gap`)，结合前置依赖与间隔复习动态推题，并提供 1 分钟薄弱点微课。
   - 化学对错永远由 **RDKit 确定性判定**，大模型仅负责教学推理与自然语言辅导。
   - [立体化学判分](STEREO_GRADING.md)按题目所给证据区分绝对构型与双键构型。普通练习中，254 道单中心题允许省略 R/S 或画任一对映体，19 道有成对烯氢证据的题要求判断 E/Z。另有 62 道题的部分立体标注待核，若仅此处不同，首次提交不计对错，可保留原图并选择「只评连接方式」。三组有重叠，共 331 道不同的题。

4. **实验室趣味模块、恢复码账号与教师端**
   - **无尽盲解**从 L4–L5+ 中随机出题，默认手绘，允许改用 SMILES。答错结束连胜，离开可续题。系统记录个人最佳、匿名 Top 10 和专属成就。[题目风险筛查](backend/scripts/audit_answer_ambiguity.py)会排除已知立体化学歧义、条件缺失等题目。
   - **量子模拟沙盒**可调节 2–4 个自旋的相对化学位移、带符号的 J、仪器频率与线宽，观察谱线变化。沙盒只生成教学模拟谱。实验室另有 60 秒闪电战和专项自旋体系练习。
   - **恢复码加密档案**：新建学生档案自动加密（服务端仅存哈希），支持恢复码（`CR-XXXX-XXXX-XXXX-XXXX`）跨设备找回；三个演示档案始终开放。
   - **轻量教师端**：支持创建班级码、查看班级学情与薄弱点统计（不展示学生私密对话）、关闭/重开加入、重置学生恢复码及轮换教师密钥；接口内置 IP 频控防暴力枚举。

---

## 本地开发与测试

### 1. 环境变量配置（可选）
复制 `.env.example` 为 `.env`，按需配置大模型（不配也可直接运行内置教学规则引擎）：
- **Gemini**：`GEMINI_API_KEY`（可选 `GEMINI_MODEL=gemini-2.5-flash`）
- **OpenAI 兼容（DeepSeek / 通义千问等）** 需要同时配置 `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`OPENAI_MODEL`。没有完整可用的模型配置时使用教学规则。详见[部署说明](DEPLOY.md)。
- **数据库**：默认使用本地 SQLite；生产环境设置 `DATABASE_URL` 指向 PostgreSQL（部署指南见 [DEPLOY.md](DEPLOY.md)）。

### 2. 启动后端（FastAPI + RDKit）
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 3. 启动前端（React + TypeScript + Vite + Tailwind）
```powershell
cd frontend
npm ci
npm run dev
```
本地开发访问 `http://localhost:5173`。

### 4. 运行自动化测试
```powershell
# 后端测试（pytest，含 RDKit 校验、防剧透、来源追溯与账号安全）
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/refine_nmrexp_snapshot.py --check
.\.venv\Scripts\python.exe scripts/audit_nmrexp_assignments.py --check
.\.venv\Scripts\python.exe scripts/audit_answer_ambiguity.py --check

# 前端测试与生产构建（Vitest + Testing Library + Vite）
cd ../frontend
npm test
npm run build
```

### 5. 持续集成（GitHub Actions）
[.github/workflows/ci.yml](.github/workflows/ci.yml) 在每次推送与 PR 时自动在 **PostgreSQL 16** 上运行全量后端 `pytest` 与实验快照科学审计，并运行前端 `npm ci`、`npm run build`、`npm test`。
