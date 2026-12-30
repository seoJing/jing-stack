// Shared by the installer and the standalone repo checks. Only read files and Git metadata.
import process from "node:process";
import console from "node:console";
import { spawnSync } from "node:child_process";
import { lstatSync, readFileSync } from "node:fs";
import { createHash } from "node:crypto";

export class Problem extends Error {}

export function git(args, allowed = [0], input) {
  const result = spawnSync(
    "git",
    ["--no-optional-locks", "-c", "core.fsmonitor=false", ...args],
    {
      encoding: "utf8",
      maxBuffer: 32 * 1024 * 1024,
      timeout: 20000,
      input,
      env: { ...process.env, GIT_TERMINAL_PROMPT: "0", GIT_NO_LAZY_FETCH: "1" },
    },
  );
  if (result.error || !allowed.includes(result.status))
    throw new Problem(
      "Git 확인 실패 · " + args[0] + " (기준과 작업 폴더를 확인하세요)",
    );
  return result;
}

export function requireRoot() {
  if (
    process.env.GIT_DIR ||
    process.env.GIT_WORK_TREE ||
    process.env.GIT_INDEX_FILE ||
    git(["rev-parse", "--is-inside-work-tree"]).stdout.trim() !== "true" ||
    git(["rev-parse", "--show-prefix"]).stdout.trim()
  )
    throw new Problem("Git 작업 트리 최상위 폴더에서 실행하세요.");
}

export function paths(args) {
  const data = git(args).stdout;
  if (data.includes("\uFFFD"))
    throw new Problem("UTF-8로 표현할 수 없는 Git 경로가 있습니다.");
  return data.split("\0").filter(Boolean);
}

// Do not resolve a directory link and then open a file outside the project.
export function stat(path) {
  const parts = path.split("/");
  if (
    !path ||
    path.includes("\\") ||
    parts.some((p) => ["", ".", "..", ".git"].includes(p))
  )
    throw new Problem("저장소 상대 경로가 필요합니다.");
  let current = ".";
  let info;
  for (const part of parts) {
    current += "/" + part;
    info = lstatSync(current, { throwIfNoEntry: false });
    if (!info) return undefined;
    if (info.isSymbolicLink())
      throw new Problem("연결된 경로를 읽지 않습니다 · " + path);
  }
  return info;
}

export function read(path) {
  const info = stat(path);
  if (!info?.isFile() || info.size > 2_000_000)
    throw new Problem("일반 파일을 확인하세요 · " + path);
  return readFileSync(path, "utf8");
}

export function digest(data) {
  return createHash("sha256").update(data).digest("hex");
}

function manifest(path) {
  const data = read(path);
  try {
    const value = JSON.parse(data.replace(/^\uFEFF/, ""));
    const record = (v) => v && typeof v === "object" && !Array.isArray(v);
    if (
      !record(value) ||
      !["scripts", ...dependencyKeys].every(
        (k) => value[k] === undefined || record(value[k]),
      ) ||
      Object.values(value.scripts ?? {}).some((s) => typeof s !== "string")
    )
      throw new Error();
    return value;
  } catch {
    throw new Problem("package.json 형식을 확인하세요 · " + path);
  }
}

const dependencyKeys = [
  "dependencies",
  "devDependencies",
  "peerDependencies",
  "optionalDependencies",
];
const frameworks = [
  "react",
  "react-dom",
  "next",
  "vinext",
  "vite",
  "vue",
  "nuxt",
  "svelte",
  "@sveltejs/kit",
  "@angular/core",
  "astro",
  "solid-js",
  "preact",
  "gatsby",
  "remix",
  "@remix-run/react",
  "@tanstack/react-router",
  "react-router",
  "react-router-dom",
  "lit",
  "webpack",
  "parcel",
];
const checks = [
  "lint",
  "typecheck",
  "type-check",
  "check:types",
  "test",
  "test:unit",
  "test:smoke",
  "test:coverage",
  "build",
  "build-storybook",
  "format:check",
];
const lockManagers = {
  "pnpm-lock.yaml": "pnpm",
  "package-lock.json": "npm",
  "npm-shrinkwrap.json": "npm",
  "yarn.lock": "yarn",
  "bun.lockb": "bun",
  "bun.lock": "bun",
};

