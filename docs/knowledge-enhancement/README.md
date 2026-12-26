# MOVO 知识库增强 · 详细实施总纲与前置准备

> 定位：这是“开发前把方案全部想透”的执行手册。配套总览见 `docs/knowledge-base-enhancement-plan.md`。
> 读者：直接接手的开发。按文档中的任务编号、文件路径、接口契约、数据模型和验收用例实现即可。
> 原则：**本文档只做规划，不含已落地的代码改动。**

---

## 1. 文档结构与阅读顺序

| 文档 | 覆盖阶段 | 包含工作包 | 建议阅读对象 |
|---|---|---|---|
| `README.md`（本文） | 全部 | 前置准备、开发铁律、任务总表、通用实现范式 | 所有人先读 |
| `01-第一阶段-基线评测与观测.md` | Phase 0（第 1-3 周） | T001–T006 评测集、基线、检索追踪、契约测试 | 后端、QA、算法 |
| `02-第二阶段-核心治理与扩展.md` | Phase 1（第 4-11 周） | WP-1 切片治理、WP-2 向量后端抽象、WP-3 图片证据链、WP-8a MMR/复合分 | 后端主力 |
| `03-第三阶段-智能层.md` | Phase 2（第 12-21 周） | WP-4 Wiki 增强、WP-5 图谱增强、WP-6 解析与定位 | 后端、AI 工程 |
| `04-第四阶段-生态与平台.md` | Phase 3（第 22-33 周） | WP-7 数据源连接器、WP-10 权限审计、WP-11 前端体验、格式扩展 | 全栈、前端 |

**WeKnora 对照源码**：位于 `开源项目/WeKnora-main/`（已加入 `.gitignore`，不提交）。下文每个工作包都给了精确到文件的对照路径，开发时直接打开看算法与边界处理，但**不要整段复制 Go 代码**（栈不同，且涉及许可，见总览 §10）。

---

## 2. 开发前必须知道的 MOVO 现状（已逐行核实，避免踩坑）

### 2.1 服务与数据访问栈

| 服务 | 框架/DB 客户端 | 异步性 | 路由前缀与鉴权 |
|---|---|---|---|
| `services/document-parser` | FastAPI + **pymongo 同步** `get_db()` + Celery（队列名默认 `document_processing`） | 路由 `async`，内部通过 `run_in_threadpool` 调同步逻辑 | 统一挂在 `/api` 下（`app/main.py`），内部接口 `Depends(verify_service_token)` |
| `services/admin-api` | FastAPI + **异步 motor** `get_db()`（必须 `await`） | 全异步 | 管理端接口，`get_current_admin_user` |
| `services/chat-api` | FastAPI + **异步 motor** `get_db()` + DSH Runtime | 全异步 | Agent 工具走 `enterprise_capabilities/runtime/` |

**跨服务调用范式（照抄现有写法）**：
admin-api 调 document-parser：
```python
base_url = str(settings.document_processing_base_url or "").rstrip("/")
headers = {"Authorization": f"Bearer {settings.document_processing_service_token}"}
# httpx.AsyncClient 请求 f"{base_url}/api/<path>"
```
chat-api 调 document-parser 检索：封装在 `app/knowledge/retrieval/retrieval_client.py`（`DOCUMENT_PROCESSING_BASE_URL`，默认 `http://127.0.0.1:8200`）。

### 2.2 已核实的关键数据集合与字段

**切片集合是 `knowledge_document_chunks`（不是 `knowledge_chunks`）**，字段为 snake_case：
`_id`, `main_id`, `document_id`, `chunk_id`, `chunk_stage`(`rag`|`raw`), `generation_id`, `ordinal`, `text`, `contextual_text`, `title_path`(list), `page_no`, `content_type`, `source_chunk_ids`(list), `metadata`(dict), `status`, `embedding_status`, `index_status`, `vector_store_type`, `vector_collection_name`, `created_at`, `updated_at`。

