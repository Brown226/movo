import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";

import { PythonWorkerPool, BOOTSTRAP, RESULT_PREFIX } from "../dist/index.mjs";
import { PYTHON_PATH, isPidAlive, waitUntil } from "./helpers.mjs";

test("Worker 跨调用保留变量（x = 42 -> print(x) 输出 42）", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  t.after(() => pool.dispose());

  const r1 = await pool.run({ key: "persist", code: "x = 42" });
  assert.equal(r1.ok, true, r1.error);
  assert.equal(r1.worker_reset, false);

  const r2 = await pool.run({ key: "persist", code: "print(x)" });
  assert.equal(r2.ok, true, r2.error);
  assert.equal(r2.stdout, "42\n");
  assert.equal(r2.workerPid, r1.workerPid, "同一 key 应复用同一 Python 进程");
});

test("中文与 emoji 输出不乱码，多行 print 正常聚合且 stdout 仅一行协议行", async (t) => {
  // 直接 spawn 底层 Worker 验证原始 stdout 协议行形态。
  const child = spawn(
    PYTHON_PATH,
    ["-I", "-B", "-X", "utf8", "-u", "-c", BOOTSTRAP],
    {
      windowsHide: true,
      stdio: ["pipe", "pipe", "pipe"],
      env: {
        ...process.env,
        PYTHONIOENCODING: "utf-8",
        PYTHONUTF8: "1",
        PYTHONDONTWRITEBYTECODE: "1",
        ENG_PARENT_PID: String(process.pid),
      },
    },
  );
  t.after(() => {
    if (child.exitCode === null) child.kill("SIGKILL");
  });

  let rawStdout = "";
  let rawStderr = "";
  child.stdout.setEncoding("utf8");
  child.stderr.setEncoding("utf8");
  child.stdout.on("data", (c) => (rawStdout += c));
  child.stderr.on("data", (c) => (rawStderr += c));

  const send = (obj) => child.stdin.write(JSON.stringify(obj) + "\n");
  send({ id: "p1", type: "ping" });
  await waitUntil(() => rawStdout.includes("ENG_RESULT"), 10_000, 30);
  const before = rawStdout.split(/\r?\n/).filter(Boolean).length;

  send({ id: "r1", type: "run", code: 'print("中文设计值：梁截面 300×600\\n第二行：钢筋 HRB400 🧪🚀")' });
  send({ id: "r2", type: "run", code: 'print("A" * 300000)' });

  const done = await waitUntil(
    () => rawStdout.split(/\r?\n/).filter((l) => l.includes('"r2"')).length >= 1,
    15_000,
    50,
  );
  assert.equal(done, true, `worker 未返回两行结果，stderr=${rawStderr}`);

  child.stdin.end();
  await new Promise((resolve) => child.once("exit", resolve));

  const lines = rawStdout.split(/\r?\n/).filter(Boolean);
  assert.equal(before, 1, "ping 只应输出一行协议结果");
  assert.equal(lines.length, 3, "ping + 2 次 run 总共恰好 3 行协议输出，无杂散行");
  for (const line of lines) {
    assert.ok(line.startsWith(RESULT_PREFIX), "每行必须以哨兵前缀开头");
    const parsed = JSON.parse(line.slice(RESULT_PREFIX.length));
    assert.equal(parsed.ok, true);
  }
  const r1Line = lines.find((l) => JSON.parse(l.slice(RESULT_PREFIX.length)).id === "r1");
  const r2Line = lines.find((l) => JSON.parse(l.slice(RESULT_PREFIX.length)).id === "r2");
  const r1 = JSON.parse(r1Line.slice(RESULT_PREFIX.length));
  const r2 = JSON.parse(r2Line.slice(RESULT_PREFIX.length));

  assert.equal(r1.stdout, "中文设计值：梁截面 300×600\n第二行：钢筋 HRB400 🧪🚀\n");
  assert.equal(r1.worker_reset, false);
  assert.ok(r1Line.length > 0);

  assert.ok(r2.stdout.length >= 256 * 1024 && r2.stdout.length < 256 * 1024 + 200, `截断后长度=${r2.stdout.length}`);
  assert.ok(r2.stdout.includes("256 KB") && r2.stdout.includes("已截断"), "截断提示缺失");
  assert.ok(r2Line.indexOf("\n") === -1, "协议行内不得出现换行符");
});

