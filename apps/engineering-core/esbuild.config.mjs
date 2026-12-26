/**
 * esbuild 构建脚本：
 *   1. 主产物（stdio MCP 服务端，单文件 bundle）：
 *      - <repo>/services/chat-api/dsh/runtime-host/src/engineering/generated/engineering-mcp-server.mjs
 *      - <pkg>/dist/engineering-mcp-server.mjs（本地独立测试副本）
 *   2. 库产物（方便 node:test 直接 import 源码模块 API）：
 *      - <pkg>/dist/index.mjs
 *
 * `@modelcontextprotocol/sdk` 保持 external，运行时从宿主 node_modules 解析。
 * stdout 严禁出现任何非协议内容，这里额外用 `pure` 剥掉潜在的 console.log 调用。
 */

import { build } from "esbuild";
import { copyFileSync, mkdirSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const pkgRoot = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(pkgRoot, "..", "..");

const banner = {
  js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);",
};

const common = {
  bundle: true,
  platform: "node",
  format: "esm",
  target: "node24",
  banner,
  // 默认完全自包含（SDK 打进单文件，在 runtime-host 任意部署目录下均可独立运行，不依赖宿主 node_modules 解析）
  external: [],
  pure: ["console.log"],
  legalComments: "none",
  sourcemap: false,
  logLevel: "info",
};

const localServerPath = join(pkgRoot, "dist", "engineering-mcp-server.mjs");
const hostGeneratedDir = join(
  repoRoot,
  "services",
  "chat-api",
  "dsh",
  "runtime-host",
  "src",
  "engineering",
  "generated",
);
const hostServerPath = join(hostGeneratedDir, "engineering-mcp-server.mjs");

await build({
  ...common,
  entryPoints: [join(pkgRoot, "src", "mcp-server-main.ts")],
  outfile: localServerPath,
});

mkdirSync(hostGeneratedDir, { recursive: true });
copyFileSync(localServerPath, hostServerPath);

await build({
  ...common,
  external: ["@modelcontextprotocol/sdk", "@modelcontextprotocol/sdk/*"],
  entryPoints: [join(pkgRoot, "src", "index.ts")],
  outfile: join(pkgRoot, "dist", "index.mjs"),
});

const sizeKb = (p) => (statSync(p).size / 1024).toFixed(1);
process.stdout.write(
  `[engineering-core] built server bundle (${sizeKb(localServerPath)} KB) -> ${hostServerPath}\n`,
);
