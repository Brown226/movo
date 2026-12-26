# MOVO 知识库板块能力增强计划

> **开发者实施版（更细化的执行手册）已拆分到 [`docs/knowledge-enhancement/`](./knowledge-enhancement/README.md)**：包含任务编号、精确文件路径、数据模型字段、API JSON 契约、函数签名、测试用例名与验收清单。本文档作为目标与总体路线总览。

> 编写日期：2026-12-25
> 对照基线：WeKnora v0.9.0 原生源码（`Tencent/WeKnora` main，commit `97f5362a8b4ab3fa6dbe0856c5fd9cce91311b05`，源码保留在 `开源项目/WeKnora-main/`，已加入 `.gitignore`，不随仓库提交）
> 范围：仅知识库板块（文档接入 → 解析 → 切片 → 索引 → 检索 → 重排 → 多模态 → 知识图谱 → Wiki → 治理/权限 → 评测 → 前端），不涉及 Agent 平台其余能力
> 性质：规划文档，不含任何代码改动

---

## 1. 目标与原则

### 1.1 目标

把 MOVO 知识库从"能查"推进到"能运营、可度量、可扩展"，在 3 个阶段内补齐与 WeKnora 原生代差最大的能力，同时保留 MOVO 已有优势（三路统一证据包、引用锚点、个人知识、组织权限）。

### 1.2 原则

1. **不重写已有优势模块**：四路 RRF 融合、`unified_search` 统一证据、`citation_ref/sourceAnchor`、个人知识生命周期、部门/岗位授权继续沿用，只做增量扩展。
2. **优先级按"代差 × 投入产出"排序**：先补知识资产运营（切片治理），再补扩展性（向量后端抽象），再补多模态与生态（图片证据、数据源、Wiki 智能层）。
3. **先度量再优化**：Phase 0 先建评测集与基线，之后每个能力上线都要有指标对比。
4. **参考设计，不复制代码**：WeKnora 是 Go 栈，MOVO 是 Python 栈（FastAPI + Celery + MongoDB + Weaviate + Neo4j + Redis），以架构借鉴和 Python 重实现为主；如确需直接移植代码，遵守 MIT 许可（见 §10）。
5. **默认关闭、灰度、向后兼容**：所有新能力通过 `knowledge_document_settings` 开关控制；不破坏现有 MongoDB 文档与 Weaviate schema；旧数据可无损迁移。

---

## 2. 现状盘点（已核实）

| 模块 | MOVO 现状 | 代码位置 |
|---|---|---|
| 检索融合 | vector + keyword + generated_question + exact_identifier 四路 RRF，权重可配（默认 0.7 / 0.3 / 0.4 / 1.0），支持 `rrfK` | `services/document-parser/app/services/retrieval_service.py`（221 行）、`retrieval_selection.py`（69 行） |
| 问题索引 | 文档生成问题单独入 Weaviate collection，检索时召回并回填原块 | `services/document-parser/app/services/question_index.py`（80 行） |
| 精确标识 | 编号/标识符类查询走精确命中通道 | `exact_identifier_retrieval.py`（65 行） |
| 父子块 | 命中后扩展父块，单块 7000 字符、总量 24000 字符 | `parent_context.py`（63 行） |
| 重排 | 单点 reranker 调用，可配 topK/阈值/fallback | `reranker_provider.py`（170 行） |
| 向量库 | 仅 Weaviate（collection `AskAIKnowledgeChunks`）；设置里已预留 6 种类型但后端非 weaviate 直接抛错 | `vector_store.py`（332 行）、`knowledge_settings.py:83` |
| 文档解析 | docling 统一解析 + LibreOffice 转旧格式 + fallback + OCR；格式覆盖 pdf/docx/pptx/xlsx/xlsm/图片/txt/md/csv/json | `document_parsing_service.py`（977 行）、`libreoffice.py` |
| OCR | Office 内嵌图 OCR、PDF 页级 OCR 策略、PDF 文本恢复质量标记 | `office_image_ocr.py`（148）、`pdf_page_ocr.py`（42）、`pdf_ocr_policy.py`（46） |
| 切片 | 解析时切片 + `rag_chunk_optimizer.py`（397 行）；**无切片编辑/修订/回滚/发布** | `rag_chunk_optimizer.py`、`admin-api/routes/knowledge_documents.py`（仅 GET chunks） |
| Wiki | 生成流水线（总结 → 候选抽取 → 引用 → 合成）、版本快照 `knowledge_wiki_revisions`、贡献对账、manual_override、树/链接/索引、后台页面 | `services/document-parser/app/services/wiki_*.py`（978 行）；`admin-api/routes/knowledge_wiki.py`（含编辑、修订列表、恢复）；`admin-web/src/views/knowledge/KnowledgeWikiPage.vue` 等 |
| 知识图谱 | 实体/关系抽取、准入校验、qualifiers/assertion/state_evidence、Neo4j 存储、Cypher 检索、后台编辑（改名/合并/拆分/隐藏关系/回填） | `services/document-parser/app/services/graph_*.py`（887 行）；`admin-api/routes/knowledge_graph.py` |
| 统一检索 | 原文 / Wiki / 图谱三路并行召回 + 证据融合，带 `citation_ref`、`sourceAnchor`、`usage_targets` | `services/chat-api/app/enterprise_capabilities/knowledge/unified_search.py`（161 行）及同目录 reader/evidence 模块 |
| 权限 | 开源版共享知识 + 个人知识所有权/共享策略；企业版可替换策略；检索层有 scope 过滤 | `retrieval_access_policy.py`（173 行）、`search_scope.py`、`personal_knowledge/*` |
| 数据源 | 无文档数据源同步；`connectors/` 下的 feishu/dingtalk/wecom 是 IM 机器人 | `services/chat-api/app/connectors/*` |
| 设置项 | parse / embedding / vectorStore / retrieval（含 hybrid、rerank、questionGeneration、context、citation、index、wiki、graph）全量可配 | `apps/admin-web/src/api/knowledge-settings.ts`、`admin-api/routes/knowledge_settings.py` |
| 重建与维护 | 批量重建、向量清理、重试解析/索引/预览 | `admin-api/routes/knowledge_rebuild.py`、`document-parser/routes/vector_maintenance.py` |
| 检索追踪 | 仅日志级 `trace_stage` | `retrieval_trace.py`（18 行） |
| 测试 | document-parser + chat-api 共 464 个测试文件（含 retrieval/graph/wiki/question/parent-child 等） | `services/document-parser/tests/`、`services/chat-api/tests/` |

