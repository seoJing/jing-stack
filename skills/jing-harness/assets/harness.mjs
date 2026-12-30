// Repo-local, read-only planning. No package manager, browser or external service is invoked.
import process from "node:process";
import console from "node:console";
import { readFileSync, lstatSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { posix } from "node:path";
import {
  Problem,
  fail,
  git,
  inventory,
  paths,
  read,
  requireRoot,
  stat,
  stamp,
} from "./repository.mjs";

export const intents = ["work", "verify", "pr", "review", "learn"];
export const skillPath = (intent) =>
  ".agent/skills/frontend-" + intent + "/SKILL.md";
const required = [
  "AGENTS.md",
  "CLAUDE.md",
  ".agent/rules/project.md",
  ".agent/rules/conventions.md",
  ".agent/rules/verification.md",
  ".agent/rules/repository.md",
  ".agent/templates/evidence.md",
  ".agent/scripts/harness.mjs",
  ".agent/scripts/repository.mjs",
  ".agent/scripts/harness.test.mjs",
  ...intents.map(skillPath),
];
const code = (s) => "`" + s + "`";

export function renderMap(facts) {
  const lines = [
    "# 확인한 패키지와 실행 경로",
    "",
    "<!-- inventory " + stamp(facts) + " -->",
    "",
    "패키지 매니저는 " +
      (facts.pm ? code(facts.pm) : "미확인") +
      "입니다. 스크립트는 실행 전 해당 폴더의 정의와 CI를 대조하세요.",
    "이 목록에는 확인용 후보만 표시합니다. 후보가 없는 패키지는 소비자를 확인하세요.",
    "",
  ];
  for (const p of facts.packages) {
    lines.push("## " + code(p.dir) + (p.name ? " · " + code(p.name) : ""), "");
    for (const [title, items] of [
      ["기술", p.stack],
      ["위치", p.layout],
      ["내부 의존", p.deps],
      ["검사 후보", p.scripts],
    ]) {
      if (items.length)
        lines.push("- " + title + " · " + items.map(code).join(", "));
    }
    for (const note of p.checkNotes ?? []) lines.push("- " + note);
    if (![p.stack, p.layout, p.deps, p.scripts].some((l) => l.length))
      lines.push("직접 확인할 패키지입니다.");
    lines.push("");
  }
  if (facts.configs.length)
    lines.push("## 실행 근거", "", facts.configs.map(code).join(", "), "");
  if (facts.warnings.length)
    lines.push(...facts.warnings.map((v) => "- " + v), "");
  return lines.join("\n");
}

function baseInfo(explicit) {
  const head = git(
    ["rev-parse", "--verify", "--quiet", "HEAD"],
    [0, 1],
  ).stdout.trim();
  if (
    explicit !== undefined &&
    (!explicit || explicit.startsWith("-") || /[\s\0]/.test(explicit))
  )
    throw new Problem("올바른 --base 기준을 지정하세요.");
  const branch = git(
    ["symbolic-ref", "--quiet", "--short", "HEAD"],
    [0, 1],
  ).stdout.trim();
  const candidates = explicit
    ? [explicit]
    : [
        "origin/HEAD",
        "origin/main",
        "origin/develop",
        "main",
        "develop",
        "master",
      ].filter((r) => r !== branch);
  for (const ref of candidates) {
    if (!head) break;
    const revision = git(
      [
        "rev-parse",
        "--verify",
        "--quiet",
        "--end-of-options",
        ref + "^{commit}",
      ],
      [0, 1],
    );
    if (revision.status) continue;
    const merge = git(["merge-base", revision.stdout.trim(), head], [0, 1]);
    if (!merge.status)
      return {
        ref,
        head,
        mergeBase: merge.stdout.trim(),
        source: explicit ? "explicit" : "inferred",
      };
  }
  if (explicit)
    throw new Problem("기준 커밋이나 공통 조상을 확인할 수 없습니다.");
  return { ref: null, head: head || null, mergeBase: null, source: "unknown" };
}

function changes(base) {
  const diff = ["diff", "--no-ext-diff", "--no-textconv", "--no-renames"];
  const comparisons = {
    ...(base.mergeBase ? { branch: [base.mergeBase, base.head] } : {}),
    staged: ["--cached"],
    unstaged: [],
  };
  const layers = { branch: [] };
  const hygiene = [];
  for (const [name, args] of Object.entries(comparisons)) {
    layers[name] = paths([...diff, "--name-only", "-z", ...args, "--"]);
    if (
      layers[name].length &&
      git([...diff, "--check", ...args, "--"], [0, 2]).status
    )
      hygiene.push(name);
  }
  layers.untracked = paths([
    "ls-files",
    "--others",
    "--exclude-standard",
    "-z",
  ]);
  return { layers, hygiene };
}

export function isSensitive(path) {
  return path
    .split("/")
    .some((name) =>
      /^(?:\.agent-local|\.env(?:$|rc|[._-])|\.dev\.vars|\.netrc|\.npmrc|\.pypirc|\.auth|\.wrangler|credentials(?:\.json)?$|id_(?:rsa|ed25519)$)|\.(?:key|p12|pfx|pem)$/i.test(
        name,
      ),
    );
}

function untrackedHygiene(list) {
  const issues = [];
  for (const path of list) {
    if (
      isSensitive(path) ||
      !/\.(?:[cm]?[tj]sx?|json|vue|svelte|css|md|ya?ml|html|txt)$/i.test(path)
    )
      continue;
    const file = lstatSync(path, { throwIfNoEntry: false });
    if (!file?.isFile() || file.size > 1_000_000) continue;
    const body = readFileSync(path, "utf8");
    if (
      !body.includes("\0") &&
      /(?:[ \t]+\r?$|^(?:<{7}|>{7}|={7})(?: |$))/m.test(body)
    )
      issues.push(path);
  }
  return issues;
}

function localIssues() {
  const issues = [];
  for (const file of required) {
    if (!stat(file)?.isFile()) {
      issues.push("필수 파일 누락 · " + file);
      continue;
    }
    if (!file.endsWith(".md")) continue;
    const body = read(file);
    if (!body.trim()) issues.push("비어 있는 지침 · " + file);
    if (
      file.endsWith("/SKILL.md") &&
      !body
        .replaceAll("\r\n", "\n")
        .startsWith(
          "---\nname: " +
            posix.basename(posix.dirname(file)) +
            "\ndescription: ",
        )
    )
      issues.push("스킬 이름 또는 설명 확인 · " + file);
    for (const [, link] of body.matchAll(/\]\(([^)\s]+)\)/g)) {
      if (/^(?:https?:|#|mailto:)/.test(link)) continue;
      let target;
      try {
        target = decodeURIComponent(link.split("#")[0]);
      } catch {
        issues.push("링크 인코딩 확인 · " + file);
        continue;
      }
      const dest = posix.join(posix.dirname(file), target);
      if (
        target.startsWith("/") ||
        dest.startsWith("../") ||
        dest === ".." ||
        !stat(dest)
      )
        issues.push("로컬 링크 확인 · " + file + " → " + link);
    }
  }
  if (stat("AGENTS.md")?.isFile()) {
    const entry = read("AGENTS.md");
    for (const action of intents) {
      if (!entry.includes("(" + skillPath(action) + ")"))
        issues.push("진입점 누락 · " + action);
    }
  }
  return issues;
}

function owner(path, packages) {
  return (
    packages
      .filter((p) => p.dir !== "." && path.startsWith(p.dir + "/"))
      .sort((a, b) => b.dir.length - a.dir.length)[0] ?? packages[0]
  );
}

function routePattern(path, pkg) {
  if (!pkg.stack.some((k) => k === "next" || k === "vinext")) return null;
  const rel = pkg.dir === "." ? path : path.slice(pkg.dir.length + 1);
  const match = /^(?:src\/)?app\/(.*)page\.[jt]sx?$/.exec(rel);
  if (!match || (match[1] && !match[1].endsWith("/"))) return null;
  const segments = match[1].split("/").filter(Boolean);
  if (segments.some((s) => /^[@_]|^\(\./.test(s))) return null;
  return "/" + segments.filter((s) => !/^\([^)]*\)$/.test(s)).join("/");
}

export function select(
  facts,
  files,
  exists = (p) => lstatSync(p, { throwIfNoEntry: false })?.isFile(),
) {
  const { packages, pm } = facts;
  const affected = new Set();
  const patterns = new Set();
  const uiFiles = [];
  for (const path of files) {
    if (
      isSensitive(path) ||
      /^(?:\.agent\/|\.gitignore$|(?:AGENTS|CLAUDE)\.md$)/i.test(path)
    )
      continue;
    const pkg = owner(path, packages);
    const content =
      /(?:^|\/)(?:app|pages|routes|content|posts|blog|articles?)\/.*\.(?:md|markdown|mdoc|svx)$/i.test(
        path,
      );
    if (
      path.startsWith(".github/workflows/") ||
      content ||
      !/\.(?:md|txt)$/i.test(path)
    ) {
      if (pkg.dir === ".") {
        for (const p of packages) affected.add(p);
      } else affected.add(pkg);
    }
    if (
      (content ||
        /\.(?:[jt]sx|html|css|scss|sass|less|vue|svelte|astro|svg|woff2?|png|webp|jpe?g|avif|gif|mdx)$/i.test(
          path,
        )) &&
      !/\.(?:test|spec|smoke)\.[jt]sx?$/.test(path)
    ) {
      uiFiles.push(path);
      const pattern = routePattern(path, pkg);
      if (pattern && exists(path)) patterns.add(pattern);
    }
  }
  // Set iteration visits newly added entries too, including transitive dependents and cycles.
  for (const pkg of affected) {
    if (pkg.name)
      for (const candidate of packages)
        if (candidate.deps.includes(pkg.name)) affected.add(candidate);
  }
  const suggested = [];
  if (pm)
    for (const p of affected) {
      for (const script of p.scripts) {
        if (script === "test:coverage" && p.scripts.includes("test")) continue;
        if (script === "test:unit" && p.scripts.includes("test")) continue;
        suggested.push({ cwd: p.dir, argv: [pm, "run", script] });
      }
    }
  return {
    affected: [...affected].map((p) => p.dir),
    checkNotes: [...affected].flatMap((p) =>
      (p.checkNotes ?? []).map((note) => p.dir + " · " + note),
    ),
    suggested,
    executed: [],
    ui: {
      inspect: uiFiles.length > 0,
      files: uiFiles,
      patterns: [...patterns],
    },
  };
}

function planWarnings(facts, plan) {
  const warnings = facts.warnings.slice();
  if (plan.affected.length && !plan.suggested.length)
    warnings.push(
      "자동 제안이 없습니다. 실제 소비자와 CI에서 필요한 검사를 찾으세요.",
    );
  return warnings;
}

function main(argv) {
  requireRoot();
  const facts = inventory();
  if (argv.length === 1 && argv[0] === "--map") {
    process.stdout.write(renderMap(facts));
    return;
  }
  if (argv[0] === "--impact" && argv.length > 1) {
    const focus = [...new Set(argv.slice(1))];
    if (focus.some((path) => isSensitive(path) || !stat(path)?.isFile()))
      throw new Problem(
        "영향 미리보기에는 현재 존재하는 일반 소스 경로를 지정하세요.",
      );
    const plan = select(facts, focus);
    console.log(
      JSON.stringify(
        { mode: "impact", focus, ...plan, warnings: planWarnings(facts, plan) },
        null,
        2,
      ),
    );
    return;
  }
  if (argv.length && !(argv.length === 2 && argv[0] === "--base"))
    throw new Problem(
      "사용법 · node .agent/scripts/harness.mjs [--base <ref> | --map | --impact <file> ...]",
    );
  const base = baseInfo(argv[1]);
  const { layers, hygiene } = changes(base);
  const files = [...new Set(Object.values(layers).flat())].sort();
  const sensitive = [
    ...new Set([
      ...files.filter(isSensitive),
      ...paths(["ls-files", "-z", "--", ".agent-local/"]),
    ]),
  ];
  const issues = localIssues();
  const map = ".agent/rules/repository.md";
  if (
    stat(map)?.isFile() &&
    !read(map).includes("<!-- inventory " + stamp(facts) + " -->")
  )
    issues.push(
      "저장소 구성이 바뀌었습니다. --map 결과와 프로젝트 규칙을 대조하세요.",
    );
  const localIgnored =
    git(
      ["check-ignore", "-q", "--no-index", "--", ".agent-local/evidence.md"],
      [0, 1],
    ).status === 0;
  const localArtifacts =
    localIgnored &&
    !lstatSync(".agent-local", { throwIfNoEntry: false })?.isSymbolicLink() &&
    !sensitive.some((s) => s.startsWith(".agent-local/"))
      ? "ignored"
      : "disabled";
  if (sensitive.length) issues.push("로컬 또는 민감 경로 검토 필요");
  if (hygiene.length) issues.push("Git diff --check · " + hygiene.join(", "));
  for (const file of untrackedHygiene(layers.untracked))
    issues.push("공백 또는 충돌 표시 · " + file);
  const plan = select(facts, files);
  const warnings = planWarnings(facts, plan);
  if (
    stat(map)?.isFile() &&
    read(map).replaceAll("\r\n", "\n").trim() !== renderMap(facts).trim()
  )
    warnings.push(
      "패키지 지도와 현재 탐색 결과가 다릅니다. --map으로 위치와 설정을 비교하세요.",
    );
  if (!base.mergeBase)
    warnings.push("기준 미확인 · 커밋 간 변경은 제외했습니다.");
  console.log(
    JSON.stringify(
      {
        mode: "changes",
        base,
        layers,
        ...plan,
        sensitive,
        localArtifacts,
        issues,
        warnings,
      },
      null,
      2,
    ),
  );
  if (issues.length) process.exitCode = 1;
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  try {
    main(process.argv.slice(2));
  } catch (error) {
    fail(error);
  }
}
