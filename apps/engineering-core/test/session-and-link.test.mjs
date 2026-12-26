import test from "node:test";
import assert from "node:assert/strict";

import {
  pidToMcpPort,
  HttpMcpSession,
  openMcpSession,
  resolveMcpPortByPid,
  probeMcpInitialize,
  BimBaseLink,
  registerEngineeringLink,
  unregisterEngineeringLink,
  EngineeringExecutor,
  invokeEngineeringTool,
} from "../dist/index.mjs";
import { PYTHON_PATH, startMockMcpServer } from "./helpers.mjs";

test("pidToMcpPort 公式端口推导规则", () => {
  assert.equal(pidToMcpPort(12345), 12345);
  assert.equal(pidToMcpPort(70000), 7000);
  assert.equal(pidToMcpPort(123456), 1234);
  assert.equal(pidToMcpPort(65535), 65535);
  assert.equal(pidToMcpPort(65536), 6553);
});

test("HttpMcpSession 通过 @modelcontextprotocol/sdk 支持 JSON 与 SSE 两种 Streamable HTTP 响应", async (t) => {
  for (const sse of [false, true]) {
    const mock = await startMockMcpServer(0, { sse });
    try {
      const url = `http://127.0.0.1:${mock.port}/mcp`;
      const session = await HttpMcpSession.connect(url, { timeoutMs: 5_000 });
      try {
        const tools = await session.listTools();
        assert.ok(tools.some((tool) => tool.name === "AddNumbers"));

        const res = await session.callTool("AddNumbers", { a: 20, b: 22 }, 5_000);
        assert.equal(res.content[0].text, "42");
      } finally {
        await session.close();
      }

      const opened = await openMcpSession({ host: "127.0.0.1", port: mock.port, timeoutMs: 5_000 });
      assert.notEqual(typeof opened, "string");
      const openedTools = await opened.listTools();
      assert.equal(openedTools.length, 2);
      await opened.close();
    } finally {
      await mock.close();
    }
  }
});

test("连接不通时 openMcpSession 返回中文错误字符串而不抛异常", async () => {
  const closedPort = await new Promise((resolve) => {
    import("node:net").then(({ createServer }) => {
      const s = createServer();
      s.listen(0, "127.0.0.1", () => {
        const p = s.address().port;
        s.close(() => resolve(p));
      });
    });
  });
  const res = await openMcpSession({ host: "127.0.0.1", port: closedPort, timeoutMs: 1_500 });
  assert.equal(typeof res, "string");
});

test("resolveMcpPortByPid：PID 公式端口优先，失败时回退 TCP 监听端口反查", async (t) => {
  // 1) 公式端口优先：端口 P 的监听者并不是名为 PID=P 的进程，但只要公式端口本身可完成 initialize 即命中。
  const mockFormula = await startMockMcpServer(0);
  t.after(() => mockFormula.close());
  const portViaFormula = await resolveMcpPortByPid(mockFormula.port, { handshakeTimeoutMs: 2_000 });
  assert.equal(portViaFormula, mockFormula.port);
  await mockFormula.close();

  // 2) 公式端口不通时回退监听端口反查：选择公式端口未监听的 pid（当前测试进程 process.pid）。
  const pidFormulaPort = pidToMcpPort(process.pid);
  const mockFallback = await startMockMcpServer(0);
  t.after(() => mockFallback.close());
  assert.notEqual(mockFallback.port, pidFormulaPort);

  const fallbackPort = await resolveMcpPortByPid(process.pid, { handshakeTimeoutMs: 2_000 });
  assert.equal(fallbackPort, mockFallback.port, "监听端口反查未找到本进程上的 MCP 端口");

  assert.equal(await probeMcpInitialize(mockFallback.port, "127.0.0.1", 1_500), true);
});

test("端到端：BimBaseLink 连本地 HTTP MCP -> Python 注入桩通过宿主桥调用真实 MCP 工具", { timeout: 45_000 }, async (t) => {
  const mock = await startMockMcpServer(0);
  t.after(() => mock.close());

  class LocalMockLink extends BimBaseLink {
    constructor() {
      super({ serverName: "mockpkpm", productName: "MockPKPM", host: "127.0.0.1" });
    }
    async startMcpServer() {
      return mock.port;
    }
  }

  const link = new LocalMockLink();
  t.after(() => {
    unregisterEngineeringLink("mockpkpm");
    link.disconnect();
  });

  registerEngineeringLink("mockpkpm", link);

  const poolOpts = { pythonPath: PYTHON_PATH };
  const { PythonWorkerPool } = await import("../dist/index.mjs");
  const pool = new PythonWorkerPool(poolOpts);
  t.after(() => pool.dispose());
  const executor = new EngineeringExecutor({ pool });

  const connectResult = await invokeEngineeringTool(
    { name: "connect_engineering_software", args: { server: "mockpkpm" } },
    { executor, mode: "full" },
  );
  assert.equal(connectResult.ok, true, connectResult.content);

  // 注入函数桩调用：Python 里直接调用 AddNumbers(a=..., b=...) -> 宿主桥 -> HTTP MCP session.callTool
  const runResult = await invokeEngineeringTool(
    {
      name: "run_engineering_script",
      args: {
        server: "mockpkpm",
        code: 'r = AddNumbers(a=19, b=23)\nprint("SUM=" + r["content"][0]["text"])',
        sessionId: "e2e-mcp",
      },
    },
    { executor, mode: "full" },
  );
  assert.equal(runResult.ok, true, runResult.content);
  assert.ok(runResult.content.includes("SUM=42"), runResult.content);
  assert.ok(mock.calls.some((c) => c.name === "AddNumbers" && c.args.a === 19 && c.args.b === 23));

  // search_engineering_functions 在已连接 server 上正常工作
  const searchRes = await invokeEngineeringTool(
    { name: "search_engineering_functions", args: { server: "mockpkpm", action: "GetDescription", funcNames: ["AddNumbers"] } },
    { executor, mode: "full" },
  );
  assert.equal(searchRes.ok, true);
  assert.ok(searchRes.content.includes("AddNumbers"));
});
