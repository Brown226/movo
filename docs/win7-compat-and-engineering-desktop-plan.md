# 网页端 Win7 兼容与 MOVO 桌面端工程化深度改造总体规划方案

> 编写日期：2026-12-26
> 文档性质：总体规划与实施蓝本（含精确到文件/符号的施工清单）。本文编写过程不改动任何业务代码，也不改动 Reactor-Work。
> 代码基线：`C:\Work\自建工作\movo`（分支 `main`，远端 `origin` 为自有 fork `github.com/Brown226/movo`，`upstream` 为官方 `github.com/himovo/movo`）。
> 参考基线：PKPM Agent 2.5.10 官方安装包（`C:\Users\Administrator\Downloads\PKPMAgent_Setup.exe`）、PKPM Agent 逆向与还原私有仓库 `Brown226/pkpm-agent-reverse-engineering`（`main` 分支，最后推送 2026-12-22）、`C:\Work\自建工作\Reactor-Work`（只读参考，本期冻结不改）。
> 授权前提（由项目负责人确认，作为本方案既定前提，不再重复论证）：① MOVO 官方已书面授权本项目对 MOVO（含桌面客户端 Logo、名称、图标、身份标识等）进行修改、换牌与再分发；② PKPM 公司（北京构力科技）已正式授权参考、使用其 PKPM Agent 的相关源码与技能资产。

---

## 目录

