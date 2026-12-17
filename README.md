# TraceRAG 8.0

面向多用户的智能对话与知识库问答系统，基于大模型 + RAG 构建，支持公网部署、流式输出与容器化运维。

## 功能

| 模块 | 说明 | 状态 |
| --- | --- | --- |
| 用户体系 | 注册 / 登录，JWT 会话，注册开关可控 | 可用 |
| 多轮对话 | 会话创建、重命名、删除，消息持久化 | 可用 |
| 流式输出 | SSE 逐字返回，Nginx 关闭缓冲 | 可用 |
| 模型接入 | 前端别名 `deepseek-api`，直连 DeepSeek（`deepseek-flash`） | 可用 |
| 搜索引擎问答 | `/api/chat/search_engine_chat` | 后端就绪 |
| Agent 对话 | `/api/chat/agent_chat` | 后端就绪 |
| 知识库 | 建库 / 删库 / 文件列表 / 知识库问答接口 | 后端就绪，前端页面待实现 |

## 技术栈

- **后端**：Python 3.10、FastAPI 0.111、Uvicorn、LangChain 0.2、SSE-Starlette
- **前端**：Vue 3（构建产物随仓库分发）
- **数据**：MySQL 8.0（用户 / 会话 / 消息 / 知识库元数据）、FAISS（向量检索）、BGE（向量化）
- **部署**：Docker Compose 三容器（app / mysql / nginx）、Nginx 反向代理、离线 wheel 依赖安装
- **大模型**：DeepSeek API（`deepseek-flash`）

## 目录结构

```
TraceRAG_8.0/
├── server/                 # FastAPI 服务端
│   ├── api_router.py       # 全部路由注册
│   ├── chat/               # 各类对话实现（通用/知识库/搜索/Agent）
│   ├── db/                 # ORM 模型与仓储
│   ├── knowledge_base/     # 知识库文档处理与向量库
│   └── model_workers/      # 在线模型适配
├── configs/                # 配置（模型、知识库、服务、Prompt）
├── static/dist/            # 前端构建产物
├── deploy/
│   ├── entrypoint.sh       # 容器入口：等库 → 建表 → 启动
│   ├── nginx.conf          # 反向代理 + SSE 关键配置
│   └── nltk_data/          # 离线语言包（必须保留）
├── startup.py              # 多进程启动入口（含 OpenAI 网关开关）
├── utils_patch.py          # 挂载补丁：模型别名 → 上游真名
├── db_base_patch.py        # 挂载补丁：连接池自愈
├── chat_debug.py           # 挂载补丁：完整堆栈日志
├── docs/                   # 安装、挂载补丁与运维速查
├── docker-compose.yml
├── Dockerfile
└── 部署说明.md              # 线上实测配置、踩坑与运维手册
```

## 快速开始

> **本地部署提示**：仓库里的 `DEEPSEEK_API_KEY` 是已失效的旧 Key，本地部署前请先替换成你自己的 DeepSeek API Key（改 `一键启动.bat` / `启动服务.bat` 里的那一行，或在 `.env` 里填 `DEEPSEEK_API_KEY`），否则无法调用大模型。
> 
> (盗用我api key的人你扫码了，你个穷B，没素质没教养玩意的狗，你用的所有api都是偷别人的，没钱就叫你妈出去卖，天天薅别人羊毛，傻逼玩意，你的浮木也是偷来的,祝你浮木早日脱离苦海。)

```bash
# 1. 准备环境变量
cp deploy/env.example .env
# 编辑 .env，至少填 DEEPSEEK_API_KEY

# 2. 启动（首次约 100–110 秒）
docker compose up -d --no-build

# 3. 验证
curl -o /dev/null -w "%{http_code}\n" http://127.0.0.1/   # 期望 200
```

浏览器打开 `http://<服务器IP>/`，注册后即可对话。

## 关键设计

**1. 离线依赖安装**
目标机器公网 pip 只有 15–100 KB/s，torch 190 MB 装不完。做法是在本地 `pip download` 出全部 wheel（约 273 个 / 918 MB），`COPY` 进镜像后用 `--no-deps --no-index --find-links=/wheels` 安装。

