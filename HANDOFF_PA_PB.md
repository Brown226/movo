# PA / PB 修复交接文档

> 本提交把「PA（批次 A）+ PB（批次 B）」的当前全部进度（含已完成 / 部分完成 / 未开始）连同工作区里既有的未提交改动（密保找回、自助注册、应用中心 portal 等）一起归档，供他人接手。
> 登录页 `apps/user-web/src/components/login/LoginLanding.vue` 的外观样式未被本次改动（其 diff 是此前已有的找回密码 / 自助注册入口接线）。

## 一、环境

| 项 | 值 |
|---|---|
| 仓库 | `C:\Work\自建工作\movo` |
| user-web | :3000 (vite) |
| admin-web | :3100 (vite) |
| chat-api | :8000 (uvicorn --reload) |
| 管理后端 | :8100（目录名被占位符化为 `services/admin-api/`） |
| DSH Runtime Host | Docker `movo-dsh-runtime-host-1` :8101 |
| 模型网关 | http://127.0.0.1:3425/v1 |
| Mongo | 容器 `movo-mongo-1` :27017 库 `gragentic` |
| Node | `C:\Program Files\WorkBuddy Console\node.exe` |
| Python | `services/chat-api/venv/Scripts/python.exe` |
| Docker CLI | `C:\Users\Administrator\AppData\Local\Programs\DockerDesktop\resources\bin\docker.exe` |

重启单个服务：`powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\Administrator\movo-local\dev\start-dev.ps1 -Only chat-api`

陷阱：
- `start-dev.ps1` 必须保持 UTF-8 BOM；它生成的 `run-*.cmd` 是 GBK，手改 `.cmd` 必须保持 GBK，否则中文路径乱码导致服务起不来。
- PowerShell 5.1 不支持 `? :`。
- 内联 `python -c` / `node -e` 含引号或 `$` 极易被吞 → 一律写临时 `.py` / `.cjs` 到 `C:\Users\Administrator\AppData\Local\Temp\opencode\` 再执行。
- 本机运行时没有 `run_mcp` / `Task`，子代理会卡死；实际可用通道是原生 `read/edit/write/shell/grep/glob` 或 `ToolSearch`+`DeferExecuteTool` 调 `client_*`。

## 二、PA 完成度

### PA-1 本机模型对话链路 — ✅ 完成并实测
- `services/chat-api/.env`（被 gitignore，未提交）：`DSH_MODEL_GATEWAY_URL=http://host.docker.internal:8000/internal/dsh/model/generate`、`DSH_TOOL_GATEWAY_URL=http://host.docker.internal:8000/internal/dsh/tools`、`BACKEND_INTERNAL_BASE_URL=http://127.0.0.1:8000`、`SELF_REGISTRATION_ENABLED=true`。
- DB `admin_model_instances`：MiniMax 改为 `trae-cn/minimax-m4`；所有 `base_url` 统一 `http://127.0.0.1:3425/v1`；默认模型 `6b2a6f4e9d2f58a329b2089a`（`workbuddy-ai/deepseek-v4.1-flash`）；`max_context_tokens` 修正为 1000000。
- `app/llm/configured_models.py` 新增 `_normalize_provider_base_url()`：宿主机运行时把 `host.docker.internal` 换成 `127.0.0.1`。
- 实测真实 `/api/chat/completions` 正常返回正文；根因是 DSH 容器回调 `127.0.0.1:8000` 指向容器自身。

