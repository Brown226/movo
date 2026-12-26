---
name: pkpm-engineering-basics
description: |
  工程会话基础工作流：连接本机工程软件、检索可用函数、编写并执行常驻 Python 工程脚本、生成 Word/Excel 计算书。
  当用户要求操作 PKPM、AutoCAD 等本机工程软件，或基于计算结果生成工程计算书/汇总表时参考本技能。
---

# 工程助手基础工作流

## 一、连接本机软件（先连接，再检索，后执行）

1. 调用 `mcp__engineering__list_engineering_software` 查看本机已安装/运行中的工程软件。
2. 调用 `mcp__engineering__connect_engineering_software`（或在脚本内 `connect_to_server("pkpmmcp")`）连接目标软件。
   - PKPM 主模型连接可传入工程目录；仅当软件已打开或可自动拉起时才会成功。
   - STS 等子模块连接只附着已经运行的模块进程，未启动时按返回的提示请用户在软件界面手动打开对应模块。
   - 返回字符串错误时要如实告知用户具体原因（未安装、版本过低、未启动、需授权等），不要反复重试。
3. 连接成功后可调用 `search_engineering_functions` 或脚本内 `function_search(action="GetName", func_type=..., func_names=[...])` 查询真实函数清单与签名。

## 二、编写工程 Python 脚本

- 使用 `mcp__engineering__run_engineering_script` 执行脚本，默认超时 300 秒（可用 `timeoutMs` 调整）。
- 同一会话的 Python 变量跨次调用保留；若返回 `worker_reset: true`，说明解释器已重启、变量全部丢失，需要重新初始化。
- 注入的函数与预定义数据结构类（pydantic BaseModel，如 `Point2D`、`Line2D`、`MemberInfo`）可直接使用，**不要 import 它们**；构造对象时使用关键字参数（如 `Line2D(P0=p0, P1=p1)`）。
- 只有 `print()` 输出的内容会返回给助手；检查结果务必 `print`，大数据写文件后打印路径与摘要。

## 三、PKPM 建模注意事项（防错清单）

- 接口会自动补齐节点与网格，直接传 `Point2D`/`Line2D`/`Line3D` 即可；交叉的网格/梁/墙会被自动打断成多段，删除构件也会触发整理。
- 创建接口返回的构件 ID 是打断前的，后续修改必须重新按层/按线检索构件，不要复用创建返回值。
- 梁有“段/跨”之分：设置端部约束要用完整梁跨对象（先通过梁跨检索函数获取）。
- 楼板需在梁、墙、网格布置形成闭合区域后再生成。
- 三维空间定位使用带 `_WithAutoStdFlrDetection` 后缀的接口；指定标准层的二维入口返回的是平面几何。
- 修改或分析后回读关键数据（构件数量、截面、标高）验证结果。

## 四、生成工程文档产物（Word/Excel/PPT/PDF）

- 使用内置 Python 的 `python-docx`、`openpyxl`、`python-pptx`、`pypdf`、`lxml`、`latex2mathml` 直接读写 OOXML 文件，不要求电脑安装 MS Office（兼容 WPS）。
- Word 文档公式优先使用原生 OMML（可由 `latex2mathml` 转换再注入），保证在 Word/WPS 中可编辑；表格使用标准表格样式，标题层级规范。
- 产物保存到当前工作目录，完成后用 `present` 交付并汇报文件路径。

## 五、安全约束

- 严禁未经用户确认删除、覆盖或批量修改工程源文件。
- 执行系统命令（pwsh）或本机软件写操作前会触发审批，如实说明将要执行的脚本与影响范围。
