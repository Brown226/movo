/**
 * 本地工程技能 / API 目录根目录解析。
 *
 * 移植自 Reactor `skills/builtin-skills.ts`，去掉打包态外部注入耦合：
 * 优先使用 `setEngineeringSkillsRoot` 注入值或 `ENGINEERING_SKILLS_DIR` 环境变量，
 * 否则在包内 `skills/` 目录（含 8 份 `api.catalog.json`）中查找。
 */

import { existsSync } from "node:fs";
import { readdir } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));

let injectedRoot: string | undefined;

export function setEngineeringSkillsRoot(root: string | undefined): void {
  injectedRoot = root?.trim() || undefined;
}

export function builtinEngineeringSkillsRoot(): string {
  if (injectedRoot) return injectedRoot;
  const fromEnv = process.env.ENGINEERING_SKILLS_DIR?.trim() || process.env.ENGINEERING_SKILLS_ROOT?.trim();
  if (fromEnv) return fromEnv;

  // 源码态 HERE = <pkg>/src/skills；打包态 HERE = <pkg>/dist 或 runtime-host generated 目录。
  const candidates = [
    join(HERE, "..", "..", "skills"),
    join(HERE, "..", "skills"),
    join(HERE, "skills"),
  ];
  for (const candidate of candidates) {
    if (existsSync(candidate)) return candidate;
  }
  return candidates[0]!;
}

export interface BuiltinSkillSummary {
  dir: string;
  path: string;
  skillFile: string;
}

export async function listBuiltinEngineeringSkills(): Promise<BuiltinSkillSummary[]> {
  const root = builtinEngineeringSkillsRoot();
  let entries: { name: string; isDirectory: () => boolean }[];
  try {
    entries = await readdir(root, { withFileTypes: true });
  } catch {
    return [];
  }

  const result: BuiltinSkillSummary[] = [];
  for (const entry of entries) {
    if (!entry.isDirectory() || entry.name.startsWith(".")) continue;
    const path = join(root, entry.name);
    result.push({ dir: entry.name, path, skillFile: join(path, "SKILL.md") });
  }
  result.sort((a, b) => a.dir.localeCompare(b.dir));
  return result;
}

export async function getBuiltinEngineeringSkill(
  dir: string,
): Promise<BuiltinSkillSummary | undefined> {
  const all = await listBuiltinEngineeringSkills();
  return all.find((item) => item.dir === dir);
}