---

## 3. 差距矩阵（vs WeKnora v0.9.0 原生）

| # | 能力 | MOVO | WeKnora 原生（实测） | 差距 | 优先级 |
|---|---|---|---|---|---|
| 1 | 切片级治理（编辑/修订/回滚/发布） | 无 | `chunk.go` 1,041 行（UpdateDocumentChunk / ListChunkRevisions / RevertDocumentChunk / 图片同步 / 问题重建）；发布模型 261+903 行 | 大 | **P0** |
| 2 | 向量后端多实现 | 1 个（Weaviate） | 10 个（Doris/ES/Milvus/Neo4j/OpenSearch/Postgres/Qdrant/SQLite/TencentVectorDB/Weaviate），约 17,887 行；多存储实例注册表 | 大 | **P0** |
| 3 | 图片证据链 / 多模态 | 有 OCR，无图片召回与证据继承 | `image_evidence.go`（证据继承/保留）、`knowledgebase_search_image.go`（图片召回/回填）、`knowledge_multimodal.go`（VLM 任务与槽位治理） | 大 | **P1** |
| 4 | 文档解析广度与原文定位 | 10 类格式，pageNo 级 | 16 个专用 parser（含 EPUB/MHTML/XMind/网页/HTML）；`source_locator.py` 页几何 + 块坐标定位 | 中 | **P1** |
| 5 | Wiki lint / 健康分 / 自动修复 | 无 | `wiki_lint.go`：6 类问题（孤儿页/断链/过期引用/缺交叉引用/空内容/重复 slug）+ 0-100 健康分 + AutoFix | 中 | **P1** |
| 6 | Wiki Agent 编辑工具 | 无（仅后台人工编辑） | 12 个工具（写页/替换文本/重命名/删页/改链接/标记与处理问题/源引用/路由） | 中 | **P1** |
| 7 | Wiki 长文档 Map-Reduce 与并发批次 | 有分段候选抽取，无 Map-Reduce 与队列治理 | `wiki_ingest.go` 3,989 行：>32768 字 Map-Reduce、pending 队列、行认领、slug 锁、并发槽位、重试、去重、分类学 | 中 | **P1** |
| 8 | Wiki 修订裁剪与回滚 | 有恢复接口，无裁剪策略 | `wiki_page.go` 2,346 行：revision 裁剪、`RevertPageToVersion`、图谱子集、BFS 邻域、相似页查找 | 小 | P2 |
| 9 | 图谱检索融入统一检索 | 图谱关系读取 + 可选分支 | `graph_search.go` + `graph.go` 32KB + Neo4j 检索后端 | 中 | **P1** |
| 10 | 检索后处理（MMR/复合分/FAQ/多库扇出） | 部分（RRF、rerank、父子块） | `internal/reranking`（Rerank/CompositeScore/PreBoostScore/MMR/图像重排/可观测）、FAQ 检索、多库 fanout、store group | 中 | **P1** |
| 11 | 可观测性与评测 | 日志级 trace | 16 个检索测试文件、Langfuse 全链路、检索任务看板 | 中 | **P1** |
| 12 | 数据源同步连接器 | 无 | 11 个连接器（Confluence/DingTalk/Feishu/GitLab/IMA/Nextcloud/Notion/RSS/Seafile/WeComDrive/语雀），25,835 行，diff 引擎 + 同步日志 | 大（投入大） | **P2** |
| 13 | 权限与审计 | 组织权限 + 系统审计 | 多工作区 RBAC 四角色 + 资源归属 + 工作区审计日志 + 带 principal 的 API Key | 中 | P2 |
| 14 | 解析格式扩展（EPUB/XMind/HTML/网页/归档限制） | 无 | 16 parser + 归档限制/并发/流式 | 中 | P2 |
| 15 | 测试规模 | 464 | Go 2,346 + docreader 74（含 100 个 wiki 测试） | 大 | 贯穿各阶段 |

---

## 4. 总体路线图

```
Phase 0  度量与基线（2-3 周）
   ├─ 评测集与指标基线
   ├─ 检索分阶段 trace
   └─ 契约测试与回归门禁
Phase 1  核心治理与扩展（6-8 周）—— 解决 P0
   ├─ WP-1 切片级治理与发布
   ├─ WP-2 向量后端抽象与多存储
   ├─ WP-3 图片证据链与多模态
   └─ WP-8 检索与重排增强（MMR/复合分/FAQ 先行）
Phase 2  智能层（8-10 周）—— 解决 P1
   ├─ WP-4 Wiki 增强（lint/健康分/Agent 工具/Map-Reduce）
   ├─ WP-5 知识图谱增强（模板 + 检索融合）
   ├─ WP-6 文档解析与定位增强
   └─ WP-9 可观测性与评测（持续）
Phase 3  生态与平台（8-12 周）—— 解决 P2
   ├─ WP-7 数据源同步连接器
   ├─ WP-10 权限、审计与多租户
   ├─ WP-11 前端与产品体验
   └─ 格式扩展与持续调优
```

