# 已迁移至独立仓库（只读存档）

> 迁移日期：2026-12-24
> 新仓库：https://github.com/Brown226/self-check-platform

本目录是自检平台的历史存档，**不再在这里开发**，也不要向这里提交代码。

## 内容去向

| 本目录内容 | 现在的位置 |
|---|---|
| `docs/`（8 篇方案 + 12 张 Demo 图） | 新仓库 `docs/`（V2 独立平台架构） |
| `plugins/`（drawing-review-pdf、drawing-gen-dwg、excel-to-word） | 新仓库 `plugins/`，协议不变 |

剥离时使用 `git subtree split --prefix=self-check-platform`，提交历史（迁入 + V2 架构重写两条）已完整保留到新仓库 `main`（当前 `8ec52c1`）。

## 与 MOVO 的关系

自检平台是独立仓库、独立部署、独立发版。与 MOVO 之间只有两条缝：

1. **身份**：MOVO 新增 `POST /askai-api/api/auth/app-ticket`，签发 60 秒一次性票据；自检平台验签建会话。密钥使用独立的 `SELF_CHECK_APP_TICKET_SECRET`，不复用 `END_USER_AUTH_SECRET`。
2. **入口**：MOVO 应用中心配置一条「自检中心」条目，指向自检平台地址，点击时先取票据再跳转。

除这两点外，MOVO 侧不再需要承载自检平台的任何代码或数据。

## 为什么保留本目录

作为迁移前的快照，便于追溯「当时的设计是什么样」。若确认无回溯需求，可整目录删除，同时删除 `feat/self-check-platform` 分支。
