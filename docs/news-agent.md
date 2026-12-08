# 新闻检索与摘要 Agent

本实现覆盖搜索、模型接入、工具调用、带来源回答、多轮会话与评测。现已迁移到 LangChain `create_agent`，底层使用框架提供的 LangGraph 运行时；未另外设计自定义图。检索范围为现有 MySQL 新闻库，不联网抓取新闻，尚未加入向量检索、RAG 或 MCP。

## 启动

在项目目录的 PowerShell 中执行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# 在编辑器中填写 .env。
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

`.env` 中填写 DASHSCOPE_API_KEY、AGENT_MODEL 与 AGENT_BASE_URL。模型必须支持 Function Calling，地域/地址/密钥应匹配百炼控制台。默认模型名为 qwen-plus，但账号是否有权限需要实际验证。不要把真实密钥提交到 Git。

启动 MySQL 及 Redis。Redis 有认证时填写 REDIS_USERNAME 和 REDIS_PASSWORD。默认 Redis 库为 0。仅单进程演示时可设置 `AGENT_SESSION_BACKEND=memory`，此时重启丢失会话，不适用于多 worker。

打开 http://127.0.0.1:8000/agent ，使用项目已有账户登录；没有账户先在 /docs 注册。页面的请求均发往自己的 FastAPI，模型密钥不返回浏览器。另已将 `D:\前端\xwzx-news` 的 `/aichat` 页面接入同一接口，迁移 LangChain 无须再修改前端。

可先执行 `.\.venv\Scripts\python.exe scripts/check_agent_environment.py`，检查密钥是否配置、Redis PING 和 MySQL 新闻数量，不打印密钥、不调用模型。若 Redis 在 WSL 中，先打开 Ubuntu 并执行 `redis-cli ping`，需要时执行 `sudo service redis-server start`。

## 接口

- GET `/api/news/search?keyword=人工智能&limit=3`：支持 category_id、start_time、end_time，无时区时间按北京时间处理，有时区输入先转换为北京时间；标题/简介按关键词子串匹配，按发布时间和 ID 降序，最多 5 条。
- POST `/api/agent/chat`：请求 `{"message":"搜索人工智能新闻，读三条正文并总结", "session_id":null}`。后续追问传返回的 session_id。
- 两个 API 均需要 Authorization，支持 Bearer Token。会话绑定当前用户，不能读取其他用户会话。

响应 data 含 answer、sources、session_id、trace、metrics。sources 来自本轮成功读取的新闻，URL 指向现有详情 API；点击这个链接由原详情路由增加浏览量，Agent 自己读取正文不会增加。answer 使用 `[新闻ID]` 引用。

## 调用结构

```text
浏览器 → routers/agent.py → services/news_agent.py
                           ├─ services/agent_llm.py → 模型 API
                           ├─ search_news/read_news → crud/agent.py → MySQL
                           └─ agent_sessions.py → Redis
```

工具清单使用 JSON Schema，模型输出 tool_calls 后由后端验证并执行，再把结果作为 role=tool 交给模型。工具白名单只有搜索和读取，不执行任意 SQL 或代码。认证查询与每次工具查询都及时关闭数据库会话，不在模型等待期间保持连接。

## LangChain 迁移

- `services/agent_llm.py`：通过 `langchain_openai.ChatOpenAI` 配置现有兼容接口，不再手动使用 httpx 拼装模型请求。继续读取原有 DASHSCOPE_API_KEY、AGENT_BASE_URL、AGENT_MODEL；使用 Chat Completions，超时25秒、最多重试一次。错误对前端做脱敏转换。
- `services/news_agent.py`：通过 `StructuredTool.from_function` 注册两个异步工具，继续使用原 Pydantic 参数模型；`create_agent(...).ainvoke(...)` 管理模型、工具及消息循环。
- `wrap_model_call` 中间件限制每次任务最多7次模型调用；`wrap_tool_call` 限制10次工具调用，记录耗时并处理参数错误；`after_model` 累计 token、校验来源和 JSON 格式，不合格时让框架回到模型节点修正。
- 每次请求新建执行状态与证据集合，避免并发请求共享工具证据；保留原 Memory/Redis 会话、用户隔离、会话锁、6轮上限和90秒任务超时。
- 最终 JSON 响应字段保持不变。测试使用 LangChain BaseChatModel 的离线实现，走真实框架执行流程，而不是绕过框架模拟最终答案。

框架版本固定在 requirements.txt 中。迁移后需要重启 FastAPI，不需要修改现有模型密钥或前端 API 地址。未配置 LangSmith 托管追踪。

