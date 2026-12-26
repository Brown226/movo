#!/usr/bin/env node
/**
 * 工程 MCP stdio 服务可执行入口（esbuild 打包入口）。
 * 可用环境变量：
 *   PYTHON_RUNTIME_DIR        便携 Python 运行时目录（内含 python.exe）
 *   PYTHON_EXECUTABLE         开发测试用 Python 解释器路径
 *   ZCODE_ENGINEERING_PYTHON  兼容旧变量：Python 解释器路径
 *   ENGINEERING_PERMISSION_MODE / ZCODE_ENGINEERING_PERMISSION_MODE  ask | auto | full
 *   ENGINEERING_ASSUME_YES    默认开启；设 0 关闭自动确认
 */
import { startEngineeringMcpServer } from "./mcp-server.js";

startEngineeringMcpServer();
