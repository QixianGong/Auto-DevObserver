# 模块二：评估表单 Q4 完美话术

## 题目：请描述你使用 Agent 或 AI 驱动构建的具体成果。

---

**项目名称：Auto-DevObserver — 基于多 Agent 协作的自动化 GitHub 仓库维护与安全审查系统**

### 一、解决的核心痛点

开源项目维护者面临三大结构性挑战，Auto-DevObserver 通过 AI Agent 系统性地解决了这些问题：

1. **Issue 响应瓶颈**：热门开源项目每日新增数十个 Issue，维护者需要手动阅读、分类、定位根因并回复，耗时且容易遗漏关键信息。Auto-DevObserver 通过 Issue Agent 自动监听 Webhook 事件，基于 AST 级代码向量检索相关上下文，生成结构化的根因分析报告并自动回复，将维护者的首次响应时间从数小时缩短至 30 秒内。

2. **跨文件 Bug 定位困难**：传统调试依赖开发者对代码库的全局记忆，当 Bug 涉及多个模块的交互时（如 API 层参数传递 → Service 层处理 → DAO 层持久化的链路断裂），人工定位极其低效。本系统在接收到 Issue 后，会自动执行基于抽象语法树（AST）的代码切片与向量化检索，从整个代码库中召回最相关的函数/类级别代码片段，为 LLM 提供精准的长上下文推理基础。

3. **安全漏洞的"最后一公里"盲区**：传统静态代码扫描工具（如 SonarQube、Semgrep）依赖预定义规则，无法理解业务逻辑语义。最典型的例子是**"仅有前端校验而缺失后端二次验证"**的逻辑漏洞——攻击者直接构造 HTTP 请求即可绕过所有前端限制（如表单长度校验、下拉框选项限制、客户端金额计算），而静态扫描工具通常无法识别这类跨层（前端 JS ↔ 后端 Python）的语义断裂。Auto-DevObserver 的 Security PR Agent 以白帽安全专家的视角，结合 Diff 变更和 AST 向量上下文，通过 LLM 的长链推理能力精准识别此类漏洞。

### 二、核心逻辑流

**1. 多 Agent 协作架构**

系统采用两个隔离的 Agent 角色，通过 GitHub Webhook 事件驱动进行分工协作：

- **Issue Agent（问题复现与诊断 Agent）**：监听 `issues.opened` 事件。执行流程为：解析 Issue 描述 → 提取关键词和错误特征 → 在 ChromaDB 向量库中进行 AST 级代码片段召回 → 将 Issue 内容 + 检索到的代码上下文融合注入 LLM → 输出结构化的根因分析、修复建议和代码补丁。该 Agent 专注于"理解问题"。

- **Security PR Agent（安全审计 Agent）**：监听 `pull_request.opened` 和 `pull_request.synchronize` 事件。执行流程为：获取 PR Diff → 并行执行规则引擎预扫描（正则匹配 SQL 注入、XSS、硬编码密钥等模式）→ 在向量库中检索 Diff 涉及文件的 AST 上下文 → 将 Diff + 规则预扫结果 + AST 上下文三重信息融合注入 LLM → 输出包含严重等级、攻击向量、修复方案的完整安全审计报告。该 Agent 专注于"发现问题"。

两个 Agent 的隔离设计确保了职责单一：Issue Agent 不会被安全扫描逻辑干扰其诊断精度，Security PR Agent 也不会被 Issue 的用户描述分散其安全审查专注度。它们通过 GitHub 平台作为"事件总线"进行隐式协作——当 Security PR Agent 标记 PR 存在高危漏洞时，维护者可据此创建新 Issue 进一步追踪。

**2. 长链推理过程（以 PR 安全审查为例）**

```
PR Webhook 触发
    ↓
Step 1: GitHub API 获取 PR Diff（逐文件 patch）
    ↓
Step 2: AST 代码库切片引擎
    - 对 Diff 涉及的文件，在 ChromaDB 向量库中检索 Top-K 相关 AST 块
    - 每个块为函数/类级别的完整代码单元（非暴力行切割）
    ↓
Step 3: 规则引擎预扫描（SEC-001 ~ SEC-006）
    - 正则模式匹配 + 上下文窗口验证
    - 例如：检测到 request.form 接收输入 → 检查周围 500 字符是否存在 validate/sanitize 模式
    - 生成结构化预扫结果列表
    ↓
Step 4: 上下文融合推理
    - 将 PR Diff + AST 向量召回结果 + 规则预扫结果 三重信息融合
    - 注入白帽安全专家 System Prompt
    - 调用 LLM 进行长链推理
    ↓
Step 5: 结构化输出生成
    - 安全漏洞分类（Critical / High / Medium / Low）
    - 攻击向量描述
    - 具体代码行号定位
    - 可执行的修复代码建议
    ↓
Step 6: GitHub API 发布 Review Comment
```

**3. 技术亮点**

- **AST 级代码切片**：区别于传统的固定行数或段落切片，系统使用 Python `ast` 模块解析源码，按函数/类边界进行语义切片，确保每个向量化的代码块都是完整的逻辑单元，显著提升检索精度。
- **规则引擎 + LLM 双层安全审计**：规则引擎快速捕获已知模式（O(1) 响应），LLM 深度分析未知模式（语义理解），两者互补形成纵深防御。
- **事件驱动的无状态架构**：FastAPI + BackgroundTasks 实现异步处理，Webhook 签名校验保障安全性，Agent 运行无状态可水平扩展。
