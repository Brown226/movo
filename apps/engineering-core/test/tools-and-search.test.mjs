import test from "node:test";
import assert from "node:assert/strict";

import {
  functionSearch,
  pidToMcpPort,
  ENGINEERING_TOOLS,
  invokeEngineeringTool,
  evaluateEvidence,
  preflightSpec,
  compactMessages,
  classifyTool,
  decidePermission,
  resolveApiCatalogPath,
  loadApiCatalogTools,
  listMcpTools,
  PythonWorkerPool,
  EngineeringExecutor,
} from "../dist/index.mjs";
import { PYTHON_PATH } from "./helpers.mjs";

test("function-search：GetDescription 查不到时明确结论不存在，不推荐改拼写重试", () => {
  const snapshot = {
    serverName: "demo",
    categories: ["建模"],
    functionsByCategory: { 建模: ["CreateBeam"] },
    dataStructures: [],
  };
  const functions = [
    { name: "CreateBeam", summary: "创建梁", parameters: [], returns: "str", definitions: {}, group: "建模" },
  ];
  const res = functionSearch(
    { action: "GetDescription", funcNames: ["CreatBeam_typo"] },
    { snapshot, functions },
  );
  assert.equal(res.ok, false);
  assert.ok(res.text.includes("不存在"), res.text);
  assert.ok(res.text.includes("不要改动拼写重试"), res.text);
  // 不得给出诱导改拼写重试的措辞
  assert.ok(!/建议.*拼写|请检查拼写|尝试.*相近|拼写可能/.test(res.text), res.text);
});

test("evaluate_engineering_evidence 与 determinism 规则一致（review 不自动通过）", () => {
  const verdict = evaluateEvidence(
    [
      { metric: "stress", operator: "between", limit: [0, 200] },
      { metric: "crack", operator: "review" },
    ],
    { stress: 120 },
  );
  assert.equal(verdict.passed, false);
  assert.equal(verdict.summary.passed, 1);
  assert.equal(verdict.summary.needsReview, 1);
});

function fullSpec(criteria) {
  return {
    schema_version: "1.0",
    analysis_type: "static",
    units: { length: "mm" },
    materials: [{ name: "C30" }],
    geometry: {},
    steps: ["load"],
    boundary_conditions: [],
    connections: [],
    loads: [],
    mesh: {},
    outputs: [],
    acceptance_criteria: criteria,
  };
}

test("evaluate_engineering_evidence / run_verified_engineering_script / list_engineering_software 工具", { timeout: 60_000 }, async (t) => {
  const pool = new PythonWorkerPool({ pythonPath: PYTHON_PATH });
  t.after(() => pool.dispose());
  const executor = new EngineeringExecutor({ pool });

  // 1. list_engineering_software 无参可用且不抛异常
  const listRes = await invokeEngineeringTool(
    { name: "list_engineering_software", args: {} },
    { executor, mode: "auto", approved: true },
  );
  assert.equal(listRes.ok, true, listRes.content.slice(0, 500));
  const parsedList = JSON.parse(listRes.content);
  assert.ok(Array.isArray(parsedList.software) && parsedList.software.length >= 10);
  assert.ok(parsedList.supported.includes("pkpmmcp"));

  // 2. evaluate_engineering_evidence 通过场景
  const evOk = await invokeEngineeringTool(
    {
      name: "evaluate_engineering_evidence",
      args: { criteria: [{ metric: "disp", operator: "approximately", limit: { target: 10, tolerance: 0.5 } }], evidence: { disp: 10.2 } },
    },
    { executor, mode: "full" },
  );
  assert.equal(evOk.ok, true);
  assert.ok(evOk.content.includes("通过"));

  // 3. run_verified_engineering_script（纯 Python 无 server）通过与不通过两条路径
  const spec = fullSpec([{ metric: "stiffness_ratio", operator: "between", limit: [0.8, 1.2] }]);
  const passRun = await invokeEngineeringTool(
    {
      name: "run_verified_engineering_script",
      args: { code: 'import json\nprint(json.dumps({"evidence":{"stiffness_ratio":1.05}}))', spec },
    },
    { executor, mode: "full" },
  );
  assert.equal(passRun.ok, true, passRun.content);

  const failRun = await invokeEngineeringTool(
    {
      name: "run_verified_engineering_script",
      args: { code: 'import json\nprint(json.dumps({"stiffness_ratio": 5.0}))', spec },
    },
    { executor, mode: "full" },
  );
  assert.equal(failRun.ok, false);
  assert.ok(failRun.content.includes("未通过") || failRun.content.includes("未经确认"));

  // 4. 预检缺项即停（不替用户补默认值）
  const preflight = preflightSpec({ schema_version: "1.0" });
  assert.equal(preflight.status, "FAIL");
  assert.ok(preflight.blocking.length >= 10);

  // 5. 权限判定：auto 模式下 run_engineering_script 需要确认，approved=true 放行
  const denied = await invokeEngineeringTool(
    { name: "run_engineering_script", args: { code: "print(1)" } },
    { executor, mode: "auto" },
  );
  assert.equal(denied.ok, false);
  assert.equal(denied.needsConfirmation, true);
  assert.equal(classifyTool("DeleteBeam"), "destructive");
  assert.equal(decidePermission({ toolName: "DeleteBeam" }, "full").allowed, false);

  // 6. MCP 工具 inputSchema 完整
  const mcpTools = listMcpTools();
  const runDef = mcpTools.find((t) => t.name === "run_engineering_script");
  assert.deepEqual(runDef.inputSchema.required, ["code"]);
  const listDef = mcpTools.find((t) => t.name === "list_engineering_software");
  assert.deepEqual(listDef.inputSchema.required, []);
  assert.equal(ENGINEERING_TOOLS.length, 7);
});

test("上下文压缩安全切点与内置 API 目录解析可用", async () => {
  const msgs = [
    { role: "user", content: "1" },
    { role: "ai", content: "", toolCalls: [{ id: "c1", name: "run" }] },
    { role: "tool", toolCallId: "c1", content: "res" },
    { role: "user", content: "2" },
    { role: "user", content: "3" },
    { role: "user", content: "4" },
  ];
  const compacted = await compactMessages(msgs, { tailKeep: 3 });
  assert.equal(compacted.changed, true);
  // 切点不能落在 tool_call 与 tool_result 之间
  assert.ok(compacted.messages.some((m) => m.role === "tool" && m.toolCallId === "c1") || compacted.compactedCount === 3);

  const catalogPath = resolveApiCatalogPath("sap2000");
  assert.ok(catalogPath, "应能在包内 skills 目录找到 SAP2000 api.catalog.json");
  const tools = await loadApiCatalogTools({ id: "sap2000", path: catalogPath });
  assert.ok(tools.length > 1000, `SAP2000 目录函数数异常：${tools.length}`);
});