### PA-2 思考链透传 / 错误码分层 / 端到端测试 — ✅ 后端+前端主体完成，管理端待联调
已完成：
- `app/llm/types.py`（`Message.reasoning_content`、`LLMResponse.reasoning_content`）、`app/llm/providers/default_openai.py`（`_extract_reasoning`，流式/非流式）、`app/dsh_runtime/model_gateway/stream_guard.py`（纯 reasoning 不算空流）、`app/dsh_runtime/model_gateway/service.py`（yield `reasoning-delta`、纯思考兜底、`model_provider_unreachable`）。
- DSH 插件 `dsh/runtime-host/src/askai-model-gateway-plugin.mjs`（reasoning 块状态机，已 docker cp 进容器并重启生效）、`official-host/event-compat.mjs`（展开 `reasoning-chunks`，已拷进容器）。
- `app/dsh_runtime/events/projection.py`（`item_kind='reasoning'` 投影 + `_wrap()`，不吞正文）、`events/failure_details.py`（`classify_public_failure` → MODEL_CALLBACK_UNREACHABLE / MODEL_PROVIDER_UNREACHABLE / INSUFFICIENT_QUOTA）、`event_mapper.py`（尊重 `retryable`）。
- 前端：新建 `features/execution-v3/components/ReasoningItem.vue`；`protocol.ts` 加 `'reasoning'`；`executionStore.ts`、`ExecutionViewV3.vue` 接入；新建 `locales/paRuntimeMessages.ts` 并展开进 `messages.ts`；`failureMessage.ts` 映射新码。
- 死接口：删 `useChatStream.ts` 的 `resolvePermission`（原请求不存在的 `/api/chat/permission`）；`ChatWindow.vue` 改调 `api/toolApprovals.ts` 的 `decideToolApproval`。
- 端到端测试后端：新建 `app/services/model_e2e_test.py`（`run_dsh_e2e_model_test`，走真实 DSH 容器跑一轮并清理 runtime）；`app/api/endpoints/models.py` 新增 `POST /api/models/{model_id}/test-dsh`。
- 管理端转发：`services/admin-api/app/services/model_connectivity.py` 加 `backend_dsh_e2e_model_test`；`app/api/routes/models.py` 加 `POST /api/models/instances/{id}/test-dsh`（遵循该目录 AGENTS.md：英文注释/日志）。
- admin-web：`api/models.ts` 加 `testModelDshE2e`；`views/models/ModelsPage.vue` 加「端到端链路测试」按钮与结果块；新建 `locales/modules/modelE2eTest.ts` 并展开进 admin `messages.ts`。
实测：`/api/models/{id}/test-dsh` 返回 `{ok:true, stage:'completed', reply_preview:'正常正常'}`；真实流中出现 `item_kind:'reasoning'` 的 `item.delta`。
遗留：`:8100` 进程仍是旧代码，`/test-dsh` 未出现在运行中服务的 `/openapi.json`（源码已写好），需重启该服务；管理端按钮未做浏览器联调（`vue-tsc` 已过）。

### PA-3 安全三漏洞 — ✅ 主体完成
已完成：
- 新增 `app/services/rate_limit.py`（`enforce_rate_limit`，超限 429 `rate_limited`，`reset_rate_limits_for_tests`）。
- 新增 `app/services/url_safety.py`（`validate_public_http_url` 拒绝私网/回环/链路本地/组播/保留地址及 100.64/10、192.0.0/24、198.18/15；`allowed_private_hosts` 读 `EXTERNAL_TOOL_HTTP_ALLOW_HOSTS`）。
- 新增 `app/services/document_access.py`（`assert_object_path_access(db, *, principal, object_path, write=False)`，403 `artifact_access_denied`）。
- `app/api/endpoints/documents.py`：render/sign/edit-source/save-blueprint/render-presentation-pptx/fetch 全部改用 `principal.user_id` + 归属校验，不信任客户端 `user_id`；`save-blueprint` 支持 `base_sha256`(409 version_conflict)、`save_as_new`、覆盖前自动备份、返回 `sha256`。
- `app/services/external_tools.py`：SSRF 校验 + 手动重定向 ≤3 跳逐跳校验 + 跨域剥离敏感头 + 256KB 上限 + `_redact_for_log` 日志脱敏。
- `app/api/endpoints/account_recovery.py` + `app/services/account_recovery.py`：`SELF_REGISTRATION_ENABLED` 开关（`config.py` 新增字段，`product/extensions.py` 的 `is_self_registration_enabled()` 与 `capability_payload()` 同步）；限流（注册 10/h/IP，找回问题 10/min/IP+5/min/账号，重置 10/min/IP+5/min/账号）；账号不存在或未设密保返回结构一致的确定性伪问题（name/orgName 置空）；`find_reset_target_user` 限单租户；重置统一 400 `invalid_recovery_credentials` + dummy 哈希防时序；会话撤销限定 `main_id`。
- 前端 `api/securityQuestions.ts` 补 `invalid_recovery_credentials` / `self_registration_disabled` / `rate_limited` 文案。
测试：`tests/auth/test_account_recovery_and_registration.py` + `tests/services/test_external_tools_http_proxy.py` + `tests/services/test_http_tool_response.py` → 22 passed。
遗留：未新增 `tests/security/test_pa_security_fixes.py` 综合测试（IDOR / SSRF 重定向与跨域剥头 / caplog 无 secret / 开关 403 / 伪问题结构一致 / 跨租户不改密 / 限流 429）；`documents.py` 归属校验无独立单测。

### PA-4 假按钮收尾 — ⚠️ 部分完成
已完成：死 `/api/chat/permission` 删除并改接真实审批；`ExternalSearchSettingsPage.vue` 向量库下拉只留 Weaviate。
未完成：
- `email_draft`（`registries/artifacts.ts` 仍 `actions:['edit']`）点击掉进通用 Markdown 编辑框、`regenerateDocument` 静默失败 → 需专用弹窗（主题/正文/复制/导出 `.eml`）。
- `code_diff` 需只读 diff 展示；`.diff` / `.patch` 未加进 `app/services/chat_file_previews.py` 的 `CODE_SUFFIXES`。
- 无 Blueprint 的 PPT 导出（`useDocumentEditors.ts` 的 `confirmPresentationPreview`）仍静默 `return`，需明确提示。

