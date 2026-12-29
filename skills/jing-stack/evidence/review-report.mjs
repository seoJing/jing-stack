import { ui, fill } from './ui.mjs';
import { renderStudy, renderScope } from './study.mjs';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

const status = {
  fail: '실패',
  blocked: '차단',
  'not-run': '미실행',
  unknown: '기록 없음',
  pass: '통과',
};
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const idPattern = /^[A-Za-z][A-Za-z0-9_-]*$/;
const mediaPattern = /^data:(image\/(?:png|jpeg|webp)|video\/mp4);base64,[A-Za-z0-9+/]+={0,2}$/;
const css = ui.css + (await readFile(new URL('./review.css', import.meta.url), 'utf8'));
// Serialized into the offline document. Read only rendered labels, never execute report data.
function enableReview() {
  const form = document.querySelector('.filter');
  const select = form.querySelector('select');
  const rows = Array.from(document.querySelectorAll('tr[data-status]'));
  const empty = document.querySelector('.empty-result');
  form.classList.add('ready');
  select.addEventListener('change', () => {
    for (const row of rows) row.hidden = select.value !== 'all' && row.dataset.status !== select.value;
    empty.hidden = rows.some((row) => !row.hidden);
  });

  const dialog = document.querySelector('.image-viewer');
  if (!dialog?.showModal) return;
  const frame = dialog.querySelector('.original');
  const trigger = document.querySelector('template').content.firstElementChild;
  dialog.querySelector('button').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    if (!dialog.open) frame.replaceChildren();
  });
  for (const image of document.querySelectorAll('figure img')) {
    const caption = image.closest('figure').querySelector('figcaption');
    const label = caption.textContent;
    const button = trigger.cloneNode(true);
    button.setAttribute('aria-label', '원본 보기 · ' + label);
    button.addEventListener('click', () => {
      frame.replaceChildren(image.cloneNode());
      dialog.querySelector('strong').textContent = label;
      dialog.showModal();
      frame.scrollTo(0, 0);
    });
    caption.append(button);
  }
}
const script = `(${enableReview.toString().replaceAll('\r\n', '\n')})();`;
const viewer = `<template>${ui.viewImage}</template><dialog class="image-viewer" aria-label="검수 이미지 원본">
  <div><strong></strong>${ui.closeImage}</div><div class="original" tabindex="0" role="region" aria-label="원본 크기 이미지"></div>
</dialog>`;

