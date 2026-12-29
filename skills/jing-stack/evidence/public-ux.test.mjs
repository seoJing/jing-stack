import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { chromium } from 'playwright';
import { findChromeBinary } from 'chrome-capture';
import { observePublic } from './public-ux.mjs';
import { renderSourcePage } from './review-report.mjs';

test('mock HTTPS page → one click → aggregate only → UI and source reports', async (t) => {
  const browser = await chromium.launch({ executablePath: await findChromeBinary(), headless: true });
  t.after(() => browser.close());
  const url = 'https://ux-fixture.example.org/panel';
  for (const mode of ['count', 'zero', 'unavailable', 'source']) {
    const page = await browser.newPage({ serviceWorkers: 'block' });
    const withRequests = mode === 'count' || mode === 'source';
    const html = `<!doctype html><meta charset="utf-8">
      <button hidden>펼치기</button><output hidden>상세 보기</output>
      <script>
        ${mode === 'unavailable' ? 'window.PerformanceObserver = undefined;' : ''}
        const button = document.querySelector("button");
        fetch("/private-before").then(r => r.text()).then(() => button.hidden = false);
        button.onclick = async () => {
          ${withRequests ? `
            await fetch("/private-fetch?q=private-token").then(r => r.text());
            await new Promise(resolve => {
              const req = new XMLHttpRequest();
              req.onload = resolve;
              req.open("GET", "/private-xhr");
              req.send();
            });
          ` : ''}
          document.querySelector("output").hidden = false;
        };
      </script>`;
    // Fulfill every request in memory. No DNS resolution or service access.
    let calls = 0;
    await page.context().route('**/*', (route) => {
      calls++;
      return route.request().url() === url
        ? route.fulfill({ contentType: 'text/html', body: html })
        : route.fulfill({ headers: { 'x-fixture': 'private-header' }, body: 'private-body' });
    });
    let source;
    if (mode === 'source') {
      source = JSON.parse(readFileSync(new URL('../../jing-search/examples/reveal.verified.json', import.meta.url)));
      await assert.rejects(observePublic(page, url, '펼치기', '상세 보기', source), /same product/);
      assert.equal(calls, 0);
      source.sources[0].product.url = url; // Synthetic identity only for this renderer fixture.
    }
    const report = await observePublic(page, url, '펼치기', '상세 보기', source);
    const { performance: stats } = (report.ui ?? report.sources[0].product).observation;
    assert.equal(stats.appeared, true);
    assert.ok(Number.isInteger(stats.elapsedMs) && stats.elapsedMs >= 0);
    const expected = mode === 'unavailable' ? null : Number(withRequests);
    assert.deepEqual([stats.fetch, stats.xhr], [expected, expected]);
    const rendered = renderSourcePage(report);
    assert.match(rendered, /펼치기.*상세 보기/);
    assert.match(rendered, /백그라운드 통신/);
    assert.match(rendered, expected === null ? /통신 관찰 불가/ : new RegExp(`fetch ${expected}건 · XHR ${expected}건`));
    if (source) assert.match(rendered, /확인한 연결/);
    assert.doesNotMatch(rendered + JSON.stringify(report), /private-/);
    await page.close();
  }
});