## 三、PB 完成度

### PB-1 知识引用与证据链 — ❌ 未开始
- 后端 `app/dsh_runtime/evidence_citations.py` 的 `annotate_citations`：保留 `#knowledge-source=` 链接识别；仅当无链接时识别正文纯角标 `[n]`（先剥代码块与行内代码，正则 `(?<!!)\[(\d{1,3})\](?!\()`），命中 sources 第 n 项标 `cited`。**务必保持 `tests/dsh_runtime/test_explicit_evidence_citations.py` 原断言不回归**（无链接无角标时仍为 `candidate`）。
- 前端 `features/execution-v3/domain/evidenceCitations.ts`：**不改** `answerEvidenceBundle`（`tests/evidence-citations.test.ts` 依赖），新增 `resolvableEvidenceSources()` 与 `assignCitationNumbers()`。
- `delivery.ts`：`EvidenceSourceItem` 加 `citationNumber?: number`，`citation_status` 加 `'retrieved'`。
- `components/chat/useEvidenceViewer.ts`：用上述函数控制「查看依据」可见性与抽屉数据；`openCitation` 无匹配时回退开抽屉。
- `EvidenceDrawer.vue` / `EvidenceSourceBadges.vue`：固定 `[n]` 徽标 + 「引用来源 / 检索来源」标签。
- `KnowledgeSourceViewer.vue`：约 1166/1168 行 `idx + 1` 改 `source.citationNumber`；选中滚动定位；预览 409 显示「文档预览转换中」+ 自动重试 + 手动刷新；加「下载原件」按钮（后端 `GET /api/knowledge/sources/documents/{document_id}/download` 已实现并注册）。

### PB-2 交付物版本/另存/插图 — ⚠️ 后端完成，前端未做
已完成（后端，路由已验证可加载）：
- 新增 `app/services/document_version_store.py`（`record_document_version(db, *, main_id, user_id, object_path, content, content_type, label, source)`、`get_version_by_id`、`serialize_version`；集合 `document_versions`；单对象最多 50 版，单版 ≤5MB）。
- 新增 `app/api/endpoints/document_versions.py`：`GET /api/documents/versions`、`POST /api/documents/versions/record`、`GET /api/documents/versions/{id}`、`POST /api/documents/versions/{id}/restore`（`base_sha256` 冲突 409、覆盖前自动备份、默认生成 `_restored_v...` 新路径）。
未完成（前端）：`api/documents.ts` 补 `base_sha256`/`save_as_new`/`sha256` 与版本 API；`DocumentEditorDialog.vue` 历史版本/回滚面板 + 暗色修复；`PresentationEditor.vue` 传 `base_sha256` 处理 409、加「另存为新版本」、接图表插入（后端 `POST /api/documents/render-chart-svg` 已存在）；无 pytest。

### PB-3 搜索/分享/导出 — ⚠️ 后端主体完成，前端未做
已完成（后端，路由已验证可加载）：新增 `app/api/endpoints/session_exports.py`：`POST /api/sessions/{session_id}/export`，body `{"format":"md"|"docx"}`，经 `SessionReadAuthorizer` 鉴权，docx 用 python-docx（1.1.2 已装），返回附件流。
未完成：
- `session_snapshots.py` 去掉 `snapshot_requires_desktop_code`（约 45–47 行）、`SnapshotRequest` 加 `expiresInHours`、新增 `GET /api/sessions/{session_id}/snapshot-shares`。
- `sessions.py` `/sessions/search`（约 842 行 `message_limit = max((offset+limit)*12, 120)`）先截最新 120 条会漏老会话 → 改聚合或扩大扫描。**改完必须跑 `pytest tests/services/test_frozen_boundary_guards.py`**（钉死「只搜本人 user_id、matched_message_count 只数本人消息」）。
- 前端 `SessionSearchOverlay.vue` 展示 `snippets` 并高亮关键词。
- 前端 `SessionShareDialog.vue` 加「导出 Markdown / 导出 Word」与「只读快照链接」（有效期 + 复制 + 撤销）。

