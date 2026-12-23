import {ui,fill} from './ui.mjs';
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { findChromeBinary, startRecording } from 'chrome-capture/playwright';
import { chromium } from 'playwright';

const escape = (text) => String(text).replace(/[&<>"']/g, (char) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[char]);

function renderReport(title, status, summary, chrome) {
  return `<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; media-src 'self' file:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>${escape(title)}</title>
<style>${ui.css}
  main { margin: 2rem auto; padding: 0 1rem; max-width: 64rem; }
  h1 { margin:28px 0 8px; font-size:clamp(22px,3vw,32px); letter-spacing:-.035em }
  h2 { margin:32px 0 10px; font-size:18px }
  img,video { display:block; max-width:100%; height:auto; margin:auto }
  figure { margin: 0; min-width:0; }
  figcaption { font-size:13px; padding:0 0 5px; color:var(--muted-foreground) }
  .pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px }
  .pair img,video { border:1px solid var(--border); border-radius:8px }
  p { margin:10px 0; font-size:14px; color:var(--muted-foreground) }
  pre { white-space:pre-wrap; overflow-wrap:anywhere; font:13px/1.7 var(--mono) }
  @media(max-width:520px){.pair{grid-template-columns:1fr}}
</style>
<main>
  ${ui.brand}
  <h1>${escape(title)}</h1>
  <p>${fill(ui.status,(status==='passed'?ui.pass:ui.fail)+status)} · Chrome ${escape(chrome)}</p>
  <pre>${escape(summary)}</pre>
  <h2>테스트 전후 화면</h2>
  <div class="pair">
    <figure><figcaption>실행 전</figcaption><img src="before.png" alt="테스트 전 화면"></figure>
    <figure><figcaption>실행 후</figcaption><img src="after.png" alt="테스트 후 화면"></figure>
  </div>
  <h2>동작 녹화</h2>
  <video controls playsinline aria-label="테스트 과정" preload="auto" src="recording.mp4"></video>
  <p><a href="recording.mp4">원본 MP4 열기</a></p>
</main>
</html>
`;
}

export async function captureEvidence({
  outputDir, url, title = 'jing-stack evidence', chromePath, headless = true,
  viewport = { width: 800, height: 450 },
}, run) {
  if (!outputDir || !url || typeof run !== 'function') {
    throw new TypeError('captureEvidence requires outputDir, url, and a test callback');
  }
  const { width, height } = viewport ?? {};
  if (!Number.isSafeInteger(width) || width < 1 || !Number.isSafeInteger(height) || height < 1) {
    throw new TypeError('viewport width and height must be positive integers');
  }
  const target = new URL(url);
  if (!['http:', 'https:', 'file:'].includes(target.protocol)) {
    throw new TypeError('url must use http:, https:, or file:');
  }
  const browser = await chromium.launch({ executablePath: await findChromeBinary(chromePath), headless });
  try {
    const chrome = browser.version();
    if (Number(chrome.split('.')[0]) < 153) throw new Error(`Chrome 153+ required; found ${chrome}`);
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
    page.setDefaultTimeout(10_000);
    const response = await page.goto(target.href);
    if (response && !response.ok()) throw new Error(`Page navigation returned HTTP ${response.status()}`);

    const root = resolve(outputDir);
    await mkdir(root, { recursive: true, mode: 0o700 });
    const dir = await mkdtemp(join(root, 'run-'));
    const before = join(dir, 'before.png');
    const after = join(dir, 'after.png');
    const video = join(dir, 'recording.mp4');
    const report = join(dir, 'report.html');
    let status = 'passed';
    let summary;

    await page.screenshot({ path: before });
    const recording = await startRecording(page, {
      audio: false, frameRate: 30, maxWidth: width, maxHeight: height,
    });
    try {
      try {
        summary = (await run(page)) ?? 'Test completed successfully.';
      } catch (error) {
        status = 'failed';
        summary = error instanceof Error ? error.message : String(error);
      }
      await page.screenshot({ path: after });
    } finally {
      const bytes = await recording.stop();
      if (bytes.length < 12 || bytes.toString('ascii', 4, 8) !== 'ftyp') {
        throw new Error('Chrome capture did not produce an MP4');
      }
      await writeFile(video, bytes);
    }
    await writeFile(report, renderReport(title, status, summary, chrome));
    return { status, summary: String(summary), chrome, dir, before, after, video, report };
  } finally {
    await browser.close();
  }
}