---

## 5. 详细工作包

### WP-1 切片级治理与发布（P0，约 4 人周）

**目标**：知识库从"只读"变为"可运营"——切片可编辑、可追溯、可回滚、可发布。

**现状**：`admin-api/routes/knowledge_documents.py` 只有 `GET /{document_id}/chunks`、`GET /{document_id}/chunks/{chunk_id}`；切片由解析任务生成，`knowledge_chunks` 无编辑历史。

**方案要点**：

1. **数据模型**：新增 `knowledge_chunk_revisions` 集合：
   `{_id, main_id, document_id, chunk_id, generation_id, revision, reason(edit|revert|reindex), text, contextual_text, title_path, content_type, page_no, ordinal, source_chunk_ids, edited_by, created_at}`
   保留现有 `knowledge_chunks` 作为"当前生效"集合，编辑时先快照到 revisions 再更新。
2. **编辑语义**：编辑只改 `text/contextual_text` 与必要元数据，不改 `chunk_id`（引用锚点稳定）；编辑后触发单块重嵌入，不走整文档重建；校验图片引用（参考 WeKnora `validateEditedChunkImages` / `syncEditedChunkImages` 的思路）。
3. **回滚**：`POST /{document_id}/chunks/{chunk_id}/revert` 把指定 revision 写回当前块并重新嵌入；支持按 revision 列表逐条回滚。
4. **发布模型**：引入 `publication_status`（draft/published/archived）与 `published_generation_id`，检索默认只命中已发布切片；现有 `active_generation_id` 逻辑兼容保留。
5. **索引同步**：编辑/回滚后同步 Weaviate 对应向量与关键词字段；同步失败进入重试队列，并在 `knowledge_usage` 记录变更审计。
6. **父块与问题索引**：编辑子块后重建父块内容（`rebuildParentContent` 思路）；该块已生成的派生问题标记失效或重新生成。

**改动落点**：

- `services/document-parser/app/services/`：新增 `chunk_revision_service.py`、`chunk_edit_service.py`；扩展 `document_indexing_service.py` 支持单块索引。
- `services/document-parser/app/api/routes/`：新增 `chunk_governance.py`（编辑、回滚、重嵌入、修订列表）。
- `services/admin-api/app/api/routes/knowledge_documents.py`：新增 `PUT /{document_id}/chunks/{chunk_id}`、`GET .../chunks/{chunk_id}/revisions`、`POST .../chunks/{chunk_id}/revert`、`POST /{document_id}/chunks/{chunk_id}/publish`。
- `apps/admin-web/src/views/knowledge/`：文档详情页增加切片编辑弹窗、修订抽屉、diff 视图。

**验收标准**：

- 编辑切片后 10 秒内检索命中新文本；原引用锚点 `chunk_id` 不变。
- 修订列表可按时间倒序查询；任意版本可回滚，回滚后检索结果与文本一致。
- 未发布切片不被检索命中（发布开关关闭时保持现有行为，零回归）。
- 现有 464 个测试中检索/索引相关用例全部通过；新增切片治理单测与接口契约测试。

**风险**：与现有 `active_generation_id` 代际模型冲突 → 先做兼容层，`published_generation_id` 缺省回退到 `active_generation_id`。

**估算**：后端 3 人周 + 前端 1 人周。

---

### WP-2 向量后端抽象与多存储（P0，约 5 人周）

**目标**：打破 Weaviate 单点绑定，支持多向量库与多存储实例，满足已有 ES/Milvus 客户与大规模场景。

**现状**：`vector_store.py` 只有 `WeaviateVectorStore`；`get_vector_store()` 对非 weaviate 抛 `VectorStoreError("已预留，当前默认实现为 Weaviate")`；设置页已列 6 种类型（weaviate/qdrant/milvus/elasticsearch/opensearch/pgvector）。

**方案要点**：

1. **抽象接口**（Python Protocol / ABC）：`ensure_schema`、`upsert`、`delete_by_document`、`delete_by_chunk`、`search_vector`、`search_keyword`、`search_hybrid`、`filter_ids`、`count`、`health`。
2. **适配器优先级**：Weaviate（保留）→ Qdrant → PostgreSQL/pgvector → Elasticsearch/OpenSearch（原生 BM25 关键词）→ Milvus。Doris/SQLite/TencentVectorDB 作为可选后续。
3. **注册表**：参考 WeKnora `RetrieveEngineRegistry` 的思路实现 `VectorStoreRegistry`：按 store id 注册多实例、同类型多存储、generation 变更重建、失败冷却（failure cooldown）、`CanRebuildStores`。
4. **配置**：`knowledge_document_settings.config.vectorStore` 增加 `storeId`、`instanceName`；`knowledgeBaseId` 可绑定指定 store；切换 store 时提供"重建迁移"任务（复用 `knowledge_rebuild.py` 批量重建）。
5. **关键词检索抽象**：Weaviate 用 BM25，ES/OpenSearch 用 match query，pgvector 用 `tsvector`/`pg_trgm`，Qdrant 用 payload 过滤 + 全文索引；统一返回 `{documentId, chunkId, score}`。
6. **健康检查与运维**：`vector_maintenance.py` 增加 store 级健康、索引统计、重建进度查询。

**改动落点**：

- `services/document-parser/app/services/vector_store.py` 拆为 `vector_stores/` 包（base.py、weaviate.py、qdrant.py、pgvector.py、elasticsearch.py、registry.py）。
- `services/admin-api/app/api/routes/knowledge_settings.py`：放开类型校验，增加 storeId 校验与连接测试。
- `services/document-parser/app/api/routes/vector_maintenance.py`：store 级维护接口。
- 依赖：`qdrant-client`、`elasticsearch`/`opensearch-py`、`psycopg`（按适配器引入，懒加载）。

