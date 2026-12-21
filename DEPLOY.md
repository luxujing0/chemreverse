# ChemReverse 云端部署指南（支持 `git push` 自动同步更新）

本项目已配置为 **单端口 Docker 生产架构**（FastAPI 同时托管 React 前端与 `/api` 后端，内置 263 道 RDKit 核验题库 JSON 快照，启动即自动初始化，零外网依赖）。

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
   cd C:\Users\陆旭景\.gemini\antigravity\scratch\chemreverse
   git init
   git add .
   git commit -m "Deploy ChemReverse with 263 verified 1H NMR cases"
   git remote add space https://huggingface.co/spaces/<你的用户名>/<Space名>
   git push space main
   ```
4. 等待约 2–3 分钟构建完成后，直接把 `https://<你的用户名>-<Space名>.hf.space` 发给队友/老师即可！
5. **（可选）启用 Gemini AI 满血模式**：在 Space 的 `Settings → Variables and secrets → New secret` 添加 `GEMINI_API_KEY`，Space 会自动重启生效。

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
cd C:\Users\陆旭景\.gemini\antigravity\scratch\chemreverse\backend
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
