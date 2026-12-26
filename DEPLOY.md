# ChemReverse 云端部署指南（支持 `git push` 自动同步更新）

FastAPI 在同一个端口提供 React 前端和 `/api` 后端。启动时从本地快照同步题库，无需在线下载实验数据。

## 检查 Render 发布

合并到 `main` 后，检查 [健康接口](https://chemreverse.onrender.com/api/health) 的 `revision` 是否与合并提交的前 12 位一致。确认 `status` 为 `ok`、`rdkit_available` 为真、`database_backend` 为 `postgresql`。健康检查不调用模型。未设置 Render 提交信息的本地环境会返回空版本号。

服务首次启动会创建 `blind_streaks` 和 `spectrum_reports` 两张表。题库按题号同步，保留题目 ID 与学生历史。下架题会从学生入口和推荐中排除，旧库仍可保留对应历史记录。频率缺失时，既有非空整数字段以 0 存储，API 返回 `null`。

有数据库读取权限的维护者可按题号和峰组汇总复盘反馈。同一学生重复点击同一题、同一峰组只计一次，空标签代表整题。

```sql
SELECT c.code, COALESCE(NULLIF(r.signal_label, ''), '整题') AS scope,
       COUNT(*) AS reports, MAX(r.created_at) AS latest_utc
FROM spectrum_reports AS r
JOIN cases AS c ON c.id = r.case_id
GROUP BY c.code, r.signal_label
ORDER BY reports DESC, latest_utc DESC;
```

复核时先检查 DOI、文献读数和结构。旧题的教学原子编号保存在 `backend/app/data/review_atom_maps.json`，按原始 SMILES 的 RDKit 原子顺序记录。调整 SMILES 或峰组后须重新核对编号、积分和连线，不能用推断覆盖原始实验读数。

## Render 上的导师配置

在服务的 **Environment** 页设置下表对应的后端环境变量，保存后重新部署。密钥只填在服务端密钥栏。本地开发可将 `.env.example` 复制为 `.env`，不要把真实密钥放入前端、提交记录、浏览器 URL 或截图。

| 目标 | 设置 | 行为 |
|---|---|---|
| 仅教学规则 | 留空两项 API 密钥 | 不发送外部模型请求 |
| Gemini | `GEMINI_API_KEY`、`GEMINI_MODEL` | 模型未指定时默认使用 `gemini-2.5-flash` |
| OpenAI 兼容协议 | `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`OPENAI_MODEL` | 三项均需配置，支持提供 Chat Completions 接口的服务 |

**旧版本升级**  若之前仅填写了兼容协议的密钥，请按实际服务商补齐地址和模型。服务端不会自动选择 DeepSeek。地址需包含服务要求的版本前缀，例如 `https://api.deepseek.com/v1`。程序自动追加 `/chat/completions`。使用 HTTPS，地址中不要带账号密码、查询参数或片段。仅本机开发允许使用 HTTP 回环地址。

两个服务都配置时，优先使用 Gemini，失败后预算允许才会向兼容服务发送同一份提示。提示可能包含学生问题、近期错误、知识掌握情况和题目内容。请只配置获准处理这些数据的服务。每次外部请求都计入预算，默认每名学生每分钟 6 次、进程每分钟 60 次、每天 3,000 次，可通过 `.env.example` 中的 `LLM_*` 变量调整。

### 验证导师

1. 查看 `/api/health` 的 `llm_provider`，可取 `gemini`、`openai_compatible` 或 `pedagogical_rule_engine`。前两者会令 `llm_configured` 为真。旧字段 `gemini_configured` 和 `gemini_model` 仅反映 Gemini 配置。
2. 健康检查不会调用付费接口，也无法验证密钥权限或余额。需要确认真实连通性时，使用测试账号在导师页提问一次，查看该条答复的 `model_used`。
3. `pedagogical_rule_engine` 表示当前没有完整可用的配置。后缀 `_fallback` 表示上游失败或无可用回答，`_rate_limited` 表示调用预算不足。`+spoiler_guard` 表示防剧透检查将回答替换为教学底稿。模型不参与结构判分。

---

## 方式一：免费永久 HTTPS 在线版 —— Hugging Face Spaces（最推荐，¥0）

Hugging Face Spaces 免费提供 **2 vCPU / 16 GB RAM** Docker 容器与永久 HTTPS 网址，且本质是一个 Git 仓库，之后每次本地修改只需 `git push` 即可自动重新构建上线。

### 首次部署步骤（约 3 分钟）
1. 打开 https://huggingface.co/new-space ，创建一个新 Space：
   - **Space name**：例如 `chemreverse`
   - **SDK**：选择 **`Docker`**（Blank 模板）
   - **Visibility**：选择 `Public`（方便老师、同学和评委直接点开）
2. 在项目根目录的 `README.md` 最顶部加上 Hugging Face Spaces 识别头（或直接在 HF 网页生成的 `README.md` 保留该头部）：
   ```yaml
   ---
   title: ChemReverse 氢语者
   emoji: 🧪
   colorFrom: cyan
   colorTo: indigo
   sdk: docker
   app_port: 7860
   ---
   ```
3. 在本机项目根目录初始化 Git 并推送到你的 Space：
   ```powershell
   # 在项目根目录运行
   git init
   git add .
   git commit -m "Deploy ChemReverse with bundled NMR cases"
   git remote add space https://huggingface.co/spaces/<你的用户名>/<Space名>
   git push space main
   ```
4. 等待约 2–3 分钟构建完成后，直接把 `https://<你的用户名>-<Space名>.hf.space` 发给队友/老师即可！
5. **（可选）启用 Gemini 导师**：在 Space 的 `Settings → Variables and secrets → New secret` 添加 `GEMINI_API_KEY`，Space 会自动重启生效。

### 以后本地改动如何同步云端？
每次本地改完代码或导入新题，运行 3 行命令即可自动触发云端重新构建上线：
```powershell
git add .
git commit -m "Update ChemReverse"
git push space main
```

---

## 方式二：国内云服务器部署（阿里云 / 腾讯云 2核2G，国内访问最快）

在装有 Docker 的 Linux 服务器上：
```bash
git clone <你的仓库地址> chemreverse
cd chemreverse
docker build -t chemreverse .
docker run -d --name chemreverse -p 80:7860 -e GEMINI_API_KEY="" --restart always chemreverse
```
即可直接通过服务器 IP 或绑定 HTTPS 域名访问。

---

## 方式三：本机单端口预览（无需开前端 Vite）

后端已支持自动托管 `frontend/dist`，本机只需启动 1 个服务即可访问完整页面：
```powershell
Set-Location backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```
打开 http://127.0.0.1:8000 即可使用。

---

## 持久化学生数据（PostgreSQL）

Render 免费实例的磁盘不持久：默认的 SQLite 数据库在 `/tmp`，**每次部署或实例休眠后重启，学生记录都会清空**。题库会在启动时自动重新导入，所以只有学生数据会丢。

后端已支持 PostgreSQL。在 Render 后台的服务页 → Environment，把 `DATABASE_URL` 设为一个 PostgreSQL 连接串即可，`postgres://…` 和 `postgresql://…` 两种写法都能用。首次启动会自动建表并导入题库；之后再部署，已有数据会保留，题库也只会同步、不会重复导入。

- 部署后打开 `/api/health`：`database_backend` 应为 `postgresql`，`database_persistent` 应为 `true`。
- 数据库选择：Render 自带的免费 PostgreSQL **创建 30 天后过期**，宽限期后会被删除，并且没有备份，不适合长期使用。可以选 Render 付费 PostgreSQL，或其他提供免费 PostgreSQL 的服务（选之前请看清对方当前的免费额度、休眠和过期规则）。
- 时区：连接时会固定使用 UTC 会话时区，数据库服务器设在哪个时区都不会让时间错位。
- 本地用 PostgreSQL 跑测试：`TEST_DATABASE_URL=postgresql://user@host:5432/空库 pytest -v`。推送到 GitHub 后，`.github/workflows/ci.yml` 也会自动在 PostgreSQL 16 上跑一遍（仓库 Actions 页可看结果）。

## 防止猜码（可选环境变量）

班级码、恢复码、教师密钥输错时按「客户端 IP + 码的种类」计数，只计失败：

| 变量 | 默认 | 含义 |
|------|------|------|
| `CODE_FAILURE_LIMIT` | `20` | 窗口内允许的失败次数，超过后返回 429 |
| `CODE_FAILURE_WINDOW_SECONDS` | `600` | 计数窗口（秒） |
| `TRUSTED_PROXY_HOPS` | `1` | `X-Forwarded-For` 从右数第几个是可信代理写入的客户端地址。Render、Hugging Face 等前面有一层反向代理时用 `1`；直接暴露端口、没有代理时设 `0`（忽略该请求头）；前面再加一层 CDN 时设 `2` |

计数存在进程内存里，单实例部署（Render 免费实例、HF Space）够用；重启后清零。

上线后建议核对一次 IP 取得是否正确：用同一台电脑连续输错 21 次班级码应得到 429，换一个网络（例如手机流量）应仍能正常加入。若所有人一起被拒，说明 `TRUSTED_PROXY_HOPS` 取到的是代理自己的地址，应调大一位。