迁移后验证：13项离线测试通过，pip check 无依赖冲突；5组真实模型固定语料自动检查通过，报告为 `evals/results/langchain.json`。真实 MySQL 新闻摘要及同会话追问也已通过。小规模用例不代表通用准确率；Redis 的跨 WSL 连接问题不属于此次框架迁移，当前本机仍使用 memory 会话配置。

官方参考：[LangChain Agents](https://docs.langchain.com/oss/python/langchain/agents)、[ChatOpenAI](https://docs.langchain.com/oss/python/integrations/chat/openai)。当前通过标准兼容格式调用现有模型；如果后续切换到依赖非标准 reasoning 字段的模型，需要另行评估提供商专用集成。

多轮保存问题、最终回答和来源列表，保留新闻 ID 供“第一条”等追问；不会永久保存全文。追问引用新闻时要求本轮重新读取。每会话最多 6 轮、闲置 1 小时过期、同会话同一时间只处理一个请求；Redis 锁 120 秒、整体任务超时 90 秒。模型单次超时 25 秒，传输错误、429、5xx 最多重试一次。工具最多调用 10 次。模型输入正文每篇最多 6000 字符，截断会标记 truncated。

普通新闻缓存失败时仍可以查 MySQL；Agent 会话存储失败时明确返回 503，不悄悄丢弃会话。失败任务不写入半成品会话。日志只记录会话 ID、工具次数、耗时和 token 数，不输出密钥、密码、问题或新闻全文。

## 验证与评测

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_news_agent -v
.\.venv\Scripts\python.exe scripts/evaluate_news_agent.py
# 下条命令调用真实模型，会产生 API 费用；使用固定测试新闻，不访问生产新闻库。
.\.venv\Scripts\python.exe scripts/evaluate_news_agent.py --live
```

单元检查使用脚本化模型和模拟工具，验证工程行为，不代表真实模型效果。真实评测基于 evals/news_agent_cases.json 和脚本内的固定语料，覆盖关键词、时间范围、无结果、对比摘要和正文指令注入，输出到 evals/results/latest.json，包含自动检查、回答、来源、耗时和 token 用量。

自动评测检查预期来源集合、指定时间参数和注入标记，不能证明事实正确、摘要完整或真正抵御所有提示注入。需要人工逐条对照正文检查。另用 `/agent` 对真实新闻库做联调，确认无结果、数据库不可用、模型配置错误和“第一条展开”等情形。

## 当前边界

- LIKE 关键词检索，不是语义检索；查询词过于宽泛或同义词可能漏检。
- sources 校验确保 ID 来自已读取新闻，不证明回答中的每句话真实；禁止指令注入主要依靠提示词与工具白名单。
- 长文截断可能丢失末尾信息；结果不适合作为专业事实核查系统。
- 不缓存模型回答，不承诺实时外部新闻；当前数据库里没有的新闻无法检索。
- 现有 DB 和全局异常处理沿用原项目；本次不重构收藏、历史或原前端。

## 本机验证记录 2026-11-20

- 13 项离线测试通过，包括工具参数、伪造引用、会话隔离、并发保护、超时、模型重试、数据库异常和接口校验。
- 使用本机配置的真实模型完成 5 组固定语料评测，最终自动检查 5/5 通过；人工阅读最终回答，与固定语料的事件、日期和引用相符。该小样本结果不能作为通用准确率或安全保证。
- 首轮关键词测试未限定只选一篇，而预期仅接受一篇，导致有效的两篇摘要被判失败；已将问题改为明确“只选最新一条”，未通过放宽检查来隐藏失败。
- 真实 MySQL 新闻库含 403 条新闻，最新发布时间为 2025-09-22，已完成一次真实摘要和同会话追问，来源均为实际读取的新闻。测试过程没有增加浏览量或写入新闻。
- Redis 在 Ubuntu 内可 PING，Windows localhost 连接超时，Ubuntu Redis 仅监听回环地址。未修改系统监听范围；本机 `.env` 的 AGENT_SESSION_BACKEND 已显式改为 memory 以便演示，模型配置保持原值。Redis 持久会话尚未完成真实连接验证。
- 本机 .env 修改后需要重启 FastAPI。可在 Redis 转发问题解决后把 AGENT_SESSION_BACKEND 改回 redis。

完整评测结果保存在被 Git 忽略的 `evals/results/latest.json`；真实新闻库摘要与追问保存在 `evals/results/mysql-smoke.json`。可运行 `python scripts/smoke_news_agent.py --live` 重现后者，会产生模型调用费用。

参考： https://help.aliyun.com/zh/model-studio/qwen-function-calling