admin-api 返回给前端时由 `_serialize_chunk()` 转成 camelCase（`knowledge_documents.py:103`）：`id, documentId, chunkId, chunkStage, ordinal, text, contextualText, titlePath, pageNo, contentType, sourceChunkIds, metadata, status, createdAt, updatedAt`。**新增字段若要给前端，必须同时改 `_serialize_chunk()`。**

**配置集合**：`knowledge_document_settings`，文档结构 `{"main_id": ..., "kind": "knowledge", "config": {...}, "updated_at": ...}`。document-parser 内统一通过 `retrieval_service._effective_config(main_id)` 读取并补默认值（新配置项的默认值也加在这里）。

### 2.3 五个最容易踩的坑（务必写进开发检查单）

1. **Pydantic 模型会丢弃未声明字段**：
   chat-api 的 `RetrievalChunkItem`（`services/chat-api/app/knowledge/retrieval/schemas.py`）与 document-parser 的 `RetrievalSearchRequest`（`services/document-parser/app/domain/jobs.py`）都是显式字段声明。
   **结论**：任何新检索请求参数（如 `mmr`）或返回字段（如 `imageUrl`、`sourceAnchor`）必须**同时**加到这两边的模型里，否则会被静默丢弃。
2. **问题索引硬编码了 Weaviate**：
   `question_index.py:16` 的 `question_store(chunk_store)` 直接 `WeaviateVectorStore(...)`，且 collection 名为 `{主集合}Questions`。
   `vector_maintenance.py` 也直接调用 `store.delete_*`。**做向量库抽象时，这两处必须一起改，否则换库后问题索引与向量清理会报错。**
3. **向量对象 ID 是确定性 UUID**：
   `upsert_chunks()` 里 `object_id = _stable_uuid(main_id, document_id, chunk_id)`。
   **结论**：编辑切片后只要保持 `chunk_id` 不变，重新调用 `upsert_chunks()` 就是原地覆盖，不需要先删再写（简化 WP-1 实现）。
4. **检索有“分页授权扫描”机制**：
   `_search_authorized_candidates()` 按页拉候选并调用 `knowledge_retrieval_access_policy.filter_candidates()` 过滤，直到凑够 `target = max(top_n, candidate_top_k)`。
   **结论**：新增任何召回通道（图片召回、FAQ 召回）都必须复用这一授权过滤模式，不能直接绕过权限拼进 `items`。
5. **Celery 任务新模块必须在 `include` 注册**：
   新任务文件放 `app/tasks/xxx.py` 后，必须加进 `app/workers/celery_app.py` 的 `include=[...]` 列表，否则 worker 不识别。

### 2.4 任务提交与回调范式（新增异步任务照此写）

```python
# app/api/routes/<module>.py
job_id = f"wiki_lint_{uuid.uuid4().hex}"
payload_dict = payload.model_dump()
create_job(job_id, "<job_type>", payload_dict)
try:
    my_task.apply_async(args=[job_id, payload_dict], task_id=job_id, queue=settings.celery_queue)
except Exception as exc:
    mark_job_failed(job_id, str(exc))
    raise HTTPException(status_code=503, detail="任务队列不可用") from exc
return {"jobId": job_id, "status": "queued"}
```
任务内部：`mark_job_running` → `update_job_progress`（0-100）→ `mark_job_succeeded(result)` / 失败重试（参考 `app/tasks/wiki_generation.py` 的 `max_retries` + `retryable_generation_error` 判断）→ `post_callback` 通知 admin-api。

---

## 3. 前置准备工作清单（开工第 0 周完成，不依赖功能代码）

以下准备做完，开发阶段就只剩写代码和跑验收。

### 3.1 环境与依赖准备