**验收标准**：

- 同一套检索/索引契约测试在 Weaviate 与至少 1 个新后端（Qdrant）上全部通过。
- 设置页切换 store 类型后，重建任务可完成全量迁移，迁移前后检索召回对比达标（差异 < 2%）。
- 多存储实例可同时注册，单实例故障进入冷却不影响其他实例。

**风险**：不同后端打分不可比 → 统一在 `retrieval_selection` 的 rank/RRF 层归一化；适配器差异导致行为漂移 → 契约测试 + 金标评测集门禁。

**估算**：后端 4 人周 + 测试/运维 1 人周。

---

### WP-3 图片证据链与多模态（P1，约 4 人周）

**目标**：图片从"被 OCR 成文本"升级为"一等检索证据"，并支持 VLM 描述与图片召回。

**现状**：有 `office_image_ocr.py`、`pdf_page_ocr.py`、`pdf_ocr_policy.py`；图片只作为文本来源，无独立图片块、无图片召回、无证据继承。

**方案要点**：

1. **图片资产**：解析阶段为每个图片生成 `image_asset`（存储 URL、页号、bbox、OCR 文本、VLM 描述），切片关联 `image_asset_ids`。
2. **VLM 描述任务**：参考 `knowledge_multimodal.go` 的 `enqueueImageMultimodalTasks`/`buildImageTasks`，新增 Celery 任务 `image_multimodal`：调用 VLM 生成描述并写回图片块，带槽位治理与失败重试。
3. **图片召回**：`retrieval_service.py` 增加 `applyImageRecall` 分支：文本检索结果不足时按图片向量召回并回填；支持 `embeddingTakesImages` 开关。
4. **证据继承**：参考 `image_evidence.go`：`IsImageEvidence` / `InheritImageEvidence` / `TopKKeepingKept` / `CaptureImageEvidence` / `ContextImages`——当图片块被截断或合并时保留其证据标记，避免 topK 裁剪丢失图片证据。
5. **Schema 扩展**：Weaviate 增加 `contentType=image` 的块与 `imageUrl/imageAssetId` 字段；不破坏现有字段。
6. **展示**：`unified_search` 证据包中图片证据带 `imageUrl` 与 `sourceAnchor`；admin 预览页与 user-web 引用卡片展示图片缩略图。

**改动落点**：

- `services/document-parser/app/services/`：新增 `image_assets.py`、`image_multimodal.py`；修改 `document_parsing_service.py`、`vector_store.py`、`retrieval_service.py`、`retrieval_selection.py`。
- `services/chat-api/app/enterprise_capabilities/knowledge/unified_search.py`：图片证据字段透传。
- `apps/admin-web/src/views/knowledge/` 与 `apps/user-web/src/components/knowledge/`：图片证据展示。

**验收标准**：

- 含图文档上传后，图片可被独立召回（文本查询与图片描述语义匹配）。
- topK 截断后图片证据不丢失（单测覆盖 `InheritImageEvidence` 等价逻辑）。
- 关闭 `imageRecall` 开关时行为与现网一致。

**估算**：后端 3 人周 + 前端 1 人周。

---

### WP-4 Wiki 增强（P1，约 6 人周）

**目标**：把现有 Wiki 从"能生成"升级为"可维护、可自愈、可被 Agent 编辑"。

**现状**：`wiki_pipeline.py`（193 行）已有总结 → 候选 → 引用 → 合成；`wiki_store.py` 有 `knowledge_wiki_revisions`、`reconcile_document`、`manual_override`；`admin-api/routes/knowledge_wiki.py` 有页面编辑、修订列表、恢复接口。缺 lint、健康分、Agent 工具、长文档 Map-Reduce 与并发治理。

**方案要点**：

1. **Wiki lint**（参考 `wiki_lint.go`）：新增 `wiki_lint.py`，检测 6 类问题：`orphan_page`、`broken_link`、`stale_ref`、`missing_cross_ref`、`empty_content`、`duplicate_slug`；每项带 `severity`、`auto_fixable`、`target_slug`；输出 `health_score`（0-100）与统计；提供 `POST /knowledge/wiki/lint` 与自动修复接口。
2. **Wiki Agent 工具**（参考 `internal/agent/tools/wiki_*.go` 12 个工具）：在 chat-api / DSH 运行时注册 `wiki_search`、`wiki_read_page`、`wiki_write_page`、`wiki_replace_text`、`wiki_rename_page`、`wiki_delete_page`、`wiki_link_mutation`、`wiki_flag_issue`、`wiki_read_issue`、`wiki_update_issue`、`wiki_source_refs`、`wiki_route_resolver`；写操作走修订快照与 manual_override 保护。
3. **长文档 Map-Reduce 与批次治理**（参考 `wiki_ingest.go`）：超过 32,768 字（或按 token 预算）的文档分段 map-reduce 抽取 + 汇总；引入 pending 队列、认领与超时回收、slug 锁、并发槽位上限、失败重试、去重、分类学（taxonomy）；Lite/标准模式区分串行与并发。
4. **修订治理**：revision 裁剪策略（按数量/时间保留）、`RevertPageToVersion` 语义对齐、相似页查找与合并建议。
5. **检索联动**：检索阶段对命中 Wiki 页加权（参考 `wiki_boost.go`），并让 Wiki 证据进入统一证据包。
6. **前端**：Wiki 健康分面板、lint 问题列表与一键修复、修订 diff 视图（`WikiRevisionDrawer.vue` 已有基础）。

**改动落点**：