test("256 KB 截断下 pool.run 不卡死且结果完整", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  t.after(() => pool.dispose());
  const res = await pool.run({ key: "cap", code: 'print("甲" * 400000)' });
  assert.equal(res.ok, true, res.error);
  assert.ok(res.stdout.startsWith("甲".repeat(1000)));
  assert.ok(res.stdout.length < 256 * 1024 + 200, `stdout 超长：${res.stdout.length}`);
  assert.ok(res.stdout.includes("已截断"));
});

test("exit() 与 sys.exit() 不杀掉 Worker，变量保留", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  t.after(() => pool.dispose());

  const r0 = await pool.run({ key: "sys-exit", code: "val = 'still-here'\nexit()" });
  assert.equal(r0.ok, false);
  assert.equal(r0.worker_reset, false);
  assert.ok(r0.error.includes("exit"), r0.error);

  const r1 = await pool.run({ key: "sys-exit", code: "import sys\nsys.exit(7)" });
  assert.equal(r1.ok, false);
  assert.equal(r1.worker_reset, false);
  assert.ok(r1.error.includes("7"));

  const r2 = await pool.run({ key: "sys-exit", code: "print(val)" });
  assert.equal(r2.ok, true, r2.error);
  assert.equal(r2.stdout, "still-here\n");
  assert.equal(r2.workerPid, r0.workerPid, "exit() 不应导致 Worker 重启");
});

test("超时（死循环 1500ms）：预算+5s 内返回 worker_reset=true，下一次 run 正常且变量已重置", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  t.after(() => pool.dispose());

  const init = await pool.run({ key: "timeout", code: "stale_var = 12345" });
  assert.equal(init.ok, true);

  const t0 = Date.now();
  const rTimeout = await pool.run({ key: "timeout", code: "while True: pass", timeoutMs: 1500 });
  const elapsed = Date.now() - t0;

  assert.equal(rTimeout.ok, false);
  assert.equal(rTimeout.worker_reset, true, "超时必须返回 worker_reset=true");
  assert.ok(
    rTimeout.error.includes("执行超时或中断，Python 进程已重启，此前定义的变量和临时内存状态已丢失，请重新初始化必要数据后重试。"),
    `超时提示不符：${rTimeout.error}`,
  );
  assert.ok(elapsed <= 1500 + 5000, `超时返回耗时 ${elapsed}ms 超过预算`);

  const rAfter = await pool.run({ key: "timeout", code: 'print("x" in globals(), "新进程OK")' });
  assert.equal(rAfter.ok, true, rAfter.error);
  assert.equal(rAfter.stdout.trim(), "False 新进程OK", "重启后旧变量不应存在");
  assert.notEqual(rAfter.workerPid, init.workerPid, "重启后 workerPid 应变化");
});

test("顽固死循环（吞掉异常）在 interrupt 宽限后被 SIGKILL 强杀重置", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH, interruptGraceMs: 600 });
  t.after(() => pool.dispose());

  const t0 = Date.now();
  const res = await pool.run({
    key: "stubborn",
    code: "while True:\n  try:\n    pass\n  except BaseException:\n    pass\n",
    timeoutMs: 800,
  });
  const elapsed = Date.now() - t0;
  assert.equal(res.ok, false);
  assert.equal(res.worker_reset, true);
  assert.ok(elapsed < 800 + 600 + 4000, `顽固循环强杀超时：${elapsed}ms`);
  assert.ok(isPidAlive(res.workerPid) === false, "强杀后原 worker PID 应已退出");
});

test("同 key 严格 FIFO 串行执行，不同 key 可并行", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  t.after(() => pool.dispose());

  const p1 = pool.run({
    key: "serial",
    code: 'import time\norder = ["first-start"]\ntime.sleep(0.5)\norder.append("first-end")',
  });
  const p2 = pool.run({
    key: "serial",
    code: 'order.append("second-start")\nprint("|".join(order))',
  });
  const [r1, r2] = await Promise.all([p1, p2]);
  assert.equal(r1.ok, true, r1.error);
  assert.equal(r2.ok, true, r2.error);
  assert.equal(r2.stdout.trim(), "first-start|first-end|second-start", "同 key 两个脚本发生交错！");

  // 先预热两个不同 key 的 worker（排除冷启动 spawn 开销），再计时比较并行度。
  await Promise.all([
    pool.run({ key: "par-a", code: "pass" }),
    pool.run({ key: "par-b", code: "pass" }),
  ]);
  const t0 = Date.now();
  await Promise.all([
    pool.run({ key: "par-a", code: "import time\ntime.sleep(0.5)" }),
    pool.run({ key: "par-b", code: "import time\ntime.sleep(0.5)" }),
  ]);
  const parallelElapsed = Date.now() - t0;
  assert.ok(parallelElapsed < 950, `不同 key 应并行执行（实际 ${parallelElapsed}ms）`);
});