| 项目 | 具体动作 | 完成标志 |
|---|---|---|
| 对照源码 | 确认 `开源项目/WeKnora-main` 完整解压，记录 commit SHA（当前为 `97f5362a`） | 本地可打开 `internal/application/service/chunk.go` |
| 评测容器 | 准备独立 docker compose override，额外拉起 **Qdrant**（`qdrant/qdrant:v1.12.5`，端口 `16333:6333`）和 **pgvector**（`pgvector/pgvector:pg16`，端口 `15432:5432`）用于 WP-2 测试；不影响现有 Weaviate（`8080`）与 Neo4j | 两个新向量库可连通 |
| 新增 Python 依赖 | 规划引入：`qdrant-client>=1.12`、`psycopg[binary]>=3.2`、`elasticsearch>=8.15`（或 `opensearch-py`，二选一）、`pytest-cov`、`ebooklib`（EPUB）、`beautifulsoup4`/`lxml`（HTML）、`xmindparser`（XMind） | 先在 `pyproject.toml` 预研版本锁定，确认构建镜像可访问 PyPI 镜像源 |
| 模型准备 | 确认模型中心已有可用 VLM（图像理解）实例与 rerank 模型实例；记录 `modelInstanceId` 用于测试环境 | 测试环境配置可跑通 VLM 与 rerank |
| 数据快照 | 备份开发/测试库 `knowledge_documents`、`knowledge_document_chunks`、`knowledge_wiki_pages`、`knowledge_document_settings` | 可一键恢复 |

### 3.2 评测集准备（T001 的输入材料）

**目录规划**：`services/document-parser/tests/eval_data/`（随仓库提交，属于测试资产，不含客户敏感原文）。

文件 `golden_qa.jsonl`，每行一条，schema 如下：
```json
{
  "id": "q_0001",
  "category": "original | wiki | graph | image | faq | identifier",
  "query": "用户自然语言问题",
  "expected_document_ids": ["doc_xxx"],
  "expected_chunk_ids": ["chunk_yyy"],
  "expected_answer_keywords": ["必须出现在召回片段中的关键短语"],
  "min_top_k": 5,
  "notes": "出题依据"
}
```
**制作规则（重要）**：
- 数量：首批 120 条，分布建议：原文 40、Wiki 20、图谱 15、图片 10、FAQ 10、精确标识 15、跨文档综合 10。
- `expected_chunk_ids` 必须在**建库固定后**生成（用真实库内 chunk_id 回填脚本生成），不要手写猜测。
- 文档来源：用仓库内可公开或自造的测试文档（不要放真实涉密 PSAR 原文），建议 20–30 份 PDF/Word/Excel/图片混合。

**文件 `baseline.json`**（T002 产出）：
```json
{
  "created_at": "2026-01-xx",
  "commit": "git-sha",
  "config_snapshot": {"retrievalMode": "hybrid"},
  "metrics": {"recall_at_5": 0.0, "recall_at_10": 0.0, "mrr": 0.0, "ndcg_at_10": 0.0, "p50_ms": 0, "p95_ms": 0}
}
```

### 3.3 开发纪律与分支策略

- 每个 WP 一个特性分支：`feat/kb-chunk-governance`、`feat/kb-vector-registry`、`feat/kb-image-evidence`……，按依赖合并，不并行改 `retrieval_service.py` 同一函数（**合并冲突高危区**：`retrieval_service.py`、`knowledge_settings.py`、`schemas.py`、`celery_app.py` 由指定负责人统一收口）。
- 所有新能力配置开关默认关闭或保持现网值；合并前跑：
  ```bash
  # 命令以本机工具链为准（见团队约定，用仓库指定 Python 解释器）
  cd services/document-parser && <python> -m pytest tests -q
  cd ../chat-api && <python> -m pytest tests/knowledge tests/enterprise_capabilities -q
  ```
- 提交前检查 `.gitignore`：`开源项目/` 与任何评测临时缓存（如 `*.trace.json`）不得入库。

---

## 4. 任务总表与依赖关系

### 4.1 依赖图

```
T001-T006（Phase 0 基线） ──┬──> WP-1 切片治理（T101-T108）
                            ├──> WP-2 向量后端（T201-T208）──> WP-7 多库扇出（T801）
                            ├──> WP-3 图片证据链（T301-T308）──> WP-6 坐标定位（T602）
                            └──> WP-8a MMR/复合分（T802-T804）
WP-4 Wiki 增强（T401-T410）  可与 WP-1 并行（不同文件，交集仅 wiki_store）
WP-5 图谱增强（T501-T505）   依赖 WP-9 trace（T004）
WP-7 数据源连接器（T701-T708） 依赖 WP-1 的发布/来源字段（可选，不阻塞）
WP-10 权限审计（T1001-T1004）依赖 WP-1/WP-4 写接口落地（埋点审计）
WP-11 前端                   各 WP 的后端契约确定后即可并行开发
```