### PB-4 体验项 — ❌ 未开始
- `DocumentEditorDialog.vue` / `SessionSearchOverlay.vue` 暗色白块清理。
- `Ctrl/Cmd+K` 命令面板（新建 `CommandPalette.vue` 挂 `App.vue`；`>` 命令过滤、普通文本/`#` 会话全文搜索带片段跳转；忽略 IME composing）。
- `ChatComposer.vue` 上箭头召回历史输入（非 composing、光标首行、localStorage 最近 30 条）。
- 字号调节（新建 `useUiFontSize.ts` + `PersonalizationDialog.vue` 三档 + CSS 变量）。
- 注册/找回组件（`ForgotPasswordDialog.vue`、`SelfRegistrationDialog.vue`、`DepartmentSelect.vue`、`SecurityQuestionsFields.vue`、`SecurityQuestionsForm.vue`）中文硬编码改 i18n（**不动 `LoginLanding.vue` 外观**）。
- 品牌配置化：`product.py` 的 `/product/capabilities` 返回 `brandName`、`rootDepartmentName`；`AppSidebarLayout.vue`（第 48 行写死「华数智能平台」）与 admin-web `BasicLayout.vue` 改读配置（默认值不变）；修仓库原有失败测试 `apps/user-web/tests/code-platform-contract.test.ts`。
- 根部门默认名：`services/admin-api/app/repositories/directory_repository.py:100` 仍写死 `"name": "企业总部"`（未动 DB 数据）。

## 四、提交时已验证状态

| 检查项 | 结果 |
|---|---|
| chat-api 改动 `py_compile` | ✅ exit=0 |
| chat-api `/ready` | ✅ `{"status":"ready","dsh_host":"healthy"}` |
| 重启后新增后端路由 | ✅ test-dsh / documents/versions(+record/get/restore) / sessions/export / knowledge download 均在 |
| `user-web` vue-tsc | ✅ exit=0 |
| `admin-web` vue-tsc | ✅ exit=0 |
| chat-api 定向 pytest（reasoning / e2e probe / empty stream / evidence citations / auth recovery / http proxy / http tool response） | ✅ 43 passed |
| 管理后端 `tests/test_invite_security_questions.py` | ✅ 5 passed |
| 前端单测（pa-reasoning-failure / markdown-extras / security-questions-form / evidence-citations / failure-message / execution-v3-store / artifact-markdown-links / assistant-svg） | ✅ 全部 exit=0 |
| `apps/user-web/tests/code-platform-contract.test.ts` | ❌ 失败（**仓库原有问题**：断言 `DesktopWindowChrome.vue` 含 `'MOVO'`，实际文案已变；见 PB-4） |

## 五、接手建议顺序
1. 建 `services/chat-api/.env`（见 PA-1 三项 + `SELF_REGISTRATION_ENABLED=true`），重启 chat-api 与 :8100 管理服务。
2. 补 `tests/security/test_pa_security_fixes.py` 与版本/导出/快照 pytest。
3. 按 PB-1 → PB-4 补前端（清单见上，均有明确文件与函数位置）。
4. 改 `sessions.py` 搜索务必回归 `test_frozen_boundary_guards.py`。
5. 全部改完跑：两个 `vue-tsc`、上述 pytest、前端 esbuild 单测，并用 Playwright 登录 `demo` 实测「发消息 + 思考过程卡片 + Ctrl+K + 搜索片段 + 分享导出」截图。
6. `.gitignore` 已忽略 `.env*`，本提交不含任何密钥文件。

## 六、本提交包含但非本任务的既有改动（勿误删）
- 密保 / 找回 / 自助注册：`services/chat-api/app/services/{security_questions,self_registration,account_recovery}.py`、`api/endpoints/account_recovery.py`，前端 `SecurityQuestionsForm.vue`、`SecurityQuestionsFields.vue`、`SelfRegistrationDialog.vue`、`ForgotPasswordDialog.vue`、`DepartmentSelect.vue`、`api/securityQuestions.ts`、`utils/securityQuestions.ts`。
- 管理端邀请密保：`services/admin-api/app/services/invite_security_questions.py` 及测试。
- 应用中心 portal：`apps/admin-web/src/locales/modules/portalApps.ts`、`portalAnalytics.ts`、`views/app-portal/*`、`api/appPortalAnalytics.ts`、`services/admin-api/app/app_portal/*`。
- admin 登录页 `apps/admin-web/src/views/auth/LoginPage.vue` 与 `locales/modules/adminLogin.ts`。
- 侧栏 / 首页 / 资源页第三批 UI 改造（`AppSidebarLayout.vue`、`WebFeatureNavigation.vue`、`MySkillsPage.vue`、`MyPluginsPage.vue`、`MyToolsPage*.vue`、`MyKnowledgePage.vue`、`SessionHistorySidebar.vue`、`styles/design-tokens.css`、`styles/resource-lists.css` 等）。
- Markdown 渲染增强：`components/chat/AssistantMarkdownTree.ts`、`AssistantMarkdown.vue`、`MarkdownImage.vue`、`markdownBlockExtras.ts`、`markdownTableExport.ts`、`mathMarkdown.ts`、`utils/assistantCodeHighlight.ts`、`utils/assistantMarkdown.ts`。