- `services/document-parser/app/services/`：新增 `wiki_lint.py`、`wiki_ingest.py`（批次与 Map-Reduce）；修改 `wiki_pipeline.py`、`wiki_store.py`、`wiki_tree.py`。
- `services/admin-api/app/api/routes/knowledge_wiki.py`：lint、健康分、自动修复接口。
- `services/chat-api/app/enterprise_capabilities/knowledge/`：Wiki 工具适配与加权。
- `apps/admin-web/src/views/knowledge/`：健康分与 lint 面板。

**验收标准**：

- lint 6 类问题可检出，健康分在测试集上稳定；一键修复后健康分提升且可回滚。
- Agent 写 Wiki 页产生 revision，manual_override 保护生效。
- 长文档（>5 万字）Wiki 生成不截断、不超时，产出页数覆盖度达标。
- 现有 wiki 测试全部通过，新增 lint/ingest 测试。

**估算**：后端 4.5 人周 + 前端 1.5 人周。

---

### WP-5 知识图谱增强（P1，约 4 人周）

**目标**：图谱从"可抽取可查看"升级为"可检索、可融合进统一证据、可评测"。

**现状**：`graph_extraction.py`（169 行）、`graph_store.py`（136 行）、`graph_retrieval.py`（40 行）；Neo4j 存 `KgEntity`/`KgFact`，带 tenant、qualifiers、assertion、state_evidence；`admin-api/routes/knowledge_graph.py` 已有实体改名/合并/拆分、关系隐藏/显示、回填、任务列表；`unified_search.py` 有 graph 分支。

**方案要点**：

1. **抽取模板可配置**：参考 `graph_extraction.yaml`（11 类实体：Person/Organization/Location/Product/Event/Date/Work/Concept/Resource/Category/Operation），在 `knowledge_document_settings.config.graph` 中支持自定义实体类型与关系类型目录；保留现有 1-40 关系类型校验。
2. **图谱检索增强**（参考 `graph_search.go`）：除现有词项匹配外，增加 seed 实体向量/关键词召回 + 一跳/两跳邻域扩展 + qualifiers/state_evidence 过滤，返回带引用锚点的关系证据。
3. **检索融合**：`unified_search.py` 把图谱关系作为独立证据类型与原文/Wiki 证据合并，带 `citation_ref`；支持 `graphWeight` 与开关。
4. **质量与评测**：补充抽取准确率/召回率评测集；对 `assertion`（established/negated/uncertain）与 `state_evidence` 做回归测试。
5. **前端**：图谱检索结果在引用抽屉中展示关系路径；`GraphInspector.vue` 增加证据溯源。

**改动落点**：

- `services/document-parser/app/services/graph_*.py`：检索增强、模板加载、评测钩子。
- `services/chat-api/app/enterprise_capabilities/knowledge/graph_reader.py`、`unified_search.py`：融合与权重。
- `apps/admin-web/src/views/knowledge/KnowledgeGraphPage.vue`、`GraphInspector.vue`。

**验收标准**：

- `graphEnabled=true` 时统一检索返回图谱证据，且每条证据可追溯到 `KgFact` 与原文块。
- 图谱检索在评测集上相对基线的 recall 提升可量化；关闭开关零影响。
- 现有 graph 测试全部通过。

**估算**：后端 3 人周 + 前端 1 人周。

---

### WP-6 文档解析与原文定位增强（P1/P2，约 5 人周）

**目标**：提升格式覆盖与引用定位精度，向 WeKnora docreader 的广度与定位能力靠拢。

**现状**：docling 统一解析 + LibreOffice；`document_parsing_service.py` 977 行；定位到 pageNo；16 个专用 parser 在 WeKnora，MOVO 缺 EPUB/XMind/HTML/网页/MHTML 等。

**方案要点**：

1. **原文定位**（参考 `docreader/parser/source_locator.py` 的 `PageGeometry`、`page_blocks`、`locate_lines`、`normalize_with_positions`）：PDF 输出块级 bbox（页号 + 坐标），`sourceAnchor` 从 chunk 级升级为可高亮坐标；前端预览高亮命中。
2. **格式扩展**：按需求优先级补 EPUB、XMind、HTML/网页、MHTML、CSV/JSON（已有）、Markdown（已有）；复杂格式走专用 parser，失败回退 docling。
3. **工程健壮性**：归档解压限制（大小/文件数/路径穿越）、并发解析、流式处理、文档级超时与重试；PDF OCR 质量统计与 `reviewPages` 提示。
4. **表格与 Office 细节**：参考 docreader 的 docx 合并、xlsx 修复/合并、pptx 媒体处理思路，补齐表格切片保真度。
5. **质量评测**：建立解析回归集（每格式样本 + 预期关键字段），输出解析成功率、字符保真度、定位命中率。

**改动落点**：

- `services/document-parser/app/services/document_parsing_service.py` 及新增 `parsers/` 模块。
- `services/document-parser/app/services/pdf_text_recovery.py`、`pdf_ocr_policy.py`。
- `apps/admin-web/src/views/knowledge/KnowledgeDocumentPreviewPage.vue`（高亮坐标）。

**验收标准**：

- 定位命中率（引用块能定位到页/坐标）在测试集 ≥ 95%；PDF 高亮可点。
- 新增格式各有解析单测与回归样本；解析失败可降级不阻断。
- 解析耗时 P95 不劣化超过 20%。

**估算**：后端 4 人周 + 前端 1 人周。

---

### WP-7 数据源同步连接器（P2，约 10 人周）

**目标**：支持外部知识源自动同步，减少手工上传。

**现状**：无文档数据源同步；`connectors/` 是 IM 机器人（feishu/dingtalk/wecom）。

**方案要点**：

