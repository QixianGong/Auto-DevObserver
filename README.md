# Auto-DevObserver

> 基于 LLM Agent 的自动化 GitHub 仓库维护与代码审查系统

Auto-DevObserver 是一个开源的 AI Agent 系统，通过监听 GitHub Webhook 事件，自动完成 Issue 分析与 PR 代码审查。系统采用多 Agent 协作架构，结合 AST 级代码向量检索（RAG），能够理解复杂业务逻辑并识别传统静态扫描工具无法发现的安全漏洞。

## 技术栈

| 层级 | 技术选型 |
|------|----------|
| Web 框架 | FastAPI + Uvicorn |
| Agent 编排 | LangChain (ReAct Agent) |
| 向量数据库 | ChromaDB (本地持久化) |
| 代码解析 | Python ast 模块 (AST 级语义切片) |
| GitHub 交互 | PyGithub |
| LLM 后端 | OpenAI-compatible API |

## 核心工作流

```mermaid
sequenceDiagram
    participant GH as GitHub
    participant FAPI as FastAPI Webhook
    participant BG as BackgroundTask
    participant IA as Issue Agent
    participant SA as Security PR Agent
    participant RAG as ChromaDB (AST Vectors)
    participant LLM as LLM (推理引擎)

    GH->>FAPI: POST /webhook (Issue Opened)
    FAPI->>BG: dispatch(issue_handler)
    BG->>RAG: 检索相关 AST 代码片段
    RAG-->>BG: Top-K 代码上下文
    BG->>IA: Issue + 代码上下文
    IA->>LLM: 长链推理 (Bug 复现 + 修复建议)
    LLM-->>IA: 结构化分析报告
    IA->>GH: POST /issues/{n}/comments

    GH->>FAPI: POST /webhook (PR Opened / Sync)
    FAPI->>BG: dispatch(pr_handler)
    BG->>GH: GET /pulls/{n}/files (Diff)
    BG->>RAG: 检索 AST 向量上下文
    RAG-->>BG: 相关代码片段
    BG->>SA: PR Diff + AST 上下文
    SA->>LLM: 白帽安全审查推理
    LLM-->>SA: 安全漏洞报告 + 修复建议
    SA->>GH: POST /pulls/{n}/reviews
```

## 项目结构

```
Auto-DevObserver/
├── app/
│   ├── __init__.py
│   ├── main.py               # FastAPI Webhook 路由入口 + 签名校验
│   ├── core/
│   │   ├── __init__.py
│   │   ├── agent.py          # 多 Agent 编排 (Issue Agent + Security PR Agent)
│   │   ├── rag_builder.py    # AST 代码解析与 ChromaDB 向量库构建
│   │   └── github_client.py  # PyGithub 封装 (Diff 获取 + 评论发布)
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── code_search.py    # ChromaDB 向量检索工具
│   │   └── security_scan.py  # 安全规则匹配与漏洞检测
│   └── prompts/
│       ├── __init__.py
│       └── templates.py      # 核心提示词库 (Issue/PR/Security)
├── data/                     # ChromaDB 持久化存储目录
├── .env.example              # 环境变量模板
├── requirements.txt          # Python 依赖
└── Dockerfile                # 容器化部署
```

## 快速开始

```bash
# 1. 克隆仓库
git clone https://github.com/your-org/Auto-DevObserver.git
cd Auto-DevObserver

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 GITHUB_TOKEN、LLM_API_KEY 等

# 4. 构建代码向量库 (首次运行，需先 clone 目标仓库到本地)
git clone https://github.com/owner/repo.git /tmp/repo
python -m app.core.rag_builder --repo owner/repo --path /tmp/repo

# 5. 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## 配置 GitHub Webhook

1. 进入目标仓库 → Settings → Webhooks → Add webhook
2. Payload URL: `https://your-server:8000/webhook`
3. Content type: `application/json`
4. Secret: 与 `.env` 中 `GITHUB_WEBHOOK_SECRET` 一致
5. Events: 选择 `Issues` 和 `Pull requests`

## License

MIT