function manager(root, warnings) {
  const locks = [
    ...new Set(
      Object.entries(lockManagers)
        .filter(([p]) => stat(p)?.isFile())
        .map(([, pm]) => pm),
    ),
  ];
  const field = root.packageManager;
  const declared =
    typeof field === "string" && /^(pnpm|yarn|npm|bun)@\d[\w.+-]*$/.test(field)
      ? field.split("@")[0]
      : null;
  if (
    (field !== undefined && !declared) ||
    locks.length > 1 ||
    (declared && locks.length && locks[0] !== declared)
  ) {
    warnings.push(
      "패키지 매니저 선언과 잠금 파일을 대조하세요. 자동 명령 제안을 보류합니다.",
    );
    return null;
  }
  if (!declared && !locks.length)
    warnings.push("패키지 매니저 미확인 · 팀 설치 문서를 확인하세요.");
  return declared || locks[0] || null;
}

// Intentionally narrow. Do not execute pnpm, plugins, or a project's JS config to discover packages.
function workspaceGlobs(root) {
  let patterns = root.workspaces?.packages ?? root.workspaces;
  if (stat("pnpm-workspace.yaml")?.isFile()) {
    const lines = read("pnpm-workspace.yaml").split(/\r?\n/);
    const index = lines.findIndex((line) => /^packages\s*:/.test(line));
    if (index !== -1) {
      const inline = lines[index]
        .replace(/^packages\s*:\s*/, "")
        .replace(/\s*#.*$/, "")
        .trim();
      let raw = [];
      if (inline) {
        if (!/^\[.*\]$/.test(inline)) return null;
        raw = inline.slice(1, -1).split(",");
      } else {
        for (const line of lines.slice(index + 1)) {
          if (!line.trim() || /^\s*#/.test(line)) continue;
          if (/^[^\s-]/.test(line)) break;
          if (!/^\s*-\s+/.test(line)) return null;
          raw.push(line.replace(/^\s*-\s+/, "").replace(/\s+#.*$/, ""));
        }
      }
      patterns = raw.map((s) => s.trim().replace(/^(['"])(.*)\1$/, "$2"));
      if (!patterns.length) return null;
    } else if (!patterns) return null;
  }
  if (patterns === undefined) return [];
  if (
    !Array.isArray(patterns) ||
    !patterns.every(
      (s) =>
        typeof s === "string" &&
        /^!?[\p{L}\p{N}._*/@-]+$/u.test(s) &&
        !s.split("/").includes(".."),
    )
  )
    return null;
  return patterns.map((pattern) => {
    const clean = pattern
      .replace(/^!/, "")
      .replace(/^\.\//, "")
      .replace(/\/$/, "");
    const expression = clean
      .split("/")
      .map((part, i, all) => {
        if (part === "**") return i === all.length - 1 ? ".+" : "(?:[^/]+/)*";
        return (
          part.replaceAll(".", "\\.").replaceAll("*", "[^/]*") +
          (i < all.length - 1 ? "/" : "")
        );
      })
      .join("");
    return {
      negative: pattern.startsWith("!"),
      regex: new RegExp("^" + expression + "$"),
    };
  });
}

function safeLabel(s) {
  return (
    typeof s === "string" &&
    /^[\p{L}\p{N} @._+/-]{1,180}$/u.test(s) &&
    !s.startsWith("-")
  );
}

// Script names are hints, never permission to run. Withhold common mutating or live tasks,
// including matching pre/post hooks. Indirect shell commands still need human/agent review.
const reviewScript =
  /(?:^|[\s;&|])(?:--(?:fix|write|updateSnapshot|watch)(?:\b|=)|-u\b|(?:deploy|publish|release|push|upload|migrate|postinstall|install|clean)(?:\b|:)|git\s+(?:commit|push|add)\b|[^\s;&|]*:(?:deploy|publish|release|upload|fix|write|live|prod)\b)/i;

const placeholder =
  /^(?:(?:echo|printf)\b[^;&|]*(?:&&\s*exit(?:\s+\d+)?)?|true|:|exit(?:\s+\d+)?)\s*;?$/i;

function packageFacts(folder, data, warnings) {
  const deps = [
    ...new Set(dependencyKeys.flatMap((key) => Object.keys(data[key] || {}))),
  ].sort();
  const scripts = data.scripts ?? {};
  const chain = (key) =>
    ["pre" + key, key, "post" + key].map((name) => scripts[name]?.trim() ?? "");
  const commands = checks.filter((key) => {
    if (!scripts[key]?.trim()) return false;
    if (placeholder.test(scripts[key].trim())) {
      warnings.push("실제 검사를 찾을 수 없음 · " + folder + " / " + key);
      return false;
    }
    if (chain(key).some((body) => reviewScript.test(body))) {
      warnings.push("실행 범위 수동 확인 · " + folder + " / " + key);
      return false;
    }
    return true;
  });
  const checkNotes = [];
  const build = commands.includes("build") ? scripts.build.trim() : "";
  if (/^(?:pnpm\s+exec\s+)?storybook\s+build(?:\s+[^|;&]+)?$/.test(build)) {
    checkNotes.push(
      "build · Storybook 정적 빌드입니다. 소비 앱의 실제 동작은 따로 확인하세요.",
    );
    // Avoid proposing the same Storybook command twice. Distinct lifecycle hooks are significant.
    if (
      commands.includes("build-storybook") &&
      build === scripts["build-storybook"].trim() &&
      !/[$%]/.test(build) &&
      [
        "prebuild",
        "postbuild",
        "prebuild-storybook",
        "postbuild-storybook",
      ].every((k) => !scripts[k]?.trim())
    )
      commands.splice(commands.indexOf("build-storybook"), 1);
  } else if (
    /^(?:pnpm\s+exec\s+)?tsc\b[^|;&]*\s--emitDeclarationOnly(?:\s|$)/.test(
      build,
    )
  ) {
    checkNotes.push(
      "build · 타입 선언만 생성합니다. 런타임 export와 스타일은 소비 앱에서 확인하세요.",
    );
  }
  return {
    dir: folder,
    checkNotes,
    // Detect runner or hook changes even if the public name is unchanged. Never emit command bodies.
    checkFingerprint: digest(
      JSON.stringify(commands.map((key) => [key, ...chain(key)])),
    ),
    name: safeLabel(data.name) ? data.name : null,
    stack: frameworks.filter((name) => deps.includes(name)),
    scripts: commands,
    deps,
    delegated: commands.filter((key) =>
      /\b(?:turbo|nx|lerna)\b|--workspaces\b|\bpnpm\s+(?:-r|recursive)\b/.test(
        data.scripts[key],
      ),
    ),
    layout: [
      "src/app",
      "app",
      "src/pages",
      "pages",
      "src/features",
      "src/entities",
      "src/widgets",
      "src/shared",
      "src/components",
      "components",
      "src/api",
      "src/routes",
      "worker",
      ".storybook",
    ].filter((d) => stat(folder === "." ? d : folder + "/" + d)?.isDirectory()),
  };
}

// A removed, linked or otherwise unsafe path is not evidence of a frontend.
function currentSource(path) {
  try {
    return stat(path)?.isFile() === true;
  } catch (error) {
    if (error instanceof Problem) return false;
    throw error;
  }
}

export function inventory() {
  const warnings = [];
  const root = stat("package.json") ? manifest("package.json") : {};
  const pm = manager(root, warnings);
  const patterns = workspaceGlobs(root);
  const files = paths([
    "ls-files",
    "-z",
    "--cached",
    "--others",
    "--exclude-standard",
  ]);
  const packages = [packageFacts(".", root, warnings)];
  const candidates = [
    ...new Set(
      files.filter(
        (s) =>
          s.endsWith("/package.json") &&
          !/(?:^|\/)(?:node_modules|dist|coverage|\.agent-local|\.next|\.yarn|\.turbo|\.pnpm)(?:\/|$)/.test(
            s,
          ),
      ),
    ),
  ].sort();
  if (!patterns)
    warnings.push(
      "복합 workspace 문법 · 멤버를 직접 확인하세요. 패키지 명령은 생략합니다.",
    );
  for (const file of candidates) {
    const dir = file.slice(0, -"/package.json".length);
    if (
      !patterns?.some((p) => !p.negative && p.regex.test(dir)) ||
      patterns.some((p) => p.negative && p.regex.test(dir))
    )
      continue;
    if (!safeLabel(dir))
      throw new Problem("워크스페이스 경로를 수동 검토하세요.");
    // A deleted manifest is a change, never a license to follow an external symlink.
    if (!stat(file)) continue;
    packages.push(packageFacts(dir, manifest(file), warnings));
  }
  if (candidates.length && packages.length === 1 && patterns)
    warnings.push("하위 manifest가 있지만 확인된 workspace 멤버가 없습니다.");
  const names = packages
    .slice(1)
    .map((p) => p.name)
    .filter(Boolean);
  if (new Set(names).size !== names.length)
    throw new Problem("중복된 workspace 패키지 이름을 확인하세요.");
  for (const item of packages) {
    item.deps = item.deps.filter((name) => names.includes(name));
    if (item.dir === ".")
      item.scripts = item.scripts.filter(
        (script) =>
          !item.delegated.includes(script) ||
          packages.slice(1).some((p) => p.scripts.includes(script)),
      );
    delete item.delegated;
  }
  const conventionCandidates = files
    .filter(
      (path) =>
        /(?:^|\/)(?:[\p{L}\p{N}_. -]*[-_. ])?(?:contributing|conventions?|code[-_ ]?style|style[-_ ]?guide|컨벤션|규약)(?:[-_. ][\p{L}\p{N}_. -]*)?\.(?:md|txt|mdx)$/iu.test(
          path,
        ) &&
        !path.startsWith(".") &&
        !/(?:^|\/)(?:node_modules|dist|vendor|fixtures?)\//.test(path) &&
        stat(path)?.isFile(),
    )
    .sort();
  const frontend =
    packages.some((p) => p.stack.length) ||
    files.some(
      (s) =>
        /^(?:[^/]+\/)*(?:index\.html|[^/]+\.(?:jsx|tsx|vue|svelte|astro))$/i.test(
          s,
        ) &&
        !s.startsWith(".") &&
        !/(?:^|\/)(?:fixtures?|examples?|node_modules|dist)\//.test(s) &&
        currentSource(s),
    );
  const configs = [
    "pnpm-workspace.yaml",
    "turbo.json",
    "nx.json",
    ".github/workflows",
    "commitlint.config.js",
    "commitlint.config.cjs",
    "CONTRIBUTING.md",
    "tsconfig.json",
    "eslint.config.js",
    "eslint.config.mjs",
    ".prettierrc",
    ".prettierrc.js",
    ".editorconfig",
  ].filter((p) => stat(p));
  return { pm, frontend, packages, configs, warnings, conventionCandidates };
}

export function stamp(facts) {
  // A new folder is informative. A stale script or package relationship invalidates the map.
  return digest(
    JSON.stringify([
      facts.pm,
      facts.packages.map(
        ({ dir, name, scripts, deps, stack, checkFingerprint }) => [
          dir,
          name,
          scripts,
          deps,
          stack,
          checkFingerprint,
        ],
      ),
    ]),
  );
}

export function fail(error) {
  const message =
    error instanceof Problem
      ? error.message
      : "로컬 파일 또는 실행 환경을 확인하세요.";
  console.log(
    JSON.stringify({ status: "blocked", error: message, created: [] }),
  );
  process.exitCode = 2;
}
