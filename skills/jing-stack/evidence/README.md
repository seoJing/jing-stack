# jing-stack evidence

Local, scriptable UI evidence. Playwright drives an isolated Chrome tab and saves two viewport PNGs. `chrome-capture` records native AV1 MP4 from **the same tab**. Nothing is uploaded by the adapter. There is no browser download or Reticle setup during installation.

## Install

```sh
cd skills/jing-stack/evidence
npm ci --ignore-scripts --no-audit --no-fund
```

Requires Node.js 24.11+ and local Google Chrome 153+ (native CDP screen recording). The adapter checks `chromePath`, then `CHROME_PATH`, then known local Chrome locations via `chrome-capture`. It does not use the regular Chrome profile. The capture packages are `chrome-capture@0.1.3` and `playwright@1.65.1`. Markdown previews include [Marked 18.0.11](../upstream/marked/LICENSE). FFmpeg and ffprobe are needed only for the smoke test.

## One interaction

[Public UX checks](../../jing-search/service.md#외부-url에서-한-동작-관찰) use a fresh browser for one permitted button click. Only browser timing totals and the visible result enter the study. [Local test checks](../../jing-search/service.md#통신-근거-대조) compare a known route with a selected source range. [UI reference checks](../../jing-search/service.md#조작부와-영향-영역) run bundled controls in an offline page. Fetching the pinned Free menu CSS separately requires an explicit option. None of these paths records video.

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

## 코드 선례, 검수, PR과 블로그

이 폴더에서 Node 24.11 이상으로 바로 실행할 수 있다. [shadcn/ui](https://ui.shadcn.com/docs) 컴포넌트를 미리 렌더링한 `shadcn.json`과 로컬 CSS가 포함된다. HTML 생성에는 패키지 설치나 브라우저, 계정이 필요 없다. Chrome과 FFmpeg는 실제 화면을 검증할 때 쓴다. 외부 전송을 준비한다면 `preflight`에서 정한 횟수와 시간도 HTML에 표시되며 `prepare`와 같아야 한다.

### 코드 선례만 전달할 때

```sh
node review-report.mjs study decision.json source.html
node review-report.mjs study product.json service.html --logic comparison.json
```

발췌문을 제외한 `trace.py --out` 결과를 사용한다. 실무 코드의 분기와 테스트, 채택·제외, 다시 볼 조건을 한 페이지에 정리한다. 소스 위치를 확인해도 실행 결과가 생기지는 않는다. 이 파일에는 OCR용 검수 통과 표식이 없다.

[서비스 추적](../../jing-search/service.md)에서 `feature.py --out`으로 만든 자료도 같은 자리에 넣을 수 있다. `--logic`으로 별도의 `trace.py` 결과를 선택적으로 이어 붙인다. 검수에서는 `--study product.json --logic comparison.json`을 쓴다. 제품의 `evidence.source`는 `owner/repo@전체SHA#선택한기능`이다. 원본에 테스트가 없거나 사용 조건이 불명확할 때도 확인한 구간과 한계를 표시한다.

### 1. 검수 보고서

```sh
node review-report.mjs qa.json qa.html --study decision.json --preflight preflight.json
```

좁은 화면에서는 비교 이미지가 위아래로 표시된다. 캡처나 **원본 보기**를 누르면 해당 이미지의 원래 크기로 열리며, 작은 화면에서는 열린 창 안을 스크롤할 수 있다. 키보드에서는 Tab으로 이동하고 Enter로 열고 Esc로 닫는다. 이미지는 보고서 안에서 읽는다. 자바스크립트가 비활성화되어도 기본 이미지와 전체 검사 목록은 남는다.

두 플래그는 선택이다. `evidence`의 `source`에 `owner/repo@전체SHA` 또는 `local@전체SHA`를 넣으면 해당 소스에 재현 결과 링크가 생긴다. 해당 리비전이 없는 경우 렌더링을 중단한다. `--study`는 [실제 코드 추적](../references/prior-art.md)의 발췌문 없는 결과, `--preflight`는 [게이트](../gate/README.md)에서 확인한 같은 기준과 후보의 전송 명세다. 승인 준비에는 두 번째 플래그로 전송 범위를 함께 표시한다. `cases`에서 별도 기기처럼 원래부터 선택이었던 조건만 `optional: true`로 표시한다. 모든 요구사항에 통과 증거가 하나 이상 있고 필수 항목이 모두 통과하며 실패가 하나도 없을 때만 `jing-checks`가 `ready`다. 누락된 검증을 선택 항목으로 바꾸지 않는다. 이 상태가 OCR 결과를 대체하지 않는다.

### 2. PR 초안

```sh
node preview.mjs pr pr.json body.md pr.html
```

`pr.json`에 `repo`(owner/repo), `author`, `title`, `base`(대상 브랜치), `head`(기능 브랜치), `baseSha`(기준 전체 SHA), `candidate`(전체 지문), `commit`(한 줄 메시지), `draft`(참/거짓)를 넣는다. 검토 전의 문안만 볼 때는 `example: true`로 표시하고, 아직 알 수 없는 `baseSha`와 `candidate`는 생략한다. 지문을 임의로 만들지 않는다. 예제는 게시 대조를 통과할 수 없다. 게시에는 방금 검증한 값을 사용한다.

첫 승인에서 수정과 재검토를 진행한 경우 `verify --json`의 `review` 값을 복사하고 그 안에 `changes`로 수정을 설명하는 한 줄을 더한다. 예를 들어 `review` 객체는 `original`(첫 후보 지문), `rounds`(검토 횟수), `changes`(요약) 세 필드다. 실제 PR 본문과 구분해 로컬 사이드바에 보여 준다. 검토 횟수·처음과 마지막 후보·커밋 메시지·본문 중 하나라도 맞지 않으면 `--check`가 중단된다.

미리보기는 표·체크리스트·코드 블록을 포함한 Markdown을 로컬에서 렌더링한다. 본문에 넣은 HTML은 문자로, 이미지는 대체 텍스트로 표시한다. 외부 이미지를 자동으로 불러오지 않는다. 인증 정보가 없는 HTTPS 링크만 활성화한다. 멘션·참조 자동 연결과 GitHub 서버에서만 지원하는 확장 문법은 다를 수 있다. `body.md`의 원문을 확인한다. 수정 시 새 HTML과 식별자를 만든다. `--check`는 실제 게시 동작을 수행하지 않는다.

#### 제목과 본문 편집

브라우저에서 수정한 초안을 로컬 파일로 저장하려면 다음 명령을 쓴다.

```sh
node preview.mjs edit pr.json body.md edits
```

- 프로젝트 밖의 새 비공개 폴더를 출력 경로로 지정한다. 출력된 `url`을 같은 컴퓨터에서 연다. 이 주소는 한 초안 전용이며 공유하지 않는다. 서버는 `127.0.0.1`에서만 동작하며 Ctrl+C로 종료하거나 2시간 후 닫힌다.
- **Markdown 편집**에서 제목과 본문을 바꾼다. 선택한 문장에 서식을 넣고 넓은 화면에서는 오른쪽, 좁은 화면에서는 **미리보기** 탭에서 확인한다. **수정본 저장**(⌘/Ctrl+S)을 누르기 전에는 파일에 반영되지 않는다.
- 저장 후 “수정본 반영해 줘”라고 요청한다. 에이전트는 출력된 `latest` 경로(`edits/latest.json`)를 다시 읽고 `directory`의 `pr.json`, `body.md`, `pr.html`을 한 세트로 사용한다. 이전 버전과 원본은 남는다. 다른 탭에서 먼저 저장한 경우 덮어쓰지 않는다.
- 서버에 연결할 수 없으면 `pr.html`의 **수정본 다운로드**로 받은 JSON을 대화에 첨부한다. 아래 명령에 현재 초안과 첨부 파일의 실제 경로, 새 출력 폴더를 전달한다. 다른 초안의 수정본이나 게시 대상 필드는 거부한다.

```sh
node preview.mjs apply pr.json body.md pr-edit.json revised
```

저장과 가져오기는 승인이나 게시가 아니다. 바뀐 제목·본문을 검토하고 새 `preview`로 [게시 절차](../gate/README.md#두-번째-결정)를 진행한다.

### 글 내보내기

```sh
node preview.mjs blog draft.md draft.html
```

[문체 분석](../../jing-blog/SKILL.md)을 마친 글을 첫 줄 `# 제목`, 다음 문단부터 본문, `##`로 목차를 구성한다. 글은 Markdown으로 직접 편집한다. 내보내기는 새 파일에만 쓰며, 공유 전 개인 정보와 예제 링크를 다시 확인한다.
