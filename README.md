---
title: ChemReverse 氢语者
emoji: 🧪
colorFrom: cyan
colorTo: indigo
sdk: docker
app_port: 7860
---

# ChemReverse · AI 个性化核磁共振氢谱（¹H NMR）学习系统

ChemReverse 是一个面向大学化学专业学生的自适应 ¹H NMR 教学辅助平台。它将**确定性化学规则验证（RDKit）**、**过程级错误诊断**、**可解释知识掌握度估计**、**前置依赖感知的自适应出题引擎**与 **AI 私人导师（Gemini API + 本地教学回退引擎）**结合在完整的学习闭环中。

## 核心能力（Phase 1 MVP）

1. **交互式 ¹H NMR 谱图解谜（CASE）**
   - 严格遵循 NMR 习惯（高 ppm 在左，低 ppm 在右）的 SVG 交互式谱图。
   - 基于洛伦兹线型与帕斯卡峰强比实时绘制多重峰（`s / d / t / q / sept`），支持点击选峰、局部放大、积分显示与偶合关系高亮。
   - 10 道覆盖 Level 1–5 的核心教学案例（所有谱图均明确标注为 `simulated_pedagogical` 教学模拟谱图，分子式与总氢积分均经 RDKit 校验）。
2. **AI 私人导师（AI Personal Tutor）**
   - 4 级循序渐进提示阶梯（观察谱图 → 核心知识点 → 分析方向 → 完整讲解），前 3 级严禁直接剧透答案。
   - 过程级错误诊断，区分**偶发失误 (`slip`)** 与 **持续性知识漏洞 (`recurring_gap`)**，并自动捕捉典型有机波谱概念混淆（如将自身积分误作 `n+1` 规则中的邻碳氢数）。
   - 支持 Gemini API（通过 `.env` 配置 `GEMINI_API_KEY`），未配置或网络异常时无缝回退至本地教学规则引擎。
3. **AI 自适应出题引擎（Adaptive Question Engine）**
   - 初始 4 题能力诊断，快速初始化 10 项核心 ¹H NMR 知识点画像。
   - 掌握度综合评估正确率、连续错误、提示依赖度与信心度，并结合前置依赖与间隔复习自动推荐下一道最合适的案件。

## 快速启动

### 1. 配置环境变量（可选）
复制 `.env.example` 为 `.env`，填入 `GEMINI_API_KEY` 即可启用 Gemini 实时个性化讲解；不填亦可完整使用内置教学引擎。

### 2. 启动后端（FastAPI + SQLite + RDKit）
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 3. 启动前端（React + TypeScript + Vite + Tailwind）
```powershell
cd frontend
npm run dev
```

打开浏览器访问 `http://localhost:5173`。

### 4. 运行后端自动化测试
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 5. 运行前端自动化测试
```powershell
cd frontend
npm test
```
Vitest + Testing Library（jsdom）：API 客户端的令牌发送、本地档案存储、富文本渲染、闪电战题库、新手引导，以及解谱页、教师端、建档/恢复码登录三条关键流程。

### 账号、班级与教师端（2026-12-17）
- 新建的学生档案自动加密：服务器只保存令牌的哈希，浏览器记住令牌；换设备时在顶栏钥匙图标输入**恢复码**（`CR-XXXX-XXXX-XXXX-XXXX`）。早期创建的档案仍然开放，可在「知识画像」页一键加密；三个演示档案始终开放。
- 老师在「教师端」创建班级，得到**班级码**（发给学生）和**教师密钥**（自己保存，用来打开班级学情）。教师端只显示做题统计、知识点掌握与易错题，不显示学生的推理文字和 AI 导师对话。
- 全部是新增数据表（`student_credentials`、`classrooms`、`classroom_members`），启动时 `create_all` 自动建表，现有数据库不需要迁移。

### 实验题化合物名称
`backend/scripts/fetch_pubchem_names.py` 用 RDKit 计算 InChIKey，到 PubChem 按完整 InChIKey 精确匹配，取 PubChem 的 IUPAC 名称和 CID，结果存在 `backend/app/data/compound_names_pubchem.json`，建库时叠加到实验题上（只在解出后显示）。PubChem 未收录的分子保留原占位名。
