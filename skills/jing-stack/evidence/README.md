# jing-stack evidence

Local, scriptable UI evidence. Playwright drives an isolated Chrome tab and saves two viewport PNGs. `chrome-capture` records native AV1 MP4 from **the same tab**. Nothing is uploaded by the adapter. There is no browser download or Reticle setup during installation.

## Install

```sh
cd skills/jing-stack/evidence
npm ci --ignore-scripts --no-audit --no-fund
```

Requires Node.js 24.11+ and local Google Chrome 153+ (native CDP screen recording). The adapter checks `chromePath`, then `CHROME_PATH`, then known local Chrome locations via `chrome-capture`. It does not use the regular Chrome profile. Dependencies: `chrome-capture@0.1.3` and `playwright@1.65.1` (see `package-lock.json`). FFmpeg and ffprobe are needed only for the smoke test.

## API

Save this as an `.mjs` file next to `index.mjs` (or adjust the import path):

```js
import assert from 'node:assert/strict';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { captureEvidence } from './index.mjs';

const result = await captureEvidence({
  url: new URL('./demo.html', import.meta.url), // also accepts http(s) URLs
  outputDir: join(homedir(), '.codex/cache/jing-stack-demo/evidence'),
  title: 'Counter interaction',
  // chromePath: '/path/to/Google Chrome',
  // headless: false,
  // viewport: { width: 390, height: 844 }, // both positive integers; default 800 × 450; not a physical device
}, async (page) => {
  const count = page.locator('output');
  assert.equal(await count.textContent(), 'Count: 0');
  await page.waitForTimeout(500); // optional: hold the before state on film
  await page.getByRole('button', { name: 'Increment' }).click();
  assert.equal(await count.textContent(), 'Count: 1');
  await page.waitForTimeout(700); // optional: hold the after state on film
  return 'Count changed from 0 to 1';
});
console.log(result.report);
if (result.status !== 'passed') process.exitCode = 1;
```

`captureEvidence(options, run)` navigates first, captures the before PNG, records the callback and captures the after PNG before stopping. Return a summary string (optional); throw on a failed check. Keep the supplied page open and act in that tab. The adapter returns `{ status, summary, chrome, dir, before, after, video, report }` with absolute paths in a fresh `run-*` directory under `outputDir`. Assertion failures produce a `failed` report with the error message. Setup, navigation, capture, or write errors reject the promise and may leave partial artifacts; a complete report is written last.

Open `report.html` in Chrome; keep `before.png`, `after.png`, and `recording.mp4` next to it. The report uses no remote assets. Use a local target for offline capture; HTTP(S) targets can make their own network requests. Treat screenshots and video as potentially sensitive.

## Verify with the bundled local UI

```sh
export JING_STACK_EVIDENCE_DIR="$HOME/.codex/cache/jing-stack-demo/evidence"
npm test
```

The smoke test exercises a real click and a deliberate failed assertion, checks PNGs and MP4 with ffprobe, checks the video’s before/after colors with FFmpeg, and opens the HTML report in Chrome to verify the images, video playback, and summary. It writes `verification.json` with exact artifact paths and probe output. Omit `JING_STACK_EVIDENCE_DIR` for disposable test output.

## Decision-first QA report

Render one local, read-only HTML from a prepared QA record. This supplements capture; it does not run QA, grant approval, or replace the PR report. Pass absolute input and output paths. Use a new output path to avoid overwriting a delivered report.

```sh
node review-report.mjs /path/to/report.json /path/to/report.html
```

Use top-level `title`, `label`, `summary`, `decision`, `risk`, `base`, `candidate`, `requirements`, `cases`, and `evidence`. Requirements use `id` and `title`; cases use `id`, `requirement` (its ID), `title`, `environment`, `method`, `expected`, `observed`, `status`, and `evidence` (an array of evidence IDs). Statuses: `pass`, `fail`, `blocked`, `not-run`, `unknown` (historical record missing). Evidence entries use `id`, `title`, `note`, the same `base` and `candidate`, and optional `media` entries with `label`, `alt` and an inline PNG/JPEG/WebP/MP4 `src`. `lead` is an optional evidence ID with the representative image pair. `findings` may include `title` and `detail`, and `flow` may describe one verified path as a list of labels. Totals are derived from the cases. Pass and fail require an observed result and evidence reference. The metadata checks consistency; the author must still verify the media's actual provenance and content.

Keep report JSON and media outside the app repo. For portfolios render a separate sanitized input; never hide private fields in CSS. If you use an illustration, label it as a reconstruction, not direct test evidence. Open the final file at wide and narrow viewports to verify image decoding and rendered bounds within the figure, video playback, QA filters, and keyboard access. A successful media decode alone cannot detect clipping inside a figure.

## Optional Reticle 3.10.7

```sh
npm run --silent reticle -- --version
npm run --silent reticle -- judge /path/to/reference.json /path/to/again.json /path/to/candidate.json
```

The wrapper resolves only `@reticlehq/server@3.10.7` on demand via npm. Each input is a local Reticle snapshot (for example `{"lines":["counter: 1"]}`); the first two capture known-good state, the last is the candidate. The command emits JSON and returns Reticle's verdict code: `0` pass, `1` fail, `2` unverified. It does not run the browser or read the media report. Only `--version` and offline `grade judge` are exposed; no `init`, installer hooks, daemon, account, cloud, or telemetry. The first invocation can fetch packages from the npm registry; set `npm_config_offline=true` to require already cached packages. Reticle runs with a temporary home and working directory, not your project's or user's Reticle configuration.