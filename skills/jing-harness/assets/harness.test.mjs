import { strict as assert } from "node:assert";
import { test } from "node:test";
import { isSensitive, select } from "./harness.mjs";

const sample = {
  pm: "npm",
  packages: [
    { name: "root", dir: ".", deps: [], scripts: ["lint"], stack: [] },
    { name: "base", dir: "libs/base", deps: [], scripts: [], stack: [] },
    {
      name: "kit",
      dir: "libs/kit",
      deps: ["base"],
      scripts: ["test"],
      stack: [],
    },
    {
      name: "site",
      dir: "apps/site",
      deps: ["kit"],
      scripts: ["build"],
      stack: ["next"],
    },
    {
      name: "other",
      dir: "apps/other",
      deps: [],
      scripts: ["lint"],
      stack: ["vite"],
    },
  ],
};

test("include transitive consumers without inventing checks or a route", () => {
  const plan = select(sample, ["libs/base/a.css"]);
  assert.deepEqual(plan.affected, ["libs/base", "libs/kit", "apps/site"]);
  assert.deepEqual(
    plan.suggested.map((step) => step.argv[2]),
    ["test", "build"],
  );
  assert.deepEqual(plan.executed, []);
  assert.equal(plan.ui.inspect, true);
  assert.deepEqual(plan.ui.patterns, []);
});

test("only file-router pages still present can suggest patterns", () => {
  const plan = select(
    sample,
    [
      "apps/site/src/app/(group)/[id]/page.tsx",
      "apps/site/app/old/page.tsx",
      "apps/site/app/@modal/page.tsx",
      "apps/site/app/_internal/page.tsx",
      "apps/other/app/page.tsx",
    ],
    (path) => !path.includes("/old/"),
  );
  assert.deepEqual(plan.ui.patterns, ["/[id]"]);
});

test("do not suggest deployment, product testing for docs, or an unknown manager", () => {
  assert.deepEqual(
    select(sample, ["AGENTS.md", ".gitignore", ".agent/rules/project.md"])
      .suggested,
    [],
  );
  assert.deepEqual(
    select({ ...sample, pm: null }, ["apps/site/x.ts"]).suggested,
    [],
  );
  assert.deepEqual(select(sample, ["apps/other/x.test.tsx"]).ui.files, []);
});

test("flag local paths without reading their contents", () => {
  for (const path of [
    ".agent-local/log.md",
    "apps/one/.env.local",
    ".npmrc",
    "key.pem",
  ])
    assert.equal(isSensitive(path), true);
  assert.equal(isSensitive("src/key.ts"), false);
});