**2. 挂载补丁代替重建镜像**
低配 ESSD 磁盘 I/O 撑不住 5 GB 镜像层的重新导出，`docker compose build` 会把机器拖死。所有运行时修改都通过只读挂载生效，改完 `docker compose up -d --no-build --force-recreate app` 即可，秒级生效。

**3. 内存治理**
MySQL 侧关闭 performance_schema、收缩 buffer pool（96 MB）、限制连接数；应用侧用 `MALLOC_ARENA_MAX`、`OMP_NUM_THREADS` 等压住多线程内存放大；再用 `mem_limit` / `memswap_limit` 分层兜底。整机可用内存由 185 MB 提升至 419 MB。

**4. 连接池自愈**
`db_base_patch.py` 覆盖 `server/db/base.py`，关闭 SQL echo，开启 `pool_pre_ping` 与 `pool_recycle`。MySQL 单独重启后，无需重启应用即可恢复对话。

**5. 流式输出**
Nginx 对 `/` 关闭 `proxy_buffering`、清空 `Connection` 头、延长读写超时到 600s，否则 SSE 回答会一次性吐出。

## 已知限制

- 未备案，只能 IP:80 访问，无 HTTPS。
- 4 GiB 内存余量薄，适合 1–3 人并发；更多人需升 4 核 8 GiB。
- 知识库前端页面为占位组件，仅后端接口可用。

## 版本

- **8.0**：品牌与版本号统一为 TraceRAG 8.0；补丁文件归位；部署文档脱敏；移除课程素材与演示数据。
- 3.0：TraceRAG 首个线上可用版本（DeepSeek 直连 + 离线依赖 + 内存治理 + 连接池自愈）。

## 许可

仅供个人学习与内部演示使用。商业使用请遵守对应开源协议。详见 [LICENSE](./LICENSE)。

## 2026-12 更新

以下为在既有代码上新增与修复的内容，原有段落未做改动：

**1. 检索阈值改为环境变量可配**
`configs/kb_config.py` 的 `SCORE_THRESHOLD` 改为 `float(os.getenv("SCORE_THRESHOLD", "1.0"))`。本地 large 模型保持默认 1.0；服务器 small 模型通过环境变量传 0.8（small 的相关文档距离实测 0.41–0.60，噪声在 0.9 以上）。

**2. 空召回不再中断 SSE**
`server/chat/knowledge_base_chat.py` 中 `memory` 在召回为空时未初始化，会抛 `UnboundLocalError` 导致流式回答中断。已在判空分支前补 `memory = None`。

**3. 修复文档对象重复传参**
`server/knowledge_base/kb_doc_api.py` 构造 `DocumentWithVSId` 时对 `id` 重复传参会抛 `TypeError`，改为先取 dict、`pop("id")` 后再构造。

**4. 新增建库脚本**
`scripts/build_kb_versions.py`：按不同 chunk_size 批量建立独立索引版本（如 `wiki_c250` / `wiki_c500`），绕开原生 `create_kb` / `add_doc` 的入库缺陷，直接调用底层 `do_add_doc` 并用 mysql 客户端补写 `knowledge_base` / `knowledge_file` 记录。

```bash
python scripts/build_kb_versions.py --sizes 250 500 --limit 1500
```

**5. 新增检索检查脚本**
`scripts/check_retrieval.py`：对指定知识库跑一批问题，输出 Top-K 片段、距离与命中情况，用于校准阈值和排查召回问题。

**6. 评测语料**
`knowledge_base/wiki_c250/content/education.jsonl`：10861 条中文百科语料，作为 AI 评测平台的检索测试集；向量索引不入库（`.gitignore` 已排除 `knowledge_base/**/vector_store/`）。

**7. 启动脚本编码**
一键启动、一键停止、启动服务三个 bat 改为 UTF-8 BOM，避免 Windows 下中文输出乱码。

