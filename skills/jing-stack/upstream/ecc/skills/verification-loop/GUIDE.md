# Verification Loop · selected guidance

## Verification Phases

Review the repository's check definitions and use its installed, pinned toolchain. Select commands for the affected project and use the host's native shell. Review changed or unfamiliar scripts before running them. If a required command is missing, report the prerequisite and use the repository's pinned setup only when installation is in scope.

### Phase 1: Build Verification

Run the configured build for the affected package, such as `npm run build` or `pnpm build` when the corresponding script is present. Check its actual exit status before summarizing its output. Stop dependent checks when build fails and report the cause or fix it within the task scope.

### Phase 2: Type Check

Run the repository's configured type-check command, such as `npm run typecheck` when defined. A known, already installed local type checker can be used for the affected modules. Report type errors without downloading a floating tool as a fallback.

### Phase 3: Lint Check

Run the configured lint target, such as `npm run lint` or a pinned, installed `ruff` for Python. Report the exit status, relevant diagnostics, and any warnings. Summarize or truncate logs only after saving the status of the original command.

### Phase 4: Test Suite

Run tests only against local or dedicated test resources. If the test
configuration points at a shared or production database or API, stop and
report instead of running it.

Run the relevant local test suites and use the project's coverage command and threshold when applicable. Apply any coverage minimum required by project instructions, including ECC's 80% minimum where applicable; do not substitute a lower configured threshold or report missing coverage as passing. Record executed, passed, failed, and skipped tests and measured coverage. Identify checks that were blocked, cached, or found no tests.

### Phase 6: Diff Review

Check the diff against the intended base, including staged or unstaged changes in scope. Review unintended changes, missing error handling, and edge cases.

## Target Acceptance

When the requested outcome requires deployment or target-environment verification,
report target acceptance separately from local checks. Record the environment and
installed version when known, the evidence, and the next permitted check or precise
access dependency. Passing local checks, review, merge, or release does not establish
target acceptance. Report VERIFIED or FAILED for an executed target check, with its evidence.
Do not access production or make external changes without authorization. For
local-only tasks, mark target acceptance as not applicable.

For example: local checks PASS; staging verification NOT PERFORMED (no access);
next step: an authorized maintainer runs the staging smoke test.