1. **同步框架**（参考 `internal/datasource/README.md`）：`data_sources`（配置与状态）、`sync_logs`（历史与元数据）集合；Connector 接口（连接校验、列出资源、拉取、增量）；DataSourceService（创建/更新/手动同步/暂停/校验）；Celery beat 定时调度；diff 引擎识别新增/更新/删除；失败重试与告警。
2. **连接器优先级**：飞书（知识库 + 云盘）→ 钉钉 → 企业微信微盘 → Notion → Confluence → GitLab → 语雀 → RSS → Nextcloud/Seafile → IMA。先做飞书、钉钉、企微（与现有 IM 机器人同域，复用鉴权与配置体系）。
3. **权限**：数据源绑定目录/知识库，同步文档继承其可见范围；删除同步文档走回收/归档而非硬删。
4. **后台管理**：连接器配置页、同步任务列表、日志、手动触发、暂停/恢复。

**改动落点**：

- `services/admin-api/app/api/routes/`：新增 `knowledge_datasources.py`、`knowledge_sync.py`。
- `services/admin-api/app/services/datasource/`：框架与各 connector（或独立 worker）。
- `apps/admin-web/src/views/knowledge/`：数据源管理页。

**验收标准**：

- 至少 2 个连接器端到端跑通：连接校验、全量同步、增量同步、删除回收、失败重试。
- 同步任务可观测（日志、状态、耗时）；不影响在线检索性能。
- 连接器凭据加密存储（复用 `secret_codec`）。

**估算**：框架 3 人周 + 首批 2 个连接器 4 人周 + 后台/前端 3 人周。

---

### WP-8 检索与重排增强（P1，约 4 人周）

**目标**：补齐检索后处理与召回策略，提升回答质量与多样性。

**现状**：`retrieval_service.py` 四路 RRF + rerank + 父子块扩展 + 访问策略；无 MMR、无复合分、无 FAQ、无多库扇出。

**方案要点**：

1. **MMR 多样性**（参考 `internal/reranking/mmr.go`）：`SelectMMR(results, k, lambda)`，配置 `rerank.mmrEnabled/lambda`。
2. **复合分与预加权**（参考 `rerank.go` 的 `CompositeScore`/`PreBoostScore`）：模型分与基础分按比例合成，支持 FAQ boost、标题命中 boost；阈值过滤与 fallback 策略已有，补齐"全低分回退"语义。
3. **FAQ**：问答对作为一等块（问题 + 答案），检索时直接命中 FAQ 优先返回；支持导入/批量创建/去重。
4. **多库扇出与 store group**（参考 `knowledgebase_search_fanout.go` / `storegroup`）：跨知识库并行召回 + 统一融合；多存储实例分组检索。
5. **查询改写**：`remote_knowledge_rag_service` 已有 `enableRewrite`，统一到主检索链路并加开关。
6. **问题生成增强**：支持对已生成问题重新生成（`RegenerateChunkQuestions` 思路），问题带 revision 元数据。
7. **评测门禁**：每次调参在评测集上跑 recall@k / MRR / nDCG / 延迟对比。

**改动落点**：

- `services/document-parser/app/services/retrieval_service.py`、`retrieval_selection.py`、`question_index.py`、`reranker_provider.py`。
- 新增 `faq_store.py`、`mmr.py`、`query_rewrite.py`。
- `admin-api/routes/knowledge_settings.py`：新增配置项。
- `apps/admin-web/src/api/knowledge-settings.ts`。

**验收标准**：

- 评测集上 recall@10 与 MRR 不劣于基线，开启 MMR 后重复内容占比下降。
- FAQ 命中时答案直接返回且引用可溯源。
- 所有开关默认值与现网行为一致。

**估算**：后端 3.5 人周 + 配置/前端 0.5 人周。

---

### WP-9 可观测性与评测体系（P1 起持续，约 3 人周）

**目标**：让检索质量可量化、可回归。

**方案要点**：

1. **分阶段 trace**：在 `retrieval_trace.py` 基础上，把各阶段（候选、融合、重排、上下文扩展、最终选择）的数量、分数分布、耗时写入 `knowledge_retrieval_traces`（只存元数据，不存正文/查询），支持按 requestId 查询；后台诊断页展示。
2. **指标**：召回率、MRR、nDCG、引用命中率、P50/P95 延迟、解析成功率、Wiki 健康分、索引重建耗时。
3. **评测集**：100-200 条问答对（覆盖原文/Wiki/图谱/图片/FAQ 场景），带预期文档与块；CI 中跑检索回归，指标劣化超阈值阻断合并。
4. **测试补齐**：参考 WeKnora 的检索测试（16 个文件）补契约测试（document-parser ↔ chat-api）、集成测试（docker compose 起 Weaviate/Neo4j/Mongo/Redis）、E2E（`qa/` 下 Playwright）。
5. **可选链路追踪**：接入 Langfuse 或等价方案追踪检索与生成链路（按需）。

**改动落点**：

- `services/document-parser/app/services/retrieval_trace.py`、新增 `retrieval_trace_store.py`。
- `services/admin-api/app/api/routes/knowledge_usage.py` 或新增诊断路由。
- `qa/` 下评测与回归脚本；`services/*/tests/`。

**验收标准**：

- 任意检索请求可按 requestId 查看各阶段漏斗与耗时。
- CI 跑评测集并输出报告；劣化门禁生效。
- 新增契约/E2E 测试覆盖主链路。

**估算**：2 人周 + 持续投入。

---

### WP-10 权限、审计与多租户（P2，约 4 人周）

**目标**：面向企业多租户的知识治理能力。

**现状**：`retrieval_access_policy.py` 开源版策略 + 企业版可替换；`admin-api` 已有系统审计与图谱审计钩子。

**方案要点**：