test("全局最大活跃 Worker 数限制生效（maxWorkers=2）", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH, maxWorkers: 2 });
  t.after(() => pool.dispose());

  const codes = Array.from({ length: 4 }, (_, i) =>
    [
      "import time, json",
      "s = time.time()",
      "time.sleep(0.35)",
      "e = time.time()",
      "print(json.dumps({'s': s, 'e': e}))",
    ].join("\n"),
  );
  const results = await Promise.all(codes.map((code, i) => pool.run({ key: `slot-${i}`, code })));
  const intervals = results.map((r) => {
    assert.equal(r.ok, true, r.error);
    const line = r.stdout.trim().split(/\n/).pop();
    return JSON.parse(line);
  });

  let maxOverlap = 0;
  for (let i = 0; i < intervals.length; i++) {
    const overlap = intervals.filter((x) => x.s < intervals[i].e && x.e > intervals[i].s).length;
    maxOverlap = Math.max(maxOverlap, overlap);
  }
  assert.ok(maxOverlap <= 2, `同时重叠执行数 ${maxOverlap} 超过 maxWorkers=2`);
});

test("空闲超时 LRU 自动回收 Worker 进程", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH, idleTimeoutMs: 300 });
  t.after(() => pool.dispose());

  const r = await pool.run({ key: "idle", code: "print(1)" });
  assert.equal(r.ok, true);
  const pid = r.workerPid;
  const gone = await waitUntil(() => !isPidAlive(pid), 4_000, 100);
  assert.equal(gone, true, "空闲 Worker 未被自动回收");
  assert.equal(pool.listWorkerPids().length, 0);
});

test("指定内置解释器不存在时返回明确中文错误且不残留进程", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: "C:\\no-such-dir-huashu\\python.exe" });
  t.after(() => pool.dispose());
  const r = await pool.run({ key: "bad", code: "print(1)" });
  assert.equal(r.ok, false);
  assert.ok(r.error.includes("未找到指定的内置 Python 解释器"), r.error);
  assert.equal(pool.listWorkerPids().length, 0);
});

test("dispose() 后所有 worker 子进程均已退出（含正在死循环的 worker）", async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  // 起两个空闲 worker + 一个死循环 worker
  const r1 = await pool.run({ key: "k1", code: "print(1)" });
  const r2 = await pool.run({ key: "k2", code: "print(2)" });
  const busyPromise = pool.run({ key: "k3", code: "while True: pass", timeoutMs: 60_000 });
  const startedBusy = await waitUntil(() => pool.listWorkerPids().length >= 3, 10_000, 50);
  assert.equal(startedBusy, true);
  const pids = pool.listWorkerPids();
  assert.ok(pids.length >= 3);

  await pool.dispose();
  void busyPromise; // busy 调用在 dispose 中被唤醒并返回结果，不再悬挂。

  for (const pid of [...pids, r1.workerPid, r2.workerPid]) {
    assert.equal(isPidAlive(pid), false, `dispose 后仍有 Python 进程存活：PID ${pid}`);
  }
  const rAfterDispose = await pool.run({ key: "k1", code: "print(1)" });
  assert.equal(rAfterDispose.ok, false);
});

test("Windows Job Object 连坐回收：Worker 退出后其 subprocess 孙进程也被系统清理", { skip: process.platform !== "win32" }, async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  t.after(() => pool.dispose());

  const r = await pool.run({
    key: "job-tree",
    code: [
      "import subprocess, sys",
      "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])",
      "print('GRANDCHILD_PID=' + str(child.pid))",
    ].join("\n"),
  });
  assert.equal(r.ok, true, r.error);
  const match = r.stdout.match(/GRANDCHILD_PID=(\d+)/);
  assert.ok(match, `未取到孙进程 PID：${r.stdout}`);
  const grandchildPid = Number(match[1]);
  assert.equal(isPidAlive(grandchildPid), true, "孙进程应在运行中");

  await pool.dispose();
  const gone = await waitUntil(() => !isPidAlive(grandchildPid), 4_000, 100);
  assert.equal(gone, true, `Python Worker 退出后孙进程 ${grandchildPid} 残留（Job Object 未生效）`);
});