function index(items, name) {
  const byId = new Map();
  for (const item of items) {
    if (typeof item?.id !== 'string' || !idPattern.test(item.id) || byId.has(item.id))
      throw Error(`Invalid or duplicate ${name} id`);
    byId.set(item.id, item);
  }
  return byId;
}
function figures(group) {
  return group.length
    ? `<div class="grid">${group.map((m) => `<figure><figcaption>${esc(m.label)}</figcaption>${m.src.startsWith('data:video/') ? `<video src="${m.src}" controls playsinline preload="metadata" aria-label="${esc(m.alt)}"></video>` : `<img src="${m.src}" alt="${esc(m.alt)}">`}</figure>`).join('')}</div>`
    : '';
}
export function renderReview(report) {
  const { requirements, cases, evidence, base, candidate, lead, findings = [], flow = [] } = report;
  if (typeof base !== 'string' || !base || typeof candidate !== 'string' || !candidate)
    throw Error('Missing base or candidate');
  const reqs = index(requirements, 'requirement'),
    proof = index(evidence, 'evidence');
  index(cases, 'case');
  const ids = [...reqs.keys(), ...proof.keys(), ...cases.map((x) => x.id)];
  if (new Set(ids).size !== ids.length || ids.includes('qa')) throw Error('Duplicate report anchor');
  for (const e of evidence) {
    if (e.base !== base || e.candidate !== candidate)
      throw Error(`Evidence candidate/base mismatch: ${e.id}`);
    for (const m of e.media ?? [])
      if (typeof m.src !== 'string' || !mediaPattern.test(m.src) || !m.alt || !m.label)
        throw Error(`Invalid embedded media: ${e.id}`);
  }
  if (
    lead &&
    (!proof.has(lead) ||
      proof.get(lead).media?.length !== 2 ||
      !proof.get(lead).media.every((m) => m.src.startsWith('data:image/')))
  )
    throw Error('Lead requires a matching image pair');
  const totals = Object.fromEntries(Object.keys(status).map((key) => [key, 0]));
  for (const c of cases) {
    if (
      typeof c.status !== 'string' ||
      !Object.hasOwn(status, c.status) ||
      !reqs.has(c.requirement) ||
      !c.environment ||
      !c.method ||
      !c.expected
    )
      throw Error(`Invalid case: ${c.id}`);
    if ((c.evidence ?? []).some((id) => !proof.has(id))) throw Error(`Unknown evidence: ${c.id}`);
    if (['pass', 'fail'].includes(c.status) && (!c.observed || !(c.evidence ?? []).length))
      throw Error(`Missing observed result or evidence: ${c.id}`);
    totals[c.status]++;
  }
  const ready =
    requirements.length > 0 &&
    requirements.every((r) => cases.some((c) => c.requirement === r.id && c.status === 'pass')) &&
    cases.every((c) => c.status === 'pass' || (c.optional === true && c.status !== 'fail'));
  const scope = renderScope(report.scope, base, candidate);
  const plan = scope ? `<meta name="jing-plan" content="${report.scope.review_plan}">` : '';
  const scriptHash = createHash('sha256').update(script).digest('base64');
  const hasImages = evidence.some((e) => e.media?.some((m) => m.src.startsWith('data:image/')));
  const row = (c) =>
    `<tr data-status="${c.status}" id="${c.id}"><th scope="row">${c.id} · ${esc(c.title)}${c.optional === true ? ' (선택)' : ''}<span class="cell-note"><a href="#${c.requirement}">${c.requirement}</a></span></th><td>${esc(c.environment)}<span class="cell-note">${esc(c.method)}</span></td><td>${esc(c.expected)}<span class="cell-note">관찰: ${esc(c.observed || '—')}</span></td><td>${fill(ui.status, ui[c.status] + status[c.status])}</td><td>${(c.evidence ?? []).map((id) => `<a href="#${id}">근거 ${id}</a>`).join(' · ') || '—'}</td></tr>`;
  const rows = [...cases]
    .sort((a, b) => Object.keys(status).indexOf(a.status) - Object.keys(status).indexOf(b.status))
    .map(row)
    .join('');
  const representative = lead ? proof.get(lead) : null;
  return `<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="jing-base" content="${esc(base)}"><meta name="jing-candidate" content="${esc(candidate)}"><meta name="jing-checks" content="${ready ? 'ready' : 'open'}">${plan}<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; media-src data:; style-src 'unsafe-inline'; script-src 'sha256-${scriptHash}'; base-uri 'none'; form-action 'none'"><title>${esc(report.title)} · jing-stack</title><style>${css}</style></head><body><header class="top"><div class="shell">${ui.brand}<span class="context">검수 보고서 · ${esc(report.label)}</span></div></header><main><section class="mast"><div>${fill(ready ? ui.accent : ui.status, ready ? ui.pass + '필수 조건 확인 완료' : ui.blocked + '검증할 조건이 남아 있습니다')}<h1>${esc(report.title)}</h1><p class="summary">${esc(report.summary)}</p></div><aside class="action">${fill(ui.panel, `<strong>${esc(report.decision)}</strong><p>${esc(report.risk)}</p>`)}</aside></section><div class="bar" aria-label="QA 상태 요약">${Object.entries(
    totals,
  )
    .map(([key, n]) => fill(ui.metric, `${status[key]} <b data-total="${key}">${n}</b>`))
    .join('')}</div>
${representative ? `<section class="block lead" id="${representative.id}"><div class="block-head"><h2>무엇이 바뀌었나</h2><a href="#qa">QA 항목 보기 ↓</a></div>${figures(representative.media)}<p class="legend">${esc(representative.note)}</p></section>` : ''}
${renderStudy(report.study, evidence)}
${findings.length ? `<section class="block findings">${fill(ui.panel, `<h3>남은 검증과 발견 사항</h3>${findings.map((f) => `<p><strong>${esc(f.title)}</strong> — ${esc(f.detail)}</p>`).join('')}`)}</section>` : ''}
  <section class="block" id="qa"><div class="block-head"><h2>요구사항과 QA</h2><div class="filter">상태 ${fill(
    ui.filter,
    Object.entries(status)
      .map(([key, value]) => `<option value="${key}">${value}</option>`)
      .join(''),
  )}</div></div><ul class="guide">${requirements.map((r) => `<li id="${r.id}"><strong>${r.id}</strong> · ${esc(r.title)}</li>`).join('')}</ul>${flow.length ? `<div class="flow" aria-label="확인한 변경 경로">${flow.map((s) => `<span>${esc(s)}</span>`).join('<span aria-hidden="true" class="arrow">→</span>')}</div>` : ''}${fill(ui.frame, `<div class="table-wrap"><table><caption>시나리오별 기대·관찰 결과</caption><thead><tr><th scope="col">시나리오</th><th scope="col">환경</th><th scope="col">기대와 관찰</th><th scope="col">상태</th><th scope="col">증거</th></tr></thead><tbody>${rows}</tbody></table><p class="empty-result" role="status" hidden>이 상태에 해당하는 검수 항목이 없습니다.</p></div>`)}</section>
  <section class="block"><div class="block-head"><h2>검증 근거</h2><span>이미지·영상·기록</span></div>${evidence.map((e) => (e.id === lead ? `<article class="evidence"><h3>${e.id} · ${esc(e.title)}</h3><p><a href="#${e.id}">상단 전후 화면 보기</a></p></article>` : `<article class="evidence" id="${e.id}"><h3>${e.id} · ${esc(e.title)}</h3><p>${esc(e.note)}</p>${figures(e.media ?? [])}</article>`)).join('')}</section>
  ${scope ? fill(ui.panel, scope) : ''}<details class="meta"><summary>기준 및 후보 식별자</summary><p>기준 <code>${esc(base)}</code><br>후보 <code>${esc(candidate)}</code></p></details><footer>읽기 전용 보고서 · 승인과 게시는 기존 채팅 흐름에서 진행</footer></main>${hasImages ? viewer : ''}<script>${script}</script></body></html>`;
}

