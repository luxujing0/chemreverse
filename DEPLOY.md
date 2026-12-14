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
