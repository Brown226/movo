import { existsSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { createServer } from "node:http";

export const PYTHON_PATH = (() => {
  const preferred = "C:\\Program Files\\Python313\\python.exe";
  if (existsSync(preferred)) return preferred;
  return process.env.PYTHON_EXECUTABLE || "python";
})();

export function isPidAlive(pid) {
  if (!pid) return false;
  try {
    process.kill(pid, 0);
  } catch (error) {
    if (error && error.code === "ESRCH") return false;
  }
  // Windows 下再用 tasklist 二次确认，排除句柄未释放导致的误判。
  if (process.platform === "win32") {
    try {
      const out = execFileSync(
        "tasklist",
        ["/FI", `PID eq ${pid}`, "/NH", "/FO", "CSV"],
        { encoding: "utf8", windowsHide: true, timeout: 5_000 },
      );
      return out.includes(`,${pid},`) || out.includes(`, "${pid}",`) || out.includes(`,"${pid}",`);
    } catch {
      return false;
    }
  }
  return true;
}

export async function waitUntil(predicate, timeoutMs = 5_000, intervalMs = 100) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await predicate()) return true;
    await new Promise((r) => setTimeout(r, intervalMs));
  }
  return predicate();
}

const MOCK_TOOLS = [
  {
    name: "AddNumbers",
    description: "把两个数字相加并返回结果。",
    inputSchema: {
      type: "object",
      properties: {
        a: { type: "number", description: "加数 a" },
        b: { type: "number", description: "加数 b" },
      },
      required: ["a", "b"],
    },
  },
  {
    name: "GetModelSummary",
    description: "返回当前工程模型摘要。",
    inputSchema: { type: "object", properties: {}, required: [] },
  },
];

/**
 * 启动一个内存中的 Streamable HTTP MCP 服务，用于真实握手 / tools/list / tools/call 测试。
 * 支持返回 JSON 或 SSE（text/event-stream）两种响应形式。
 */
export async function startMockMcpServer(port = 0, options = {}) {
  const sse = options.sse === true;
  const calls = [];
  const server = createServer((req, res) => {
    if (req.method === "GET") {
      res.writeHead(405, { "content-type": "application/json" });
      res.end(JSON.stringify({ error: "GET SSE not supported in mock" }));
      return;
    }
    if (req.method !== "POST") {
      res.writeHead(405);
      res.end();
      return;
    }

    let body = "";
    req.setEncoding("utf8");
    req.on("data", (chunk) => {
      body += chunk;
    });
    req.on("end", () => {
      let msg;
      try {
        msg = JSON.parse(body);
      } catch {
        res.writeHead(400).end();
        return;
      }

      if ((msg.id === undefined || msg.id === null) && typeof msg.method === "string") {
        res.writeHead(202);
        res.end();
        return;
      }

      let result;
      switch (msg.method) {
        case "initialize":
          result = {
            protocolVersion: "2024-11-05",
            capabilities: { tools: {} },
            serverInfo: { name: "mock-engineering", version: "1.0.0" },
          };
          break;
        case "ping":
          result = {};
          break;
        case "tools/list":
          result = { tools: MOCK_TOOLS };
          break;
        case "tools/call": {
          const name = msg.params?.name;
          const args = msg.params?.arguments ?? {};
          calls.push({ name, args });
          if (name === "AddNumbers") {
            const sum = Number(args.a) + Number(args.b);
            result = { content: [{ type: "text", text: String(sum) }] };
          } else if (name === "GetModelSummary") {
            result = { content: [{ type: "text", text: "梁:3 柱:2 中文模型摘要" }] };
          } else {
            result = {
              content: [{ type: "text", text: `未知工具 ${name}` }],
              isError: true,
            };
          }
          break;
        }
        default:
          result = null;
      }

      const rpc = msg.method === undefined
        ? { jsonrpc: "2.0", id: msg.id ?? null, error: { code: -32601, message: "method not found" } }
        : { jsonrpc: "2.0", id: msg.id ?? null, result };

      const payload = JSON.stringify(rpc);
      if (sse) {
        res.writeHead(200, {
          "content-type": "text/event-stream",
          "cache-control": "no-cache",
          connection: "keep-alive",
          "mcp-session-id": "mock-sse-session",
        });
        res.end(`event: message\ndata: ${payload}\n\n`);
      } else {
        res.writeHead(200, {
          "content-type": "application/json",
          "mcp-session-id": "mock-json-session",
        });
        res.end(payload);
      }
    });
  });

  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, "127.0.0.1", () => resolve());
  });

  const address = server.address();
  return {
    server,
    port: address.port,
    calls,
    async close() {
      if (typeof server.closeAllConnections === "function") server.closeAllConnections();
      await new Promise((resolve) => server.close(() => resolve()));
    },
  };
}

/** 找到指定范围内当前空闲的 TCP 端口。 */
export async function findFreePort(preferred) {
  return new Promise((resolve, reject) => {
    const srv = createServer();
    srv.once("error", reject);
    srv.listen(preferred ?? 0, "127.0.0.1", () => {
      const p = srv.address().port;
      srv.close(() => resolve(p));
    });
  });
}
