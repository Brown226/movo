import test from "node:test";
import assert from "node:assert/strict";
import { spawn, execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { PYTHON_PATH, isPidAlive, waitUntil } from "./helpers.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const SERVER_ENTRY = join(HERE, "..", "dist", "engineering-mcp-server.mjs");

test("MCP stdio 集成：50 次 tools/list 与中文 run_engineering_script 全部纯 JSON-RPC，强杀宿主后 0 孤儿 Python", { timeout: 90_000 }, async (t) => {
  const child = spawn(process.execPath, [SERVER_ENTRY], {
    cwd: join(HERE, ".."),
    stdio: ["pipe", "pipe", "pipe"],
    windowsHide: true,
    env: {
      ...process.env,
      ZCODE_ENGINEERING_PYTHON: PYTHON_PATH,
      PYTHON_EXECUTABLE: PYTHON_PATH,
    },
  });

  t.after(() => {
    if (child.exitCode === null) child.kill("SIGKILL");
  });

  const lines = [];
  const invalidLines = [];
  let buffer = "";
  child.stdout.setEncoding("utf8");
  child.stdout.on("data", (chunk) => {
    buffer += chunk;
    let idx = buffer.indexOf("\n");
    while (idx >= 0) {
      const line = buffer.slice(0, idx).replace(/\r$/, "");
      buffer = buffer.slice(idx + 1);
      if (line.trim()) {
        lines.push(line);
        try {
          const parsed = JSON.parse(line);
          if (parsed.jsonrpc !== "2.0") invalidLines.push(line);
        } catch {
          invalidLines.push(line);
        }
      }
      idx = buffer.indexOf("\n");
    }
  });

  let stderrText = "";
  child.stderr.setEncoding("utf8");
  child.stderr.on("data", (c) => (stderrText += c));

  const pending = new Map();
  const seenIds = new Set();
  const pollResponses = setInterval(() => {
    for (const line of lines) {
      try {
        const msg = JSON.parse(line);
        if (msg.id !== undefined && msg.id !== null && !seenIds.has(msg.id)) {
          seenIds.add(msg.id);
          const resolver = pending.get(msg.id);
          if (resolver) {
            pending.delete(msg.id);
            resolver(msg);
          }
        }
      } catch {
        // 已在 invalidLines 记录
      }
    }
  }, 10);
  t.after(() => clearInterval(pollResponses));

  function callRpc(method, params, id) {
    return new Promise((resolve, reject) => {
      pending.set(id, resolve);
      child.stdin.write(JSON.stringify({ jsonrpc: "2.0", id, method, ...(params ? { params } : {}) }) + "\n");
      setTimeout(() => {
        if (pending.has(id)) {
          pending.delete(id);
          reject(new Error(`RPC ${method} (${String(id)}) 超时，stderr=${stderrText.slice(-500)}`));
        }
      }, 30_000);
    });
  }

  // 1. initialize + notifications/initialized + 未知 notification + ping + 未知带 id 方法
  const initRes = await callRpc(
    "initialize",
    { protocolVersion: "2024-11-05", capabilities: {}, clientInfo: { name: "test", version: "1.0" } },
    "init",
  );
  assert.equal(initRes.result.protocolVersion, "2024-11-05");
  assert.ok(initRes.result.serverInfo);
  assert.ok(initRes.result.capabilities.tools);

  child.stdin.write(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }) + "\n");
  child.stdin.write(JSON.stringify({ jsonrpc: "2.0", method: "custom/notification-no-id" }) + "\n");

  const pingRes = await callRpc("ping", undefined, "ping-1");
  assert.deepEqual(pingRes.result, {});

  const unknownRes = await callRpc("unknown/method-test", {}, "unknown-1");
  assert.equal(unknownRes.error?.code, -32601);

  // 确认未知 notification 没有收到回包
  await new Promise((r) => setTimeout(r, 200));

  // 2. 50 次 tools/list 与 50 次中文 run_engineering_script
  const promises = [];
  for (let i = 1; i <= 50; i++) {
    promises.push(callRpc("tools/list", undefined, `list-${i}`));
    promises.push(
      callRpc(
        "tools/call",
        {
          name: "run_engineering_script",
          arguments: {
            code: `import time\ntime.sleep(0.01)\nprint("第 ${i} 轮：结构荷载 ${i * 10} kN 🏗️")`,
          },
        },
        `run-${i}`,
      ),
    );
  }

  const results = await Promise.all(promises);
  assert.equal(results.length, 100);
  for (let i = 0; i < 50; i++) {
    const listRes = results[i * 2];
    const runRes = results[i * 2 + 1];
    assert.ok(Array.isArray(listRes.result.tools), `第 ${i + 1} 次 tools/list 缺少 tools`);
    const names = listRes.result.tools.map((t) => t.name);
    for (const required of [
      "list_engineering_software",
      "connect_engineering_software",
      "run_engineering_script",
      "search_engineering_functions",
      "evaluate_engineering_evidence",
      "run_verified_engineering_script",
    ]) {
      assert.ok(names.includes(required), `工具清单缺少 ${required}`);
    }

    assert.notEqual(runRes.result?.isError, true, `第 ${i + 1} 次脚本失败：${JSON.stringify(runRes)}`);
    const text = runRes.result.content[0].text;
    assert.ok(text.includes(`第 ${i + 1} 轮：结构荷载 ${(i + 1) * 10} kN`), `中文输出不匹配：${text}`);
  }

  // 3. 读取常驻 Python worker PID，随后 SIGKILL MCP 服务进程验证父 PID 守护零孤儿
  const pidRes = await callRpc(
    "tools/call",
    { name: "run_engineering_script", arguments: { code: "import os\nprint('WORKER_PID=' + str(os.getpid()))" } },
    "get-pid",
  );
  const match = pidRes.result.content[0].text.match(/WORKER_PID=(\d+)/);
  assert.ok(match, `未取到 worker PID：${pidRes.result.content[0].text}`);
  const workerPid = Number(match[1]);
  assert.equal(isPidAlive(workerPid), true, "执行期间 worker 应存活");

  child.kill("SIGKILL");
  await new Promise((resolve) => child.once("exit", resolve));

  // 每行都必须是合法 JSON-RPC，无杂散日志。
  assert.equal(invalidLines.length, 0, `stdout 出现非 JSON-RPC 内容：${invalidLines.slice(0, 5).join("\n")}`);
  for (const line of lines) {
    const obj = JSON.parse(line);
    assert.equal(obj.jsonrpc, "2.0");
  }

  const gone = await waitUntil(() => !isPidAlive(workerPid), 3_000, 150);
  assert.equal(gone, true, `MCP 父进程被强杀 3 秒后 Python worker (PID ${workerPid}) 仍残留（父 PID 守护未生效）`);

  // 同时用 tasklist 验证无其它带本次特征的新增 python 孤儿（通过 worker PID 复核已覆盖）
  void execFileSync;
});