1. **RBAC**：知识库/目录/文档/数据源级权限（查看/编辑/管理），角色可配；检索层 scope 过滤与权限一致。
2. **审计日志**：所有写操作（切片编辑/回滚、Wiki 编辑、图谱编辑、数据源变更、设置变更）写审计日志，可查询导出；复用现有 `system_audit` 机制。
3. **API Key / principal**：对外 API 访问知识库支持 scoped API key 与 principal 模型，可限制知识库范围与操作。
4. **多工作区/存储实例隔离**：与 WP-2 的 store 绑定联动。

**验收标准**：

- 权限矩阵测试覆盖四类角色；越权访问被检索层与接口层同时拦截。
- 审计日志可按操作者/对象/时间检索。

**估算**：3 人周 + 前端 1 人周。

---

### WP-11 前端与产品体验（P1-P2，约 5 人周）

**目标**：把后端能力变成可用的界面。

**内容**：

- **admin-web**：切片编辑器（编辑/修订/diff/回滚/发布）、Wiki 健康分与 lint 面板、数据源管理页、检索诊断页、向量后端切换与迁移向导、图谱证据溯源。
- **user-web**：图片证据展示、Wiki 引用、原文定位跳转高亮、FAQ 命中样式。
- **一致性**：沿用现有 `apps/admin-web/src/views/knowledge/` 与 `apps/user-web/src/components/knowledge/` 的组件与样式规范；中文文案走 `locales/modules/wiki.ts` 等。

**验收标准**：核心流程有 Playwright E2E（`qa/`）；移动端/桌面端布局符合现有规范。

**估算**：5 人周。

---

## 6. 数据模型变更汇总（MongoDB）

| 集合 | 变更 | 说明 |
|---|---|---|
| `knowledge_chunks` | 增加 `publication_status`、`edited_at`、`edited_by`、`revision`、`image_asset_ids` | 向后兼容，缺省值视为 published |
| `knowledge_chunk_revisions` | 新增 | 切片修订快照 |
| `knowledge_wiki_revisions` | 增加 `reason` 枚举与裁剪元数据 | 现有集合扩展 |
| `knowledge_wiki_lint_reports` | 新增 | lint 报告与健康分历史 |
| `knowledge_image_assets` | 新增 | 图片资产（URL、bbox、OCR、VLM 描述） |
| `knowledge_document_settings.config` | 扩展 `vectorStore.storeId`、`retrieval.mmr`、`retrieval.faq`、`graph.entityTypes`、`wiki.lint`、`retrieval.imageRecall` | 均为可选字段 |
| `knowledge_retrieval_traces` | 新增 | 元数据级检索追踪 |
| `knowledge_datasources`、`knowledge_sync_logs` | 新增 | 数据源与同步日志 |
| `knowledge_publications` | 新增（或复用 generation 字段） | 发布状态与发布代际 |

**Weaviate schema 扩展**（向后兼容）：`contentType` 支持 `image`；新增 `imageAssetId`、`imageUrl` 属性；新后端按适配器 schema 实现。

---

## 7. 接口变更汇总（admin-api / document-parser）

| 方法 | 路径 | 用途 | 所属 WP |
|---|---|---|---|
| PUT | `/api/knowledge/documents/{document_id}/chunks/{chunk_id}` | 编辑切片 | WP-1 |
| GET | `/api/knowledge/documents/{document_id}/chunks/{chunk_id}/revisions` | 修订列表 | WP-1 |
| POST | `/api/knowledge/documents/{document_id}/chunks/{chunk_id}/revert` | 回滚 | WP-1 |
| POST | `/api/knowledge/documents/{document_id}/chunks/{chunk_id}/publish` | 发布/下线 | WP-1 |
| POST | `/api/settings/knowledge/vector-store/test` | 连接测试 | WP-2 |
| POST | `/api/knowledge/rebuild/migrate-store` | 存储迁移 | WP-2 |
| POST | `/api/knowledge/wiki/lint` | 运行 lint | WP-4 |
| POST | `/api/knowledge/wiki/lint/fix` | 自动修复 | WP-4 |
| GET | `/api/knowledge/wiki/health` | 健康分 | WP-4 |
| GET | `/api/knowledge/datasources` 等 | 数据源 CRUD/同步 | WP-7 |
| GET | `/api/knowledge/retrieval/traces/{request_id}` | 检索诊断 | WP-9 |

document-parser 新增内部路由：切片编辑/重嵌入、图片多模态任务、Wiki 批次任务、图谱检索增强；均带服务 token 鉴权（复用现有 `DOCUMENT_PROCESSING_SERVICE_TOKEN`）。

---

## 8. 测试与验收策略

1. **单元测试**：每个 WP 新增服务逻辑必须有单测（切片修订、向量适配器契约、lint 规则、MMR、图片证据继承等）。
2. **契约测试**：document-parser 检索接口 ↔ chat-api `retrieval_client` 的请求/响应契约，覆盖新增字段。
3. **集成测试**：docker compose 起 Mongo/Redis/Weaviate/Neo4j，跑端到端索引 → 检索 → 引用。
4. **评测集**：100-200 条问答，覆盖原文/Wiki/图谱/图片/FAQ/精确标识；指标：recall@10、MRR、nDCG@10、引用命中率、P50/P95 延迟、解析成功率、Wiki 健康分。
5. **回归门禁**：CI 跑评测集与现有 464 个测试；指标劣化超过阈值阻断合并。
6. **E2E**：`qa/` 下 Playwright 覆盖切片编辑/回滚、Wiki 编辑与恢复、图谱检索引用、数据源同步。

---

## 9. 排期与人力建议

假设投入：后端 2-3 人、前端 1 人、QA 0.5 人。

