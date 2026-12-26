/**
 * 最小 Node 环境类型垫片。
 *
 * 本包刻意不引入 `@types/node` 依赖（devDependencies 只保留 typescript 与 esbuild），
 * 通过这里的声明让 `tsc --noEmit` 在零额外类型包的前提下完成语法与内部类型检查。
 */

declare const process: any;
declare const console: { error: (...args: any[]) => void; warn: (...args: any[]) => void };

declare function setTimeout(callback: (...args: any[]) => void, ms?: number, ...args: any[]): any;
declare function clearTimeout(timer: any): void;
declare function setInterval(callback: (...args: any[]) => void, ms?: number, ...args: any[]): any;
declare function clearInterval(timer: any): void;

interface ImportMeta {
  url: string;
}

declare class URL {
  constructor(input: string, base?: string);
  port: string;
  protocol: string;
  hostname: string;
  pathname: string;
  toString(): string;
}

declare class AbortController {
  signal: any;
  abort(): void;
}

declare function fetch(url: string, init?: any): Promise<{ ok: boolean; status: number; text(): Promise<string>; json(): Promise<any> }>;

declare namespace NodeJS {
  type Platform = "aix" | "android" | "darwin" | "freebsd" | "haiku" | "linux" | "openbsd" | "sunos" | "win32" | "cygwin" | "netbsd" | string;
  type Timeout = any;
}

declare module "node:child_process" {
  export type ChildProcess = any;
  export type ChildProcessWithoutNullStreams = any;
  export const spawn: any;
  export const execFile: any;
  export const spawnSync: any;
  export const execFileSync: any;
}

declare module "node:fs" {
  export const existsSync: any;
  export const readdirSync: any;
  export const readFileSync: any;
  export const writeFileSync: any;
  export const mkdirSync: any;
  export const statSync: any;
}

declare module "node:fs/promises" {
  export const mkdtemp: any;
  export const rm: any;
  export const writeFile: any;
  export const readFile: any;
  export const mkdir: any;
  export const copyFile: any;
  export const readdir: any;
  export const stat: any;
}

declare module "node:os" {
  export const tmpdir: any;
  export const homedir: any;
}

declare module "node:path" {
  export const join: any;
  export const dirname: any;
  export const resolve: any;
  export const basename: any;
}

declare module "node:crypto" {
  export const createHash: any;
  export const randomUUID: any;
}

declare module "node:readline" {
  export const createInterface: any;
}

declare module "node:net" {
  export const createConnection: any;
  export const createServer: any;
}

declare module "node:url" {
  export const fileURLToPath: any;
  export const pathToFileURL: any;
}