### 4.2 全量任务索引

| 编号 | 任务名称 | 所属 | 预估工时 | 前置依赖 | 主要产出 |
|---|---|---|---|---|---|
| T001 | 评测集与评测跑分脚本 | Phase 0 | 3 人日 | 无 | `eval/` 数据集与 runner |
| T002 | 基线报告与 CI 门禁 | Phase 0 | 2 人日 | T001 | `baseline.json`、阈值门禁 |
| T003 | 检索配置 Schema 统一收口 | Phase 0 | 2 人日 | 无 | `retrieval_config.py` 默认值收敛 |
| T004 | 结构化检索追踪（元数据级） | Phase 0 | 3 人日 | T003 | `knowledge_retrieval_traces` |
| T005 | document-parser ↔ chat-api 契约测试 | Phase 0 | 2 人日 | T001 | 契约测试套件 |
| T006 | 切片数据模型与修订存储层 | Phase 0/1 桥接 | 2 人日 | T003 | `chunk_revision_store.py` |
| T101 | 切片编辑与修订写入 | WP-1 | 3 人日 | T006 | `chunk_edit_service.py` |
| T102 | 切片回滚与版本查询 | WP-1 | 2 人日 | T101 | 回滚接口 |
| T103 | 单块重嵌入与向量同步 | WP-1 | 3 人日 | WP-2 接口（先用现有 store 实现） | `reembed_chunk()` |
| T104 | 父子块与问题索引联动 | WP-1 | 2 人日 | T103 | 父块重算、问题失效 |
| T105 | 发布状态与检索过滤 | WP-1 | 3 人日 | T101 | `publication_status` 过滤 |
| T106 | 切片治理 API 与审计 | WP-1 | 2 人日 | T102-T105 | admin-api 接口 |
| T107 | 切片编辑前端（含 diff） | WP-1 | 4 人日 | T106 | 编辑弹窗+修订抽屉 |
| T108 | 切片治理回归与 E2E | WP-1 | 3 人日 | T107 | 测试与验收报告 |
| T201 | VectorStore 接口抽象（保持 Weaviate 行为不变） | WP-2 | 3 人日 | T004 | `vector_stores/base.py` |
| T202 | Weaviate 适配器迁移 + question_store 去硬编码 | WP-2 | 3 人日 | T201 | `weaviate_adapter.py` |
| T203 | VectorStoreRegistry 与按租户配置解析 | WP-2 | 3 人日 | T202 | 注册表与缓存/冷却 |
| T204 | Qdrant 适配器 | WP-2 | 4 人日 | T201 | `qdrant_adapter.py` |
| T205 | PostgreSQL/pgvector 适配器 | WP-2 | 4 人日 | T201 | `pgvector_adapter.py` |
| T206 | 向量迁移与批量重建接口 | WP-2 | 3 人日 | T203 | 迁移任务 |
| T207 | 设置页向量库切换与连接测试 | WP-2 | 3 人日 | T203 | 后端+前端表单 |
| T208 | 多后端契约测试与评测对比 | WP-2 | 3 人日 | T204/T205 | 对比报告 |
| T301 | 图片资产模型与解析提取 | WP-3 | 4 人日 | T006 | `knowledge_image_assets` |
| T302 | 图片独立切片与向量字段扩展 | WP-3 | 3 人日 | T301 | image chunk 写入 |
| T303 | VLM 图片描述异步任务 | WP-3 | 3 人日 | T301 | `image.multimodal` 任务 |
| T304 | 图片召回与权限扫描 | WP-3 | 3 人日 | T302 | `apply_image_recall` |
| T305 | 图片证据继承与 TopK 保护 | WP-3 | 3 人日 | T304 | `image_evidence.py` |
| T306 | chat-api 透传与前端图片引用 | WP-3 | 4 人日 | T305 | 引用图片展示 |
| T307 | 图片证据评测 | WP-3 | 2 人日 | T306 | 图片类指标报告 |
| T802 | MMR 多样性选择 | WP-8a | 2 人日 | T004 | `mmr.py` |
| T803 | 复合打分与分数阈值策略 | WP-8a | 2 人日 | T802 | 融合后打分优化 |
| T804 | FAQ 一等块存储与召回 | WP-8a | 4 人日 | T803 | FAQ 问答对 |
| T401 | Wiki lint 六类检测 | WP-4 | 4 人日 | T003 | `wiki_lint.py` |
| T402 | Wiki 健康分与自动修复 | WP-4 | 3 人日 | T401 | 自动修复+健康分 |
| T403 | Wiki 长文档 Map-Reduce 分段器 | WP-4 | 4 人日 | T401 | 分段与汇总 |
| T404 | Wiki 摄入队列、认领与 slug 锁 | WP-4 | 5 人日 | T403 | 摄入批次治理 |
| T405 | Wiki 版本裁剪与回滚对齐 | WP-4 | 3 人日 | T402 | revision prune |
| T406 | Wiki 12 个 Agent 工具后端 | WP-4 | 5 人日 | T404 | `wiki_tools.py` |
| T407 | chat-api Wiki 工具注册与可见性 | WP-4 | 3 人日 | T406 | catalog/adapters 注册 |
| T408 | Wiki 检索加权（wiki boost） | WP-4 | 2 人日 | T407 | Wiki 分支加权 |
| T409 | Wiki 前端健康分与 diff | WP-4 | 4 人日 | T402 | 健康面板+diff |
| T410 | Wiki 回归与长文档压测 | WP-4 | 3 人日 | T409 | 验收报告 |
| T501 | 图谱抽取模板配置化 | WP-5 | 3 人日 | T003 | 实体类型模板 |
| T502 | 图谱混合检索（seed + 邻域扩展） | WP-5 | 4 人日 | T004 | `graph_search.py` |
| T503 | 图谱证据融入统一检索 | WP-5 | 3 人日 | T502 | unified_search 融合 |
| T504 | 图谱质量评测与断言回归 | WP-5 | 3 人日 | T503 | 图谱评测集 |
| T505 | 图谱引用溯源前端 | WP-5 | 2 人日 | T503 | 关系证据卡片 |
| T601 | PDF 块级 bbox 定位与 anchor | WP-6 | 4 人日 | T301 | `source_locator.py` |
| T602 | 前端预览高亮跳转 | WP-6 | 4 人日 | T601 | 高亮定位 |
| T603 | 解析保护（归档限制/超时/并发） | WP-6 | 3 人日 | T003 | 解析守卫 |
| T604 | 新格式解析器（EPUB/HTML/XMind） | WP-6 | 5 人日 | T603 | 新 parser |
| T605 | 解析质量评测回归 | WP-6 | 2 人日 | T604 | 解析报告 |
| T701 | 数据源框架与数据模型 | WP-7 | 4 人日 | T003 | `data_sources`/`sync_logs` |
| T702 | diff 引擎与同步任务调度 | WP-7 | 4 人日 | T701 | 同步 worker |
| T703 | 飞书文档连接器 | WP-7 | 5 人日 | T702 | Feishu connector |
| T704 | 钉钉文档连接器 | WP-7 | 4 人日 | T702 | DingTalk connector |
| T705 | 数据源管理后台与前端 | WP-7 | 4 人日 | T703 | CRUD+日志页 |
| T1001 | 知识库 RBAC 矩阵落地 | WP-10 | 4 人日 | WP-1/WP-4 写接口 | 权限校验中间件 |
| T1002 | 知识写操作审计日志 | WP-10 | 3 人日 | T1001 | 审计记录与查询 |
| T1003 | 知识检索诊断前端 | WP-9 | 3 人日 | T004 | 追踪查询页 |