export function renderSourcePage(study) {
  const content = renderStudy(study, [], true);
  return `<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>${esc(study.question)} · Jing Stack</title><style>${css}</style></head>
<body class="source-page"><header class="top"><div class="shell">${ui.brand}${fill(ui.metric, study.ui ? '화면 관찰' : '코드 선례')}</div></header>
<main>${content}
<footer>${study.ui ? '제공된 화면 관찰을 정리했습니다. 서비스 내부 구현은 미확인입니다.' : '고정한 소스에서 확인한 범위입니다.'} 확인 방법은 제안이며 실행 결과는 별도 검수 보고서에서 다룹니다.</footer>
</main></body></html>`;
}

async function main(argv) {
  const standalone = argv[0] === 'study';
  const [input, output, ...options] = standalone ? argv.slice(1) : argv;
  if (!input || !output) throw Error('Use [study] input.json output.html');
  const report = JSON.parse(await readFile(input, 'utf8'));
  let logic;
  while (options.length) {
    const flag = options.shift(),
      path = options.shift();
    if (flag === '--logic' && path && logic === undefined) {
      logic = JSON.parse(await readFile(path, 'utf8'));
      continue;
    }
    if (!path || standalone || !['--study', '--preflight'].includes(flag))
      throw Error('Use --study trace.json, --logic comparison.json or --preflight details.json');
    const field = flag === '--study' ? 'study' : 'scope';
    if (Object.hasOwn(report, field)) throw Error('Duplicate ' + field);
    report[field] = JSON.parse(await readFile(path, 'utf8'));
  }
  if (logic !== undefined) {
    const study = standalone ? report : report.study;
    if (
      !(study?.sources?.[0]?.product || (study?.ui && study.sources?.length === 0)) ||
      logic?.schema !== 1 ||
      !Array.isArray(logic.sources) ||
      !logic.sources.length ||
      logic.sources.some((entry) => entry.product)
    )
      throw Error('Use --logic with a product and a separate implementation study');
    study.sources.push(...logic.sources);
  }
  await writeFile(output, standalone ? renderSourcePage(report) : renderReview(report), {
    mode: 0o600,
    flag: 'wx',
  });
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  main(process.argv.slice(2)).catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