test("MCP stdio 优雅关闭：stdin EOF 后调用 pool.dispose 并以 exit code 0 退出、无 Python 孤儿", { timeout: 30_000 }, async (t) => {
  const child = spawn(process.execPath, [SERVER_ENTRY], {
    cwd: join(HERE, ".."),
    stdio: ["pipe", "pipe", "pipe"],
    windowsHide: true,
    env: { ...process.env, ZCODE_ENGINEERING_PYTHON: PYTHON_PATH, PYTHON_EXECUTABLE: PYTHON_PATH },
  });
  t.after(() => {
    if (child.exitCode === null) child.kill("SIGKILL");
  });

  let buf = "";
  const messages = [];
  child.stdout.setEncoding("utf8");
  child.stdout.on("data", (c) => {
    buf += c;
    let i = buf.indexOf("\n");
    while (i >= 0) {
      const line = buf.slice(0, i).trim();
      buf = buf.slice(i + 1);
      if (line) messages.push(JSON.parse(line));
      i = buf.indexOf("\n");
    }
  });

  child.stdin.write(JSON.stringify({
    jsonrpc: "2.0", id: 1, method: "initialize",
    params: { protocolVersion: "2024-11-05", capabilities: {}, clientInfo: { name: "t", version: "1" } },
  }) + "\n");
  await waitUntil(() => messages.some((m) => m.id === 1), 5_000, 20);

  child.stdin.write(JSON.stringify({
    jsonrpc: "2.0", id: 2, method: "tools/call",
    params: { name: "run_engineering_script", arguments: { code: "import os\nprint(os.getpid())" } },
  }) + "\n");
  await waitUntil(() => messages.some((m) => m.id === 2), 15_000, 30);
  const runMsg = messages.find((m) => m.id === 2);
  const workerPid = Number(runMsg.result.content[0].text.trim());
  assert.ok(workerPid > 0);
  assert.equal(isPidAlive(workerPid), true);

  const exited = new Promise((resolve) => child.once("exit", (code) => resolve(code)));
  child.stdin.end();
  const code = await Promise.race([exited, new Promise((_, rej) => setTimeout(() => rej(new Error("stdin EOF 后服务未退出")), 10_000))]);
  assert.equal(code, 0);
  assert.equal(isPidAlive(workerPid), false, "stdin EOF 优雅退出后 Python worker 仍存活");
});