| 阶段 | 周期 | 交付 | 出口标准 |
|---|---|---|---|
| Phase 0 | 2-3 周 | 评测集、基线报告、检索 trace、契约测试骨架 | 基线指标入库；CI 可跑 |
| Phase 1 | 6-8 周 | WP-1 切片治理、WP-2 向量抽象（Weaviate+Qdrant）、WP-3 图片证据链、WP-8 部分（MMR/复合分） | P0 全部上线且默认兼容；评测集无劣化 |
| Phase 2 | 8-10 周 | WP-4 Wiki 增强、WP-5 图谱增强、WP-6 解析与定位、WP-9 评测持续 | Wiki lint/健康分、Agent 工具、图谱融合、定位命中率达标 |
| Phase 3 | 8-12 周 | WP-7 数据源（首批 2 个）、WP-10 权限审计、WP-11 前端、格式扩展 | 2 个连接器端到端；审计与 RBAC 上线 |

**可快速见效的"快赢"项**（1-2 周内可先做，纳入 Phase 1 前置）：
- Wiki lint + 健康分（规则明确、纯读计算、风险低）。
- 切片修订快照 + 恢复（先不做发布模型，最小可用）。
- 检索 trace 结构化 + 评测集。
- MMR 与复合分（改 `reranker_provider` 与 `retrieval_selection`）。

---

## 10. 合规与许可

- WeKnora 采用 **MIT** 许可。**仅参考设计/思路重实现**不涉及复制；若直接移植代码片段，必须保留原始版权声明与许可文本，并在 `THIRD_PARTY_NOTICES.md` 中登记（MOVO 仓库已有该机制，可参照 `psar-smart-review` 的做法）。
- `开源项目/WeKnora-main/` 为本地对照源码，已加入 `.gitignore`，不随仓库分发；如未来需要随产品分发，须单独做许可合规审查。
- 新引入的 Python 依赖（qdrant-client、elasticsearch、psycopg 等）需检查许可证并登记。

---

## 11. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| 切片发布模型与现有 generation 机制冲突 | 检索回归 | 兼容层 + 开关灰度；先做修订/恢复，再做发布 |
| 多向量后端行为差异 | 召回漂移 | 契约测试 + 评测集门禁；先 Qdrant 试点再扩 |
| 图片 VLM 成本与延迟 | 摄入变慢、费用上升 | 任务异步化 + 槽位治理 + 按需开关；仅对关键图生成 |
| Wiki Agent 写操作误改 | 知识污染 | manual_override + 修订快照 + 权限校验 + 可回滚 |
| 数据源连接器鉴权复杂、平台 API 变更 | 同步失败 | 抽象 Connector 接口 + 重试 + 告警；先做 2 个验证 |
| 大规模索引迁移耗时 | 影响线上 | 后台批量重建 + 双写过渡 + 可回退 |
| 测试与评测投入不足 | 质量不可控 | Phase 0 先建评测集，CI 门禁强制 |

---

## 12. 附录：WeKnora v0.9.0 参考源码索引

> 位置：`开源项目/WeKnora-main/`（本地对照，不提交）

| 能力 | 参考路径 | 规模/要点 |
|---|---|---|
| 向量后端（10 个） | `internal/application/repository/retriever/{weaviate,qdrant,milvus,elasticsearch,opensearch,postgres,doris,sqlite,tencentvectordb,neo4j}/` | 约 17,887 行 |
| 引擎注册表 | `internal/application/service/retriever/{registry,factory,composite}.go` | 多 store 注册、generation 重建、失败冷却 |
| 检索融合 | `internal/application/service/knowledgebase_search_fusion.go` | 加权 RRF 归一化 |
| 检索主流程 | `internal/application/service/knowledgebase_search*.go` | 6,305 行；HybridSearch、rerank、image recall、fanout、FAQ |
| 重排 | `internal/reranking/{rerank,mmr,image,passage,observability}.go` | 复合分、MMR、图像重排 |
| 切片器 | `internal/infrastructure/chunker/` | 7,247 行；标题层级、启发式、token 预算、保护区间 |
| 切片治理 | `internal/application/service/{chunk,chunk_write,knowledge_publication}.go`、`repository/chunk_revision*` | 编辑/修订/回滚/发布 |
| 问题生成 | `internal/application/service/knowledge_question_generation.go` | 生成、解析、重新生成 |
| Wiki 摄入 | `internal/application/service/wiki_ingest*.go` | 3,989 行；Map-Reduce、队列、并发 |
| Wiki 页面 | `internal/application/service/wiki_page.go`、`wiki_lint.go`、`wiki_linkify.go` | 版本、回滚、图谱子集、lint、自动修复 |
| Wiki Agent 工具 | `internal/agent/tools/wiki_*.go` | 12 个工具 |
| 知识图谱 | `internal/application/service/{graph,graph_search}.go`、`config/prompt_templates/graph_extraction.yaml` | 11 类实体抽取 |
| 多模态 | `internal/application/service/{knowledge_multimodal,knowledgebase_search_image}.go`、`internal/searchutil/image_evidence.go` | VLM 任务、图片召回、证据继承 |
| 文档解析 | `docreader/parser/`（16 个 parser）、`docreader/splitter/`、`docreader/parser/source_locator.py` | 15,746 行；页几何定位 |
| 数据源连接器 | `internal/datasource/connector/{feishu,dingtalk,wecomdrive,notion,confluence,gitlab,yuque,rss,nextcloud,seafile,ima}/` | 11 个，25,835 行 |
| 数据源框架 | `internal/datasource/README.md`、`connector.go` | 调度、diff、同步日志 |
| 测试规模 | `**/*_test.go`、`docreader/tests` | Go 2,346 个测试文件，docreader 74 个 |
