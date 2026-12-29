// One ordinary, non-mutating public UI interaction. Never read resource names or payloads.
import { lstat, readFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { chromium } from 'playwright';
import { findChromeBinary } from 'chrome-capture';
import { publicUrl, renderStudy } from './study.mjs';

// Runs in the page. Only totals leave this closure, even if the timing API is unavailable.
function startCounters() {
  let observer, fetch = 0, xhr = 0, lost = false;
  const start = performance.now();
  function count(entries) {
    for (const entry of entries) {
      if (entry.startTime < start || !(entry.responseEnd > 0)) continue;
      if (entry.initiatorType === 'fetch') fetch++;
      if (entry.initiatorType === 'xmlhttprequest') xhr++;
    }
  }
  try {
    if (PerformanceObserver.supportedEntryTypes.includes('resource')) {
      observer = new PerformanceObserver((list, _, options) => {
        if (options?.droppedEntriesCount) lost = true;
        count(list.getEntries());
      });
      observer.observe({ type: 'resource' });
    }
  } catch {
    lost = true;
  }
  return () => {
    if (!observer || lost) return null;
    count(observer.takeRecords());
    observer.disconnect();
    return { fetch, xhr };
  };
}

export async function observePublic(page, url, button, result, study) {
  if (!publicUrl(url) || ![button, result].every((s) => typeof s === 'string' && s.trim() && s.length <= 120))
    throw Error('Expected a public HTTPS page, one button name and a visible result label.');
  const product = study?.sources?.[0]?.product;
  if (study !== undefined) {
    renderStudy(study);
    if (product?.url !== url || product.observation || study.sources.length !== 1)
      throw Error('Use the same product URL and an unobserved source study.');
  }
  page.setDefaultTimeout(5000);
  const navigation = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 15000 });
  const samePage = () => page.url() === new URL(url).href && page.context().pages().length === 1;
  if (!navigation?.ok() || !samePage()) throw Error('Unexpected page');
  const click = page.getByRole('button', { name: button, exact: true });
  const outcome = page.getByText(result, { exact: true });
  await click.click({ trial: true });
  if (await outcome.isVisible() || !samePage()) throw Error('Invalid starting state');
  const meter = await page.evaluateHandle(startCounters);
  const start = performance.now();
  await click.click();
  let appeared = true;
  try {
    await outcome.waitFor({ state: 'visible' });
  } catch (error) {
    if (error.name !== 'TimeoutError') throw error;
    appeared = false;
  }
  const elapsedMs = Math.round(performance.now() - start);
  if (!samePage()) throw Error('Page changed');
  const totals = await meter.evaluate((finish) => finish()).catch(() => null);
  await meter.dispose();
  const valid = [totals?.fetch, totals?.xhr].every((n) => Number.isSafeInteger(n) && n >= 0);
  const observation = {
    method: '격리된 Chrome · ' + new Date().toISOString(),
    steps: [{ action: `「${result}」 미표시 상태에서 「${button}」 한 번 클릭`,
      result: `「${result}」 ${appeared ? '표시 확인' : '5초 이내 표시 미확인'}` }],
    performance: { fetch: valid ? totals.fetch : null, xhr: valid ? totals.xhr : null, elapsedMs, appeared },
    limit: '같은 화면에서 한 번 관찰했습니다. 클릭 시도부터 확인 종료까지의 시간에는 브라우저 자동화 비용도 포함됩니다.',
  };
  if (product) {
    product.observation = observation;
    return study;
  }
  return {
    schema: 1, question: `「${button}」을 누르면 「${result}」이 표시되나요?`,
    local: '참고 화면과 우리 앱의 같은 동작을 비교할 때 쓰는 관찰 기록입니다.', sources: [],
    ui: {
      name: new URL(url).hostname, url, focus: 'click', observation,
      take: '화면 동작의 채택 여부는 우리 요구와 대조한 뒤 결정합니다.',
      leave: '참고 서비스의 내부 구조와 호출 방식은 구현 조건에서 제외합니다.',
      revisit: '초기 상태나 데이터 규모가 달라지면 다시 확인합니다.',
      probe: '팀 하네스에서 같은 초기 상태와 입력으로 결과 표시 여부를 확인합니다.',
      unknown: '요청별 목적, 서버 처리와 인과관계는 확인하지 않았습니다.',
    },
  };
}

async function main([url, button, result, output, source, ...extra]) {
  if (!output || extra.length || !publicUrl(url)) throw Error('Invalid arguments');
  try {
    await lstat(output);
    throw Error('Use a new output file');
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
  const study = source ? JSON.parse(await readFile(source, 'utf8')) : undefined;
  const browser = await chromium.launch({ executablePath: await findChromeBinary(), headless: true });
  try {
    const page = await browser.newPage({ acceptDownloads: false });
    const data = await observePublic(page, url, button, result, study);
    await writeFile(output, JSON.stringify(data, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
  } finally {
    await browser.close();
  }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  main(process.argv.slice(2)).catch(() => {
    console.error('Observation incomplete. Check Chrome, public URL, labels, source and new output path.');
    process.exitCode = 1;
  });
}
