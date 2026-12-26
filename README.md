# ChemReverse（氢语者）· AI 个性化核磁共振氢谱（¹H NMR）学习平台

> **在线体验（Live Demo）**：👉 **https://chemreverse.onrender.com**
>
> *注：托管于 Render 免费容器 + Neon 永久免费 PostgreSQL；若长时间无人访问，首次打开可能需要等待 20–40 秒冷启动唤醒。*

ChemReverse 是一个面向大学化学及相关专业学生的 **¹H NMR 自适应学习与交互解谱平台**。它将 **确定性化学规则验证（RDKit）**、**量子自旋哈密顿裂分模拟**、**过程级错误诊断**、**前置依赖感知的自适应出题引擎** 与 **AI 私人导师（支持 Gemini / DeepSeek / 通义千问等 OpenAI 兼容模型）** 整合进完整的学习闭环中。

---

## 核心特性

1. **1,009 道严格校验题库（965 道真实文献实验谱 + 44 道教学基础谱）**
   - 真实实验谱均源自同行评审期刊（NMRexp，附可追溯文献 DOI、实测溶剂与磁场频率），与教学模拟谱严格分离，**绝不将 AI 模拟谱冒充实验谱**。
   - 覆盖 **Level 1–5+** 全难度梯度（最高 30 重原子、15 组峰，含 257 道手性分子与 411 道 `dd`/`ddd`/`dt`/`td` 精细裂分），每题均经 RDKit 总氢守恒、3 个同分子式结构异构体干扰项、分子图拓扑近程偶合距离过滤及 `audit_case`（CAT / INT / J）全项 0 告警核验。
   - 通过 [fetch_pubchem_names.py](backend/scripts/fetch_pubchem_names.py) 按精确 InChIKey 同步 PubChem IUPAC 正式命名与 CID（解谱前严格隐藏防剧透，解出后展示并附 PubChem 链接）。

2. **左图右题双栏式交互解谱 + 量子哈密顿精细裂分**
   - **左图右题双栏布局**：桌面端左侧常驻交互谱图（高 ppm 在左、低 ppm 在右，支持滚轮/框选/双指缩放、D₂O 重水振摇实验、位移参考带与积分曲线），右侧直接进行候选结构选择或 **2D 手绘盲解（JSME + SMILES 实时校验）**；逐峰笔记、片段 IHD 预算与裂分树收纳为可选折叠工具箱。
   - **量子哈密顿裂分与实战盲看**：主谱接入精确自旋哈密顿对角化求解器（AB / ABX 屋顶效应）与 **高分辨局部裂分放大窗（裂分镜）**；默认隐藏文字裂分与 J 值避免剧透，四重以上及复杂多重峰统一按真实习惯标为 `m`。
   - **解谱后交互式分子原子联动复盘**：由 RDKit 导出 2D 分子图与含氢重原子精确坐标，点击分子上任意氢原子组即可联动高亮左侧对应谱峰、在分子上高亮其偶合邻近氢，并聚焦展示该氢组的化学环境与裂分树。

3. **AI 私人导师与自适应出题引擎**
   - **4 级防剧透提示阶梯**（观察谱图 → 核心知识点 → 分析方向 → 完整讲解），前 3 级严禁泄露答案与来源信息。
   - **6 题分级初始诊断** + **12 项本科 ¹H NMR 知识点画像**，区分偶发失误 (`slip`) 与持续性漏洞 (`recurring_gap`)，结合前置依赖与间隔复习动态推题，并提供 1 分钟薄弱点微课。
   - 化学对错永远由 **RDKit 确定性判定**，大模型仅负责教学推理与自然语言辅导。

4. **实验室趣味模块、恢复码账号与教师端**
   - **实验室模块**：60 秒化学位移/裂分 **闪电战**、**精确量子自旋哈密顿模拟实验室**（AB/AX、AA'BB'/AA'XX' 实时交互调参挑战）、每日挑战、段位/连胜/成就系统。
   - **恢复码加密档案**：新建学生档案自动加密（服务端仅存哈希），支持恢复码（`CR-XXXX-XXXX-XXXX-XXXX`）跨设备找回；三个演示档案始终开放。
   - **轻量教师端**：支持创建班级码、查看班级学情与薄弱点统计（不展示学生私密对话）、关闭/重开加入、重置学生恢复码及轮换教师密钥；接口内置 IP 频控防暴力枚举。

---

## 本地开发与测试

### 1. 环境变量配置（可选）
复制 `.env.example` 为 `.env`，按需配置大模型（不配也可直接运行内置教学规则引擎）：
- **Gemini**：`GEMINI_API_KEY`（可选 `GEMINI_MODEL=gemini-2.5-flash`）
- **OpenAI 兼容（DeepSeek / 通义千问等）**：`OPENAI_API_KEY`、`OPENAI_BASE_URL`（默认 `https://api.deepseek.com/v1`）、`OPENAI_MODEL`（默认 `deepseek-chat`）
- **数据库**：默认使用本地 SQLite；生产环境设置 `DATABASE_URL` 指向 PostgreSQL（部署指南见 [DEPLOY.md](DEPLOY.md)）。

### 2. 启动后端（FastAPI + RDKit）
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 3. 启动前端（React + TypeScript + Vite + Tailwind）
```powershell
cd frontend
npm install
npm run dev
```
本地开发访问 `http://localhost:5173`。

### 4. 运行自动化测试
```powershell
# 后端测试（pytest，含 RDKit 校验、防剧透、来源追溯与账号安全）
cd backend
.\.venv\Scripts\python.exe -m pytest -q

# 前端测试与生产构建（Vitest + Testing Library + Vite）
cd frontend
npm test
npm run build
```

### 5. 持续集成（GitHub Actions）
[.github/workflows/ci.yml](.github/workflows/ci.yml) 在每次推送与 PR 时自动在 **PostgreSQL 16** 上运行全量后端 `pytest` 与实验快照科学审计，并运行前端 `npm ci`、`npm run build`、`npm test`。
