# 模块四：实操落地指南

拿到代码和物料后，在本地完成项目组装并提交表单的 5 个步骤：

---

### Step 1：项目初始化与依赖安装

```powershell
# 进入项目目录
cd D:\量化\小宝的项目\Auto-DevObserver

# 创建 Python 虚拟环境（推荐 3.11+）
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 安装所有依赖
pip install -r requirements.txt
```

验证：运行 `python -c "import fastapi; import langchain; import chromadb; print('OK')"` 确认无报错。

---

### Step 2：配置环境变量

```powershell
# 复制环境变量模板
Copy-Item .env.example .env
```

用 VS Code 打开 `.env` 文件，填入以下真实值：

| 变量 | 获取方式 |
|------|----------|
| `GITHUB_TOKEN` | GitHub → Settings → Developer settings → Personal access tokens → 生成一个具有 `repo` 权限的 Token |
| `GITHUB_WEBHOOK_SECRET` | 自定义一个强随机字符串（如 `openssl rand -hex 32`） |
| `LLM_API_KEY` | 从你申请的大模型开放平台获取 API Key |
| `LLM_BASE_URL` | 对应平台的 API 地址（如 `https://api.openai.com/v1` 或国产模型的兼容地址） |
| `LLM_MODEL` | 模型名称（如 `gpt-4o`、`deepseek-chat` 等） |

---

### Step 3：构建代码向量库 + 启动服务

```powershell
# 先克隆一个测试目标仓库（如你自己的项目）
git clone https://github.com/your-username/your-test-repo.git ..\your-test-repo

# 运行 AST 向量化构建
python -m app.core.rag_builder --repo your-username/your-test-repo --path ..\your-test-repo

# 启动 FastAPI 服务
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

看到 `Uvicorn running on http://0.0.0.0:8000` 和 `Application startup complete.` 即表示服务就绪。

---

### Step 4：配置 GitHub Webhook 并触发测试

1. 进入你的测试仓库 → **Settings** → **Webhooks** → **Add webhook**
2. 填写：
   - **Payload URL**: `http://你的服务器IP:8000/webhook`（本地可用 ngrok 暴露：`ngrok http 8000`）
   - **Content type**: `application/json`
   - **Secret**: 与 `.env` 中 `GITHUB_WEBHOOK_SECRET` 一致
   - **Events**: 勾选 **Let me select individual events** → 选择 `Issues` 和 `Pull requests`
3. 创建一个测试 Issue 或提交一个测试 PR
4. 观察终端日志输出，确认 Agent 完整执行了 RAG 检索 → LLM 推理 → GitHub 评论发布的全流程

---

### Step 5：截图日志并提交表单

1. **截图终端日志**：确保日志中包含以下关键信息：
   - `Received GitHub event: type=pull_request` / `type=issues`
   - `RAG retrieval complete | chunks=N`
   - `LLM response received | tokens_in=X tokens_out=Y`
   - `Review comment posted successfully` / `Comment posted successfully`
   - 完整的时间戳和 Token 统计

2. **填写表单**：
   - **Q4**：直接复制 `docs/Q4_form_text.md` 中的内容
   - **Q5**：将 `docs/Q5_terminal_log.md` 中的日志截图作为证明材料，或将日志文本直接粘贴到表单中

3. **提交仓库链接**：将 `Auto-DevObserver` 目录推送到你的 GitHub 仓库作为项目证明

```powershell
cd D:\量化\小宝的项目\Auto-DevObserver
git init
git add .
git commit -m "feat: Auto-DevObserver - LLM-powered GitHub repo maintenance & security review agent"
git remote add origin https://github.com/your-username/Auto-DevObserver.git
git push -u origin main
```