1. [产品矩阵定位与本期目标边界](#1-产品矩阵定位与本期目标边界)
2. [现状盘点与已核实的工程事实](#2-现状盘点与已核实的工程事实)
3. [工程桌面端总体技术架构](#3-工程桌面端总体技术架构)
4. [工程 A：网页端 Win7 / 老内核浏览器兼容方案](#4-工程-a网页端-win7--老内核浏览器兼容方案)
5. [工程 B：MOVO 桌面端深度改造为工程专用客户端](#5-工程-bmovo-桌面端深度改造为工程专用客户端)
6. [PKPM Agent 参考资料使用指南与仓库卫生](#6-pkpm-agent-参考资料使用指南与仓库卫生)
7. [Reactor Work 冻结原则与后期去重收敛计划](#7-reactor-work-冻结原则与后期去重收敛计划)
8. [分阶段实施路线图、工作量估算与里程碑](#8-分阶段实施路线图工作量估算与里程碑)
9. [测试策略、质量门禁与验收标准](#9-测试策略质量门禁与验收标准)
10. [风险登记册与应对措施](#10-风险登记册与应对措施)
11. [待负责人拍板的决策项](#11-待负责人拍板的决策项)
12. [附录](#12-附录)

---

## 1. 产品矩阵定位与本期目标边界

### 1.1 三产品长期定位

| 产品 | 载体与目标运行环境 | 目标用户 | 核心心智与场景 | 刻意不做（边界） | Agent 与工具执行位置 |
|---|---|---|---|---|---|
| **华数智能平台（MOVO 网页端）** | 浏览器；覆盖 Win10/11 现代浏览器，并专门保障 **Win7 存量电脑**（Chrome/Edge 109、360 等 Chromium 极速内核） | 全体员工、职能部门、普通办公人员 | 打开浏览器即用：企业知识问答、深度研究、制度检索、报告/PPT/Word/Excel/PDF 生成与预览导出 | 不直接驱动用户本机的 CAD/CAE/PKPM/Office 软件；不承担重型本地工程计算；不承诺支持 IE 内核 | 服务端容器沙箱（`sandbox-manager`）与服务端 DSH Runtime Host |
| **Reactor Work（通用研发桌面端）** | Windows 10/11+ 桌面应用（另有 Web/CLI 形态） | 研发人员、信息化人员、脚本与自动化高手 | 通用编程、代码工程、Git、命令行/PTY、通用脚本批处理、插件生态 | 本期不做功能增删；后期不再重复维护工程行业连接层 | 本机 CLI / Agent 内核 |
| **工程专用桌面端（由 MOVO Desktop 深度改造，下称“工程桌面端”）** | Windows 10/11+ 桌面应用（内置便携 Python 运行时与工程连接内核） | 建筑、结构、机电、勘察设计等工程师 | 连接并驱动工程师本机的专业软件（PKPM 系、后续 CAD 等）与 Office/WPS 文档链路；建模、查算、校审、自动出计算书/报告 | 不做通用编程 IDE 的深层 Git/多仓调试（留给 Reactor Work）；一期不做加密狗与积分商城；不强求断网跑模型 | **Agent 循环在本机 DSH 跑，模型推理由内网/服务端模型网关提供，工具与 Python 代码在本机执行** |

补充说明：

- **Win7 只能走网页端**是内核生命周期决定的物理约束：Chromium 110 起官方停止支持 Win7/8，MOVO Desktop（Electron 44）、PKPM Agent 和 Reactor Work 桌面端在 Win7 上都无法原生运行。因此三端矩阵在系统兼容性上天然互补。
- **工程桌面端复用华数智能平台（MOVO 服务端）作为“企业中台”**：统一账号、部门/角色权限、模型可见范围与配额、企业三重知识库、审计日志、会话历史与技能下发继续由服务端承担；桌面端负责“本机专业执行”。这样工程版不需要像原厂 PKPM Agent 那样另起一套积分商城、用户中心和试用中心。

### 1.2 本期范围

本期只做两件事，外加一条不动原则：

1. **工程 A（网页端 Win7 兼容）**：让华数智能平台网页端在 Win7 主流极速内核浏览器和内网 HTTP 环境下真正可用，核心链路（登录、对话流式输出、知识库与引用、PDF/Office/PPT 预览与导出）实机验收通过；顺带低成本修复 `admin-web` 在内网 HTTP 下的已知硬伤。
2. **工程 B（MOVO 桌面客户端深度改造）**：将 `apps/desktop-electron`（配套 `user-web` 桌面视图、`runtime-host` 本地运行时、`chat-api` 桌面会话接口）深度改造成面向工程行业的专用桌面智能体，对标 PKPM Agent 的核心工程能力。
3. **Reactor Work 冻结不动**：本期对 `C:\Work\自建工作\Reactor-Work` **只读、零修改**。允许把其中已验证的工程连接与执行层代码**复制/移植进 MOVO 仓库内独立模块**，之后独立演进；待工程桌面端成熟度达标后，再按 §7 的步骤把 Reactor 内部重复的 engineering 代码剔除干净。

### 1.3 明确非目标（本期不做）

- 不做 IE 8–11 内核兼容（Vue 3 依赖 Proxy，无法 polyfill；对误入 IE 内核的浏览器做检测并给出中文引导）。
- 不做加密狗/硬件锁授权、不做积分充值商城、不做订阅套餐与代理分销（企业内部按组织权限和模型配额管理即可）。
- 不把工程桌面端做成“完全离线单机也能推理”的产品：它默认连接内网 MOVO 服务端完成登录、模型网关鉴权和会话绑定。
- 第一期不做全局悬浮快捷输入条（`Alt+Space` 悬浮窗）、不做 Windows 托盘驻留与开机后台静默启动（MOVO 主进程当前没有 Tray/globalShortcut 基础设施，属于投入大、对首期核心价值影响小的非必要项，列为后期可选项）。
- 第一期不追求覆盖 PKPM Agent 全部 24 个技能族，先收敛打通 **P0 主力链路**（见 §5.4.3 与 §11 待确认项），验证端到端成功率后再横向扩软件。

---

## 2. 现状盘点与已核实的工程事实

本节所有结论均经 2026-12-26 对本机源码、配置、构建产物或 GitHub API 的只读核查，非推测。

### 2.1 网页端与部署现状（工程 A 基线）

- 技术栈：`apps/user-web` 为 Vue 3（实际安装到 3.5.26 响应式库）+ Vite 5.4 + TypeScript 5.6 + Naive UI 2.44 + Tailwind 3.4；无 Pinia，状态主要靠 composables。通信以 `/askai-api/api` REST（Bearer Token）为主，发消息是 `POST /chat/completions` 的 fetch NDJSON 流，会话协同是 SSE `GET /askai-api/api/sessions/{id}/live`。
- 当前构建目标：`apps/user-web/vite.config.ts:21-28` 明确写了 `build.target: 'esnext'` 和 `optimizeDeps.esbuildOptions.target: 'esnext'`。
- PDF 组件已用 legacy 入口，但**仍然不兼容 Chrome 109**：
  - `apps/user-web/src/utils/pdfjs.ts:1,7-8`（`apps/admin-web/src/utils/pdfjs.ts:1,7` 同样）使用 `pdfjs-dist/legacy/build/pdf.mjs`（安装版本 `5.6.205`）与 `pdf.worker.min.mjs?url`。
  - 实测 `node_modules` 中的 `legacy/build/pdf.mjs` 含 **27 处 `Promise.withResolvers`**，`pdf.worker.min.mjs` 含 **14 处**；构建后的 `dist/assets/pdf-CxUiavAc.js` 含 **40 处**。`Promise.withResolvers` 是 **Chrome 119** 才引入的 API，因此在 Chrome 109 上**打开 PDF 预览必抛 `TypeError: Promise.withResolvers is not a function`**。
  - 另需注意：**Web Worker 有独立全局作用域**，主线程 `window` 上打的 polyfill 不会自动进入 `pdf.worker`。
- 其余源码现代语法/API 情况：
  - `apps/user-web/src` 563 个 TS/Vue 文件中，`toSorted`/`toReversed`/`toSpliced`/`Object.groupBy`/`Promise.withResolvers` 源码调用为 **0**；用 esbuild `chrome109` 做语法检查为 0 错误。
  - 少量使用的 API：`Object.hasOwn` 2 处、`.at(` 18 处、`structuredClone`（主要在 pdfjs 与个别代码中，Chrome 98+）、`AbortSignal.prototype.throwIfAborted` 3 处裸调用（位于 `src/components/chat/charts/mermaidAdapter.ts:11,18`、`echartsAdapter.ts:7`、`chartjsAdapter.ts:9`，该方法 Chrome 109 才原生支持）。
  - CSS：产物中有 32 处 `:has()`（Chrome 105+ 支持，Chrome 109 可用，更老 360 内核样式降级）；`ChatWindow` 样式有 1 处 `color-mix()`（Chrome 111+ 才有，Chrome 109 不支持）。
- 内网 HTTP（非安全上下文）现状（已做得较好）：
  - `user-web` 已有 UUID 兜底（`src/utils/clientUuid.ts:18-36`，`crypto.randomUUID` 不可用时回退 `getRandomValues`/`Math.random`）和剪贴板兜底（`src/utils/copyTextToClipboard.ts` 回退 `execCommand('copy')`，两处直调 `navigator.clipboard.writeText` 的地方也有 catch 回退）。
  - `admin-web` 有未兜底点：`src/api/knowledge-usage.ts:5` 默认参数直接 `crypto.randomUUID()`（HTTP 内网 IP 访问时报 `TypeError`），以及 `src/views/organizations/connectors/ConnectorDrawer.vue:356` 等 9 处剪贴板调用无 `execCommand` 降级。
- 构建与部署：
  - `docker-compose.yml:516-527` 中 `user-web` 拉的是预构建镜像 `${MOVO_IMAGE_PREFIX}-user-web:${MOVO_VERSION:-latest}`；`docker-compose.build.yml:86-95` 构建用的是 **`Dockerfile.prod`**（Node 20 执行 `npm run build` 产出 `dist`，再用 nginx 提供静态文件）。**切勿用 `apps/user-web/Dockerfile`**，那个文件跑的是 `npm run dev`（Vite 开发服务器，输出未打包的原生 ES 模块）。
  - 网关配置真实文件是 `deploy/docker/nginx.conf`（挂载进 `gateway` 容器）。它目前无显式 gzip、无静态资源缓存策略；**80 端口没有配置 CSP 响应头**（仅 81 端口 plugin-ui 有 CSP 且已含 `'unsafe-inline' 'unsafe-eval'`）。
  - 仓库根目录下存在一个名为 `nginx.conf` 的**空目录**（同目录还有空目录 `auto-login.html`、`auto-admin.html`），是早期 Docker bind-mount 源文件缺失时被守护进程自动创建的目录残留，**不是配置文件**，修改网关配置时切勿改错对象。
- 依赖现状：`apps/user-web/node_modules/@vitejs` 与 lock 文件中均**没有** `@vitejs/plugin-legacy`，也没有 `core-js` 依赖。

### 2.2 MOVO 桌面端与本地运行时现状（工程 B 基线）

#### 2.2.1 桌面端基本形态

- `apps/desktop-electron`（v0.3.0，Electron 44.11.5，`"type": "commonjs"`）只有一层壳，**没有独立前端工程**：`scripts/build-community-ui.mjs` 直接在 `apps/user-web` 下执行 `npm run build` 生成 Vue 3 SPA。
- 主进程用 `UiServer` 监听 `127.0.0.1:随机端口` 提供该 SPA，并把 `/askai-api/*` 代理到配置的 MOVO 服务端（含 SSE 流转发）。渲染层 `contextIsolation: true`、`sandbox: true`、禁 Node。
- 前后端环境识别在 `apps/user-web/src/platform/index.ts:12-19`：通过 `globalThis.__ASKAI_ELECTRON__` 在 `platform/electron.ts` 与 `platform/web.ts` 之间二选一。`capabilities`（`platform/types.ts:48-60`）控制本地工作区选择、Code 执行、文件树、Git diff、PTY 终端、桌面更新等能力开关。Web 端这些开关全部关闭。
- 本地 Agent 会话两类：
  - `code`：`apps/desktop-electron/src/main/dsh/desktop_code_runtime.ts:263` 向本地 DSH Runtime Host 发 `presetId: 'code'`（第 270 行强校验返回的 presetId 一致），支持工作区文件树、终端（`node-pty`）、Git/worktree 和快照撤销。
  - `askai-desktop-native`：`src/main/native_session/desktop_native_runtime.ts:76` 写死 `presetId: 'askai-desktop-native'`，带 CUA 桌面操控。
- 本地 Runtime Host 子进程：桌面把 `services/chat-api/dsh/runtime-host` 用 `utilityProcess.fork`（开发期或打包后对应启动方式见 `src/main/dsh/runtime_launcher.ts`、`electron_runtime_process.ts`）在本机拉起，监听 `127.0.0.1` 随机端口，用 token 文件鉴权。
- **不是离线产品**：桌面会话发起模型回合前，Electron 调远端 `POST /api/desktop/dsh/runtime-profile` 换取短期凭证（`src/main/dsh/desktop_profile_client.ts:21-56`，240 秒续租），模型推理指向远端 `/internal/dsh/model/generate`，工具/Skill 通过远端 Tool Gateway 桥接（`services/chat-api/dsh/runtime-host/src/askai-tool-bridge-plugin.mjs`）。因此**在管理后台配的普通 MCP/HTTP 工具默认在服务端执行，够不到工程师本机的 PKPM/CAD**。

#### 2.2.2 官方扩展插槽能力与边界（改造时要优先用，但不能过度依赖）

| 插槽机制 | 位置与契约 | 能做什么 | 做不到什么（必须硬编码薄改的地方） |
|---|---|---|---|
| 前端 UI 产品扩展 | `apps/user-web/vite.config.ts:5-15` 读 `MOVO_PRODUCT_UI_EXTENSION` 映射 alias `@movo-product-extension`（默认 `src/product/community.ts`）。契约 `src/product/contracts.ts:9-25`（`ProductUiExtension`）。桌面打包脚本 `build-community-ui.mjs:7-12` 以 `env: process.env` 跑 `npm run build`，**支持透传该环境变量** | 自定义 `loginModal`（必填）、`sidebarActions`、`inboxPage`、`teamSpacesPage` 等插槽组件；`entryVisibility` + `refreshEntryVisibility` 控制固定入口显隐（`UserEntry` 仅限 `'knowledge'|'plugins'|'skills'|'tools'|'scheduled'|'teamSpaces'`，`artifacts` 映射到 `knowledge`）；`messages` i18n 文案 | **不能替换整个桌面主布局或自定义桌面主导航**。桌面主导航在 `src/components/desktop/DesktopPrimaryNavigation.vue` 和 `AppDesktopNavigation.vue`（按 `capabilities` 与固定 section 渲染）。品牌 `brandName` 来自服务端 `getProductCapabilities()`（`src/composables/useProductBrand.ts:19-22`），也不走这个前端扩展 |
| 运行时扩展模块 | `services/chat-api/dsh/runtime-host/src/product-runtime-extension.mjs:4-10` 读环境变量 `MOVO_RUNTIME_EXTENSION_MODULE` 动态 import 并调用其 `install(ctx, options)`。唯一调用点在 `kernel-runtime.mjs:144`；返回对象可实现 `prepareTurn`、`runApproved`、`dispose` 钩子 | 在 `install` 内直接 `ctx.plugin(...)` 挂载本地工具或 stdio MCP provider、注入自定义 persona、拦截包装已批准工具执行（`runApproved`） | 环境变量必须在桌面启动本地 Runtime Host 子进程时显式传入且路径指向打包后实际存在的文件；preset 白名单校验、权限策略适用对象、后端 binding 白名单仍需按下节同步放开 |

> 结论：`MOVO_PRODUCT_UI_EXTENSION` 和 `MOVO_RUNTIME_EXTENSION_MODULE` 值得用来承载品牌弹窗/侧栏小组件、运行时本地 provider 挂载等**插槽型能力**，减少 diff；但工程版的主布局入口、`engineering` preset 注册与四层白名单打通，需要按 §5.3 做**小而集中的薄改**。

#### 2.2.3 本地 DSH preset、MCP 与打包的精确规则

- **preset 注册与挂载**：
  - `services/chat-api/dsh/runtime-host/src/official-host/overlay.mjs:23-38`（非声明式 roots）与 `:39-69`（声明式行插入）：注册 `preset-askai-enterprise`（默认，`askaiPresetRoot/config/agent-presets/askai-enterprise/` 下只有 `preset.yml` 与 `agent.cordis.yml`）与 `buildDesktopNativePresetRow(...)`。
  - `src/desktop-native/desktop-native-preset.mjs`：`id: 'askai-desktop-native'`，`plugins` 列表包含 `@deepseek-ai/dsh-tool-pwsh`（Win）/`tool-bash`（非 Win）、`tool-fs`、`tool-fs-search`、`tool-jobs`、`skill-filesystem`、`tool-skill`、compaction 组、delegation 组、`tool-web` 等。persona 通过 `official-host/enterprise-preset-plugin.mjs` 调用 `ctx.systemPrompt.section` 注入（文案常量在 `src/runtime-persona.mjs` 的 `ASKAI_RUNTIME_PERSONA`）。
  - `src/kernel-runtime.mjs:236` 接收 `presetId`（默认 `askai-enterprise`），`src/official-host/session-composer.mjs:75-88` 调 `agentPresets.resolve` 并 `presets.mount(agentCtx, preset.id)`。
  - 挂载后的硬编码策略（`session-composer.mjs:89-97`）：**凡 presetId ≠ `askai-desktop-native` 一律 `deny: ['cua', 'cua_run_code']`**；仅 `askai-enterprise` 施加企业工具 allow 白名单（自定义 preset 默认不受该白名单约束，天然可用本地 preset 内声明的工具）。
  - `src/official-host/session-policy-helper.mjs:6-8`（仅 `code` 与 `askai-desktop-native` 启用桌面权限治理，`kernel-runtime.mjs:283` 调用）与 `src/session-admission.mjs:11,30-35`（公开 API 禁裸 `cwd`，`code` 强制要求 `workspaceId` 且 `code`/`askai-desktop-native` 走 `codePermissionPolicy`）。
  - `src/runtime-placement.mjs:13-15`：远端企业 Host 只允许 `askai-enterprise`。因此新增的工程 preset 只会允许在桌面本地跑，**不会被误调度到服务端容器执行**（符合工程软件必须在用户本机的要求）。
- **本地 stdio MCP 的标准接法**（照抄现成样板）：
  - `runtime-host/package.json` 已声明依赖 `"@deepseek-ai/dsh-mcp-client": "0.3.0-rc.2"` 与 `"@modelcontextprotocol/sdk": "1.31.0"`。
  - 样板：`src/desktop-native/embedded-browser-provider.mjs:5,100-110` —— `import * as McpClient from '@deepseek-ai/dsh-mcp-client'`，按会话 `scope.ctx.plugin(McpClient, McpClient.Config({ transport: 'stdio', serverName, command, args, env, cwd, toolCallTimeoutMs, failOnStartupError: true, reconnect: { enabled: false } }))`。这样拉起的 MCP 进程生命周期与会话绑定，天然按会话隔离。
  - `src/native-plugin-registry.mjs:1-18` 的白名单**只约束** `kernel-runtime.mjs:579-580` 的远程动态 `loadPlugin` 接口；**不影响** preset `plugins` 列表或代码里直接 `ctx.plugin(...)` 挂载本地插件。
  - **不存在**官方通用的本地 `mcpServers` JSON 配置文件自动加载机制，所以本地工程 MCP 必须通过 provider 插件代码接入。
- **后端 preset 白名单是硬编码的**：
  - `services/chat-api/app/dsh_runtime/desktop_binding.py:75-76`：`identity.preset_id not in {"code", "askai-desktop-native"}` 直接抛 `ValueError`。
  - 同类字面量白名单还出现在 `app/dsh_runtime/contracts/kernel.py:75-83`、`app/dsh_runtime/bindings/repository.py:64-67`、`app/dsh_runtime/desktop_rotation.py:25`，以及 `app/api/endpoints/dsh_chat.py:77-101`（`_require_desktop_preset_capability` 按 preset 做能力/配额检查）、`:427-476`（`POST /desktop/dsh/runtime-profile` 按 `payload.local_workspace` 判 `code`/`askai-desktop-native`）、`:489-525`（`/sessions/commit` 写死 `"code"`）与 `:528-563`（`/native-sessions/commit` 写死 `"askai-desktop-native"`）。
- **前端字面量同步点**：`apps/user-web/src/platform/types.ts:117`（`preset_id: 'code'` 类型）、`src/composables/code/desktopTurnBinding.ts:9`、`src/composables/code/projectHistoryVisibility.ts:37-38`。

#### 2.2.4 桌面打包与版本兼容检查规则

- `apps/desktop-electron/scripts/build.mjs` 顺序：
  1. `write-desktop-release.mjs` 生成 `desktop-release.json`（含 `source_revision`、版本号）；
  2. `npm run build:ui`（构建 `user-web`）；
  3. `compile`（`tsc` 编译 Electron 主/preload 代码）；
  4. `scripts/stage-dsh-runtime.mjs`（把 `runtime-host` 的 `src`、`config` 拷到 `build/` 暂存目录，并执行离线生产安装 **`pnpm install --prod --frozen-lockfile`**——因此若往 runtime-host `package.json` 增加新依赖却不更新 pnpm lockfile，桌面打包会直接失败）；
  5. Windows 冒烟测试；
  6. 调 `electron-builder`（若设 `MOVO_UPDATE_BASE_URL`，追加 `--config.publish.provider=generic --config.publish.url=...`）。
- `electron-builder.yml`：
  - `extraResources`（:21-46）中 `dsh-runtime-host` 的 `filter` **只包含 `package.json`、`src/**/*`、`config/**/*` 及 `node_modules`**——自定义 runtime 文件若不放 `src/` 下（或显式补 filter），不会进安装包。
  - `nsis`（:61-64）：`oneClick: false, perMachine: false, allowToChangeInstallationDirectory: true`，当前未配置 `include` 自定义 `.nsh` 脚本；`yml` 默认无 `publish`。
- 服务端版本兼容检查：服务端 `GET /api/desktop/release`（`services/chat-api/app/api/endpoints/desktop_release.py:12-17`）无鉴权返回环境变量 `MOVO_SOURCE_REVISION` 与 `MOVO_SOURCE_VERSION`。桌面端 `src/main/compatibility/assessment.ts:20-35` 判定：`source_revision` 相同为 `aligned`，否则比较 `x.y.z` 得 `server-older` / `client-older` / `unverified`。

### 2.3 Reactor-Work 中可移植工程资产的精确清单（本期只读复制，不改源仓库）

Reactor 的 `packages/services/src/engineering/` 目录约 **8.4 MB**，非 skills 的 TypeScript 源码共 **40 个 `.ts` 文件**。按真实解析后的 import 关系核查（包含跨目录 `../../` 与动态 `import()`）：

- **外部依赖极少**：
  - 核心代码几乎只用 Node 内置模块（`node:child_process`、`node:fs`、`node:net`、`node:crypto`、`node:readline`、`node:path` 等）。
  - 仅两处外部引用需要在移植时处理：
    1. `engineeringConnectorSync.ts:23` 附近的相对 import `../reactor-server/index.js`：这是同步 Reactor Server-V2 连接器配置的模块，**移植时直接剔除**（MOVO 有自己的后台 Skill/工具与权限体系，不需要 Reactor Server-V2）。
    2. `mcp-server.ts` 中 `import type { McpServerConfig } from "@zcode/shared"`：纯类型导入，编译即擦除，改成本地 interface 即可。
  - 另有 1 处动态 import：`mcp-link/session.ts:47-49` 用 `await import("@modelcontextprotocol/client")` 建立 streamable-HTTP MCP 会话（用于连接 PKPM 自家软件暴露的 HTTP MCP），外层有 try/catch 降级。**MOVO runtime-host 已内置 `@modelcontextprotocol/sdk@1.31.0`**，移植时把 `session.ts` 改为引用 `@modelcontextprotocol/sdk/client/index.js` 与 `@modelcontextprotocol/sdk/client/streamableHttp.js`，即可**零新增 npm 依赖、零 lockfile 变更**。
- **可直接移植的核心模块**（源码在 `packages/services/src/engineering/` 下）：
  - `mcp-link/`（软件连接层）：`discovery.ts`（显式路径 > 环境变量 > 上次成功路径 > 注册表四路的安装发现，含 `win-registry.ts`）、`process-discovery.ts`、`port-lookup.ts`（PID → 监听 TCP 端口 → 逐个连通验证，不解析厂商 ini 配置）、`base.ts`（三段式 `connect`：启动服务 → 等端口 → 握手；找到进程但端口未监听时只等不重开第二个实例）、`links/com-software.ts`（通用软件链接与安装/进程发现、API 目录加载）、`links/bimbase.ts`、`registry.ts`（已登记 SAP2000、ETABS、AutoCAD、Rhino、Tekla、MIDAS、SketchUp、STAAD.Pro、Abaqus、BIMBase 等软件规格，见 `registry.ts:141-223` 的 `catalogId`）、`api-catalog.ts`、`injection.ts`、`function-search.ts`（`GetType`/`GetName`/`GetDescription`/`GetClass` 四动作）、`briefing.ts`、`capabilities.ts`、`diagnostics.ts`（一次返回 `checks` + `capabilities`，分级 `ok`/`missing`/`error`）、`session.ts`（MCP 会话适配）。
  - `executor/`（Python 执行与注入层）：`python-pool.ts`（会话 key 复用的常驻 Python 子进程池；每行 JSON stdin、带 `\u0001ZCODE_RESULT\u0001` 哨兵的 stdout 结果行、循环外 `namespace` 保留跨调用变量、`_REAL_STDOUT` 防 print 污染结果、256 KB 输出上限、超时默认 300s、stdin EOF 退出、中断处理）；`engineering-executor.ts`（连接软件 → 生成注入桩 → 送 Python 池执行）、`inject-stubs.ts`（把工具 Schema 与函数目录渲染成 Python 桩代码）、`host-bridge.ts`（Python 宿主桥接，用于回调 Node 侧 MCP 函数）、`types.ts`。
  - 权限与工具接口层：`permission/permission.ts`（`PermissionMode`、`DangerLevel` 等）、`agent-tools.ts`、`mcp-adapter.ts`、`mcp-server.ts`、`mcp-server-main.ts`、`context/compaction.ts`、`determinism/`（带 `acceptance_criteria` 的可验证脚本执行与证据评估）、`userDataDir.ts`。
  - 测试参考：`packages/services/test/` 下已有 `engineeringApiCatalog.test.ts`、`engineeringCapabilities.test.ts`、`engineeringCatalogFreshness.test.ts`、`engineeringDesktopServers.test.ts`、`engineeringMcpPermission.test.ts`、`engineeringPortLookup.test.ts` 等 6 个测试文件，移植时可一并转成对应单测。
- **Python Worker 池现状的局限（移植必须修正，不能原样照搬）**：
  - `python-pool.ts` 文件头注释明确写着“这里不内置 Python 解释器，用系统 python3”——在目标工程师电脑上不能假设有系统 Python，必须改为**指向随安装包内置的便携 Python 绝对路径**。
  - 目前未强制 `windowsHide: true` 与 `PYTHONUTF8=1`：从 Electron/Node 子进程在 Windows 拉起 `python.exe`、`netstat`（`port-lookup.ts:25`）、进程查询命令（`process-discovery.ts:13`）时会**闪黑色控制台窗口**；中文 Windows 默认 GBK 编码会导致中文输出乱码。MOVO 仓库自身也有 `runtime/windows-hidden-child-processes.mjs` 处理同类问题，移植时必须补齐。
  - 进程树回收仅靠 Node 正常退出与 stdin EOF 不够：Electron 或宿主异常强杀时可能残留 Python 进程，必须按 §5.4.2 增加 Job Object 与父 PID 守护双保险。
- **已沉淀的技能与 API 目录明文资产**（`packages/services/src/engineering/skills/` 下实测）：
  - **22 个 `SKILL.md` 全部是明文**（已实测确认 0 个带 `PKPM-SKILL-ENC` 加密标记），涵盖 `PKPM-Link`、`PKPM-Checker`、`PKPMCAE-Link`、`AutoCAD-Link`、`BIMBase-Parametric-Component`、`Word-Link`、`Excel-Link`、`PPT-Link`、`PDF-Link`、`GBP-Link`、`PlantS-Link`、`SSG-Link`、SAP2000、ETABS、MIDAS、Rhino、Tekla、Abaqus、STAAD.Pro、SketchUp 以及 `skill-creator`、`plugin-creator`。
  - 各技能带参考资料 `.md` 和 Python 脚本（例如 `GBP-Link` 有 97 个 md + 8 个 py，`PPT-Link` 41 个 md，`PKPMCAE-Link` 39 个 md，`Word-Link` 9 个 md，`PDF-Link` 8 个 py，`PKPM-Checker` 6 个 py）。
  - **8 个软件自带 `references/api.catalog.json`**：`Abaqus-Link`、`ETABS-Link`、`MIDAS-Link`、`Rhino-Link`、`SAP2000-Link`、`STAADPro-Link`、`SketchUp-Link`、`Tekla-Link`。
  - 注意：**PKPM 系、AutoCAD、Office 四件套、GBP 等目录下没有 `api.catalog.json`**——因为它们的调用方式不同（见 §5.4.3 的三类通道分类）。
  - 移植到 MOVO 后，技能包目录放哪里、如何被 `@deepseek-ai/dsh-skill-filesystem` 扫描见 §5.4.5；MOVO runtime-host `electron-builder.yml` 与 `stage-dsh-runtime.mjs` 只自动包含 `runtime-host/src` 和 `config`，所以技能与 API 目录建议放到 `electron-builder.yml` 显式 `extraResources` 中分发。

### 2.4 PKPM Agent 参考资产的真实可得性与技术边界

本机当前事实（2026-12-26 下午复核，已实测运行验证）：

1. **本机装有 PKPM Agent（AI 助手客户端）2.5.10，安装目录为 `D:\Program Files\PKPM Agent`**（2026-12-26 12:08 完成安装，`resources/backend/.venv`、Python 3.12.8 `prebuilt\uv_python`、`WinKey` 均完整，Electron 运行时版本为 Electron 43.8.13 / Chrome 150 / Node 24.22.3）。注意区分：**这是 AI 助手软件，本机并未安装 PKPM 结构设计软件本体（`PKPMMain.exe` / `PKPM.exe`）**——已核查注册表卸载表、各盘 `Program Files`、`HKLM/HKCU\SOFTWARE\PKPM` 均无结构设计软件本体。`D:\Program Files\PKPM Agent\resources\backend\PKPMAgent\skills` 里的技能是“操控外部工程软件”的技能，软件本体需另行安装。
2. **原程序实跑与免登录验证结论**（已在原程序运行并调用其本机 `127.0.0.1` API 只读核验）：
   - 原程序启动后 Electron 在主进程 `10000–32767` 段随机拉起 Python 后端（`main.py --port <LangGraph端口> --model_config_port <FastAPI端口> --parent_pid <ElectronPID>`），并自动预热常驻 Python 执行子进程（`from PKPMAgent.execworker.worker import main; main()`，在用户扩展环境 `python_env\cp312` 中运行）。
   - 本机授权状态实测 `GET <FastAPI>/lock_status` 返回：`{"status":"unauthorized","productNames":[],"dongle":false,"cloudChecked":true,"trialDaysLeft":null}` —— **本机未插 USB 加密狗（`dongle: false`）**。
   - **官方原版的“跳过登录”入口逻辑**（从格式化后 21,624 行明文主进程源码 `index.cjs` 与前端 chunk `1_moll5q-5oyx.js` 核实）：登录弹窗上“使用锁码授权”是 `auth.setLocalMode(true)` 本地模式；而“跳过登录 → 跳过并进入”按钮的显示条件为 `dongleAvailable`（即 `lock_status.dongle == true`），进入工作台的条件为 `localMode && dongleAvailable`。因此**原厂原版在无加密狗时原生不会显示“跳过登录”**，除非使用解锁跳过登录逻辑的改版/解包研究版（见第 4 点）。
   - **无授权时的原生锁定范围（实拉 `/get_skills` 与 `/get_mcp_servers` 结果）**：
     - 锁定技能（7 个，`locked: true, enabled: false`）：`3D3S-Link`、`ETABS-Link`、`GBP-Link`、`MIDAS-Link`、`PKPM-Link`、`SAP2000-Link`、`Tekla-Link`（核心结构类与钢结构/绿建工具被锁）。
     - 未锁技能（17 个）：`Abaqus-Link`、`AutoCAD-Link`、`BIMBase-Parametric-Component`、`Excel-Link`、`PDF-Link`、`PKPM-Checker`、`PKPMCAE-Link`、`PlantS-Link`、`PPT-Link`、`Revit-Link`、`Rhino-Link`、`SketchUp-Link`、`SSG-Link`、`STAADPro-Link`、`Word-Link`、`plugin-creator`、`skill-creator`。
     - 锁定内置 MCP（6 个）：`pkpmmcp`、`stsmcp`、`jccadmcp`、`ssgmcp`、`BIMBaseAI2PY_MCPServer`、`gbpmcp`；未锁内置 MCP：`cae-mcp`（`http://localhost:18889/mcp`）、`plantsmcp`。
     - **这从实测层面印证了我们自研工程桌面端的必要性**：若直接使用原厂软件本体，即便免登录跳进去，核心的 `PKPM-Link` 技能和 `pkpmmcp` MCP 接口也会被授权状态锁住；而我们自研连接器层不继承其锁逻辑，可按我方授权范围自由使用。
   - 自配模型接口格式已实测 OpenAPI 导出：`POST /add_user_model` 接收 `UserModel`（字段 `provider`（必填）、`id`（必填，模型名）、`url`、`api_key`、`max_tokens`、`context_length`、`proxy`），在本地模式下同样可用（接入 Magpie `http://127.0.0.1:3425/v1` 或内网 [OI] 兼容服务即可离线/本地模型推理）。
   - 本机残留的 `%LOCALAPPDATA%\PKPM\LLMEnv\.mcp_server` 明文列出了 8 个 MCP 配置样例（`pkpmmcp`/`stsmcp`/`jccadmcp`/`ssgmcp`/`cae-mcp`/`plantsmcp`/`BIMBaseAI2PY_MCPServer`/`gbpmcp`），多为 streamable-http，本体/结构 MCP 的 `url` 字段留空（由动态端口发现机制补全）。
3. **逆向重建源码工程已在本机就位**：`C:\Work\自建工作\movo\开源项目\pkpm-agent-reverse-engineering-main`（从私有仓 `Brown226/pkpm-agent-reverse-engineering` 下载 zip 解压的源码工程，不在 git 跟踪范围内——外层 MOVO `.gitignore` 第 362 行已忽略整个 `/开源项目/`）。与远程仓库相比，zip 解压目录默认不含 `build/`、`runtime/electron/`、`backend/.venv/`、`backend/prebuilt/`（被它自身 `.gitignore` 排除），但已实测可通过它自带的 `node scripts/restore-runtime.mjs "D:/Program Files/PKPM Agent"` 直接从原安装目录本地复制恢复（无需联网下载 Release），再用 `node scripts/build.mjs` 生成可运行的解包版。其包含内容：
   - `src/electron/main/index.cjs`（**约 21,624 行 Prettier 格式化、带原中文注释与命名结构的 Electron 主进程可读源码**）与 `preload.cjs`（251 行）——比压缩混淆的原始 ASAR 可读性高得多，是精读窗口/登录/更新/本地 HTTP 服务逻辑的首选。
   - `backend/`：`main.py`（16,946 字节，已预置 `pkpm_overrides.py` 的 `pre_main` / `after_config_routes` 两个补丁挂载点）、`pkpm_overrides.py`（自动加载 `user_patches/*.py` 中 `apply(event, **context)` 函数）、`user_patches/`、`custom-skills/`（额外明文技能目录）、222 个 `.pyd`、`checkpointer.py`、Abaqus 桥接与 **112 个技能明文 `.py` 脚本**、`pyproject.toml`。
   - `frontend/out/`（814 个文件的 Next.js 静态导出产物）与 `frontend/recovered-src/wakaru/`（**2,066 个可读反编译 JS/JSX 文件**，主聊天/设置/编辑器逻辑在 `module-850912.js`）。
   - `decrypted-skills/`：**278 个明文 Markdown + 15 个明文 API SQLite `.db`**（`.db` 具体归属见 §6 与附录 B 核验脚本，与早期文档笼统的“覆盖所有软件”表述有出入，以实测清单为准）。
   - `analysis/`（含 1.95 MB 完整版 `runtime-introspection.json`，含 `mcp_link` 常量如 `MIN_SUPPORTED_VERSION='2027'`、`_DEFAULT_CMD_ARGS='-PMCAD'` 及各函数中文 docstring）、`stubs/`（222 个 `.pyi` 类型桩）、`docs/`（11 篇深度报告与改造手册）、`scripts/`（含 `restore-runtime.mjs`、`build.mjs`、`verify-build.mjs`、`introspect-backend.py`、`decrypt-skills.py`）。
4. **可运行的“免登录解包研究版”已在本机构建并实测通过**（2026-12-26 实机验证）：
   - 位置：`开源项目/pkpm-agent-reverse-engineering-main/build/lab-unpacked/PKPM Agent.exe`（独立解包目录，不写入 `D:\Program Files\PKPM Agent`）。完整构建与 Electron 43.8.13 冒烟均通过。
   - 为支持在无加密狗的本机验证本地模式交互，解包研究版仅做了两处最小改动：
     a) **数据完全隔离**：在 `src/electron/main/index.cjs` 的主启动函数 `iN()` 第一行将 `process.env.LOCALAPPDATA` 指向 `%USERPROFILE%\AppData\Local\PKPM-LabUnpacked`，并将 Electron `userData` 指向 `PKPM-LabUnpacked/ElectronUserData`。**效果**：研究版的 `auth-state.json`、聊天记录 SQLite、`.mcp_server`、技能/模型配置全部落在独立目录，**与原程序的账号、聊天记录互不影响**，两个软件可同时运行（已实测并存）。
     b) **开放官方“跳过登录”入口**：将前端 chunk `frontend/out/_next/static/chunks/1_moll5q-5oyx.js` 中渲染门禁变量 `M=o?.dongle??!1` 改为 `M=!0`（原始备份保存在 `lab-backup/1_moll5q-5oyx.js.orig`），其余官方确认弹窗与 `setLocalMode(true)` 流程完全走原生代码。
   - 通过 CDP 自动化实测点击“跳过登录 → 跳过并进入”：隔离目录 `auth-state.json` 写入 `localMode: true, authUser: null`，成功进入完整工作台（左侧导航：`新建任务`、`插件 & 脚本`、`Skills & MCP`、`本地知识库`；首页提供 `CAD`、`Rhino`、`Office`、`PKPM`、`GBP绿建`、`Sap2000` 场景快捷入口；底部显示“未登录”及“使用默认工作空间”选择器）。
   - **参考边界提醒**：这套解包研究版适合**研究交互形态、脚本库/知识库/Skills & MCP 管理界面、免登录本地模式下自配模型验证、以及作为 Python 连接协议的行为参照**；由于它底层仍是原厂 `.pyd` 与未解锁技能（例如 PKPM-Link 在 UI 中仍因 `locked` 不可直接勾选），我们不把它当产品分发底座，只作研发期的“标准参照样机”。正式产品底座仍是深度改造的 MOVO 桌面端。
5. **必须向所有参与者讲清的“源码可参考边界”**（已获得授权 ≠ 存在可逐行编辑的原始 Python/TS 源码）：
   - 后端核心（Agent 图、23 个中间件、`execworker` 调度主体、`mcp_ptc`、知识库、授权）是用 **Cython 编译成机器码的 `.pyd`**。公开工具无法把机器码无损反编译回原始 Python 源码；可精确读到的是**模块/类/函数名、函数签名与默认值、中文 docstring（含 `MIN_SUPPORTED_VERSION` 等常量值与算法文字说明）、OpenAPI Schema、路由契约**，以及明文 `.py` 脚本与 `index.cjs` 格式化源码。方案中涉及 `.pyd` 的部分采取**“按接口规格、docstring 规则与 Reactor 已重写的等价代码实现”**。
   - 前端原始 Next.js/TS 工程源码和 sourcemap 不在发行包中；可参考的是 React 反编译后的 JS/JSX 可读素材与精确的 API/IPC 契约。我们在 MOVO 的 Vue 3 前端里按其交互逻辑重写。
   - **明文、可直接精读和移植参考价值最高**的资产是：`backend/main.py`（含补丁钩子接入方式）、`backend/pkpm_overrides.py`、`backend/user_patches/_example_patch.py`、`pyproject.toml`、112 个技能 `.py` 脚本、格式化后的 `src/electron/main/index.cjs`、Electron `runtime-init.ps1` / `install-files.ps1`、以及 `decrypted-skills/` 全部 278 篇明文技能文档。

---

## 3. 工程桌面端总体技术架构

### 3.1 总体拓扑

```text
                        ┌────────────────────────────────────────────────────────────┐
                        │             华数智能平台 / MOVO 服务端（内网 Docker）          │
                        │  Nginx Gateway ── user-web(Win7兼容) / admin-web(管理后台)     │
                        │  chat-api ── 账号/权限/模型ACL/配额/审计/知识库/桌面会话Binding │
                        │  模型网关(/internal/dsh/model/generate) ← Magpie/内网LLM/OpenAI │
                        │  三重知识库(RAG+Wiki+Neo4j) · MongoDB · Weaviate · Redis       │
                        └───────────────▲────────────────────────────▲───────────────┘
                                        │ HTTPS/HTTP + Bearer Token   │ 会话事件/产物回写
                                        │ 换短期凭证(240s续租)/知识库   │ NDJSON / SSE / commit
              ┌─────────────────────────┴────────────────────────────┴───────────────┐
              │                    工程桌面端（MOVO Desktop 深度改造版）                  │
              │  ┌─────────────────────────────────────────────────────────────────┐  │
              │  │ Electron 渲染进程（user-web 构建产物，本地 UiServer 127.0.0.1 提供） │  │
              │  │ 工程工作台 UI：连接总览/诊断 · 脚本库与CodeMirror编辑器 · 权限三档     │  │
              │  │ 复用 ChatWindow（对话/审批/工具卡片）· 内嵌浏览器面板(查规范/CDP)      │  │
              │  └───────────────────────────▲─────────────────────────────────────┘  │
              │                              │ preload contextBridge (engineering:*)  │
              │  ┌───────────────────────────┴─────────────────────────────────────┐  │
              │  │ Electron 主进程 (Node.js)                                        │  │
              │  │ · 设置/服务端连接/账号token同步 · 本地Runtime Host拉起与守护         │  │
              │  │ · Python便携运行时自检/修复 · 工程脚本库CRUD · 本地MCP状态诊断IPC     │  │
              │  │ · 内嵌 WebContentsView 浏览器管理 + CDP WS 服务（保留现有实现）       │  │
              │  └───────────────┬─────────────────────────────────────────────────┘  │
              │                  │ utilityProcess.fork / spawn                       │
              │  ┌───────────────▼─────────────────────────────────────────────────┐  │
              │  │ 本机 DSH Runtime Host（来自 runtime-host 打包副本，127.0.0.1 随机端口）│  │
              │  │ 会话 preset = "engineering"：                                      │  │
              │  │  persona(自研工程助手身份) + pwsh/fs/skill-filesystem + 内嵌浏览器MCP │  │
              │  │  + engineering-mcp-provider（按会话拉起本地 stdio 工程 MCP 子进程）    │  │
              │  └───────────────┬─────────────────────────────────────────────────┘  │
              │                  │ MCP stdio (JSON-RPC，仅走 stdin/stdout)            │
              │  ┌───────────────▼─────────────────────────────────────────────────┐  │
              │  │ 工程 MCP 服务子进程（自包含 Node ESM 脚本，随 runtime-host/src 分发）  │  │
              │  │ · 连接层 mcp-link：安装发现、PID→端口反查、连接三段式、诊断           │  │
              │  │ · 本机 HTTP MCP 客户端（@modelcontextprotocol/sdk，连 pkpmmcp 等）   │  │
              │  │ · API目录 / function_search / 权限策略拦截                          │  │
              │  │ · PythonWorkerPool（spawn 内置便携 python.exe）                    │  │
              │  └───────────────┬───────────────────────────────┬─────────────────┘  │
              │                  │ stdio JSON行协议               │ streamable-HTTP    │
              │  ┌───────────────▼───────────────────┐  ┌────────▼─────────────────┐  │
              │  │ 常驻 Python Worker 池（CPython3.12）│  │ 本机工程软件 HTTP MCP     │  │
              │  │ 注入 API 函数 / PTC 包装函数         │  │ (pkpmmcp/stsmcp/cae-mcp) │  │
              │  │ 依赖: pywin32/comtypes/pythonnet/   │  └────────┬─────────────────┘  │
              │  │       python-docx/python-pptx/...  │           │ 原生 API/MCP       │
              │  └───────────────┬───────────────────┘           │                    │
              │                  │ COM / .NET / 进程协议 / 文件读写  │                    │
              │  ┌───────────────▼────────────────────────────────▼─────────────────┐  │
              │  │ 工程师本机的专业软件与文件：PKPM系软件、AutoCAD/BIMBase(后续)、       │  │
              │  │ Office或WPS(非必须装Office，OOXML直读写为主)、本地JWS/DWG/DOCX/PDF文件 │  │
              │  └──────────────────────────────────────────────────────────────────┘  │
              └───────────────────────────────────────────────────────────────────────┘
```

关键设计原则：

1. **模型推理在远端网关、工具与代码执行在本机**。这样服务端依然能做模型权限、配额、调用审计与提示词治理，而工程软件、加密锁、大模型文件全部留在工程师本机。
2. **所有本机控制通道只绑定 `127.0.0.1` 并带随机端口与随机 token**。工程桌面端本身不需要额外开 HTTP 端口给 Python 用——Python Worker 与 MCP 子进程之间用 stdin/stdout JSON 行协议，DSH 与工程 MCP 之间用标准 stdio MCP。内嵌浏览器 CDP 复用现有带 token 的 WS 服务即可。
3. **进程归属链清晰、异常可自愈**：Electron 主进程 → Runtime Host 子进程 → （按会话）工程 MCP 子进程 → Python Worker 子进程。三层都用“父进程存活监测 + Job Object `KILL_ON_JOB_CLOSE` + 正常退出 dispose”三层兜底，确保关窗或强杀后不残留 `python.exe`。

### 3.2 三条核心链路的数据流

#### 3.2.1 登录、模型推理与短期凭证续租链路

1. 用户在桌面端输入企业 MOVO 服务地址（校验 `/admin-api/api/setup/status` 已初始化，见现有 `enterprise_connection.ts`）并登录，获得 `auth_token`，同步写入 Electron 主进程设置（`settings.json` 明文 token 存于 `userData`，沿用现有机制，文件权限收紧）。
2. 工程会话启动/续租时，Electron 调服务端 `POST /api/desktop/dsh/runtime-profile`（扩展支持 `engineering` 预设与 `local_workspace` 标识），拿回 `model_profile` 及短期网关地址与凭证。
3. 本地 DSH Runtime Host 内的工程 preset Agent 循环调用模型时，把请求发往服务端模型网关（`/internal/dsh/model/generate`），服务端校验用户/部门模型可见范围、扣减配额并记录审计。
4. 工程 preset 绑定的模型清单在**管理后台按用户组/部门单独配置**：只开放代码生成和推理能力强的高档位模型，普通办公模型不开放给工程角色（原因见 §10 风险 R-11）。

#### 3.2.2 工具调用与审批执行链路

1. 模型在 `engineering` preset 下看到两类工具：
   - **工程 MCP 工具**（通过 `engineering-mcp-provider` 注入到本机 `ctx.tools`，或经 `McpClient` 挂载到当前 agent scope）：例如连接软件、运行工程 Python 脚本、查 API 目录函数、验证证据等。
   - **内嵌浏览器工具**（沿用 `mcp__chrome-devtools-mcp__*`）：用于查规范、查公开资料，页面展示在桌面内嵌浏览器面板，工程师可看到 Agent 操作过程。
2. 模型调用 `run_engineering_script`（或其他危险等级非 `read` 的工具）时，先进入**权限审批层**（默认 `auto` 档：常规低风险脚本放行，危险命令/删除/高危特征拦截确认；`ask` 档：每次写模型/改文件/运行脚本均需确认；`full` 档：完全访问，UI 常驻警示）。
3. 审批通过后，工具调用经 stdio JSON-RPC 发给本会话的**工程 MCP 子进程**。
4. 工程 MCP 子进程按 `server`（目标软件）取得/建立连接，生成该软件的函数注入桩，拼入模型写的 Python `code`，交给 `PythonWorkerPool` 中该会话 key 对应的**常驻 Python 进程**执行。
5. Python Worker 执行时输出实时缓冲，结束（或超时/中断）后只把 `print` 结果与状态封装为结果 JSON 行写回 `_REAL_STDOUT`，MCP 子进程把结果包装为 MCP `content: [{ type: 'text', text: ... }]` 返回给本地 DSH。
6. 本地 DSH 把工具执行过程与最终结果通过既有的桌面事件投影链（`turn start/events/cancel` 投影回 `chat-api`）同步回服务端会话历史，实现**管理员审计可见、员工换机可回看对话记录**（本机工具执行细节若体积过大按服务端既有截断策略处理，同时本地保留完整日志文件供排查）。

### 3.3 核心架构选型与结论

#### 选型 1：新增独立 `engineering` preset，还是复用现有 `code` preset？

| 方案 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| A. 复用 `code` presetId | 在 `code` 下按额外参数区分“编程项目/工程项目”并挂载不同插件 | Python 后端 `desktop_binding.py` 等 4 处白名单不用动 | 语义混淆：`code` 默认绑 Git/worktree/diff/代码审批语义；权限策略、历史过滤、工具卡片会互相污染；后期想分开统计/审计困难 |
| **B. 新增 `engineering` presetId（推荐）** | 在 runtime-host 注册独立 preset，按 §5.3 打通 Python 白名单与前端类型 | 语义独立、权限策略独立（默认不做 Git worktree，专注工程目录与软件连接）、审计/历史独立、后续可独立演进 | 需要集中修改约 10–12 个官方已有文件中的白名单/字面量（全部是薄改，见 §5.3） |

**结论：采用方案 B（新增 `engineering` presetId）**。为了便于未来跟随 `upstream` 官方 MOVO 更新，把所有硬编码白名单改动收敛到明确列出的少数位置，并在代码注释中统一加标记 `// [ENGINEERING-EDITION] ...`，方便 rebase/merge 时识别。

#### 选型 2：Python Worker 池放在哪个进程里？

候选：放在 Electron 主进程 vs 放在独立工程 MCP stdio 子进程内（由本地 DSH 按会话拉起）。

**结论：放在独立的工程 MCP stdio 子进程内**，理由：

- 崩溃隔离：Python 连接层、脚本卡死或 Worker 异常时只影响该会话的工程 MCP 子进程，**不会卡死或拖垮 Electron 主进程（UI 冻结）**。
- 会话天然隔离：沿用 `embedded-browser-provider.mjs` 的 `scope.ctx.plugin(McpClient, ...)` 模式，工程 MCP 子进程随会话 scope 销毁而退出，不同会话不共享软件连接句柄与 Python 全局变量。
- 独立可测：工程 MCP 子进程是纯 Node 程序，不依赖 Electron API，直接用 `node` 命令行就能启动并通过 MCP stdio 客户端做自动化测试。
- Electron 主进程只保留少量需要 OS 权限或贴近 UI 的职责：便携 Python 运行时定位/自检修复、本地脚本库文件 CRUD IPC、本机软件安装情况/进程诊断汇总 IPC（读 MCP 状态或调用轻量诊断函数）。

#### 选型 3：工程核心代码用什么语言和构建形态放进 `runtime-host`？

**约束**：`runtime-host` 是 `"type": "module"`，源码全部是原生 `.mjs`（没有 TypeScript 编译步骤）；`stage-dsh-runtime.mjs` 执行 `pnpm install --prod --frozen-lockfile`，不能乱加 runtime-host 依赖；`electron-builder.yml` 只打包 `src/**/*` 与 `config/**/*`。

**结论**：采用**“独立 TypeScript 源码子包 + esbuild 打包成自包含 `.mjs` 到 runtime-host `src/engineering/generated/`”**的方案：

- 在 MOVO 仓内新建 `apps/engineering-core/`（独立小包，有自己的 `package.json`、`tsconfig.json`、单元测试、esbuild 构建脚本），作为可维护的源码工程。
- 移植自 Reactor 的 TS 代码放在 `apps/engineering-core/src/`，用 esbuild 打包为：
  - `services/chat-api/dsh/runtime-host/src/engineering/generated/engineering-mcp-server.mjs`（工程 MCP stdio 服务端，单文件 ESM，`--platform=node --format=esm --target=node24`，外部依赖只保留 `node:*` 与 `@modelcontextprotocol/sdk/*`——后者已在 runtime-host `dependencies` 中，运行时从 runtime-host 的 `node_modules` 解析）。
  - 同目录生成一份轻量的 Node 诊断入口（供 Electron 主进程在不启动会话时也能查询安装状态/诊断，或通过 IPC 调它）。
- 这样：`stage-dsh-runtime.mjs` 拷贝 `src` 时自动带走产物；`electron-builder` 的 `src/**/*` filter 自动带上；不用改 runtime-host `package.json` 和 pnpm lockfile；测试直接 `node --test` 跑生成的 `.mjs` 或编译后的测试。

#### 选型 4：PTC（Python 内函数注入）与直接 MCP 工具的关系

原厂 PKPM 的强项是模型**写一段 Python 直接调用几十个 API 函数完成建模计算**，而不是在对话里连续发几十次单个 MCP JSON 工具调用。我们的设计同时发挥两者：

- **模型直接可见的 MCP 工具控制在 8–10 个粗粒度工具**（见 §5.4.1），避免把某个软件的 200 个 API 全注册成 200 个顶层工具导致上下文爆炸和工具选择混乱。
- **模型写的 Python 代码内部支持“函数级直调”**：
  - 把目标软件的 API 目录函数 / 本机 HTTP MCP 工具包装成 Python 可调用函数，注入常驻 Worker 的 `namespace`；
  - 同时注入 `function_search`（查询函数签名/说明/类别/是否存在）与 `connect`/`diagnose` 辅助函数；
  - 模型先查 `function_search` 确认签名，再在同一段或后续脚本里调用函数并 `print` 结果。
- **内置 Python 安装 `pydantic>=2.13`（修正原方案“不装 pydantic”的决定）**：阅读解密后的 `PKPM-Link/SKILL.md` 与 `mcp_ptc` 接口确认，PKPM 系 HTTP MCP 的参数与返回值大量使用 **`pydantic.BaseModel` 预定义数据结构**（如 `Point2D`、`Line2D(P0=p0, P1=p1)`、`MemberInfo`），模型写脚本时的习惯是**关键字参数构造对象 + `对象.属性` 访问**，若不支持 pydantic 对象类型，`create_beam(Line2D(...), ...)` 这类签名就无法直接调用。`pydantic` v2 仅有 1 个 Rust 编译核心 wheel（`pydantic-core`）加纯 Python 包，体积约 6–8 MB、导入开销很小，完全值得随内置 Python 预装。`inject-stubs.ts` 需支持根据 MCP 工具 Schema 中的 `definitions`/`$defs` 自动生成对应的 `BaseModel` 类注入命名空间，使函数调用支持传对象或等价字典参数。

---

## 4. 工程 A：网页端 Win7 / 老内核浏览器兼容方案

### 4.1 浏览器支持分级与边界

| 分级 | 浏览器与系统 | 保障程度 | 说明 |
|---|---|---|---|
| **Tier 1（验收必保）** | Windows 7 SP1 x64（含 4GB 内存机型）+ **Chrome 109.0.5414 / Edge 109** + **360 极速/安全浏览器“极速模式”（Chromium ≥ 109 内核）** | 全功能完整验收：登录、对话流式、知识库引用、PDF/PPT/Word 预览、图表/Mermaid 渲染、下载导出 | 通过构建降级 + 运行时 polyfill + PDF worker 自包含包 + 强制极速模式头/meta 保障 |
| **Tier 2（争取核心可用）** | Win7 + Chromium **93–108** 内核的老款 360 浏览器（极速模式） | 争取登录、纯文本/流式对话、知识问答可用；图表/PPT 白板等重交互允许有视觉降级 | 通过把 polyfill 与语法目标下沉到 Chrome 93 覆盖大部分 API 缺口；`:has()` 失效造成的局部外观差异不作为阻断缺陷 |
| **不支持（明确拦截引导）** | IE 8–11、任何 360/搜狗浏览器的 **IE 兼容模式**（Trident 内核）、Chromium < 80 的极老内核 | 不渲染 Vue 应用，展示清晰中文全屏引导页 | Vue 3 响应式依赖 `Proxy`，IE 无 Proxy 且无法 polyfill；必须在 Vue 加载前拦截 |

内网协议假设：内网普遍用 `http://192.168.x.x:3000` 或 `http://平台域名`（非 `localhost`、非 HTTPS）。方案已确保所有功能在该**非安全上下文**下可用（不依赖 `crypto.randomUUID`、`navigator.clipboard` 等仅在安全上下文可用的 API）。

### 4.2 任务拆解（W-01 ~ W-07）

#### W-01：IE/兼容模式检测与 360/搜狗强制极速模式

1. **`apps/user-web/index.html`**（当前内容很干净，仅 `<script type="module" src="/src/main.ts">` 等）：
   - `<head>` 内加入（尽量靠前）：
     ```html
     <meta http-equiv="X-UA-Compatible" content="IE=edge,chrome=1" />
     <meta name="renderer" content="webkit" />
     <meta name="force-rendering" content="webkit" />
     ```
   - 在 `/src/main.ts` 之前加一个**普通非 module 的外链脚本**：
     `<script src="/browser-compat-check.js"></script>`。
     - 放在 `apps/user-web/public/browser-compat-check.js`（纯 ES5 语法编写，无箭头函数、无 `const`/`let`、无 `Promise` 依赖）；
     - 选择外链而不是内联 `<script>` 的原因：外链不受未来 Nginx 若增加严格 CSP（如 `script-src 'self'`）的影响，也不会因 IE 不识别 `type="module"` 而失效（IE 会忽略 `type="module"`，但普通 `<script src>` 一定执行）。
     - 检测逻辑：若 `!!document.documentMode`（IE/兼容模式）或 `typeof window.Proxy !== 'function'` 或 `typeof window.Symbol !== 'function'`，则用 `document.open()/document.write()` 或 DOM 节点覆盖输出一个**纯静态中文全屏提示页**：说明“当前浏览器使用了 IE 兼容内核，本系统基于 Vue 3 无法在此内核运行”，并配图示教用户在 360 浏览器地址栏右侧点“e”图标切换为“极速模式”，或安装 Chrome 109（附内网安装包下载地址占位）。随后 `window.stop()` 阻止后续模块脚本加载报错刷屏。
2. **Nginx 响应头强制切内核**（360/搜狗认响应头优先于 meta）：
   - 修改真实生效的 `deploy/docker/nginx.conf`（`gateway` 容器模板）：在 `location /`（以及代理到 user-web 的 HTML 路由）加：
     `add_header X-UA-Compatible "IE=edge,chrome=1" always;`
   - 同步修改 `apps/user-web/nginx.conf`（`user-web` 容器内部 nginx 配置）的 `location /`：加同一行 `add_header X-UA-Compatible "IE=edge,chrome=1" always;`，确保绕过 gateway 直连 `user-web` 端口时也带此头。
   - 提醒：`location` 块内若已有 `add_header`，Nginx 的子级覆盖规则会丢弃上级 `add_header`，因此加在已有 `add_header` 所在的同一个块里。
   - **不要改根目录下的空目录 `nginx.conf/`**。顺手在运维清理清单里注明：在确认无容器挂载占用后，删除根目录残留的 `nginx.conf/`、`auto-login.html/`、`auto-admin.html` 三个空目录（它们由早期 Docker bind-mount 路径错误自动创建）。

#### W-02：构建目标降级与运行时 API polyfill

**技术路线决策**：首选**单构建目标降级 + 显式全局 polyfill**，不首选 `@vitejs/plugin-legacy` 双构建。原因：
- Chrome 109（乃至 Chromium 93）原生支持 `<script type="module">`、ESM 静态/动态 import、class、async/await、可选链、空值合并。真正的缺口是**运行时 API**（`Promise.withResolvers`、`structuredClone` 等），而不是 ESM 模块机制。
- `plugin-legacy` 会生成 modern + legacy 两套包（SystemJS 格式）并注入 `nomodule` 脚本，体积与构建时间显著增加，且其自动 polyfill 对 Web Worker 文件同样**不生效**（PDF worker 必须单独处理）。

具体改动：

1. **`apps/user-web/vite.config.ts`**：
   - `build.target: 'chrome93'`（从 `'esnext'` 改为此值；`chrome93` 让 esbuild/Vite 把 class fields 等 Chrome 93 不支持的新语法转译为旧语法，同时保留原生 async/await 避免 regenerator 膨胀）。
   - `optimizeDeps.esbuildOptions.target: 'chrome93'`（预构建依赖同样降级，避免开发/预构建产物带未降级语法）。
2. **新增 `apps/user-web/src/polyfills.ts`**，并在 `apps/user-web/src/main.ts` 的**第 1 行**写 `import './polyfills';`（必须在 import Vue 与路由组件之前同步执行）。
   - 优先引入 `core-js` 对应模块（推荐安装固定版本 `core-js@3` 到 `dependencies` 并更新 `package-lock.json`；若为了完全离线可审计且不想增依赖，也可以用自写的精简纯函数实现——**推荐优先 `core-js` 按需模块**，成熟且覆盖边界情况如 `Symbol` species）：
     - `core-js/modules/es.promise.with-resolvers`（主线程 `pdf.mjs` 的 27 处调用靠它解决）
     - `core-js/modules/es.object.has-own`（覆盖 2 处源码及三方依赖，兼容 Chromium 93）
     - `core-js/modules/es.array.at`、`core-js/modules/es.array.find-last`（覆盖 `.at(` 与 pdfjs `findLast`）
     - `core-js/modules/esnext.promise.with-resolvers`（若用旧版 core-js 路径名）
     - `structuredClone`：若目标浏览器无原生 `structuredClone`（Chrome < 98），由于项目主要用于消息/配置纯数据拷贝，自写一个仅支持 `null/布尔/数字/字符串/Array/Plain Object/Date/Map/Set/ArrayBuffer` 的递归安全实现作为回退（并在头部注释说明不支持函数/DOM 节点拷贝，遇函数直接引用或抛明确错误），或直接引入 core-js 对应 polyfill。
     - `AbortSignal.prototype.throwIfAborted`：6 行手写 polyfill 即可（`if (this.aborted) { throw this.reason ?? new DOMException('This operation was aborted', 'AbortError'); }`），覆盖 `mermaidAdapter.ts`、`echartsAdapter.ts`、`chartjsAdapter.ts` 的 3 处调用，保证 Chromium < 109 也能跑图表。
   - 顶层 `await` 检查：目前仅 `src/platform/index.ts:6-8` 的 DEV 测试 harness 使用，生产构建已 DCE 消除，无需改动，但在 `tests` 里加一条针对构建产物的断言防回归。

#### W-03：PDF.js 5.6.205 专项兼容（唯一确认必挂的功能点）

问题拆解：
- 主线程 `pdf.mjs` 有 27 处 `Promise.withResolvers` → 已由 W-02 的全局 polyfill 覆盖。
- Worker 文件 `pdf.worker.min.mjs` 有 14 处 `Promise.withResolvers` + 多处 `.at`/`structuredClone`，且运行在独立的 Worker 全局环境，主线程 polyfill 进不去；同时该文件是 ESM（`.mjs`），部分老 360 对 `{ type: 'module' }` 的 Worker 支持不佳。

**解决方案：构建一个自带 polyfill、非模块化的 classic Worker 单文件，随前端一起分发。**

1. 新增脚本 `apps/user-web/scripts/build-pdfjs-worker.mjs`（使用已随 Vite 安装的 `esbuild`，零新增构建依赖）：
   - 创建临时入口（或直接用 `stdin` 配置）：先写内联 polyfill 片段（`Promise.withResolvers`、`Array.prototype.at`、`Object.hasOwn`、`structuredClone` 回退——与 `src/polyfills.ts` 共享同一份 polyfill 代码字符串，避免两份不一致），再 `import "pdfjs-dist/legacy/build/pdf.worker.min.mjs"`。
   - 用 `esbuild.build({ stdin: ..., bundle: true, format: 'iife', platform: 'browser', target: 'chrome93', minify: true, outfile: 'public/pdfjs/pdf.worker.compat.js' })` 打包成**普通 IIFE 脚本**（非 ESM、无 `import`/`export` 顶层语法）。
   - 产物写入 `apps/user-web/public/pdfjs/pdf.worker.compat.js`（约 1 MB 左右）。把生成步骤挂到 `package.json` 的 `build` 脚本前面：`"build": "node scripts/build-pdfjs-worker.mjs && vite build"`（`build:prod` 同步挂），并将生成的 `public/pdfjs/` 加入 `.gitignore` 避免手工提交大文件，或提交到仓库二选一（推荐构建时生成 + gitignore，Docker `Dockerfile.prod` 走 `npm run build` 会自动生成）。
2. 修改 `apps/user-web/src/utils/pdfjs.ts`：
   - 把 `GlobalWorkerOptions.workerSrc` 从 `pdf.worker.min.mjs?url` 改为指向 `/pdfjs/pdf.worker.compat.js`（或 `import workerUrl from '../../public/pdfjs/pdf.worker.compat.js?url'`——放 `src/assets/generated/` 再 `?url` import 更规范，能保证 base 路径正确；若部署在非根路径需注意 Vite `base`，当前 `user-web` 挂在根路径 `/`，写相对 base 拼接更稳）。
   - `getDocument(...)` 参数中显式配置 `isEvalSupported: false`（PDF.js 默认会 `new Function` 编译部分字体/PostScript 代码；禁用 eval 在老浏览器/安全软件拦截 eval 时更稳，性能损失很小）。
   - PDF 预览页加载逻辑加上 `loadingTask.promise.catch(...)` 的错误兜底提示（已有组件 `src/components/knowledge/PdfDocumentViewer.vue` 等若捕获笼统错误，补充在出错时给出“文件过大或浏览器兼容提示”）。
3. `apps/admin-web/src/utils/pdfjs.ts` 与 admin 构建同步做同样处理（admin 默认 Vite 4 target 是 `modules`≈ES2020，只降语法不降 API，所以 admin 的 PDF 在 Chrome 109 同样会因 `withResolvers` 挂掉）。

#### W-04：大依赖按需加载、静态压缩与流式防缓冲（兼顾 Win7 4GB 内存）

1. **按需加载优化**：
   - `fabric` 6.9 目前在 `src/components/presentation/` 下 4 个文件（`PresentationEditor.vue:3`、`presentationToolbar.ts:2`、`presentationBlueprintAdapter.ts:2`、`presentationRenderer.ts:2`）静态 `import * as fabric from 'fabric'`。改为进入 PPT 编辑功能时再 `await import('fabric')`（将纯类型引用改为 `import type`）。这能显著减小首屏/普通聊天页加载体积，降低 Win7 低内存机器首屏卡顿。
   - `mermaid`（`mermaidAdapter.ts:1`）、`echarts`（`echartsAdapter.ts:1`）、`chart.js`（`chartjsAdapter.ts:1`）现状已通过 `useDiagramRenderer.ts` 动态 import 懒加载，保持不变；在 `echartsAdapter.ts` 中确认后续如用 ECharts 6 特殊渲染器时实测 Chrome 109。
2. **Nginx gzip 开启与流式防坑（关键）**：
   - Win7 内网带宽或跨楼网络可能一般，在 `deploy/docker/nginx.conf` 和 `apps/user-web/nginx.conf` 的 `http`（或 server）作用域开启：
     `gzip on; gzip_min_length 1024; gzip_comp_level 4; gzip_types text/plain text/css application/javascript application/json image/svg+xml;`
   - **严禁对 `application/x-ndjson` 与 `text/event-stream` 开启 gzip**：gzip 默认块缓冲会把 NDJSON/SSE 的 token 小块攒在服务端不发，表现为“用户发一句话，卡很久后一大段突然蹦出来”。同时确保 `gateway` 反代 `/askai-api/` 与 `/api/` 的 `location` 上 `proxy_buffering off;` 与响应头 `X-Accel-Buffering: no`（先检查现有配置是否已关闭，如已关闭保持不动，本方案只补充静态资源 gzip）。

#### W-05：CSS 兼容小修

- 在 `ChatWindow` 相关 CSS 中给 `color-mix(...)` 前一行补一个普通 `rgba(...)`/`#hex` 颜色兜底声明（CSS 规则：后一句不支持时浏览器忽略后一句，保留前一句）。
- `:has()` 在 Chrome 109 原生支持，无需改；列入 Chromium 93–105 老 360 的“外观允许降级、功能不能失效”目检项。

#### W-06：`admin-web` 内网 HTTP 修复（低成本顺手修）

- `apps/admin-web/src/api/knowledge-usage.ts:5`：默认参数 `eventId = crypto.randomUUID()` 改为调用已有的 `src/utils/clientUuid.ts` 导出的兜底 UUID 函数（修复 `KnowledgeGraphPage.vue`、`KnowledgeWikiPage.vue`、`WikiGraphView.vue` 在 HTTP 下报错）。
- 新建或复用剪贴板工具函数（照抄 `user-web/src/utils/copyTextToClipboard.ts` 的 `execCommand('copy')` 降级逻辑），替换 `ConnectorDrawer.vue:356` 及 `CallActivity.vue:95`、`TokenTurnDrawer.vue:172`、`InviteHistoryPanel.vue:57`、`InviteMemberDetail.vue:39`、`OrganizationUsersPage.vue:1434,1444`、`ToolEditPage.vue:357`、`SetupPage.vue:340` 中的裸 `navigator.clipboard.writeText` 调用。
- 若管理员也可能在 Win7 浏览器打开后台，把 admin-web 的 `build.target` 设为 `'chrome93'` 并补同样 W-02 polyfill（改动很小，顺带完成）。

#### W-07：镜像构建与防回退纪律

- 网页端正式产物**必须**由 `apps/user-web/Dockerfile.prod` 构建（多阶段：Node 20 `npm ci && npm run build` → nginx 静态服务）。
- 自构建与启动命令（Windows 本机或构建机执行，注意 Git Bash 路径转换问题可改用 PowerShell）：
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.build.yml build user-web admin-web
  docker compose -f docker-compose.yml -f docker-compose.build.yml up -d user-web admin-web gateway
  ```
- **防官方镜像回退**：`docker-compose.yml` 里 `user-web.image` 默认是 `ghcr.io/himovo/movo-user-web:latest` 且 `pull_policy: missing`。如果不带 `docker-compose.build.yml` 直接 `./movo up` 或 `./movo update`，一旦本地镜像 tag 变化就会拉回官方原版（不含 Win7 兼容补丁）。
  - 落地规范：为自建镜像设置明确的私有 tag（如 `.env` 中设 `MOVO_VERSION=huashu-1.0.0-win7` 或在 `docker-compose.build.yml` 的 `image:` 字段显式指定带私有版本号的本地镜像名，并设 `MOVO_PULL_POLICY=never`），并在交付运维手册中写明“升级需先合入上游更新再重新本地 build，禁止裸拉 latest”。

### 4.3 网页端测试方案与验收标准（DoD）

1. **自动化兼容门禁脚本** `apps/user-web/scripts/check-legacy-output.mjs`（挂到 CI 或构建验证）：
   - 检查生成的 `dist/pdfjs/pdf.worker.compat.js` 中 `Promise.withResolvers` 之前有对应 polyfill 代码、且文件为 IIFE 无顶层 `import `；
   - 检查 `dist/index.html` 引用的入口 JS 已按 `chrome93` 降级（无未转译的 class 静态块、无私有字段 `#x` 语法）；
   - 检查 `dist/index.html` 含 `X-UA-Compatible` meta 与 `/browser-compat-check.js` 引用。
2. **Playwright 现代浏览器回归**：确认兼容改造没有破坏现代浏览器（Win10/11 Chrome 最新版、Edge）下的既有功能，跑现有的 `npm run typecheck` 与相关 `npm run test:*` 测试。
3. **真机 / 虚拟机 Win7 实测矩阵**（必须真跑，不可只在 Win11 上用 Chrome 模拟 UA）：

| 环境 | 网络方式 | 必测用例 | 通过标准 |
|---|---|---|---|
| Win7 SP1 x64（4GB 内存）+ Chrome 109 | 局域网 HTTP `http://<内网IP>:3000`（非 localhost） | ① 初始化状态检查与登录；② 新建会话连续 20 轮流式对话；③ 知识库提问并点开引用证据；④ 打开 50 页以上 PDF（缩放、翻页、文字选择）与 DOCX/PPTX 预览、导出 PPTX；⑤ 生成含 ECharts/Chart.js/Mermaid 的回答；⑥ 复制回答到剪贴板；⑦ 上传本地 Word/PDF 附件解析 | 控制台无未捕获异常；流式逐字实时输出无长时间攒批；PDF 50 页打开 ≤ 5 秒；复制成功无报错；内存峰值不导致标签页崩溃 |
| Win7 SP1 + 360 安全/极速浏览器 | 局域网 HTTP | 默认打开链接检查是否自动为极速模式；手动强制 IE 兼容模式刷新验证中文拦截引导页 | 默认或一键极速模式完整通过上述 ①–⑥；IE 模式下正确显示引导而非白屏报错 |
| Win10/11 + Chrome 最新版 + 管理后台 `admin-web` | 局域网 HTTP | 后台模型/知识库/连接器编辑保存、复制 Token/密钥、知识图谱页面打开 | `admin-web` 无 `crypto.randomUUID` TypeError，复制功能全部可用 |

---

## 5. 工程 B：MOVO 桌面端深度改造为工程专用客户端

### 5.1 对标 PKPM Agent 的能力映射总表

| PKPM Agent 能力 | 工程桌面端（MOVO 改造）实现方式 | 来源/工作量性质 |
|---|---|---|
| 本机 Python 常驻解释器（变量跨轮保留） | 随包内置便携 CPython 3.12 发行目录 + 自研/移植 `PythonWorkerPool`，会话 key 复用进程 | 移植 `python-pool.ts` + 补强（§5.4.2） |
| CodeAct（模型写 Python 直接干活） | 模型通过顶层工具 `run_engineering_script` 提交 Python 代码，在常驻 Worker 中 `exec` 执行并返回 `print` 结果 | 移植 `engineering-executor.ts` |
| 工具函数注入 Python 命名空间（PTC） | `inject-stubs.ts` 生成包装函数 + API 目录函数注入 + 本机 HTTP MCP 工具包装注入；不引 Pydantic | 移植 + 精简改造（§5.4.3） |
| API 目录与 `function_search` 防幻觉 | 复用 `function-search.ts`（GetType/GetName/GetDescription/GetClass）+ Reactor 现有 8 个 `api.catalog.json` + 从 PKPM 参考库 15 个 `.db` 转换其余目录 | 移植代码 + 编写数据转换脚本 |
| 软件安装/进程发现与 MCP 端口反查 | 移植 `discovery.ts`、`process-discovery.ts`、`port-lookup.ts`、`win-registry.ts`，补 `windowsHide: true` | 代码移植 + Windows 实机适配 |
| PKPM 系软件直连 | **优先走 PKPM 软件自带的 streamable-HTTP MCP**（`pkpmmcp`/`stsmcp`/`jccadmcp`/`cae-mcp`/`plantsmcp`/`gbpmcp` 等），发现进程→反查端口→HTTP MCP 握手→注入 Python 池供脚本调用 | 重点自研适配层（`session.ts` 改造，见 §5.4.3） |
| Office / WPS 计算书与报告 | 以 `python-docx`/`lxml`/`latex2mathml`/`python-pptx`/`openpyxl`/`pypdf` 直接读写 OOXML 为主（**不强制装 MS Office**，兼容 WPS 环境），必要时 COM 辅助 | 参考 PKPM `pyproject.toml` 与技能 `.py` 脚本，新写适配技能 |
| 三档权限审批（ask/auto/full） | 前端三档选择器 + 本地 DSH 权限策略 + 工程 MCP 工具层审批包装（复用桌面 `desktop-approval-broker` 思路） | 适配接入，不照搬 PKPM UI |
| 长驻脚本库（增删改查、运行、从对话存脚本） | 本地脚本存 `userData/engineering/scripts/`（`.py` + `meta.json` 索引），用现成 `PythonCodeEditor.vue`（CodeMirror 6 Python）编辑 | 新开发轻量 IPC + Vue 页面 |
| 内嵌浏览器查规范、带本机登录态 | **直接保留 MOVO 原生 `WebContentsView` + CDP 能力**，并在工程 preset 中启用 | 原生复用（比 PKPM 更强） |
| PDF 预览、知识库引用溯源 | 直接复用 MOVO 的 `PdfDocumentViewer` / 知识引用组件与服务端三重知识库 | 原生复用（桌面端 Electron 内核新，PDF 也可用原生 pdfjs；若统一走 W-03 的兼容 worker 也完全兼容） |
| 多轮中追加指令（Steer）、中途取消、上下文压缩 | MOVO DSH Runtime 原生支持取消/停止、上下文压缩（compaction 插件已在默认 preset 配置中）；Steer 按 DSH `kernel-runtime` 既有接口确认开放 | 原生复用 + 配置确认 |
| 企业账号、部门权限、模型配额、审计、管理后台 | 复用 MOVO 服务端 + `admin-web` | 原生复用（比 PKPM 单机更强） |
| 托盘驻留 + `Alt+Space` 全局快捷输入 | 第一期**不做**，留作 v1.1+ 候选 | 明确延后 |
| 加密狗/锁码授权、离线云端登录跳过、积分商城 | **不做** | 明确不做 |

### 5.2 工程版代码目录组织（高内聚、薄改官方文件）

新增代码全部放进以下明确目录，官方已有文件只做少量挂载/白名单修改（统一注释标记 `[ENGINEERING-EDITION]`）：

```text
movo/
├── apps/
│   ├── engineering-core/                        # 【新建】工程连接与 Python 执行内核（独立 TS 子包）
│   │   ├── package.json                         # 私有包 @huashu/engineering-core（名按 §11 品牌定）
│   │   ├── tsconfig.json
│   │   ├── esbuild.config.mjs                    # 打包为自包含 ESM 单文件到 runtime-host/src/engineering/generated/
│   │   ├── src/
│   │   │   ├── mcp-server.ts                    # stdio JSON-RPC 入口（基于移植 mcp-server.ts 精简）
│   │   │   ├── tools.ts                         # 工具定义与转发（基于 agent-tools.ts 扩展）
│   │   │   ├── permission.ts                    # PermissionMode / DangerLevel 与静态危险拦截
│   │   │   ├── executor/                        # python-pool.ts, engineering-executor.ts, inject-stubs.ts, host-bridge.ts, types.ts
│   │   │   ├── mcp-link/                        # base, discovery, process-discovery, port-lookup, win-registry,
│   │   │   │                                    #   registry, api-catalog, injection, function-search,
│   │   │   │                                    #   briefing, capabilities, diagnostics, session, types, common
│   │   │   └── links-http/                      # 【新增】PKPM 系 streamable-HTTP MCP 配置发现与连接管理
│   │   └── test/                                # node --test 单元测试与协议测试
│   ├── desktop-electron/                        # 【改造】Electron 桌面壳
│   │   ├── assets/                              # 替换/新增工程版图标 icon.ico / icon.png
│   │   ├── build/
│   │   │   ├── installer.nsh                    # 【新建】NSIS customInstall：调用 PowerShell 运行时自检
│   │   │   ├── runtime-init.ps1                 # 【新建】Python 运行时路径修正与 -I -S -B 探针自检脚本
│   │   │   ├── python-runtime/                  # 【构建生成，gitignore】便携 Python 3.12 + 依赖目录（~250–400MB）
│   │   │   └── engineering-skills/              # 【构建生成/同步，可提交文本】随包工程技能包与 api.catalog.json
│   │   ├── scripts/
│   │   │   ├── prepare-python-runtime.mjs       # 【新建】下载/组装 CPython 3.12 + 离线 pip 安装锁定依赖并瘦身
│   │   │   ├── prepare-engineering-assets.mjs   # 【新建】构建 engineering-core 并同步技能与 API 目录
│   │   │   └── engineering-packaged-smoke.mjs   # 【新建】打包后运行时冒烟测试（Python 池/MCP/进程回收）
│   │   ├── src/main/
│   │   │   └── engineering/                     # 【新建】桌面主进程侧工程管理模块
│   │   │       ├── index.ts                     # 聚合初始化，导出注册函数
│   │   │       ├── python_runtime_manager.ts    # 内置 Python 路径定位、自检、修复调用
│   │   │       ├── engineering_script_store.ts  # 本地脚本库 CRUD（读写 userData/engineering/scripts）
│   │   │       ├── desktop_engineering_runtime.ts # 本地 DSH 会话创建/恢复/销毁（presetId: 'engineering'）
│   │   │       └── diagnostics_service.ts       # 汇总本机软件诊断与连接状态供 UI 卡片展示
│   │   ├── src/preload/index.ts                 # 【薄改】在 window.__ASKAI_ELECTRON__ 上增加 engineering 桥接方法
│   │   └── electron-builder.yml                 # 【薄改】品牌/appId/extraResources/nsis.include 配置
│   └── user-web/                                # 【薄改 + 独立目录扩展】前端（与 Win7 网页端共用代码）
│       └── src/
│           ├── product/engineering/             # 【新建】MOVO_PRODUCT_UI_EXTENSION 指向的产品扩展入口
│           │   ├── index.ts                     # 默认导出 ProductUiExtension（loginModal 复用默认等）
│           │   └── config.ts                    # edition 标志、工程品牌名、可见入口配置
│           └── components/engineering/          # 【新建】工程专属 UI（全部异步懒加载）
│               ├── EngineeringConnectionsPage.vue   # 本机软件连接总览与诊断
│               ├── EngineeringScriptsPage.vue       # 脚本库 + 复用 PythonCodeEditor.vue
│               ├── PermissionModeSelect.vue         # ask / auto / full 档位选择器
│               ├── EngineeringProjectPicker.vue     # 选择/打开工程工作目录、显示本机软件状态摘要
│               └── engineeringToolCards.ts          # 工程工具结果卡片映射（可选增强）
└── services/
    └── chat-api/
        └── dsh/runtime-host/src/engineering/    # 【新建】本地 DSH 运行时内工程插件目录（自动进 src/**/* 包）
            ├── index.ts（或纯 .mjs）            # engineering-mcp-provider.mjs、engineering-preset.mjs、persona.mjs
            └── generated/                       # 【构建生成】esbuild 输出的 engineering-mcp-server.mjs 等
```

> 目录与构建要点：
> 1. `services/chat-api/dsh/runtime-host/src/engineering/` 下的 provider、preset、persona 直接写**原生 ESM `.mjs`**（与 `desktop-native/` 下其他文件一致），无需编译即可被 runtime-host 加载。
> 2. `apps/engineering-core` 用 esbuild 输出纯 ESM `.mjs` 到 `runtime-host/src/engineering/generated/`，避免 runtime-host 引入 TS 运行时。
> 3. 如果 `apps/engineering-core` 需要建独立 `package.json`，开发期依赖只需 `typescript` 和 `esbuild`（可在仓库根或桌面端 devDependencies 中已有/新增，**不动** `runtime-host/package.json` 和它的 pnpm lockfile）。

### 5.3 新增 `engineering` preset 的四层精确改造清单

下表列出打通一个名为 `engineering` 的桌面本地 preset 所需的所有已知改动点（均已核实文件与行号范围）。

#### 第 1 层：本地 DSH Runtime Host（`services/chat-api/dsh/runtime-host/src/`）

| 文件路径 | 改动内容与位置 | 注意点 |
|---|---|---|
| `src/engineering/engineering-preset.mjs`（新建） | 导出 `ENGINEERING_PRESET_ID = 'engineering'` 与 `buildEngineeringPresetRow({ askaiPresetRoot })`。返回结构仿照 `src/desktop-native/desktop-native-preset.mjs:19-132`：`id: 'preset-engineering'`、`name: '@deepseek-ai/dsh-agent-preset'`、`config: { id: 'engineering', name, description, order, plugins: [...] }` | `plugins` 列表包含：① 工程 persona 插件（绝对路径指向 `src/engineering/persona.mjs`，调用 `ctx.systemPrompt.section({ name: 'deployment:persona', order: 0, text: ENGINEERING_PERSONA })`）；② `@deepseek-ai/dsh-agent-instructions`；③ `@deepseek-ai/dsh-time-context`；④ `tool-pwsh`（Win）/`tool-bash`（非 Win）；⑤ `tool-fs`、`tool-fs-search`、`tool-jobs`；⑥ `skill-filesystem`（skills 目录指向打包的工程技能目录）与 `tool-skill`；⑦ 与 `desktop-native` 相同的 compaction 组与 delegation 组；⑧ 工程 MCP provider 插件 `src/engineering/engineering-mcp-provider.mjs`；⑨ 内嵌浏览器 provider（复用 `embedded-browser-provider.mjs` 的挂载逻辑，若其内部按 preset 判断 `shouldAttachEmbeddedBrowser`（第 135 行），需把 `'engineering'` 加进它的适用 preset 集合或参数传入） |
| `src/engineering/engineering-mcp-provider.mjs`（新建） | 仿照 `src/desktop-native/embedded-browser-provider.mjs`：在 `ctx` 上用 `ctx.tools.register(...)` 或按会话 `SessionResources` 拉起工程 MCP 子进程 `McpClient.Config({ transport: 'stdio', serverName: 'engineering', command: process.execPath, args: [mcpServerMjsPath], env: { ...process.env, ELECTRON_RUN_AS_NODE: '1', PYTHON_RUNTIME_DIR: pythonRuntimePath, ENGINEERING_SKILLS_DIR: skillsPath, ... }, cwd: workspacePath, toolCallTimeoutMs: 330_000, failOnStartupError: true, reconnect: { enabled: false } })` | **三个生死细节**：① `command` 用 `process.execPath` 时必须设 `ELECTRON_RUN_AS_NODE: '1'`（参考 `embedded-browser-provider.mjs:96-98`），否则打包后 fork 出来的是一个新的 Electron GUI 而不是 Node 进程！② **超时预算必须对齐**：Python 默认脚本超时 300 秒，因此 `McpClient.Config.toolCallTimeoutMs` ≥ `330_000`，同时如果用 `ctx.tools.register` 包装，工具描述符 `timeoutMs` 也设为 `330_000`（否则外层工具超时先切断长计算）。③ **stdout 纯净**：MCP 子进程的所有日志只能写 stderr 或文件日志，绝不能写 `process.stdout`（尤其禁止在子进程里 `console.log`），否则一行普通文本就能打断 stdio JSON-RPC 解析 |
| `src/official-host/overlay.mjs` | 在 `buildDesktopNativePresetRow(...)` 挂载处（第 39–69 行附近的 preset 行列表）追加 `buildEngineeringPresetRow(...)`，并在文件顶部 import | 同时确认 `@deepseek-ai/dsh-agent-presets` 的 `roots` 或行注册方式能让 `agentPresets.resolve('engineering')` 找到它；最稳妥是验证声明式行能直接 resolve（`desktop-native` 就是走声明式行挂载且可被 session-composer resolve 的） |
| `src/official-host/session-composer.mjs:89-97` | 现有逻辑：`preset.id !== 'askai-desktop-native'` 时 `deny: ['cua', 'cua_run_code']` | **推荐保持工程 preset 的 CUA 默认 deny**（`engineering` 不加进例外），理由：工程操作走软件 API/MCP 比看屏幕点鼠标稳定得多；Agent 只在 API 能覆盖的操作上做，避免模型屏幕乱点。内嵌浏览器 CDP 不受 `cua` deny 影响（它是独立的 browser-use 工具），照常可用 |
| `src/official-host/session-policy-helper.mjs:6-8` | 将 `engineering` 加入启用桌面权限策略的 preset 列表 | 让工程会话套用桌面权限治理（文件写入审批、命令审批），默认行为与 `code` 对齐 |
| `src/session-admission.mjs:11,30-35` | 将 `engineering` 加入“强制要求 `workspaceId`（绑定本地工作目录）并应用本地权限 policy”的分支 | 保证公开 HTTP API 不能绕过 `workspaceId` 直接传任意 `cwd` 在本机执行工程脚本（安全红线） |
| `src/runtime-placement.mjs:13-15` | 不改代码，仅补测试确认 `engineering` 不被允许放到远端企业 Host 执行 | 工程会话必须 `execution_location: "desktop"` |
| `src/product-runtime-extension.mjs` 机制（可选辅助） | 若希望少改 `overlay.mjs`/`session-composer.mjs`，可在工程版本地 Runtime Host 启动环境变量设 `MOVO_RUNTIME_EXTENSION_MODULE=file:///.../src/engineering/runtime-extension.mjs`，在 `install(ctx)` 中挂载部分工具 | 但 `overlay` 的 preset 声明与 `session-policy-helper` 白名单仍建议显式改文件，更直观且不受环境变量漏配影响。两者选一套主路径（本方案以显式 preset 声明为主，`MOVO_RUNTIME_EXTENSION_MODULE` 留给后期自定义扩展钩子） |

#### 第 2 层：MOVO Python 服务端 `chat-api`（`services/chat-api/app/`）

| 文件路径 | 改动内容 |
|---|---|
| `app/dsh_runtime/desktop_binding.py:75-76` | 白名单集合由 `{"code", "askai-desktop-native"}` 扩展为 `{"code", "askai-desktop-native", "engineering"}` |
| `app/dsh_runtime/contracts/kernel.py:75-83` | preset_id 字段校验集合同步加 `"engineering"` |
| `app/dsh_runtime/bindings/repository.py:64-67` | 绑定记录允许的 preset_id 集合同步加 `"engineering"` |
| `app/dsh_runtime/desktop_rotation.py:25` | 凭证轮换校验集合同步加 `"engineering"` |
| `app/api/endpoints/dsh_chat.py:77-101` | `_require_desktop_preset_capability` 对 `"engineering"` 复用与 `"code"` 一致的本地执行能力校验（或新增独立 `engineering` 能力位，默认跟随已登录且有桌面使用权限的账号；推荐复用 code 权限门槛 + 模型 ACL，无需新建复杂 RBAC 表） |
| `app/api/endpoints/dsh_chat.py:427-476` | `POST /desktop/dsh/runtime-profile`：请求 payload 增加可选字段（如 `preset` 或扩展 `local_workspace` 识别），让 `engineering` 能获取对应 `model_profile`；**模型可见性继续由 `ToolProfileCompiler`/`ModelProfile` 现有的用户与部门模型 ACL 决定**，不要为工程 preset 绕过模型权限 |
| `app/api/endpoints/dsh_chat.py:489-563` | 会话 commit：推荐让 `/desktop/dsh/sessions/commit` 的请求体支持显式 `preset_id`（校验属于白名单 `{"code", "engineering"}` 后使用，缺省仍为 `"code"` 保持向后兼容），而不是再硬编码写一个 `"code"`；`/native-sessions/commit` 保持原样。同时检查 `runtime_placement` / `execution_location` 记录为 `"desktop"`，确保历史回显与取消路由回到正确的本地会话 |

#### 第 3 层：Electron 主进程与 preload（`apps/desktop-electron/src/`）

| 文件路径 | 改动内容 |
|---|---|
| `src/main/engineering/desktop_engineering_runtime.ts`（新建） | 参照 `src/main/dsh/desktop_code_runtime.ts`（尤其第 263、270 行的 `{ presetId: 'engineering', workspaceId }` 请求与返回值断言）实现工程会话创建；复用本地 Runtime Host 的端口与 token 鉴权配置；`desktop_profile_client.ts:21-31` 请求 runtime-profile 时传入工程标识参数 |
| `src/main/engineering/python_runtime_manager.ts`（新建） | 解析打包资源中内置 Python 路径（`process.resourcesPath` 下的 `python-runtime/python.exe`，开发期解析到 `build/python-runtime/python.exe`）；负责启动前自检（文件是否存在、执行 `-I -S -B` 探针）、调用 `runtime-init.ps1` 修复；把 Python 根目录路径通过环境变量 `PYTHON_RUNTIME_DIR` 传给本地 Runtime Host（runtime launcher 启动 env 需带此变量） |
| `src/main/engineering/engineering_script_store.ts`（新建） | 本地脚本库存储根目录：`app.getPath('userData')/engineering/scripts/`。每个脚本一个 `.py` 文件，索引存 `scripts-index.json`（记录 id、名称、软件标签、描述、创建/更新时间、关联源会话 ID）。提供 `list/create/read/update/rename/delete` 接口；文件名做严格净化（只允许安全字符，拒绝 `../` 路径穿越，原子写入临时文件再 rename 防写一半丢数据） |
| `src/main/engineering/diagnostics_service.ts`（新建） | 汇总本机工程软件安装/运行诊断：直接 import 或子进程调用 `engineering-core` 构建出的诊断模块（`diagnostics.ts`），在不打开聊天会话时也能给“本机软件连接总览页”提供 `checks` + `capabilities` 数据 |
| `src/main/ipc/register.ts`（或新建 `src/main/engineering/ipc.ts` 在 `index.ts` 中初始化） | 注册 IPC handler（命名统一前缀 `engineering:*`）：`engineering:get-status`、`engineering:run-runtime-check`、`engineering:repair-runtime`、`engineering:diagnose`、`engineering:list-scripts`、`engineering:create-script`、`engineering:read-script`、`engineering:save-script`、`engineering:rename-script`、`engineering:delete-script`、`engineering:open-local-path`（仅允许打开工作目录内或用户通过对话框明确选中的路径，调用 `shell.openPath` 前做 `path.resolve` 边界校验） |
| `src/preload/index.ts` | 在现有暴露给渲染层的对象上增加 `engineering` 命名空间方法（内部用 `ipcRenderer.invoke('engineering:...', ...)`），并同步在 `apps/user-web/src/platform/types.ts` 声明接口。所有 IPC 入参在主进程侧做字符串/对象结构校验（长度上限、类型白名单），不盲信渲染层传值 |
| `src/main/dsh/runtime_launcher.ts`（或 `electron_runtime_process.ts`） | 启动本地 Runtime Host 子进程时在 `env` 中注入 `PYTHON_RUNTIME_DIR` 和 `ENGINEERING_SKILLS_DIR`（指向打包后的 `resources/engineering-skills`），保证 `engineering-mcp-provider.mjs` 能拿到准确路径 |

#### 第 4 层：前端 `apps/user-web/src/`（与 Win7 网页端共存的隔离纪律）

| 文件路径 | 改动内容 |
|---|---|
| `src/platform/types.ts:48-60,117` | 新增可选能力标识 `engineeringEdition?: boolean`；`preset_id` 联合类型加入 `'engineering'`；`Platform` 接口增加可选 `engineering?: EngineeringPlatformBridge` |
| `src/platform/electron.ts` | 在 `window.__ASKAI_ELECTRON__.engineering` 存在时，把 `engineering` IPC 桥接暴露到 `platform.engineering`；根据编译期常量（如 `import.meta.env.VITE_DESKTOP_EDITION === 'engineering'`）或主进程设置中的 edition 标志置 `capabilities.engineeringEdition = true` |
| `src/platform/web.ts` | 保持所有工程本地能力关闭/返回不支持（Win7 网页用户永远不看到本机工程执行按钮） |
| `src/composables/code/desktopTurnBinding.ts:9`、`src/composables/code/projectHistoryVisibility.ts:37-38` | 把 `engineering` 与 `code` 一样视为需要本地桌面 turn 绑定、且在对应会话列表规则内展示的 preset（确保切换会话后工程历史能正常加载与继续对话） |
| `src/composables/engineering/useEngineeringRuntime.ts`（新建） | 参考 `composables/code/useDshCodeRuntime.ts` 的消息发送/取消/绑定逻辑，调用 `platform` 层工程会话方法发送 `preset_id: 'engineering'` 的本地 turn；复用现有 NDJSON/桌面会话事件流解析逻辑 |
| 桌面导航与页面挂载 | 桌面主导航在 `src/components/desktop/DesktopPrimaryNavigation.vue` 与 `AppDesktopNavigation.vue`。当 `platform.capabilities.engineeringEdition` 为真时：显示“工程连接”“脚本库”两个自定义 section 入口与权限档位选择器，默认隐藏或弱化纯代码向的 Git/分支/PR 入口；点击后切换到对应工程页面组件（用 `defineAsyncComponent(() => import('../components/engineering/...'))` **懒加载**，保证 Win7 网页端不下载、不执行任何工程 UI chunk） |
| `src/utils/brand` 或品牌展示处 | `useProductBrand.ts` 目前取服务端 `getProductCapabilities()` 的品牌名（与 Web 版一致）。工程桌面端需要独立品牌名时，在桌面 edition 为 engineering 的分支里优先返回本地编译期品牌常量（如 `'XX工程智能体'`），不修改服务端返回，避免把网页端品牌也改掉 |

### 5.4 工程执行核心详细设计

#### 5.4.1 模型可见的 MCP 工具设计（控制在 8–10 个粗粒度工具内）

基于 `apps/engineering-core/src/` 对外暴露以下 MCP 工具（前 5 个直接源自已验证的 `agent-tools.ts` / `mcp-server.ts`，其余为本期针对性补充）：

1. `list_engineering_software`（无参）：返回本机受支持软件清单、安装情况、运行进程、当前连接状态、可用 API 目录条目数、MCP 通道配置状态（内部调 `diagnostics` + `capabilities`，一次返回）。模型开场或用户问“能连什么”时调用。
2. `connect_engineering_software`（`server`、`exePath?`、`projectPath?`）：按连接三段式连接目标软件（支持 `bimbase`、`autocad`、`sap2000` 等注册表内软件，以及 PKPM 系 HTTP MCP 通道标识）。幂等，重复连接返回当前状态。
3. `run_engineering_script`（`server?`、`code`、`timeoutMs?`）：
   - 若带 `server` 且该软件为“API 注入型”，先确保连接并注入该软件 API 函数桩后执行；
   - 若不带 `server`（纯 Python/文档计算/文件处理），直接在会话常驻 Worker 里执行（适合生成 Word/Excel/PPT 计算书）；
   - 返回执行成功标志、`print` 捕获文本、执行耗时、是否超时/中断及进程是否已重置。
4. `run_verified_engineering_script`（`server`、`code`、`spec`（含 `acceptance_criteria`）、`timeoutMs?`）：执行脚本并要求末行 `print` 一行 JSON 证据（`evidence`），按 `acceptance_criteria` 自动校验结果是否达标。用于“建模后回读构件数量/配筋/截面验证”这类必须闭环确认的工程动作，减少模型嘴上说改了但软件里没改的情况（移植自现有 `determinism/` 与 `verified-run.ts`）。
5. `search_engineering_functions`（`server`、`action: GetType|GetName|GetDescription|GetClass`、`funcType?`、`funcNames?`）：查询已连接软件的函数签名、描述与分类。
6. `call_engineering_http_mcp`（`server`、`toolName`、`arguments`）：直接调用本机工程软件自带的 HTTP MCP 工具（例如 PKPM 自带的建模/校审 MCP 工具）。与 Python 注入方式互为补充：模型想单步快调时用它，想批量/循环/复杂逻辑时写 Python 在 Worker 里调包装函数。**Python 命名空间里同样注入同名/前缀一致的调用包装函数**，模型不必换思维范式。
7. `evaluate_engineering_evidence`（`server`、`criteria`、`evidence`）：对照验收标准逐条比对实测值并输出未达标项（已在 `agent-tools.ts` 存在）。
8. `list_engineering_scripts` / `read_engineering_script`（可选合并或保留 2 个只读小工具）：让模型能主动读取用户在“脚本库”里沉淀好的常用模板脚本（用户在 UI 里的脚本库和 Agent 可读脚本目录指向同一位置，实现“人沉淀模板 → Agent 复用模板”的飞轮）。

#### 5.4.2 Python Worker 池补强规范（针对桌面单机与稳定性）

在 `python-pool.ts` 现有协议基础上，必须落实以下 8 项工程化补强：

1. **解释器与启动参数**：
   - `python` 路径强制为内置便携 Python 绝对路径（由 `PYTHON_RUNTIME_DIR` 环境变量传入），禁止回退系统 `python3`（找不到内置 Python 时返回明确错误并引导用户点“修复运行时”）。
   - spawn 参数：`['-I', '-B', '-X', 'utf8', '-u', '-c', WORKER_BOOTSTRAP]`。
     - `-I`：隔离模式，忽略用户 `PYTHONPATH` 与外部环境变量干扰，但标准 `Lib/site-packages` 依然会被正常加载（前提是便携运行时的包放在标准 `Lib/site-packages` 下）；
     - `-B`：禁止生成 `__pycache__`（安装目录只读也能跑，且不拖慢启动写盘）；
     - `-X utf8` 与 env `PYTHONIOENCODING: 'utf-8'`、`PYTHONUTF8: '1'`：彻底杜绝中文 Windows 下 GBK 编解码报错与乱码；
     - `-u`：stdout 无缓冲，长计算中的进度 `print` 能及时被读到。
   - spawn 选项：`{ windowsHide: true, cwd: sessionWorkingDirectory, stdio: ['pipe', 'pipe', 'pipe'] }`。stderr 单独收集，调试时落日志文件，超阈值截断，不混进 stdout 协议流。
2. **进程归属与零残留（Job Object + 父 PID 守护双保险）**：
   - 采用**纯 Python ctypes + Node 进程事件的三层组合**（无需编译任何 C++ 原生 Node addon，避免 Electron ABI 重编译痛苦）：
       a) Python bootstrap 启动一个 daemon 守护线程，每 0.5 秒调 `psutil`（不装 psutil 则用 `ctypes` 的 `kernel32.OpenProcess` 查退出码，`GetExitCodeProcess` != `STILL_ACTIVE (259)` 即父已死）检查**父 MCP 进程 PID**（启动参数传入）；一旦父进程消失，立即 `os._exit(0)`（这就是 PKPM `main.py:323-346` 验证过可行的方式，不依赖 stdin EOF，避开 loader lock 问题）。
       b) 在 Node 的 MCP 子进程侧监听 `process.stdin.on('end')` 与 `process.on('exit'/'SIGTERM'/'SIGINT')`，退出前同步遍历所有存活 worker 执行 `child.kill('SIGKILL')`（Windows 上对应 `TerminateProcess`）。
       c) 若需要回收 Python 拉起的孙进程（如 COM 外进程或 `subprocess` 子程序），Python bootstrap 用 `ctypes` 把自己加进 Job 并设 `KILL_ON_JOB_CLOSE`，Job 句柄保存在模块全局变量里：Python 进程一旦退出，句柄关闭，其整个进程树被 Windows 内核自动连坐清理。这样三层保护下来，`python.exe` 残留率可降到 0。
3. **会话串行、会话间并行与池容量**：
   - 同一个会话 key（建议 `engineering:{sessionId}:{server 或 'default'}`）**严格串行排队**：同一时刻只允许一个脚本在该 Worker 的 `namespace` 中执行，防止两个脚本同时改全局变量互相污染。
   - 不同会话 key 可并行执行，全局 Worker 上限默认 **4 个**（工程电脑同时跑多个重型建模脚本会撑爆内存或让 PKPM 卡死，限制并发上限），超出排队等待并返回排队提示。
   - 维护 1 个预热备用 Worker（`prewarm`，可开关）：提前把 `pywin32`/`comtypes` 等常用基础模块 import 好，首个脚本执行延迟可降低 1–2 秒；预热 Worker 只用于无状态新 key 认领（认领后清空临时状态）。
4. **空闲回收与超时中断语义**：
   - 空闲 LRU 回收：Worker 空闲超过 30 分钟（可配）自动优雅退出回收内存；超出最大并发数时优先淘汰最久未使用的空闲 Worker。
   - 超时或用户点击停止：先发送控制消息（现有 `_handle_interrupt` 机制）；若 **5 秒内未响应**，直接 `TerminateProcess` 杀掉该 Worker 进程，并从池中摘除。
   - **中断后必须如实告知模型状态丢失**：因为 `namespace` 常驻在进程内存里，进程强杀后之前定义的变量全部没了。工具返回中必须显式写：`"worker_reset": true, "note": "执行超时/中断，Python 进程已重启，此前定义的变量和临时内存状态已丢失，请重新初始化必要数据后重试。"` 防止模型下一句代码直接引用已不存在的变量名。
5. **输出截断与编码**：
   - 单段 stdout 捕获缓冲上限 **256 KB**，超出截断并在末尾追加 `[输出超过 256 KB 已截断，请分批打印或写入文件后分段读取]`（防止模型写个 `print` 死循环把内存吃光）。
   - 非 `print` 的真实结果通过 `_REAL_STDOUT` 写带哨兵前缀 `\u0001ENG_RESULT\u0001` 的单行 JSON，保持现有 `python-pool.ts` 已验证的隔离设计。

#### 5.4.3 三类软件连接通道与首期范围

根据 PKPM 2.5.10 与本机 `LLMEnv/.mcp_server` 的证据，目标软件分三类通道，工程架构用统一 `BaseLink` 接口适配，但底层实现不同：

| 通道类型 | 适用软件 | 连接/执行机制 | 首期优先级 |
|---|---|---|---|
| **通道 A：本机 HTTP MCP 型** | PKPM 系列自家软件：`PKPMMain`（`pkpmmcp`，启动参数 `-PMCAD`）、STS（`stsmcp`，仅附着已运行模块进程）、JCCAD（`jccadmcp`）、SSG、PKPM-CAE（`cae-mcp`，默认 `http://localhost:18889/mcp`）、PlantS、SAUSG、节能/碳排放/风环境 GBP（`gbpmcp`） | ① 查找/启动目标软件进程（HKCU 卸载项 `UninstallString` 反推安装根目录 → `<root>\Ribbon\PKPMMain.exe` 或 `<root>\PKPM.exe`，校验最低版本）；② **优先用 PID 公式算端口**（`pid<=65535 ? pid : 取十进制前4位`）并探活，失败再用 netstat 监听端口兜底；③ 用 streamable-HTTP MCP 握手 `tools/list`；④ 生成 Python 包装函数 + `BaseModel` 预定义类注入 Worker，附带 `MCP_Connected` 连接简报，同时支持 `call_engineering_http_mcp` 单步直调 | **P0（首发必做核心）** |
| **通道 B：API 目录 + COM/.NET/桥注入型** | AutoCAD/浩辰/中望（pyautocad/COM）、BIMBase、SAP2000、ETABS、MIDAS、Rhino、Tekla、STAAD.Pro、Abaqus、Revit 等 | 复用 `mcp-link/` 的安装发现、PID 端口反查或 COM ProgID 连接、`api.catalog.json` 函数目录、`function_search` 与注入桩；脚本在 Python Worker 中执行 | P1（AutoCAD 排第一梯队，其余按试点需求扩展） |
| **通道 C：纯 Python OOXML / 文件处理型** | Word 计算书/报告、Excel 表格、PPT 汇报、PDF 表单与提取 | 不连外部软件进程，直接用内置 Python 的 `python-docx`、`openpyxl`、`python-pptx`、`lxml`、`latex2mathml`、`pypdf` 在工程工作目录读写文件；产物写完后可用 MOVO 文档预览组件预览，或调 `shell.openPath` 让用户用本机 Office/WPS 打开检查 | **P0（与通道 A 并列，最快出业务价值）** |

通道 A 的关键实现要点（以下参数与机制来自 `PKPMAgent.mcp_link` 运行时 docstring 与解密 `PKPM-Link/SKILL.md` 的**第一手原文核实**，非猜测）：

- **端口发现：PID 推导公式优先，netstat 反查兜底**（修正原方案“只靠 netstat 反查端口”）：
  - `common_tools.pid_to_mcp_port(pid)` 的中文 docstring 原文写明：**“构力系列的软件由 pid 算出本机软件发布 MCP 服务用的端口。PKPM、SAUSG 这类软件的服务端口是从自己的进程号推出来的：进程号超出端口上限 (65535) 时取前四位数字，否则直接拿进程号当端口。”** 即：
    - 候选端口计算函数：`port = pid <= 65535 ? pid : parseInt(String(pid).slice(0, 4), 10)`；
    - 就绪探测：参考原厂 `is_local_port_opened(port)` 与 `wait_local_mcp_ready(port, timeout=100.0)`（每 0.5 秒探一次 TCP 端口，超时上限默认 100s），连通后再做 HTTP MCP `initialize` 握手确认；
    - 若公式端口不可达，再回退到 `port-lookup.ts` 的 TCP 监听端口列表逐个 `initialize` 握手；同时允许用户在配置里显式填写固定 URL（适配 `cae-mcp` 固定 18889 端口或特殊部署）。这样查找速度从“遍历几十次 HTTP 握手”降到“直接探测 1 个候选端口”。
- **安装路径与注册表探测的特殊性**（`find_pkpm_installs` / `check_running_version` docstring 原文规则）：
  - PKPM 注册表**只写 `HKCU` 不写 `HKLM`**，卸载项**不写 `InstallLocation`**（安装目录必须从 `UninstallString` 反推），且 **`DisplayVersion` 字段里写的不是软件版本号**——不能拿卸载表 `DisplayVersion` 判断软件版本！
  - 文件布局：安装根目录下有启动器 `PKPM.exe`，其 **`Ribbon` 子目录下有 `PKPMMain.exe`** 和 PKPM 自带的 Python。因此从运行中进程的 exe 路径反查安装根目录时要**向上退两级**（`<root>\Ribbon\PKPMMain.exe` → `<root>`）。
  - 版本检查：从 exe 文件版本或注册表其他版本键解析（不能用 `DisplayVersion`），`PKPMMCP` 主连接 `MIN_SUPPORTED_VERSION = '2027'`（不同模块发布 MCP 的最低版本不同，`PKPMModuleMCP` 各子类有自己的版本门槛），版本不够时返回“已安装但版本太低，当前接口需要 ≥ xxxx 版本”的中文可读说明；若 exe 路径读不到（权限不够）或查不到对应安装（非标准自编译），按原厂做法“不拦着”，继续尝试连接。
- **区分“自动拉起型”与“仅附着型”连接类**（根据 `pkpm.py` 与 `pkpm_module.py` / `pkpm_sts.py` 类型桩）：
  - `PKPMMCP`（`pkpmmcp` 主模型）：支持 `connect_to_server('pkpmmcp', work_dir=..., cmd_args=...)`，自动启动命令默认追加 **`'-PMCAD'`**（进入建模模块，`_DEFAULT_CMD_ARGS` 常量），若指定 `work_dir` 工程目录则创建/定位该工程文件（原厂有 `_create_jws_file(ribbon_dir)` 辅助创建空白工程文件）。
  - `PKPMModuleMCP`（`stsmcp`、`pkpm_module` 等子模块）：**只挂已经在运行的该模块进程**，挂不上直接返回 `_manual_start_hint`（提示用户在软件界面里打开哪个模块）。我方软件配置 JSON 中每个 `server` 显式声明 `connectMode: 'autoStart' | 'attachOnly'` 与 `defaultCmdArgs`，避免模型帮用户乱开软件窗口。
- **注入脚本环境的辅助函数与连接简报对齐**（来自解密 `PKPM-Link/SKILL.md`）：
  - 在原厂范式里，模型在 Python 中直接调用 `connect_to_server("pkpmmcp", work_dir=...)` 返回 `True` 或错误字符串；连接成功后**自动注入全部工具函数 + pydantic `BaseModel` 类，并在本次脚本返回结果里附带 `MCP_Connected` 简报**（列出可用函数类别与预定义数据结构说明，简报即使未 `print` 也附带）。我们的 `run_engineering_script` 完全复刻这一体验：首次连接成功的那次执行结果自动追加简报（**避免简报随工具结果裁剪器被剪掉而反复查询**），并支持 Python 内直接调 `connect_to_server`。
  - `function_search` 的参数约定兼容两套：工具入参沿用 `server/funcType/funcNames`，Python 内函数签名兼容 `func_type` / `func_names`（PKPM 技能文档里写的是 `function_search(action="GetName", func_type="pkpmmcp建模", func_names=["CreateBeam"])`），注入桩统一映射。
- **工程技能领域规则补充（直接并入 §5.4.5 首批技能）**：`PKPM-Link/SKILL.md` 补充了大量比 `CONTRACT.md` 更细的专业硬规则，应写入我们的 `pkpm-parametric-modeling` 技能：
  - 新建接口接受 `Point2D`/`Line2D`/`Line3D`（梁墙网格另支持 `Arc2D`/`Arc3D`）并**自动补齐节点与网格**；交叉打断发生在**网格、梁、墙**三类且**删除构件也会触发整理**；返回的 `MemberInfo` 是打断前捕获的，后续修改必须用 `GetOneStdFlrMember` / `FindBarByLine2DOrArc2D` 重新检索，不复用创建返回值。
  - **梁“段/跨”之分**：打断产生的是梁段，两端约束按“跨”设置（`ModifyBeamsSpanConstraint`），先用 `GetBeamSpansByBeams` / `GetOneStdFlrBeamSpans` 找回完整跨（已去重）。
  - **楼板生成时机**：楼板依赖梁墙形成的封闭区域，必须在梁、墙、网格布齐后再调用 `GenerateOneStdFlrSlabs`。
  - **两套入口与几何返回**：`_ToSpecifiedStdFlr`（显式 `StdFlrNo`，端高差取默认值，`RealFlr` 恒为 0 故只返回平面 `Line2D`）vs `_WithAutoStdFlrDetection`（取两端 z 较大值所在自然层识层，1mm 容差，返回三维 `Line3D`）。
  - **端点 z 坐标语义**：梁、墙是**顶面标高**（非形心；墙仅新建时高差固定为 0），柱 `P0.z`/`P1.z` 对应柱底/柱顶高差，斜杆是端点自身标高——不写进提示词模型极易把梁建歪或标高错位。
  - **缺函数不空转**：检索相关类别 1–3 次确认 `GetName` 清单后仍无对应函数（或报 `NameError`），立即如实告知“当前 MCP 接口暂缺该函数”并给出替代建议，**严禁反复换拼写盲猜函数名**。
- **连接不可变量**（沿用 Reactor `CONTRACT.md` 中已验证的契约）：
  - 顺序固定为“启动/确认服务 → 等端口 → 握手”，任一步失败返回**中文可读错误字符串**，不抛栈给模型、不自动无限重试；
  - “找到运行实例但端口尚未监听”时**只轮询等待**，**绝不重复启动第二个软件实例**；
  - 同一 `server` 同时只允许一个活动连接实例，重复 `connect` 幂等返回成功；
  - 工具函数与 `BaseModel` 类快照在连接激活时注入并随简报锁定，会话中途变化不影响已注入环境；
  - 目标软件中途关闭后，注入函数调用返回明确的“软件已断开，请重新连接”错误，不静默失败。
- **`session.ts` 适配 `@modelcontextprotocol/sdk@1.31.0`**：
  - 把 Reactor 中 `await import("@modelcontextprotocol/client")` 改为使用已装的 `Client`（`@modelcontextprotocol/sdk/client/index.js`）与 `StreamableHTTPClientTransport`（`@modelcontextprotocol/sdk/client/streamableHttp.js`）。封装一个最小内部类提供 `connect(url)` / `listTools()` / `callTool(name, args)` / `close()` 接口，供 `inject-stubs.ts` 和 `call_engineering_http_mcp` 复用。
  - streamable-HTTP 请求设置合理超时（普通查询 60s，建模/计算类工具默认 300s），不支持 MCP elicitation 的第三方服务端直接降级文本提示，不依赖服务端反向询问。

#### 5.4.4 API 目录（`api.catalog.json`）与数据库转换

1. **直接复用已有 8 个目录**：从 Reactor `packages/services/src/engineering/skills/<Name>/references/api.catalog.json` 复制进本项目的 `apps/desktop-electron/build/engineering-skills/<Name>/references/api.catalog.json`（对应目录名与 `registry.ts` 的 `catalogId` 保持大小写一致的匹配规则，见 `resolveApiCatalogPath` 契约）。
2. **关于 API `.db` 库的真实覆盖范围（实测修正）**：本机 `开源项目/pkpm-agent-reverse-engineering-main/decrypted-skills/` 下实测的 15 个 `.db` 归属于：**3D3S（1 个）、Abaqus（2024/2025/2026 共 3 个版本库）、ETABS、MIDAS、Revit、Rhino（4 个分库：rhino_common/rhino_examples/rhino_iron/tool_details）、SAP2000、SketchUp、STAAD.Pro（OpenStaad）、Tekla**；**PKPM 本体与 AutoCAD 不走 `.db` 目录**——PKPM 本体的工具清单由它自身的 HTTP MCP 服务 `tools/list` 实时提供（连接简报列出 `pkpmmcp建模` 等分类与 pydantic 数据结构），AutoCAD 走 `pyautocad`/COM 脚本模式（AutoCAD 的 `references` 目录在包内本身不含 `.db`）。因此我们**不写死把 15 个 `.db` 转成 PKPM 目录**，只按需转换有价值的目录（例如 3D3S），PKPM 函数文档直接复用 MCP `tools/list` 返回的 `inputSchema` 与描述生成，零离线维护成本。

   若需转换上述 `.db` 中的部分库：
   - 编写一次性脚本 `apps/engineering-core/scripts/convert-api-db-to-catalog.py`（用 Python 标准库 `sqlite3`，不依赖第三方包）：
     - 只读方式打开每个 `.db`（`sqlite3.connect(f'file:{path}?mode=ro', uri=True)`），探查表名和列名；
     - 将函数名、所属类别、中文/英文描述、参数签名/Schema 字段映射为与现有 8 个 `api.catalog.json` **完全相同的 JSON 结构**（先读一个现有 `api.catalog.json` 的前 50 行确认字段名再写转换器，保证 `api-catalog.ts` 的解析器零改动）；
     - 输出到对应 `<Skill>-Link/references/api.catalog.json`。
   - 转换后的目录随安装包 `extraResources` 内置分发（工程师电脑离线也能 `function_search` 查函数，不依赖云端接口）。
3. **目录缺失只降级、不失败**：遵循 `CONTRACT.md` 原则——某软件找不到 `api.catalog.json` 时连接依然成功，`briefing` 明确提示“API 目录缺失，`function_search` 无法查到函数列表”，模型仍可写 COM/HTTP 调用代码，并在诊断卡片上显示黄色“API 目录缺失”提示，提醒管理员补目录。

#### 5.4.5 工程技能包（Skill）体系接入

MOVO 本地 DSH 已内置 `@deepseek-ai/dsh-skill-filesystem` 与 `@deepseek-ai/dsh-tool-skill`（模型通过内置的 Skill 工具读取 `SKILL.md`），所以**不需要重写技能加载器**，只需把技能目录喂给它并保证文档与我们的工具/API 对齐：

1. **技能目录位置与发现**：
   - 构建时把精选后的技能包放在 `apps/desktop-electron/build/engineering-skills/<skill-name>/SKILL.md`（连同 `references/`、`scripts/`、`assets/`）。
   - `electron-builder.yml` 的 `extraResources` 把该目录复制到安装包 `resources/engineering-skills`。
   - 桌面启动本地 Runtime Host 时注入环境变量 `ENGINEERING_SKILLS_DIR=<resources>/engineering-skills`。在 `engineering-preset.mjs` 的 `skill-filesystem` 插件配置中指定额外扫描目录（需按 DSH `skill-filesystem` 的配置 schema 配 `roots`/`paths`——若其固定只扫描工作区 `.dsh/skills` 或用户目录，则在创建工程工作区绑定或首次启动时，把技能包**同步到该工程目录的 `.dsh/skills/`（或 userData 下 DSH 用户技能根目录）**，二选一以实测 DSH 扫描行为为准，优先同步到 userData 级目录避免污染工程师的工程文件夹）。
2. **首批技能收敛精编（不要一次性把 278 篇全倒进去）**：
   - 素材优先级：① Reactor 已有的 22 个明文 `SKILL.md` 及脚本；② 私有参考仓 `decrypted-skills/` 里 278 篇解密参考文档中对应章节；③ 私有参考仓 `backend/PKPMAgent/skills/` 下 **112 个明文 `.py` 脚本**（这部分是真正的 Python 源码，含 PDF 结构/表单提取、Word 处理、`PKPM-Checker` 校审脚本等，参考价值极高）。
   - 适配规则（每个技能都要过一遍）：
     - 去掉对原厂 `skill_kit`、加密 `vault`、厂商专属目录变量和 `software_link_kit` 内部 import 的依赖；
     - 技能正文中涉及工具调用的地方，统一改写成调用我们的 `run_engineering_script`（Python 代码内用注入函数）或 `call_engineering_http_mcp`；
     - 去掉原厂品牌标识文案（换成我方工程助手视角），保留专业技术规则与代码模板。
   - **建议首批精编 8 个高频技能**（覆盖 P0 闭环）：
     1. `pkpm-model-query`（连接 PKPM、读取当前工程模型信息/标准层/构件统计与定位；包含 `CONTRACT.md` 提到的构件打断重检索、平面网格定位骨架等关键防错规则）；
     2. `pkpm-load-analysis-extract`（提取内力/位移/配筋/周期振型等计算结果并汇总，含三维空间结构使用带 `_WithAutoStdFlrDetection` 入口的规范提醒——具体入口以目标 PKPM 版本 API 实测为准）；
     3. `pkpm-parametric-modeling`（新建节点/网格/梁/柱/墙建模与回读验证，强制使用 `run_verified_engineering_script` 校验）；
     4. `drawing-check-report`（参考 `PKPM-Checker` 技能与脚本：图纸/模型问题检查、按模板生成 `.docx` 校审清单报告，其报告设计器用到的 docxtemplater 等前端库资产可借鉴交互思路）；
     5. `word-calc-book`（生成正式计算书 `.docx`：封面、目录域、标题层级、三线表、题注、**LaTeX → MathML → Word 原生 OMML 公式**——参照 PKPM `pyproject.toml` 的 `latex2mathml` + `lxml` XSD 校验路线，让公式在 Word/WPS 里可编辑而不是截图）；
     6. `excel-calc-sheet`（用 `openpyxl`/`XlsxWriter` 生成含公式的工程量表/荷载组合表，公式计算缓存与图表数据绑定注意事项）；
     7. `ppt-report-builder`（基于模板生成工程汇报 PPTX：占位符、原生图表与表格替换；也可复用 MOVO 服务端已有的文档交付能力生成云端 PPT，二选一）；
     8. `pdf-spec-reader`（PDF 规范/图集条文提取、表格识别、关键页码定位，配合 MOVO 服务端知识库与本地引用溯源）。

#### 5.4.6 权限模型与审批闭环（安全第一）

权限采用前端三档：`ask`（请求批准）/ `auto`（替我审批，**默认值**）/ `full`（完全访问）。用户选择持久化在本地设置中，随会话上下文或工具策略传给本地 Runtime。

三层防护同时生效，**不能只做前端提示**：

1. **静态危险命令拦截层（`permission.ts` / `pwsh` 策略）**：
   - 参考 PKPM 已有的命令拦截文案与规则（如特殊字符 `^`、高危关键字、格式化磁盘/删除系统目录命令）以及 MOVO 现有 `src/code-permission-policy.mjs`：
   - 对 `pwsh` 工具及 Python 脚本中明显的 `subprocess` 调用高危系统命令做规则拦截或强制提升风险等级；
   - 把文件写入默认限制在工作区目录内（MOVO `tool-fs` 在 workspace 沙箱规则内运行，Windows 下已有 ACL 机制可参考复用）。
2. **Agent 工具审批层（MOVO 原生机制）**：
   - 通过 `session-policy-helper.mjs` 让 `engineering` 进入桌面权限策略体系；
   - `engineering-mcp-provider.mjs` 在把工程工具注册给模型时，对非只读工具（连接建模软件写操作、运行 Python 脚本、写文件等）调用本地审批 broker（参考 `services/chat-api/dsh/runtime-host/src/desktop-approval-broker.mjs`），把审批请求推给渲染层弹窗（显示软件名、操作摘要、代码预览、按钮：`允许一次` / `本次会话总是允许同类` / `拒绝`）。
   - **为什么不单靠 MCP `elicitation`**：移植的 `mcp-server.ts` 虽然定义了 `elicitation/create`，但 DSH 的 `@deepseek-ai/dsh-mcp-client` 是否把 elicitation 转发到 MOVO 前端弹窗存在不确定性；在 provider 的 `ctx.tools.register` 包装层做审批是 100% 可控、可见代码级保障的。**若采用纯 `McpClient` 自动注册工具的方式，则用 provider 中 `ctx.on('tools/execute', ...)` 拦截本 MCP 工具前缀（参考 `embedded-browser-provider.mjs:85-93` 的事件拦截写法），在放行前 `await` 审批结果——这在架构上最干净，无论工具来自 MCP 还是本地都走同一道闸。**
3. **超时与审批防挂死**：审批等待设上限（例如 240 秒，参考 `askai-tool-bridge-plugin.mjs` 的 `APPROVAL_WAIT_SECONDS = 240`），超时未点按“拒绝”处理；用户取消当前 turn 时，未完成的审批 Promise 必须立即 reject 释放。

#### 5.4.7 便携 Python 运行时的构建、打包与自检

**目标**：工程师拿到一个 Windows 安装包，双击安装完就能跑 Python 与工程连接，**不要求用户电脑预装 Python，不要求联网 pip install**。

1. **构建期准备（在有网的构建机上执行一次）**：`apps/desktop-electron/scripts/prepare-python-runtime.mjs`
   - **Python 发行版选型**：下载官方 **CPython 3.12.8 Windows x64**（与 PKPM 相同的小版本便于对照脚本兼容性）。
     - 推荐方式 A：下载 python.org 的 Windows installer（或完整 zip 发行版/python-build-standalone 的 `cpython-3.12.8+...-x86_64-pc-windows-msvc-install_only` 完整目录版）得到标准目录结构（自带 `python.exe`、`python312.dll`、`python312.zip`/`Lib/`、`DLLs/`、`include/`、`libs/`）。
     - **避免 embeddable 包的经典坑**：python.org 的 `python-3.12.8-embed-amd64.zip` 里有一个 `python312._pth` 文件，存在时会**关闭标准 site 机制并忽略 `Lib/site-packages`**！如果用 embeddable 包，必须删除或编辑该 `._pth` 文件（写入 `python312.zip`、`Lib/site-packages`、`.` 并启用 `import site`）。方案首选**完整 `install_only` 目录版**（无 `._pth` 坑，开箱即用标准 `Lib/site-packages`）。
   - 用该 Python 执行离线/锁定依赖安装：
     - 依赖清单 `apps/engineering-core/requirements-runtime.lock.txt`（用 `pip-compile` 或显式钉死版本并附 `--require-hashes` 生成），核心包：
       - 工程连接：`pywin32`（锁定稳定版，如 312/308 系）、`comtypes>=1.4`、`pythonnet>=3.1`（供 .NET Open API / Tekla 等调用）、`psutil`（进程与 PID 检查）；
       - 科学计算：`numpy==2.3.5`（**锁死不要升级到 2.4+**，PKPM 的 `pyproject.toml` 特别注明 NumPy 2.4 起默认要求 X86_V2 指令集，老设计院电脑 CPU 会直接 Illegal Instruction 崩溃！这一点直接借鉴原厂踩坑经验）、`matplotlib`（无界面后端 Agg）、`Pillow`；
       - 文档处理：`python-docx`、`lxml`、`latex2mathml`、`python-pptx`、`openpyxl`、`XlsxWriter`、`pypdf`；
       - 参数与数据结构模型：`pydantic>=2.13`（含 `pydantic-core`，用于承载 PKPM 系 MCP 的 `Point2D`/`Line2D` 等 `BaseModel` 预定义数据结构，见 §3.3 选型 4）；
       - 运行时基础：`typing_extensions` 等必要传递依赖（不装 `langgraph`/`langchain`/`fastapi`/`uvicorn`——我们不用它们的 Agent 框架和 Web 服务，这是与 PKPM 后端最大的精简！省下几百 MB 与大量启动时间）。
     - 用国内镜像（`https://mirrors.aliyun.com/pypi/simple/`）加速下载 wheel，并保留 `pip` 仅在构建机使用；装进发行目录的 `Lib/site-packages` 后，**从产物目录剔除 `pip/`、`setuptools/`、`pkg_resources/`、`*.dist-info/INSTALLER`、所有 `__pycache__` 与 `*.pyc`**（保留 `LICENSE`/`COPYING` 文本以满足开源许可证），将目录体积压到约 **150–250 MB**。
   - 在构建机最后跑一次冒烟测试（`python.exe -I -B -X utf8 -c "import win32com.client, comtypes, pythonnet, docx, pptx, lxml, latex2mathml, openpyxl, pypdf, numpy, PIL; print('RUNTIME_OK')"`），不通过不进入打包。
2. **打包进安装包**：`electron-builder.yml` 的 `extraResources` 增加：
   - `build/python-runtime` → 目标 `python-runtime`（`filter` 排除 `*.dist-info` 中非必要文档与 `__pycache__`；`extraResources` 默认不进 asar，保证 `python.exe` 在真实文件系统可直接 spawn）；
   - `build/engineering-skills` → 目标 `engineering-skills`。
   - 最终安装包整体大小预估：**350–550 MB**（对比 PKPM Agent 安装包 276 MB 但装完约 900 MB，量级相当，属于正常桌面工程软件体积）。
3. **安装期/首次启动自检**：`apps/desktop-electron/build/runtime-init.ps1`
   - 借鉴 PKPM `runtime-init.ps1`（4.1 KB 明文）的成熟做法：
     - 验证关键文件存在：`python.exe`、`python312.dll`、`Lib/os.py`、`Lib/site-packages/win32/win32api.pyd`（或对应 pyd）、`Lib/site-packages/docx/__init__.py`；
     - 原子写入（若运行时需要配置文件）：用同目录 `.tmp` 文件写入后 `Move`/`Replace`，编码统一用 **`[Text.UTF8Encoding]::new($false)`（UTF-8 无 BOM）**——避免 Windows PowerShell 5.1 默认写出 BOM 导致配置文件解析异常（本项目以前在这上面踩过坑）；
     - 用 `ProcessStartInfo`（`UseShellExecute=$false`, `CreateNoWindow=$true`）运行 `python.exe -I -S -B -X utf8 -c "<探针代码>"` 并**设置 15 秒超时**（超时 Kill），要求退出码 0 且 stdout 精确匹配 `RUNTIME_OK`；
     - 生成/写入运行目录 `pip.ini` 时默认指向内网或阿里云镜像（仅当用户日后手动开启“允许额外安装 Python 包”时使用）。
   - 调用时机：① NSIS `build/installer.nsh` 的 `customInstall` 宏里以 `nsExec::ExecToLog` 静默执行一次自检；② 桌面“设置 → 工程运行时”页面提供“检查运行时”与“一键修复”按钮（修复 = 从安装包原始资源重新同步损坏文件或重新校验，不删用户脚本）。
   - **运行时工作目录与临时文件**：Python 执行时 `cwd` 设为当前工程目录（`workspace.path`），临时注入桩文件/中间产物写到 `userData/engineering/tmp/<sessionId>/`（定期清理，不往用户工程目录乱扔 `.py` 临时文件，避免误污染 git/svn 工程）。

### 5.5 前端工程工作台 UI/UX 设计细节

设计原则：**在 MOVO 现有桌面骨架上做“工程化换装与聚焦”，不重写聊天与流式渲染，不破坏 `user-web` 对 Win7 网页端的支持。**

1. **桌面首页 / 新建工程任务引导（`EngineeringProjectPicker.vue`）**
   - 替代传统“先想 Git 仓库”的引导，提供：
     - 选择已有工程文件夹（走现有 `dialog` 选目录 IPC，返回 `workspace.path`；非 Git 目录也完全支持）；
     - 常用工程目录快捷列表（最近打开的文件夹）；
     - 卡片展示当前默认连接目标（如“连接已打开的 PKPM 工程 / 新建空白 Python 任务”），并显示当前内置 Python 运行时状态（正常绿色 / 异常可修复）；
     - 底部显示当前权限档位 `auto`（可切换）。
2. **本机软件连接总览页（`EngineeringConnectionsPage.vue`）**
   - 卡片网格展示支持的软件/通道，每张卡包含：
     - 软件图标（自绘简洁 SVG 或使用通用工程图标，不使用第三方未授权商标素材做过度联想；如用软件自身图标仅作本机识别用途并标注“已安装”检测来源）；
     - 状态徽章四态：**运行中已连接**（绿）/ **已安装未运行**（蓝灰，提供“启动并连接”按钮）/ **未安装**（灰，`level: 'missing'`，**不显示成红色错误**）/ **检测异常**（红，`level: 'error'`，显示诊断详情）；
     - 连接信息行：进程 PID、MCP 端口（如已发现）、API 目录函数数量（有目录才显示数字，没有就显示“HTTP MCP / 脚本模式”）；
     - 操作按钮：`连接` / `断开` / `详细诊断`（抽屉展示 `checks` 逐项检查明细，含安装路径来源、ProgID 或环境变量检测路径）。
3. **脚本库页（`EngineeringScriptsPage.vue`）**
   - 左栏：脚本列表（搜索框按名称/标签过滤、新建按钮、右键/更多菜单：重命名、复制副本、删除）。
   - 右栏编辑器区：
     - 顶部工具栏：脚本名称输入框、`目标软件` 下拉（选 `default` 或某个已支持软件，决定运行前注入哪套 API 函数）、权限档位提示、主按钮 **`运行`**（运行中转圈并变为 **`停止`**，调中断接口）；
     - 编辑器主体：**直接复用现有的 `src/components/PythonCodeEditor.vue`**（它已基于 CodeMirror 6 `@codemirror/lang-python` 实现，支持 Python 语法高亮与基础编辑；不要再引入 Monaco，避免增加 10+ MB 打包体积与兼容维护成本）；
     - 底部输出面板：显示运行状态（成功/失败/超时/已中断）、退出码或耗时、实时/最终 `stdout`（等宽字体、支持一键清空/复制输出，中文正常显示）。
   - **“从对话存为脚本”**：在聊天页工具调用结果展示处（或消息操作菜单里），当桌面为 engineering edition 且消息含 `run_engineering_script` 工具调用时，显示一个“存为脚本”按钮，弹出命名框并预填目标软件与该次成功代码，保存进脚本库（对应 PKPM 的 `createFromScript` / `createFromThread` 交互）。
4. **聊天页增强（复用 `ChatWindow.vue`）**
   - 顶部常驻 `PermissionModeSelect.vue`（`ask`/`auto`/`full` 三档下拉，带简洁说明文字）。
   - 审批弹窗：沿用桌面 Code 会话的审批弹窗样式，针对 `run_engineering_script` 定制正文排版——顶部显示目标软件名与预计风险，中间用只读 Python 代码块展示脚本（支持展开/折叠超过 30 行的长代码），底部显示脚本工作目录路径。
   - 工具结果卡片：默认展示摘要（执行耗时、是否完成验证、关键 `print` 前几行），点击展开看完整代码与全部输出；`run_verified_engineering_script` 返回的 `evidence` JSON 用折叠键值树展示，便于工程师核对“验收标准 vs 实际值”。
   - 右侧工具栏保留 **内嵌浏览器**（查规范）和 **知识库/文件预览**；把 `code` 专属的 Git 提交/分支面板在非 Git 工程目录下自动隐藏（现有 `capabilities` 已支持非 Git 目录，只需隐藏强制提示初始化 Git 的引导横幅）。

### 5.6 品牌替换、安装包构建与自动更新

#### 5.6.1 品牌与产品标识替换清单（已获官方书面授权前提下）

| 位置 | 改动项 | 说明 |
|---|---|---|
| `apps/desktop-electron/package.json` | `"name"`、`"description"`、`"version"` | `name` 改为工程版英文名（如 `huashu-engineering-desktop`），初始 `version: "1.0.0"`（独立版本线，不必跟随官方 `0.3.0`） |
| `apps/desktop-electron/electron-builder.yml` | `appId`（在 yml 顶部/构建参数里确认设置）、`productName`、`directories.output`（输出目录改独立子目录，如 `dist-engineering`，避免和官方包混淆）、Windows `nsis` 与 exe 图标路径 | `appId` 用自有域名反写（如 `com.huashu.engineeringagent`）。独立的 `appId` + 独立 `productName` 使 Electron `userData` 目录与注册表卸载项独立于任何已装的官方 MOVO Desktop，可共存互不影响 |
| `apps/desktop-electron/assets/` 与 `build/` 下图标 | 替换应用图标、托盘/窗口图标、安装器图标（`icon.ico` 多分辨率 16/32/48/256） | 使用自绘/自有品牌图标（可用图像生成工具按品牌设计后转多尺寸 `.ico`） |
| 主窗口标题与 About 文案 | `src/main/window/` 或窗口 `index.html` 标题、`menu`/关于面板 | 去掉 MOVO 字样，展示新品牌与自有版权声明 |
| Agent 自我身份（Persona） | `src/engineering/persona.mjs` 中 `ENGINEERING_PERSONA` | 明确写入“你是由【我方品牌】推出的工程专业智能助手……”，包含工程任务方法论、API 使用纪律、软件调用边界，**不要出现自称 MOVO 或 PKPM 的表述**；`runtime-persona.mjs` 保持原样仅供官方 `askai-enterprise` 使用 |
| 前端品牌名与登录页 | `user-web` 本地品牌覆盖（§5.3 第 4 层）+ `src/product/engineering/index.ts` 的 `loginModal`（可复用现有登录组件外观，仅替换品牌 Logo/文案槽） | 确保网页版登录页品牌不变，只有工程桌面版显示新品牌 |

#### 5.6.2 打包构建链集成（`apps/desktop-electron/scripts/build.mjs` 与 `electron-builder.yml`）

在现有 `build.mjs` 流程中插入两步（必须在 `stage-dsh-runtime.mjs` 之前完成生成，因为后者会拷贝 `runtime-host/src`）：

1. `node scripts/prepare-engineering-assets.mjs`：
   - 在 `apps/engineering-core` 执行 `esbuild` 打包（若 `apps/engineering-core/node_modules` 未装则先在仓库对应目录安装），产出 `runtime-host/src/engineering/generated/engineering-mcp-server.mjs` 与诊断辅助入口；
   - 同步/整理工程技能包（转换 `SKILL.md` 文案中的工具名映射、复制 `references`/`scripts` 和 `api.catalog.json`）到 `apps/desktop-electron/build/engineering-skills/`。
2. `node scripts/prepare-python-runtime.mjs`（若 `build/python-runtime` 已存在且 hash 匹配 lock 文件则跳过重下，实现本地构建缓存加速）：
   - 组装并瘦身 `apps/desktop-electron/build/python-runtime/`，执行 `RUNTIME_OK` 探针。
3. 后续沿用原有 `build:ui`（注意此处注入 `VITE_DESKTOP_EDITION=engineering` 与 `MOVO_PRODUCT_UI_EXTENSION=<绝对路径>/src/product/engineering/index.ts`）→ `compile` → `stage-dsh-runtime.mjs` → Windows 冒烟 → `electron-builder`。
   - **构建环境注意**：`VITE_DESKTOP_EDITION` 同时必须被 `tsconfig.json` 类型声明（在 `src/vite-env.d.ts` 或新建 `src/env.d.ts` 的 `ImportMetaEnv` 里加字段）覆盖，否则 `vue-tsc` 或 TS 检查会报属性不存在。
   - `build-community-ui.mjs` 是在 `user-web` 目录跑 `npm run build`，继承 `process.env`，因此环境变量能直接生效。
4. `electron-builder.yml` 补充 `extraResources`：
   - `python-runtime` 目录映射（可加 `filter` 排除 `**/*.pyc`、`**/__pycache__/**`）；
   - `engineering-skills` 目录映射；
   - `nsis` 增加 `include: build/installer.nsh`（在 `customInstall` 宏中执行 PowerShell 自检脚本，路径用 `$INSTDIR\resources\...` 拼接并正确转义引号）。

#### 5.6.3 自动更新与版本兼容检查对齐

- **更新源（自托管）**：沿用 `electron-updater` generic provider，通过环境变量 `MOVO_UPDATE_BASE_URL` 在构建时注入内网更新地址（例如 `http://192.168.x.x/engineering-desktop/` 或内网文件服务器目录），按平台/架构分目录存放 `latest.yml`、安装包 `.exe` 与 `desktop-release-<version>.json`（MOVO 桌面端兼容性预检查需要拉取后者，见 `desktop_compatibility_service.ts:68-96`）。**必须与官方 MOVO Desktop 的更新地址完全分开**，否则两台不同客户端会互相拉到对方安装包。
- **版本兼容误判风险与对策（重要）**：
  - 现有 `assessment.ts:20-35` 优先比较 `source_revision`（本地 `resources/desktop-release.json` vs 服务端 `GET /api/desktop/release` 返回的 `MOVO_SOURCE_REVISION`）。
  - 如果工程桌面端 git commit 和服务端自建镜像的 git commit 不同（比如桌面端打了单独 commit、或者服务端跑的还是几周前的构建），两者 `source_revision` 不同，就会落入 `server-older`/`client-older`/`unverified` 分支，可能阻止正常使用或反复提示版本不匹配。
  - **对策（选其一，推荐第 1 种）**：
    1. 服务端与桌面端统一从同一个 git commit 构建：自建服务端镜像时在构建参数中注入 `MOVO_SOURCE_REVISION=<git rev-parse HEAD>`（`docker-compose.build.yml` 或服务端 Dockerfile ARG 传入对应环境变量），桌面 `write-desktop-release.mjs` 同样取该 commit。两边天然 `aligned`。
    2. 若发布节奏需要分离，在 `desktop_release.py` 返回值与 `assessment.ts` 中针对工程 edition 增加“API 契约最低兼容版本”判断（而非严格比 git revision），工程桌面端按自身 API 协议版本与服务器比对。

### 5.7 安全基线与边界（向工程师和管理员如实承诺）

- 所有本机服务（`UiServer`、本地 Runtime Host、CDP WS、任何将来增加的本地 HTTP 口）**只监听 `127.0.0.1`**，禁止绑定 `0.0.0.0`（防止同局域网他人直接往你电脑上提交 Python 执行脚本！）。端口用随机空闲端口，带 token 校验（token 文件权限设仅当前 Windows 用户可读，参考现有 runtime-host 的 0600/token 文件机制在 Windows ACL 上的等效处理）。
- 工程 MCP 用 **stdio** 而非本机 TCP 端口通信，少开一个端口就少一个被外部网页 CSRF/DNS-rebinding 攻击的面。不启用类似 PKPM“快捷输入本地 HTTP 服务”的端口（第一期没有该需求）。
- **不做无法兑现的“绝对沙箱”承诺**：Python 脚本在用户本机 Windows 账户权限下执行，能访问该用户有权限的文件。因此安全模型是：**权限三档审批 + 默认限制工作目录写入 + 命令黑名单拦截 + 前端清晰展示将执行的代码 + 会话操作审计落盘**。在 UI 和员工使用手册中明确告知，不要用“容器级安全沙箱”描述本机 Python Worker。

---

## 6. PKPM Agent 参考资料使用指南与仓库卫生

### 6.1 参考资产统一落盘位置（不入库、不推送）

参考资产在 MOVO 仓库下统一放在已被 gitignore 的 `开源项目/` 目录里：

- 已核实根目录 `.gitignore` 第 362 行包含 `/开源项目/`（与 `开源项目/WeKnora-main` 同规则），因此**不会被 `git status` 追踪，不会被提交到 `origin` 或 `upstream`**（本次仅移除 `/docs/` 的屏蔽，不动 `/开源项目/`）。
- 本机当前已有的三个参考位置（按优先级使用）：
  1. `C:\Work\自建工作\movo\开源项目\pkpm-agent-reverse-engineering-main/`：**本地已就位的逆向重建源码工程**（含 21,624 行格式化 `index.cjs`、`analysis/`、`stubs/`、`decrypted-skills/`、11 篇深度 `docs/`、`frontend/recovered-src/wakaru/` 等）。内置依赖运行时恢复后，其 `build/lab-unpacked/` 即为已构建好的免登录解包样机。
  2. `D:\Program Files\PKPM Agent`：原厂完整安装目录（含官方加密技能原文件、原版 `app.asar`、完整 Python `.venv`），用于对照原版行为与提供 `restore-runtime.mjs` 的运行时来源；不要在此目录里做实验性修改。
  3. `开源项目/pkpm-agent-ref/`（可选补充目录）：用于存放 `README-NOT-FOR-REDISTRIBUTION.txt`（“内部参考，含原厂版权与闭源编译模块，严禁直接打包进我方发布产物、严禁推送至任何公开仓库”）及按需提取的原版安装脚本 `installer-extract/`（**只提取参考文件，不把 `.pyd`、原厂 `.venv.7z` 复制进我方代码或打包目录**）。

参考资产恢复命令见 [附录 B](#附录-b阶段-0-可执行参考环境准备命令)。

### 6.2 分模块参考对照表（去哪里查、参考什么、怎么落地）

| 我们要实现/借鉴的能力 | 去哪个参考文件查（相对 `开源项目/pkpm-agent-reverse-engineering-main/` 或原安装目录） | 具体参考内容 | 我方落地方式与不能照搬的部分 |
|---|---|---|---|
| 子进程守护、父死子亡、优雅退出与强退宽限 | `backend/main.py`（370 行完整明文源码，重点第 258–356 行） | ① 0.5s 轮询父进程 PID（说明为何用 `psutil.pid_exists`/退出码而不是 stdin EOF：Windows 下 `os.read(0)` 阻塞持锁与 `numpy` import 碰 fd 0 触发 loader lock 死锁的注释教训）；② 宽限 10 秒 + `os._exit` 强退；③ Windows Job Object 连坐回收的设计说明 | 用我们自己的 Python bootstrap 守护线程实现 PID 退出检测（`ctypes.OpenProcess`+`GetExitCodeProcess`，不依赖 psutil）与 `os._exit(0)`。不引入它的 uvicorn/LangGraph |
| 运行时安装自检与 `pyvenv.cfg`/`pip.ini` 处理 | 私有仓 `resources/` 或安装包 `resources/electron/assets/` 下的 `runtime-init.ps1`（4.1 KB）与 `install-files.ps1`（28 KB） | 原子写文件防断电 0 字节、无 BOM UTF-8 写入 `pip.ini`（阿里云镜像）、`ProcessStartInfo` 隐藏窗口与超时 15 秒 Kill、`-I -S -B` 探针输出断言 | 直接参照其写法编写我们自己的 `runtime-init.ps1`（适配完整发行版 Python 目录，不依赖 `pyvenv.cfg`） |
| Python Worker 池（预热、LRU、中断、会话句柄复用） | `analysis/runtime-introspection.json` 中 `PKPMAgent.execworker` 与 `PKPMAgent.tools`（`python_executor`）模块的类/方法签名与 docstring；配合 `docs/CORE_TECHNOLOGY.md` 第 2 节 | `WorkerManager`、`prewarm`、`_ensure_spare`、`_try_adopt_spare`、`_evict_for_capacity`、`_handle_interrupt`、`_TaskOutputBuffer.drain_delta` 的接口职责划分 | 内部函数体在 `.pyd` 里（机器码），**用 Reactor `python-pool.ts` 的已验证实现作代码底座**，再按上述接口语义补齐预热与中断 |
| PTC（MCP 工具转可编程 Python 函数） | `analysis/runtime-introspection.json` 的 `PKPMAgent.mcp_ptc` 模块（`schema_to_model`、`SyncPTCTool`、`AsyncPTCTool`、`inject_tools_to_namespace`、`briefing` 相关 docstring） | JSON Schema（含 `$ref`/`anyOf`/`allOf`）转函数参数结构的思路、`briefing` 按类别摘要工具的 token 节省策略 | 用纯 Python 生成包装函数（带参数校验与 docstring），不引 Pydantic；`host-bridge.ts` 已在 Reactor 实现 Python 调 Node MCP 的桥接，直接参考其代码 |
| 领域防幻觉与工程建模纪律 | `analysis/runtime-introspection.json` 中 `PKPMAgent.agent` 的 `SYSTEM_PROMPT` 常量（约 2,212 字符）与 `mcp_link`、`function_search` 相关 docstring；Reactor `CONTRACT.md` 中已摘录的 BIMBase/PKPM 三大几何约束 | 模型必须先查 API 再写脚本、禁止臆造函数名、构件打断重检索、三维入口后缀规则等领域硬规则 | 吸收规则内涵，**用我方品牌与工具名重写进 `ENGINEERING_PERSONA` 和技能文档**，不原封不动粘贴带原厂产品身份的整段提示词 |
| Office / PDF / 报告生成 Python 代码 | **私有仓 `backend/PKPMAgent/skills/`（112 个明文 `.py` 脚本）**、`backend/pyproject.toml`、`decrypted-skills/Word-Link`、`PPT-Link`、`Excel-Link`、`PDF-Link` | `python-docx` 处理域/表格/题注 + `lxml` XSD 校验 + `latex2mathml` 生成 Word 原生 OMML 公式；`python-pptx` 原生图表与形状；`PKPM-Checker` 校审脚本（`pkpm_check_drawing.py`、`pkpm_json_cad.py` 等）；PDF 解析与表单提取脚本 | **这是含金量最高、最可直接迁移的明文代码资产**。逐个审读其中的通用 OOXML/PDF 脚本，整理进我们 Python 技能的 `scripts/` 目录并适配内置 Python 依赖；剔除依赖原厂专有 `.pyd` 的部分（若某脚本 import 了 `PKPMAgent.*` 的 `.pyd` 模块，用标准库/PyPI 等价实现替换） |
| 软件 API 参考目录（全量函数签名） | 私有仓 `decrypted-skills/` 下 **15 个 `.db`** + Reactor 已有 8 个 `references/api.catalog.json` | 各工程软件的函数名、分类、说明、参数定义数据库 | 用只读脚本把 `.db` 转为统一 `api.catalog.json`（§5.4.4），注入我们 Python 池供 `function_search` 查询 |
| 本机 MCP 配置格式与软件对应关系 | 本机 `%LOCALAPPDATA%\PKPM\LLMEnv\.mcp_server` 与 `mcp_link` 模块符号名 | 8 个 MCP 服务命名（`pkpmmcp`/`stsmcp`/`jccadmcp`/`ssgmcp`/`cae-mcp`/`plantsmcp`/`gbpmcp`）与 streamable_http 传输方式 | 据此设计我们的通道 A 配置 schema，但不写死 url（空 url 动态发现） |
| Electron 主进程 IPC 与本地安全小服务 | 私有仓 `analysis/ipc-channels.json`、`analysis/electron-inventory.json`、安装包解出的 `index.cjs` 与 `preload.cjs`（格式化后阅读） | 快捷输入本地 HTTP 服务的安全边界设计（仅绑 127.0.0.1、随机 32 字节 token、Host/Origin 校验、限制 POST 与 64 KB body）；`safeStorage` 加密保存凭据的思路 | ① 凭据保存可借鉴用 Electron `safeStorage` 加密 token 替代明文 JSON（安全增强项）；② 第一期用 IPC + stdio，不开本地快捷 HTTP 端口，后期若做快捷输入再照此安全标准实现 |
| 前端交互与“脚本/对话/插件”关系 | `frontend/recovered-src/wakaru/`（2,066 个可读反编译模块）+ `docs/FRONTEND_MODULE_MAP.md`（定位 `module-850912.js` 主聊天/编辑器模块等）与 `docs/API_REFERENCE.md`（143 个操作表） | “从脚本新建插件 / 从一次对话新建插件”（前端 `plugins.createFromScript` / `createFromThread` 文案所指交互）、权限三档切换位置、模型选择思考等级交互、工作区文件树组织 | 只借鉴交互流程，在 MOVO 的 Vue 3 中用 CodeMirror 和现有组件重写，不移植 React/Turbopack 代码 |

### 6.3 仓库卫生与合规红线（即便有授权也要遵守的工程纪律）

1. **绝不提交原厂二进制闭源模块进我方产品**：`.pyd` 文件不进入 `apps/`、`services/` 的任何源码或打包产物目录。原因不只是版权——`.pyd` 锁定了 `cp312` Python ABI、包含原厂内置路径与机器指令（部分要求特定 CPU），还可能触发杀毒软件报毒。我们用自己的 Python + PyPI 公共库实现等价功能。
2. **第三方运行时与开源包许可证留存**：Python 解释器本身为 PSF License，`pywin32`、`numpy`、`python-docx` 等有各自 MIT/BSD/Apache 许可证。在 `prepare-python-runtime.mjs` 中保留各发行包的 `LICENSE*`/`COPYING*` 文件，并在安装目录生成 `THIRD-PARTY-NOTICES.txt` 汇总。
3. **参考资产绝不进入 git**：每次合并/提交前执行 `git status --short` 确认 `开源项目/` 未出现在暂存区；禁止对 `开源项目/` 内文件使用 `git add -f`。
4. **参考代码移植后的可追溯注释**：从 Reactor 移植的代码在文件头保留来源与许可证说明（Reactor 根 `LICENSE` 为 Apache-2.0，保留 Apache-2.0 头部说明）；从 PKPM 明文脚本借鉴的片段根据授权范围注明内部授权参考来源。

---

## 7. Reactor Work 冻结原则与后期去重收敛计划

### 7.1 本期铁律

- 对 `C:\Work\自建工作\Reactor-Work` 只做**读取和复制**，不修改它的任何 `.ts`/`.tsx`/`.json`/测试文件，也不帮它删除或重构工程模块。
- 移植进 `movo/apps/engineering-core` 的代码此后在 MOVO 仓内独立维护，**两个仓库之间没有运行时或构建期依赖**（MOVO 打包不会去找 Reactor 的目录，Reactor 编译也不依赖 MOVO）。

### 7.2 Reactor 内 `engineering` 的真实耦合面（供后期清理精确参照）

2026-12-26 对 Reactor 实测：

- 模块本体：`packages/services/src/engineering/`（约 8.4 MB，非 skills 的 TS 文件 40 个，外加 `skills/` 下 22 个技能目录、`determinism/`、`context/`、`permission/` 等子目录）。
- 模块外引用（`grep -rn -i "engineering"` 搜索 `packages/services/src`、`packages/shared/src`、`packages/ui/src`、`packages/desktop/src`、`apps/zcode-cli/packages/bootstrap/src` 并排除 `engineering/` 目录自身后）共涉及 **26 个源文件**，分五类：

| 类别 | 已核实的代表文件 |
|---|---|
| 服务与共享包导出/契约 | `packages/services/src/index.ts`、`packages/services/src/node.ts`、`packages/shared/src/index.ts`、`packages/shared/src/platform.ts`、`packages/shared/src/engineering.ts`、`packages/shared/src/channels.ts` |
| 启动与 Agent 内核装配 | `apps/zcode-cli/packages/bootstrap/src/app/create-app.ts`、`.../engineering-runtime.ts`、`.../deskdive-runtime.ts`、`.../dynamic-skill-catalog.ts` |
| 桌面主进程/IPC/预加载/渲染桥 | `packages/desktop/src/main/desktopMainIpcPlatform.ts`、`packages/desktop/src/preload/index.ts`、`packages/desktop/src/renderer/src/desktopPlatform.ts` |
| UI 入口与卡片 | `packages/ui/src/marketplace/MarketPage.tsx`、`ConnectorDetailDialog.tsx`、`MarketCardShell.tsx`、`packages/ui/src/components/EngineeringCapabilityCard.tsx`、`connectorIcons.tsx`、`packages/ui/src/prompt-editor/ChatPromptEditor.tsx`、`ChatPromptActionMenu.tsx`、`packages/ui/src/v4/composer/ConnectorQuickPick.tsx`、`V4ComposerToolbar.tsx`、`packages/ui/src/v4/ConversationComposer.tsx` |
| 文案与服务端策略同步 | `packages/ui/src/i18n/locales/en-US.ts`、`zh-CN.ts`、`packages/services/src/reactor-server/serverV2Client.ts`（以及对应的 `engineeringConnectorSync.ts` 与 `Server-V2` 后台工程连接器下发接口/策略字段） |

- 测试与编译缓存：`packages/services/test/engineering*.test.ts`（已核实 6 个：`engineeringApiCatalog.test.ts`、`engineeringCapabilities.test.ts`、`engineeringCatalogFreshness.test.ts`、`engineeringDesktopServers.test.ts`、`engineeringMcpPermission.test.ts`、`engineeringPortLookup.test.ts`）；另外 `packages/services/dist/*.d.ts`、`packages/shared/dist/*.d.ts` 中已有 `engineering` 编译声明，清理源码后必须**同步清理 `dist` 重新构建**，否则陈旧类型文件还会引用已删模块。

### 7.3 启动 Reactor 去重前必须满足的“工程桌面端成熟度门槛”

全部满足后才启动清理（防止把还没长好的新腿依赖、先把旧腿砍了）：

1. **试运行规模与时长**：工程桌面端在不少于 **3–5 名真实工程师**电脑上连续试运行 **≥ 4 周**，覆盖真实工程项目；P0（数据损坏、进程残留失控、频繁崩溃、完全无法连接主力软件）缺陷清零。
2. **核心任务成功率达标**：在标准评测任务集（≥ 20 个典型建模/查算/校审/计算书任务，见 §8 阶段 3）上的端到端成功率 **≥ 90%**（连续两轮评测）。
3. **进程卫生达标**：连续执行 50 次工程脚本（含 10 次超时强杀、5 次任务中途强关主窗口），任务管理器中残留的 `python.exe`（本软件运行时路径下）和工程 MCP `node.exe` 进程数为 **0**。
4. **Reactor 侧无在用依赖**：确认团队/试点人员已不在 Reactor 中使用工程连接器完成任务（核查使用配置/导出统计或由负责人书面确认）。

### 7.4 后期剔除五步法（届时在 Reactor 仓单独立项执行）

> 前提：届时先检查 Reactor 主分支是否有新变动，以下文件清单按 2026-12-26 盘点为基线，执行前重新 grep 一遍确认。

1. **第 1 步：服务端下发开关关闭与观察（先切流）**
   - 检查并关闭 `Server-V2` 中工程连接器策略/配置下发（对应 `serverV2Client.ts` 与 `engineeringConnectorSync.ts` 的服务端来源），确认桌面端重启后不再自动注入工程 MCP 配置。
   - 在 Reactor 建专用清理分支，跑一遍基线 `pnpm run typecheck` 确认清理前是绿的。
2. **第 2 步：剥离 UI 入口（先让用户看不见）**
   - 修改 `MarketPage.tsx`、`ConnectorDetailDialog.tsx`、`MarketCardShell.tsx` 移除工程连接器 Tab/分类与卡片；
   - 修改 `ChatPromptEditor.tsx`、`ChatPromptActionMenu.tsx`、`ConnectorQuickPick.tsx`、`V4ComposerToolbar.tsx`、`ConversationComposer.tsx` 移除工程软件快捷选择入口；
   - 移除或不再挂载 `EngineeringCapabilityCard.tsx` 与 `connectorIcons.tsx` 中的工程图标映射；清理 `en-US.ts` / `zh-CN.ts` 中已无引用的工程文案。
3. **第 3 步：剥离启动装配、IPC 与共享契约（再断链路）**
   - 修改 `packages/services/src/index.ts`、`node.ts` 与 `packages/shared/src/index.ts` 的 re-export；
   - 修改 `platform.ts`、`engineering.ts`、`channels.ts` 移除工程平台方法与 IPC 通道声明；
   - 修改 `desktopMainIpcPlatform.ts`、`preload/index.ts`、`desktopPlatform.ts` 删除对应 IPC 注册与桥接；
   - 修改 `apps/zcode-cli/packages/bootstrap/src/app/create-app.ts` 去掉 `engineering-runtime.ts` 初始化；`deskdive-runtime.ts`、`dynamic-skill-catalog.ts` 去掉工程技能目录注入；删除 `engineering-runtime.ts`。
4. **第 4 步：删除模块本体、测试与技能资产（后删文件）**
   - 删除 `packages/services/src/engineering/` 整个目录、`packages/services/test/engineering*.test.ts`、不再被其他模块引用的技能/脚本/图标资产（删除前 grep 确认没有跨模块引用 `skills/` 下的脚本路径）。
   - 清理 `Server-V2` 侧对应的连接器下发路由、定时同步与策略字段（涉及数据库字段时按 `Server-V2` 规范写迁移脚本，不手工改历史迁移文件）。
5. **第 5 步：全量门禁与干净重建验证**
   - 先删除 `packages/services/dist` 等本地旧编译产物目录，再执行 Reactor 根 `package.json` 中的标准校验：
     `pnpm run typecheck`、`pnpm run lint`、`pnpm run test:architecture`、`pnpm run architecture:check`、`pnpm run build` 以及相关单元测试；推送前按仓库规范跑 `pnpm run verify:pre-push`（其内部会跑架构检查、E2E 环境目标检查、离线检查、DB schema 检查等）。
   - 最后启动一次 Reactor 桌面端冒烟（`dev:desktop` 或打包冒烟）：确认连接器页、输入框工具栏、Agent 普通对话/编程均正常，无 `Cannot find module` 或 IPC 未注册报错。

---

## 8. 分阶段实施路线图、工作量估算与里程碑

### 8.1 估算口径说明

- 以下工作量单位均为**人日**（1 名熟悉 TypeScript/Vue 或 Python 的中高级工程师全职投入 1 天），属于**基于当前代码结构的工程估算值，不是对日历工期的承诺**。
- 假设条件：模型推理网关（如内网 Magpie/[OI] 兼容模型服务）可正常调用；构建机具备访问 npm/Aliyun PyPI 镜像与 GitHub 的网络能力（或已配置离线镜像）；可借到一台安装有**正版授权工程软件（含 PKPM 指定版本与加密锁）**的 Win10/11 测试电脑做真机联调。
- **并行性**：工程 A（网页端 Win7 兼容）与工程 B 的阶段 2（工程运行时底座）**完全可以由两拨人（或两个 Agent 工作流）并行推进**，代码改动文件几乎不重叠（唯一交叉点是 `apps/user-web` 的 `vite.config.ts` / `package.json` 与少量平台分支文件，通过前后脚合并即可化解）。

### 8.2 阶段总览

| 阶段 | 核心目标 | 预估工作量 | 里程碑产出与硬门槛 |
|---|---|---|---|
| **阶段 0：基线、分支与参考资产就位** | 恢复 PKPM 参考库、建好 Win7 测试环境并记录兼容前基线证据、确定 Git 分支与上游同步策略 | 2–3 人日 | 参考源码与样机落在 `开源项目/pkpm-agent-reverse-engineering-main/`；Win7 测试 VM 就绪；拿到原版网页端在 Win7 的真实失败截图/控制台报错清单（前后对照用） |
| **阶段 1：网页端 Win7 兼容闭环（工程 A）** | 完成 W-01 ~ W-07 全部改造与自动门禁脚本 | 6–10 人日 | **M1**：Win7 SP1 + Chrome 109 / 360 极速模式通过 §4.3 全部用例；Web 现代浏览器无回归；自构建镜像可重复部署且不回退 |
| **阶段 2：工程运行时底座 MVP（工程 B 内核）** | 建成 `apps/engineering-core`、便携 Python 运行时、本地工程 MCP stdio 服务、四层打通 `engineering` preset | 12–18 人日 | **M2**：开发版桌面端选一个本地工程文件夹发消息，模型成功调用 `run_engineering_script` 在本机内置 Python 执行并跨轮保留变量；关闭窗口后无任何残留 Python/工程 MCP 进程 |
| **阶段 3：首期软件连接与精编技能 1.0（工程 B 领域层）** | 打通 PKPM 系 HTTP MCP 通道与 Office 四件套；转换 API 目录；精编首批 8 个技能；建评测集（AutoCAD 按 §11 决策可列入或顺延） | 20–30 人日（含真机联调） | **M3**：在装有目标正版软件的工程师电脑上跑通 3 条完整业务闭环，20 题评测集成功率 ≥ 80% |
| **阶段 4：工程工作台 UI、权限、品牌与正式打包** | 连接总览/脚本库/权限三档/审批联动、品牌换标、NSIS 运行时自检、代码签名、自托管更新源与兼容检查 | 15–22 人日 | **M4**：产出可内网离线安装的正式 Windows 安装包 v1.0，通过 §9 验收清单；在断外网干净 Win10/11 虚拟机上安装即用 |
| **阶段 5：试点运营、度量与后期 Reactor 去重** | 3–5 名工程师试点 4 周、收集问题迭代；达到 §7.3 门槛后执行 Reactor 工程模块剔除 | 运营持续；后期 Reactor 清理 4–6 人日 | 试点成功率 ≥ 90%；Reactor 剔除工程层后 `typecheck`/架构检查/`verify:pre-push` 全绿 |

### 8.3 各阶段任务明细与依赖关系

#### 阶段 0：基线准备（2–3 人日）

- T0-1 按附录 B 把 PKPM 私有参考仓克隆到 `开源项目/pkpm-agent-reverse-engineering-main/`（若 GitHub 直连慢，按附录命令切换 HTTP/1.1 或镜像）；抽查关键文件存在：`docs/CORE_TECHNOLOGY.md`、`analysis/openapi-config.json`、`decrypted-skills/` 下 Markdown 计数为 278、`backend/PKPMAgent/skills/` 下 `.py` 脚本可读。
- T0-2 准备一台 Win7 SP1 x64 虚拟机（分配 4GB 内存，与真实老办公机一致），装入 Chrome 109（离线安装包可长期留存于内网软件库）与 360 极速/安全浏览器。先访问当前未改造的 MOVO 网页端，记录白屏/报错情况作为基线证据。
- T0-3 明确 Git 分支策略（在 MOVO 仓）：
  - 从当前 `main` 切出 `feature/win7-compat`（工程 A）与 `feature/engineering-desktop`（工程 B），各自小步提交，完成 M1 后先把 `feature/win7-compat` 合回 `main`（因为 `main` 同时承载华数智能平台服务端/网页端构建）；
  - 工程 B 分支长期跟踪 `main`：每 1–2 周定期把 `main` rebase/merge 进 `feature/engineering-desktop`（含 `upstream/main` 上游升级窗口），每次只解少量 `[ENGINEERING-EDITION]` 标记文件的冲突，避免最后一次性合并几千行冲突；
  - `.gitignore` 检查确认 `apps/desktop-electron/build/python-runtime/`、`runtime-host/src/engineering/generated/` 等构建产物目录是否忽略（建议构建产物 `generated/` 在打包前自动生成，忽略掉避免大文件误提交；或生成后强制跟踪二选一，**推荐忽略并在 `build.mjs` 里强制先执行生成脚本，保证任何干净 clone 都能一键构建**）。

#### 阶段 1：网页端 Win7 兼容（6–10 人日，可与阶段 2 并行）

| 子任务 | 内容 | 预估 |
|---|---|---|
| T1-1 | W-01（meta、外链 `public/browser-compat-check.js`、网关与 user-web nginx 的 `X-UA-Compatible` 头）+ 清理误建空目录 | 1 人日 |
| T1-2 | W-02（`vite.config.ts` 降 `chrome93`、安装/引入 `core-js` 所需模块、编写 `src/polyfills.ts` 并置顶引入 `main.ts`） | 1–1.5 人日 |
| T1-3 | W-03（`scripts/build-pdfjs-worker.mjs` 打包自带 polyfill 的 IIFE worker、`pdfjs.ts` 配置更新、同步修 `admin-web`） | 1–2 人日 |
| T1-4 | W-04（`fabric` 动态 import 改造、nginx gzip 与 NDJSON/SSE 防缓冲核对）+ W-05（CSS `color-mix` fallback）+ W-06（admin-web UUID/剪贴板修复） | 1–2 人日 |
| T1-5 | 自动化门禁脚本 `check-legacy-output.mjs`、镜像构建配置调整（`docker-compose.build.yml` / tag 固定防回退）与构建验证 | 1 人日 |
| T1-6 | Win7 虚拟机 Chrome 109 / 360 极速模式 / IE 兼容模式矩阵实测、性能与流式测试、修复实测暴露的小问题、现代浏览器回归 | 1–2.5 人日 |

#### 阶段 2：工程运行时底座 MVP（12–18 人日）

依赖：阶段 0 完成（需要 `apps/engineering-core` 源码蓝本与 Python 依赖参考）。不依赖阶段 1 完成。

| 子任务 | 内容 | 预估 |
|---|---|---|
| T2-1 | 新建 `apps/engineering-core` 包骨架与 esbuild 配置；从 Reactor 移植 `executor/`（`python-pool.ts` 等）、`mcp-link/`、`permission/`、`agent-tools.ts`、`mcp-adapter.ts`、`mcp-server.ts`（剔除 `engineeringConnectorSync.ts`，去掉 `@zcode/shared` 类型引用）；配 Node 单测 | 3–4 人日 |
| T2-2 | Python Worker 池补强（§5.4.2）：内置 Python 路径、`-I -B -X utf8 -u` 参数、`windowsHide`、UTF-8 env、父 PID 存活守护线程、Job Object 连坐回收、5s 中断超时强杀与 `worker_reset` 提示、同 key 串行队列与全局并发 4 上限 | 3 人日 |
| T2-3 | 便携 CPython 3.12 运行时准备脚本 `prepare-python-runtime.mjs`、锁定依赖文件、site-packages 瘦身与 `RUNTIME_OK` 冒烟 | 2–3 人日 |
| T2-4 | 本地 DSH 接入：`engineering-preset.mjs`、`engineering-persona`、按会话拉起工程 MCP 的 provider（含 `ELECTRON_RUN_AS_NODE: '1'`、超时 330s、stdio stdout 纯净保护）与 `overlay.mjs` 注册 | 2–3 人日 |
| T2-5 | 打通四层 `engineering` presetId（§5.3 全部四层文件）+ 最小可发起工程会话的前端分支（先复用简化入口即可，完整 UI 在阶段 4 做） | 2–3 人日 |
| T2-6 | MVP 集成冒烟：本地执行 Python 计算、跨轮变量保留、超时强杀、中途关闭 Electron 后检查进程全部回收 | 1.5–2 人日 |

#### 阶段 3：首期软件连接与精编技能 1.0（20–30 人日）

依赖：阶段 2（M2 达成）+ **可实际操作的 PKPM 正版测试机**（没有真实软件环境，只能写代码无法验收连接成功率，排期必须把测试机落实作为前置条件）。

- 子阶段 3a（P0 主力链路，约 14–20 人日）：
  - 通道 A（本机 HTTP MCP）连接适配器（`session.ts` 改用 `@modelcontextprotocol/sdk`、PID → 端口反查与逐个 `initialize` 握手探测、工具清单拉取与 Python 包装注入、`call_engineering_http_mcp` 工具），适配目标 PKPM 版本：`pkpmmcp`（本体）、`stsmcp`（结构）、按需 `cae-mcp`/`gbpmcp`。
  - Office 计算书链路：基于私有参考仓 `Word-Link`/`Excel-Link`/`PPT-Link`/`PDF-Link` 的明文文档与 `.py` 脚本，写出适配内置 Python 的 `word-calc-book`、`excel-calc-sheet`、`ppt-report-builder`、`pdf-spec-reader` 技能脚本；实测生成的 `.docx` 在 WPS 与 MS Word 双端都能正常打开、公式可编辑、无格式损坏。
  - 精编 `pkpm-model-query` 等 PKPM 系技能（对照真机软件实际返回字段，把 `CONTRACT.md` 中的几何约束和打断重检索写进技能示例）。
- 子阶段 3b（目录扩充与第二梯队软件，约 6–10 人日）：
  - 编写 `.db` → `api.catalog.json` 转换脚本并批量生成缺失目录；API 目录随包分发与加载测试；
  - 按 §11 负责人确认，接入 AutoCAD（COM/桥注入）或指定另一主力软件；精编对应技能并补充评测任务。
- 评测集建设（贯穿 3a/3b）：整理 **20 个标准任务集**（每个任务写清：前置工程文件状态、用户提示词、期望调用的软件动作、可机器判定的验收标准/证据 JSON、期望生成的产物文件），写一个半自动化评测脚本定期跑成功率，避免凭“聊起来感觉还行”判断成熟度。

#### 阶段 4：工程工作台 UI、权限、品牌与正式打包（15–22 人日）

- UI 完整落地（§5.5 全部页面与交互，约 6–8 人日）：连接总览、脚本库与运行输出面板、对话内“存为脚本”、权限三档选择器与审批弹窗联调、工程工具结果卡片优化。
- 品牌与图标全面替换（§5.6.1，约 2–3 人日）。
- 打包与安装自检集成（§5.6.2，约 2–3 人日）：`installer.nsh`、`runtime-init.ps1` 安装期调用、`electron-builder.yml` 资源过滤核对（实际打开打包后的 `resources/` 目录逐个确认文件在磁盘上而不在 asar 里！）。
- 代码签名与杀毒白名单验证（约 1–2 人日）：测试内网主流杀毒软件（特别是 360 安全卫士/杀毒、火绒、Windows Defender）对安装、拉起隐藏窗口 Python、加载 COM 是否报毒/拦截，必要时完成签名或制作内网白名单部署说明。
- 自托管更新源与 `/api/desktop/release` 兼容策略落地（§5.6.3，约 2 人日）+ 离线干净环境安装与全流程验收（约 2–4 人日）。

#### 阶段 5：试点、度量与后期收敛（持续）

- 发布内测版本给 3–5 名工程师，建立问题反馈通道，按“软件版本碎片化适配”“技能模板补充”“脚本稳定性”三类迭代。
- 当达到 §7.3 四项成熟度门槛时，单独立项执行 §7.4 的 Reactor 去重五步清理。

---

## 9. 测试策略、质量门禁与验收标准

### 9.1 分层测试要求

1. **`apps/engineering-core` 单元与协议测试**（`node --test` 或 vitest）：
   - 进程发现与端口反查：mock `execFile`（`netstat`/`tasklist`/PowerShell CIM 输出样例）验证解析结果不随列宽变化出错；注册表读取异常时静默降级为空候选（遵循 `CONTRACT.md`）。
   - 连接状态机：验证“找到进程但端口未监听时绝不二次拉起进程”“连接失败返回字符串错误不抛异常”“同一 server 重复 connect 幂等”三条核心契约。
   - `function_search`：验证查不到某函数时返回明确的“不存在”结论，且**绝不返回“你是否想输入 xxx”这类鼓励改拼写盲试的提示**（对照 `CONTRACT.md`）。
   - API 目录解析：缺失 `api.catalog.json` 时降级返回空清单不报错。
2. **Python Worker 池集成测试（真起 Python 子进程，CI/本地 Windows 必跑）**：
   - 跨调用状态：`run("x = 42")` 后再 `run("print(x)")` 输出 `42`；
   - `print` 与协议隔离：代码里大量 `print("结果测试")` 甚至打印含哨兵相似字符，返回给模型的结果只含真实 print 内容且不破坏协议；
   - 中文与编码：输出中文、生僻字与 emoji 不乱码（UTF-8 环境生效）；
   - 大输出截断：生成 1 MB 字符串 print，结果不超过约 256 KB 且带截断提示，进程不卡死；
   - 超时与中断恢复：执行 `while True: pass`（设 5s 超时），验证 5 秒返回超时、进程被强杀、下一次执行自动在干净新进程恢复且返回包含 `worker_reset: true` 的说明；
   - 进程零残留：直接 `taskkill /F` 杀掉 MCP 宿主进程，3 秒内所有下属 Python Worker 进程全部从系统消失（验证父 PID 守护与 Job Object 生效）；
   - stdio MCP 纯净性：以 stdio 客户端连接 `engineering-mcp-server.mjs`，连续调用工具 50 次并校验每一行 stdout 都是合法 JSON-RPC 帧（任何 `console.log` 混入都会在此测试中现形）。
3. **桌面打包冒烟测试**：
   - 扩展现有桌面打包冒烟思路，新增 `--engineering-runtime-smoke` 启动参数（仿照 `package.json` 已有的 `test:dsh-runtime-smoke` / `--dsh-runtime-smoke` 模式）：
     - 直接对打包后的安装产物（不是源码目录）启动 Electron；
     - 断言内置 `python.exe` 存在且能跑通 import 全部核心包；
     - 拉起本地 Runtime Host 并创建一个临时工作目录的 `engineering` 会话，执行一次 Python 脚本工具调用并验证结果；
     - 关闭窗口后检查无孤儿进程，输出 `ENGINEERING_SMOKE_OK`。
4. **安全验收清单**：
   - 扫描桌面进程监听端口：`netstat -ano | findstr LISTENING` 确认所有本地服务端口只绑定 `127.0.0.1`，无任何 `0.0.0.0` 监听；
   - 验证未通过权限审批的工具调用不能在本机执行 Python（审批超时或拒绝时返回拒绝结果）；
   - 验证 IPC 与脚本库接口无法通过 `../../Windows/...` 路径穿越读写系统目录外的非授权路径（脚本库严格限定在自身存储根目录内）；
   - 日志文件中不落用户模型 Token、Bearer token、完整密码（脱敏检查）；
   - `git status` 与 `git ls-files` 确认仓库中不含任何 `.pyd` 原厂二进制、`开源项目/` 参考文件或含密钥的本地 `.env`。

### 9.2 工程桌面端 v1.0 最终验收清单（M4 DoD）

- [ ] 断外网环境（仅通内网 MOVO 服务地址）下，干净 Win10/11 电脑安装工程桌面端一次成功，安装器运行时自检通过；打开软件无需用户预装 Python。
- [ ] 正常登录内网 MOVO 账号，工程角色能看到管理员分配给它的强代码模型，不能选用被禁模型。
- [ ] 在 `engineering` 预设下选择本机工程目录发起对话，模型能正确自主加载工程技能（`SKILL.md`）。
- [ ] 三条 P0 标杆业务闭环全部真机跑通（例如：① PKPM 模型数据提取并生成带原生公式的 Word 计算书；② 指定参数修改/建模并通过 `run_verified_engineering_script` 回读证据达标；③ 按模板生成校审问题报告或 Excel 计算表），产物用 WPS/Office 打开无报错。
- [ ] 权限 `ask`/`auto`/`full` 三档行为符合定义，`full` 档有明确视觉警示；审批弹窗能显示脚本与目标软件，拒绝后不执行。
- [ ] 内嵌浏览器面板可正常打开网页并保留本机登录 Cookie；知识库提问与引用证据查看正常。
- [ ] 连续执行 50 次脚本（含超时和中断）以及强关窗口测试，任务管理器残留进程为 0。
- [ ] 安装包内不含任何原厂 `.pyd` 或 PKPM 加密技能文件；软件名称、图标、安装器、窗口标题、Agent 自我介绍均为自有品牌，无 MOVO 或 PKPM 残留自称。
- [ ] 服务端管理后台能看到工程会话记录与调用审计；服务端会话历史在桌面端重新打开可正常续聊。
- [ ] 软件连接诊断页在“装了 1–2 款软件、其余未装”的普通电脑上大部分显示灰色“未安装”，**不会整屏飘红**。
- [ ] （同期回归）华数网页端在现代浏览器和 Win7 Chrome 109 / 360 极速模式下均正常，未被工程桌面前端改动破坏。

---

## 10. 风险登记册与应对措施

| 编号 | 风险描述 | 概率/影响 | 缓解措施与兜底方案 |
|---|---|---|---|
| R-01 | Win7 上 360/搜狗默认处于 IE 兼容模式，Vue 3 直接白屏 | 高 / 高 | W-01 三重保障：Nginx `X-UA-Compatible` 响应头 + HTML meta + Vue 加载前执行的 ES5 外链检测脚本给出图文切换引导。上线前在 Win7 实机专门验证 360 默认打开行为 |
| R-02 | PDF.js 5.6 的 legacy 包在 Chrome 109 因 `Promise.withResolvers` 崩溃（含 Worker 线程） | 已确认存在 / 高 | W-03 用 esbuild 预打包内嵌 polyfill 的 IIFE 版 `pdf.worker.compat.js`，并在主线程 `main.ts` 首行导入全局 polyfill；门禁脚本检查产物 |
| R-03 | 开启 gzip 或反代缓冲后，NDJSON/SSE 流式回复变成“长时间卡住后一次性输出” | 中 / 高 | W-04 明确只对静态资源类型开 gzip，排除 NDJSON 与 SSE；检查反代 `proxy_buffering off` 与 `X-Accel-Buffering: no`；Win7 验收 20 轮流式逐字到达测试 |
| R-04 | 后续运维 `./movo up` 或 `update` 把 `user-web` 镜像拉回官方未改造版本，Win7 兼容悄悄失效 | 中 / 高 | W-07 固定私有版本 tag、设 `MOVO_PULL_POLICY=never`，镜像只在本地/私有仓库构建；交付手册写明升级必须先走源码合并再 build |
| R-05 | PKPM 后端核心是 `.pyd` 机器码，原以为“有源码授权能直接复制核心代码”，实际只能按接口规格重写 | 已确认存在 / 中 | 已在 §2.4 明确边界并把预期转为资产复用：Worker 池与连接层用 Reactor 已重写的 TS 实现，明文 `.py` 脚本（112 个）与 278 篇解密 Markdown、15 个 API DB 是直接可参考的富矿 |
| R-06 | PKPM 系 HTTP MCP 端口动态分配，且不同 PKPM 大版本（如 2023/2024/2025/2026）工具名、参数或进程名有变化 | 高 / 高 | 不写死端口（PID 反查 + `initialize` 握手确认）；把目标软件 exe 名、MCP 识别关键字、默认超时做成按版本可配置的 JSON 配置；**在 §11 先锁定试点院主力 PKPM 版本号并拿真机实测**，不支持版本在连接时给出明确提示 |
| R-07 | 其他工程软件版本碎片化（CAD 2016/2022、Office vs WPS 混装）导致 COM ProgID 或 API 行为不一致 | 高 / 中 | 初期收敛 P0 软件范围；Office 文档优先走 OOXML 直接读写而非 COM（天然跨 WPS/Office）；COM 类连接提供“显式路径/ProgID 覆盖配置”；未覆盖的版本在诊断页如实标注 |
| R-08 | Python 子进程在强杀、蓝屏或杀毒拦截下残留，或 360/Defender 拦截隐藏窗口 Python、COM 与动态端口连接 | 中 / 高 | 三层回收机制（父 PID 0.5s 监测 + Job Object + stdin EOF 回收）；子进程 `windowsHide: true`；阶段 4 安排专门代码签名与 360/Defender 实测，提供内网部署白名单说明文档 |
| R-09 | `stdio` MCP 子进程内某处误写 `console.log` 或 Python 异常输出到 stderr/stdout 混杂，导致工具调用随机卡死/解析失败 | 中 / 高 | MCP 服务所有日志统一写文件或 `process.stderr.write`；`python-pool` 中 stderr 与 stdout 管道严格分离读取；把“50 次连续调用全部 JSON-RPC 合法”写进必跑自动化测试 |
| R-10 | 长计算脚本被多层默认超时提前切断（MCP 客户端默认超时、DSH 工具超时、Python 超时三者不一致） | 高 / 中 | 统一超时预算链：Python 默认 300s < MCP `toolCallTimeoutMs` 330s ≤ DSH 工具 `timeoutMs` 330s（三层数值在代码里用常量派生计算，不手填三份）；提供 `timeoutMs` 参数给确实需要更长计算的任务 |
| R-11 | 通用办公档模型写复杂工程 Python API 代码幻觉多、成功率低，拖累试点口碑 | 高 / 高 | 服务端模型 ACL 给工程角色限定高推理/强代码模型；`function_search` 强制先查签名再写代码；用 `run_verified_engineering_script` 结果自验；建立 20 题评测集持续度量，换模型可量化对比 |
| R-12 | 前端共用 `user-web`：工程版新增组件若混入现代浏览器专属写法或同步大依赖，可能再次拖垮 Win7 网页端或 `vue-tsc` | 中 / 中 | 工程 UI 全部目录隔离在 `components/engineering/` 且用 `defineAsyncComponent` 懒加载；`web.ts` 不引用任何工程桥接；CI 同时跑 Web 构建和工程 edition 构建两份产物检查（体积报告对比） |
| R-13 | 桌面端与服务端 `source_revision` 不一致触发 `/api/desktop/release` 兼容检查误报或阻断 | 中 / 中 | 按 §5.6.3 统一构建时注入同一 `MOVO_SOURCE_REVISION`，或扩展接口增加契约版本判断；更新源目录与官方 MOVO 物理隔离 |
| R-14 | `stage-dsh-runtime.mjs` 的 `pnpm install --prod --frozen-lockfile` 或打包 filter 漏拷文件导致安装包内运行报 `MODULE_NOT_FOUND` 或找不到 `python.exe` | 中 / 中 | 不往 runtime-host 加未进 lockfile 的新 npm 依赖（MCP HTTP 用已有的 `@modelcontextprotocol/sdk`）；核心代码全部 esbuild 打进 `src/engineering/generated/`；Python 与技能显式配 `extraResources`；M4 必做“安装后真实目录检查”与打包后冒烟 |
| R-15 | 两名工程师同时操作同一台电脑的同一个工程软件（或同一个进程开两个会话）导致模型构件互相干扰 | 中 / 中 | 桌面端是单机单用户软件天然比 Web 安全，但仍需约束：软件连接状态在同机多会话间通过单实例锁（MCP/连接协调）提示“该软件正被会话 A 占用”，必要时弹窗征得用户确认后切换；高风险建模前提示保存工程 |

---

## 11. 待负责人拍板的决策项

以下 5 项在正式开工（阶段 0）前确认即可，方案中已给出推荐默认值，若不回复则按默认建议执行：

1. **工程桌面端的品牌命名与标识信息**
   - 需定：中文产品名、英文短名（用于进程名/目录名）、`appId`、图标设计风格。
   - 默认建议：使用自有“华数”体系名称（如“华数工程智能体 / HuaShu Engineering Agent”），`appId` 用自有域名反写（如 `com.huashu.engineering`）。**不建议命名与“PKPM Agent”拼写过近（如 PKBMAgent）**，避免在客户现场被误认为原厂产品而产生商标与商务误会。
2. **首期（P0）工程软件清单与具体版本**
   - 需定：P0 是否锁定为“**PKPM 系主力模块（本体建模/结构计算等 HTTP MCP 通道）+ Word/Excel/PPT/PDF 计算书生成**”？AutoCAD 放在 P0 一起做还是放 P1（阶段 3b）？试点院正在使用的 PKPM **具体版本号**是什么？能否提供一台装有该正版软件及授权锁的 Win10/11 测试机？
   - 默认建议：P0 = PKPM 系主力版本（按你提供的一个确定版本号对齐）+ Office/WPS 计算书四件套；AutoCAD 放 P1（阶段 3b 前期完成目录转换后即可接入）。先把一条业务链做到 90 分，再铺软件数量。
3. **工程桌面端的“断网/不连 MOVO 服务端”容忍度**
   - 需定：是否接受“工程桌面端必须连上内网 MOVO 服务端才能发起模型对话（模型推理与鉴权走内网服务端），但代码执行与软件操控全在本机”这一默认模式？
   - 默认建议：接受。后续若个别保密车间/项目现场确实物理断网，再单独评估“直连内网模型 IP（仍不依赖外网）”或“纯离线本地模型”模式，不在 v1.0 自研加密狗授权系统。
4. **Web 网页端遇到工程软件请求时的交互**
   - 建议确认：当用户在 Win7 网页版或普通浏览器版里让 AI“帮我改一下本机 PKPM 模型”时，网页端明确回复“此操作需要本机专业软件连接，请使用工程桌面端（附内网下载链接）”，同时把软件使用说明、规范问答、计算书文档编写等**纯知识/文档类工程问题正常回答**。默认按此执行。
5. **内网代码签名与软件分发方式**
   - 需定：安装包采用①自签名证书（通过公司域控组策略/脚本把根证书推入员工电脑“受信任的根证书颁发机构”）还是②购买正式 OV/EV 代码签名证书；自动更新文件托管在内网 IIS/静态文件服务器还是随 MOVO 服务端容器卷挂载提供？
   - 默认建议：短期内部小范围试点用方案①自签名 + 组策略信任并配 360 白名单；准备在全院推广前办正式 OV 代码签名证书。更新文件先放内网静态 HTTP 服务目录（最简单可控）。

---

## 12. 附录

### 附录 A：关键文件路径速查表

#### MOVO 仓库（`C:\Work\自建工作\movo`）

- 网页端与网关：
  - `apps/user-web/vite.config.ts`（构建 target、`MOVO_PRODUCT_UI_EXTENSION` alias）
  - `apps/user-web/index.html`、`apps/user-web/src/main.ts`、`apps/user-web/src/utils/pdfjs.ts`
  - `apps/user-web/src/utils/clientUuid.ts`、`apps/user-web/src/utils/copyTextToClipboard.ts`
  - `apps/user-web/Dockerfile.prod`（生产构建）、`apps/user-web/Dockerfile`（开发 dev server，勿用于生产）、`apps/user-web/nginx.conf`
  - `deploy/docker/nginx.conf`（gateway 真实配置；注意勿碰根目录空目录 `nginx.conf/`）
  - `docker-compose.yml`（第 516–540 行 user-web/admin-web）、`docker-compose.build.yml`（第 86–107 行本地构建）
  - `apps/admin-web/src/api/knowledge-usage.ts`、`apps/admin-web/src/utils/clientUuid.ts`
- 桌面壳（`apps/desktop-electron/`）：
  - `package.json`、`electron-builder.yml`、`scripts/build.mjs`、`scripts/build-community-ui.mjs`、`scripts/stage-dsh-runtime.mjs`
  - `src/main/index.ts`、`src/main/dsh/desktop_code_runtime.ts`、`src/main/dsh/desktop_profile_client.ts`、`src/main/dsh/runtime_launcher.ts`
  - `src/main/native_session/desktop_native_runtime.ts`、`src/main/embedded_browser/embedded_browser_host.ts`、`src/main/ui/server.ts`
  - `src/main/ipc/`、`src/preload/index.ts`、`src/main/compatibility/desktop_compatibility_service.ts`、`assessment.ts`
- 本地运行时（`services/chat-api/dsh/runtime-host/`）：
  - `package.json`（含 `@deepseek-ai/dsh-mcp-client@0.3.0-rc.2` 与 `@modelcontextprotocol/sdk@1.31.0`）
  - `src/kernel-runtime.mjs`、`src/official-host/overlay.mjs`
  - `src/desktop-native/desktop-native-preset.mjs`、`src/desktop-native/embedded-browser-provider.mjs`
  - `src/official-host/session-composer.mjs`、`src/official-host/session-policy-helper.mjs`、`src/official-host/enterprise-preset-plugin.mjs`
  - `src/session-admission.mjs`、`src/runtime-placement.mjs`、`src/code-permission-policy.mjs`、`src/desktop-approval-broker.mjs`
  - `src/product-runtime-extension.mjs`、`src/askai-tool-bridge-plugin.mjs`、`src/runtime-persona.mjs`
- 服务端 Python（`services/chat-api/app/`）：
  - `api/endpoints/dsh_chat.py`、`api/endpoints/desktop_release.py`
  - `dsh_runtime/desktop_binding.py`、`dsh_runtime/contracts/kernel.py`、`dsh_runtime/bindings/repository.py`、`dsh_runtime/desktop_rotation.py`
  - `dsh_runtime/profile/compiler.py`
- 前端桌面分支与导航（`apps/user-web/src/`）：
  - `platform/index.ts`、`platform/types.ts`、`platform/electron.ts`、`platform/web.ts`
  - `components/desktop/DesktopPrimaryNavigation.vue`、`AppDesktopNavigation.vue`
  - `components/PythonCodeEditor.vue`、`components/knowledge/PdfDocumentViewer.vue`
  - `composables/code/useDshCodeRuntime.ts`、`desktopTurnBinding.ts`、`projectHistoryVisibility.ts`、`useAppNavigation.ts`、`useProductBrand.ts`

#### Reactor 只读参考（`C:\Work\自建工作\Reactor-Work`，本期不改）

- 连接层契约：`packages/services/src/engineering/CONTRACT.md`
- 核心代码：`packages/services/src/engineering/{mcp-link,executor,permission,determinism,context}/`、`agent-tools.ts`、`mcp-adapter.ts`、`mcp-server.ts`
- 明文技能与目录：`packages/services/src/engineering/skills/`（22 个明文 `SKILL.md`，8 个 `references/api.catalog.json`）

#### PKPM 参考（本机已就位：`开源项目/pkpm-agent-reverse-engineering-main/`）

- 总览与机制：`docs/CORE_TECHNOLOGY.md`、`docs/API_REFERENCE.md`、`docs/FRONTEND_MODULE_MAP.md`
- 契约与自省数据：`analysis/runtime-introspection.json`、`analysis/openapi-config.json`、`analysis/api-routes.json`、`analysis/ipc-channels.json`
- 明文源码与脚本：`backend/main.py`、`backend/pyproject.toml`、`backend/PKPMAgent/skills/**/*.py`
- 技能与 API 库：`decrypted-skills/`（278 个 `.md` + 15 个 `.db`）
- 前端反编译参考：`frontend/recovered-src/wakaru/`

### 附录 B：阶段 0 可执行参考环境准备命令

本机参考源码工程与解包免登录样机已就位；以下脚本幂等（已存在则跳过），可用于**在新机器上恢复参考环境**或在当前机器上校验完整性。在 **Git Bash** 中运行，所有命令只操作 `开源项目/` 内的参考文件，不修改 MOVO 与 Reactor 业务代码。

```bash
cd "C:/Work/自建工作/movo"

# 1. 确认参考目录仍被 gitignore 屏蔽（不会误提交到任何远程仓库）
git check-ignore -v "开源项目/pkpm-agent-reverse-engineering-main/README.md"

# 2. 若本地还没有重建源码工程（新机器），才下载 zip 解压（gh api 走 token 更稳）
if [ ! -f "开源项目/pkpm-agent-reverse-engineering-main/docs/CORE_TECHNOLOGY.md" ]; then
  export PATH="/c/Users/Administrator/AppData/Local/Programs/gh/bin:$PATH"
  gh api repos/Brown226/pkpm-agent-reverse-engineering/zipball/main \
    -H "Accept: application/vnd.github+json" > /c/Temp/pkpm-ref.zip
  mkdir -p /c/Temp/pkpm-ref-extract "开源项目"
  python -I -c "import zipfile; zipfile.ZipFile(r'C:/Temp/pkpm-ref.zip').extractall(r'C:/Temp/pkpm-ref-extract')"
  mv /c/Temp/pkpm-ref-extract/* "开源项目/pkpm-agent-reverse-engineering-main"
  rm -rf /c/Temp/pkpm-ref.zip /c/Temp/pkpm-ref-extract
fi

# 3. 若本地缺少运行环境（新机器），从已安装的原程序本地复制恢复（无需联网下载 Release zip）
REF="开源项目/pkpm-agent-reverse-engineering-main"
NODE="/c/Users/Administrator/AppData/Local/Programs/node-v24.22.3/node.exe"
if [ ! -d "$REF/backend/prebuilt/uv_python" ]; then
  "$NODE" "$REF/scripts/restore-runtime.mjs" "D:/Program Files/PKPM Agent"
fi

# 4. 核验关键参考文件与技能资产计数（用 Windows Python 全路径时按本机调整）
python -I - <<'PY'
import os
root = r"C:\Work\自建工作\movo\开源项目\pkpm-agent-reverse-engineering-main"
ds = os.path.join(root, "decrypted-skills")
md = sum(1 for _, _, fs in os.walk(ds) for f in fs if f.endswith(".md"))
db = sum(1 for _, _, fs in os.walk(ds) for f in fs if f.endswith(".db"))
print("decrypted-skills md:", md, "db:", db)  # 预期 278 / 15
for rel in ["docs/CORE_TECHNOLOGY.md", "analysis/runtime-introspection.json",
            "analysis/openapi-config.json", "backend/main.py",
            "backend/pyproject.toml", "src/electron/main/index.cjs",
            "build/lab-unpacked/PKPM Agent.exe"]:
    print(rel, os.path.isfile(os.path.join(root, rel)))
PY

# 5. 若需重建 build/lab-unpacked（含免登录跳过逻辑与数据隔离），可参考 §2.4 第 4 点说明修改源码后：
#   "$NODE" scripts/build.mjs   # 在 $REF 目录下执行；若 build/win-unpacked 因句柄锁报 EPERM，改输出子目录 lab-unpacked
```


---

## 附录 C：实施进展记录（2026-12-26）

本规划已进入实际开发阶段，已完成以下第一批与第二批核心交付（全部经过实机或真实运行时验证）：

### 1. 第一批：网页端 Win7 / Chrome 109 兼容（已提交并推送 `origin/main`）

- **真 Chromium 109 实测纠正了早期纯静态猜测**：下载了真实 `Chromium 109.0.5414.46`（Playwright build 1041，存放于 `C:/Tools/chrome109`）在局域网非安全上下文 HTTP 下实测，确认：
  - Chrome 109 原生具备 `Array.at`、`Object.hasOwn`、`structuredClone`、`AbortSignal.prototype.throwIfAborted` 和 CSS `:has()`；`Promise.withResolvers`、`Promise.try`、`URL.parse` 在 PDF.js 5.6 内嵌的 core-js 子集中已自动 polyfill。
  - **PDF 在 Chrome 109 真正崩溃的根因是 `ReadableStream` 缺少异步迭代接口（`Symbol.asyncIterator`，Chrome 124 新增）**：调用 `getTextContent()` 时抛 `TypeError: ... is not async iterable`。补充该 polyfill 后，Worker 渲染与文字提取全部通过。
- 落地实现：
  - `user-web` 与 `admin-web` 构建目标从 `esnext`/默认改为 `chrome93`，引入 `core-js` 按需模块与幂等 `legacyBrowserPolyfills.ts`（`ReadableStream` 异步迭代 + `AbortSignal.any`）。
  - 新增 `scripts/build-pdfjs-worker.mjs` 用 esbuild 将 polyfill 与 `pdf.worker.min.mjs` 打包成 `public/pdfjs/pdf.worker.compat.mjs`（构建脚本自动挂到 `build` 前，产物已加入 `.gitignore`）。
  - `index.html` 增加 `X-UA-Compatible` / `renderer` meta 与 `public/browser-compat-check.js`（纯 ES5、`<head>` 同步阻塞执行，IE 兼容模式立即 `document.open/write/close` 输出中文切换极速模式指引并 `window.stop()` 阻断模块加载）；`deploy/docker/nginx.conf` 与两个应用的 nginx 配置补充 `X-UA-Compatible` 响应头和排除流式类型的静态 gzip。
  - 修复 `admin-web` 内网 HTTP 下 `crypto.randomUUID()` 直调为已有 `createClientUuid` 兜底，以及 9 处剪贴板调用统一走带回退的 `copyTextToClipboard.ts`。
- 实测与门禁结果：`user-web` `vue-tsc` 类型检查通过、`admin-web` 严格 `vue-tsc` 构建通过；产物门禁 `check-legacy-output.mjs` 全部通过；`verify-chrome109-e2e.mjs` 在真实 Chrome 109 非安全 HTTP 下 **9/9 全过**（Vue 挂载、polyfill 生效、PDF Worker 提取 `"Hello Win7 PDF"` + canvas 渲染成功、0 未捕获异常、IE 兼容模式正确拦截引导）。

### 2. 第二批：工程执行内核 `apps/engineering-core` 与 `engineering` preset 四层打通（进行中）

- 新建独立 TS 子包 `apps/engineering-core`（移植自 Reactor 已验证代码，Reactor 保持只读未动）：
  - **常驻 Python Worker 池加固**：支持 `PYTHON_RUNTIME_DIR` 内置解释器定位、`-I -B -X utf8 -u`、UTF-8、`windowsHide`、父 PID 守护（0.5s `OpenProcess`/`GetExitCodeProcess`）+ Job Object 连坐回收 + stdin EOF 三重防残留；`exit()`/`sys.exit()` 安全拦截不杀进程不丢变量；同 key FIFO 串行、全局并发上限默认 4、超时先 interrupt 5s 后 SIGKILL 并返回 `worker_reset: true`。
  - **排查并彻底解决了 Windows 下 `import numpy` 死锁（重要实战经验）**：现象是在 Node `spawn` 拉起的 Python 子进程中 `import numpy` 卡死在 `create_module`（DLL 加载阶段，可用 `faulthandler` 复现）。根因是 **Node/libuv 在 Windows 创建的是 `OVERLAPPED` 命名管道**（同步 `ReadFile(..., NULL)` 在该句柄上行为异常），而常规 `readline()`/`os.read(0)` 又触发 UCRT `fd 0` 文件锁与 Loader Lock 互锁。最终采用 **`PeekNamedPipe` 非阻塞轮询 + 有可读字节时才 `ReadFile` + `20ms` 休眠**方案，100% 避免阻塞锁，numpy 导入与连续脚本执行恢复正常。
  - 移植 `mcp-link`（安装发现、PID 端口反查、`ComSoftwareLink`、`function_search`、诊断）并补齐 PKPM/SAUSG HTTP MCP 规格（`pkpmmcp` 默认 `-PMCAD`，PID 端口公式 `pid<=65535?pid:前4位` 优先探测 + 监听端口反查兜底）；`HttpMcpSession` 基于 `@modelcontextprotocol/sdk@1.31.0` 支持 JSON 与 SSE 响应。修复了移植源中 Python 宿主桥请求体嵌套字段不匹配导致注入桩调 MCP 失败的潜在 bug。
  - 对外提供 7 个粗粒度工具（连接总览、连接软件、运行工程脚本、查 API 函数、验证脚本与证据评估、直接调用 HTTP MCP）。构建为**完全自包含的单文件 `engineering-mcp-server.mjs`（约 822 KB，SDK 内联，不依赖 runtime-host 的 `node_modules` 即可独立运行）**，由 `prepare-engineering-assets.mjs` 输出到 `runtime-host/src/engineering/generated/`（构建产物已 gitignore，`desktop-electron` 的 `build.mjs` 已在 stage 前自动调用生成）。
  - 测试：`engineering-core` **24 项测试全部通过**（含 50 次并发 stdio JSON-RPC 纯净性校验、强杀 MCP 后 Python 由父 PID 守护自动退出 0 孤儿、以及用下述便携 Python 跑 `numpy` 不死锁 + `pydantic` 自定义模型 + `python-docx` 真实生成 `.docx` + 跨调用变量保留）。
- 纯公开依赖便携 Python 3.12 运行时脚本 `apps/desktop-electron/scripts/prepare-python-runtime.mjs`：
  - 组装标准 CPython 3.12.8 目录 + `requirements-runtime.txt`（`pydantic>=2.13`、pywin32、comtypes、pythonnet、`numpy==2.3.5`、`python-docx` 等）装至 `Lib/site-packages`，体积约 **169 MB**，零原厂二进制文件，实测全部核心库导入通过。
  - 踩坑记录：uv 分发的 Python 带 PEP 668 `EXTERNALLY-MANAGED` 标记且 `ensurepip` 不认 `--break-system-packages`；解法是通过 `PYTHONPATH` 直接指向 `Lib/ensurepip/_bundled/pip-*.whl` 运行 `pip install --target`（`--target` 不受 PEP 668 限制）。同时 `requirements-runtime.txt` 必须保持**纯 ASCII**（中文 Windows 下 pip 默认按 cp936 读取要求文件，含中文注释会直接 `UnicodeDecodeError`）。
- 本地运行时与服务端 `engineering` preset 打通：
  - 新增 `runtime-host/src/engineering/`（`persona.mjs` 自有工程身份提示词、`engineering-preset.mjs` 声明式 preset、`engineering-mcp-provider.mjs` 按会话 `createScope` + `McpClient` stdio 挂载本机 MCP，`tools/pre-execute` 接原生审批 `ask`/`allow` 与硬危险命令拦截，system prompt 注入使用指引）。桌面会话权限治理（`usesDesktopPermissionGovernance`）与 `session-admission` 白名单均已包含 `engineering`；内嵌浏览器 provider 已对 `engineering` 开放（支持查规范）。宿主机测试 `engineering-preset.test.mjs` 5/5 通过。
  - 服务端 `chat-api`：`desktop_binding.py`、`kernel.py`、`repository.py`、`desktop_rotation.py` 及 `dsh_chat.py` 放行 `engineering` preset（`/desktop/dsh/runtime-profile` 支持可选 `presetId`、`sessions/commit` 支持可选 `preset_id` 且默认 `code` 向后兼容，继续走 `code_generation` 权限与模型配额/ACL 网关）；原有 `test_desktop_binding` / `test_desktop_native_binding` **13 项 pytest 全部通过**。
  - 桌面 `DesktopCodeRuntime` 增加可选 `sessionPreset` 参数（默认 `'code'` 完全兼容原调用），前端 `createDshCodeSession` 链路传递可选 `preset_id`（当 `VITE_DESKTOP_EDITION === 'engineering'` 时使用 `engineering`）。桌面新增 `src/main/engineering/`（内置 Python 定位与隔离探针 `python_runtime.ts`、防路径穿越的本地脚本库 `engineering_script_store.ts`、本机软件分级诊断 `engineering_diagnostics.ts` 与 `register_engineering_ipc.ts`），桌面端 `tsc` 类型检查与相关 12 项测试通过。

### 下一步待推进（阶段 3/4 剩余）

- ~~桌面版工程工作台 UI 基础版与 `VITE_DESKTOP_EDITION=engineering` 构建切换~~（已在第三批完成，见下节；后续补充品牌 Logo/登录弹窗专属视觉与权限三档快捷选择器）。
- ~~用本机 Office/WPS 计算书与 AutoCAD 环境做首轮联调~~（已在第三批完成 Office 全绿与 AutoCAD COM 授权边界定位，见下节；AutoCAD 完成授权确认后可跑完整绘图回读）。
- `electron-builder` 打包含 `python-runtime`（169MB）与 `engineering-skills` 的完整 Windows 安装包并做离线干净环境冒烟（需补装 Electron 二进制、本地 DSH runtime-host 的 `node_modules` 打包依赖以及代码签名/自签名处理）。

### 第三批补充记录：工程工作台 UI、独立打包配置与本机业务联调（2026-12-26，已推送 `origin/main`）

- 工程工作台 UI（`apps/user-web/src/components/engineering/` 与 `src/product/engineering/index.ts`）：
  - 100% 复用官方 `sidebarActions`（侧栏快捷按钮“工程工作台”）与 `inboxPage`（主区整页工作台）插槽，**默认网页版构建完全不携带工程视图代码**；工程版通过 `MOVO_DESKTOP_EDITION=engineering`（或 `VITE_DESKTOP_EDITION=engineering`）在桌面打包时自动注入 `MOVO_PRODUCT_UI_EXTENSION` 与 `VITE_DESKTOP_EDITION`，并使用独立打包配置 `electron-builder.engineering.yml`（独立 `appId: com.huashu.engineering`、独立 `productName` 与输出目录 `release-engineering`，与官方包互不覆盖）。
  - 工作台包含：内置 Python 与本机软件分级状态卡片（运行中绿 / 已安装未运行蓝 / 未安装灰，符合分级诊断规范）、脚本库（增删改查、搜索、CodeMirror Python 编辑器）、本地独立进程试跑（实时 stdout/stderr 流式输出、超时与取消控制，最多并发 2 个）、一键复制 AI 执行提示词。两个应用 `vue-tsc` 类型检查与工程版 UI 独立 Vite 构建均已实测通过。
- 本机业务联调（`apps/engineering-core/scripts/verify-local-business.py`，用 169 MB 纯公开便携 Python 3.12 实测）：
  - **Office 计算书链路通过**：生成 37 KB `.docx`（含标题、三线表、表格单元格 `KL-1` 读回一致、`latex2mathml` 公式解析、原生 Word OMML `oMath` 公式节点写入并通过 XML 断言验证）。
  - **AutoCAD 2021 COM 链路边界实测**：本机已装 AutoCAD 2021（ProgID `AutoCAD.Application` 注册正常），`pywin32` 能成功拉起 AutoCAD 进程；但当前本机 AutoCAD 尚未完成首次启动的 Autodesk 许可/条款确认，OLE 自动化 `ActiveDocument` 因模态授权窗口阻塞返回 `<unknown>.Name` 错误。测试脚本的安全兜底（只按 PID 差集清理本测试新拉起的 `acad.exe`，绝不动已有进程）已实测生效。后续在已登录授权的工程师电脑上直接复用此脚本即可完成绘图与长度回读验证。
