import { readFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

const status = {
  fail: '실패', blocked: '차단', 'not-run': '미실행', unknown: '기록 없음', pass: '통과',
};
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const idPattern = /^[A-Za-z][A-Za-z0-9_-]*$/;
const mediaPattern = /^data:(image\/(?:png|jpeg|webp)|video\/mp4);base64,[A-Za-z0-9+/]+={0,2}$/;
const css = `
:root{color-scheme:light;--ink:#172822;--muted:#4b6258;--paper:#f4f6f1;--line:#d3dcd4;--green:#174d3b;--white:#fff;--warm:#fff2d8;--brown:#6c460f;font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;background:var(--paper);color:var(--ink)}
*{box-sizing:border-box}body{margin:0;font-size:15px;line-height:1.6;word-break:keep-all;overflow-wrap:anywhere}main,.shell{width:min(1120px,calc(100% - 56px));margin:auto}main{padding:38px 0 70px}.top{background:#153b30;color:#eef9f0}.shell{display:flex;justify-content:space-between;align-items:center;gap:.6rem;min-height:58px}.shell strong{letter-spacing:.11em}.shell span{font-size:12px;color:#d6e7d7;text-align:right}.eyebrow{font:700 11px/1.5 ui-monospace,SFMono-Regular,monospace;letter-spacing:.15em;text-transform:uppercase;color:var(--green)}.mast{display:grid;grid-template-columns:minmax(0,1fr) minmax(260px,.53fr);gap:28px;align-items:start;margin-bottom:24px}.mast h1{font-size:clamp(28px,4vw,51px);margin:4px 0 7px;line-height:1.17;letter-spacing:-.055em}.summary{color:var(--muted);margin:.4rem 0 0}.action{background:var(--warm);border:1px solid #e6cd9f;padding:15px 18px;border-radius:9px;color:var(--brown)}.action .eyebrow{color:var(--brown)}.action p{margin:5px 0 0}.bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:9px 0 20px}.pill,.badge{display:inline-flex;align-items:center;gap:.35rem;border-radius:5px;padding:3px 8px;font-size:12px;font-weight:650;white-space:nowrap;background:#e8ede8;color:#374b40}.pill{border:1px solid var(--line)}.pill b{font-variant-numeric:tabular-nums}[data-kind=pass]{background:#e2f0e3;color:#195037}[data-kind=fail]{background:#f8e3de;color:#822b24}[data-kind=blocked],[data-kind=not-run]{background:#faeed6;color:#68440d}h2{margin:0;font-size:23px;letter-spacing:-.035em}h3{margin:0;font-size:17px}.block{margin:28px 0}.block-head{display:flex;justify-content:space-between;align-items:baseline;gap:9px;margin-bottom:9px;flex-wrap:wrap}.small,.block-head span{color:var(--muted);font-size:13px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}figure{margin:0;min-width:0;background:var(--white);border:1px solid var(--line);border-radius:9px;overflow:hidden}
figcaption { padding: 7px 11px; font-size: 13px; line-height: 1.5; color: var(--muted); }
figure img, figure video {
  display: block;
  max-width: 100%;
  height: auto;
  margin-inline: auto;
  object-fit: contain;
}
.lead figure img { max-height: 480px; }
.legend { margin: 9px 0 0; color: var(--muted); font-size: 13px; }
a { color: var(--green); text-underline-offset: 3px; }
a:focus-visible, select:focus-visible, video:focus-visible, summary:focus-visible {
  outline: 2px solid var(--green);
  outline-offset: 3px;
}
.findings { background: var(--white); border: 1px solid var(--line); border-radius: 9px; padding: 17px 19px; }
.findings p { margin: 7px 0; color: var(--muted); font-size: 14px; }
.filter { display: none; }
.filter.ready { display: flex; gap: 7px; align-items: center; color: var(--muted); font-size: 12px; }
.filter select {
  font: inherit;
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 7px 9px;
  color: var(--ink);
  background: var(--white);
}
.guide { margin: 12px 0; padding: 10px 16px 10px 32px; background: var(--white); border: 1px solid var(--line); border-radius: 8px; font-size: 13px; }
.flow { display: flex; flex-wrap: wrap; gap: 7px; margin: 13px 0; align-items: center; }
.flow span { border: 1px solid var(--line); border-radius: 5px; padding: 3px 8px; font-size: 12px; color: var(--green); background: var(--white); }
.flow .arrow { background: none; border: 0; padding: 0; color: var(--muted); }
.table-wrap { border: 1px solid var(--line); border-radius: 9px; background: var(--white); }
table { width: 100%; border-collapse: collapse; text-align: left; font-size: 13px; }
caption { text-align: left; padding: 10px 12px; color: var(--muted); font-size: 12px; }
thead th { background: #e7eee8; padding: 10px 12px; color: var(--green); }
tbody td, tbody th { border-top: 1px solid var(--line); padding: 11px 12px; vertical-align: top; }
.cell-note { display: block; color: var(--muted); margin-top: 4px; font-weight: 400; }
tr[hidden] { display: none; }
.evidence { border-top: 1px solid var(--line); padding: 17px 0; }
.evidence p { color: var(--muted); font-size: 13px; }
.evidence .grid { align-items: start; }
.evidence figure video { max-height: 510px; }
.meta { margin-top: 16px; background: var(--white); border: 1px solid var(--line); padding: 12px 15px; border-radius: 8px; font-size: 13px; }
.meta summary { cursor: pointer; font-weight: 700; }
footer { color: var(--muted); font-size: 12px; margin-top: 17px; }
@media (max-width: 660px) {
  main, .shell { width: calc(100% - 28px); }
  main { padding-top: 22px; }
  .mast { grid-template-columns: 1fr; gap: 11px; margin-bottom: 12px; }
  .action { padding: 10px 12px; }
  .bar { padding-bottom: 13px; }
  .grid { gap: 6px; }
  .lead figure img { max-height: 300px; }
  figcaption { padding: 5px 6px; font-size: 11px; }
  table, tbody, tr, td, th[scope=row] { display: block; }
  thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  tbody tr { padding: 8px 10px; border-top: 1px solid var(--line); }
  tbody td, tbody th { border: 0; padding: 3px 0; }
  .cell-note { display: inline; margin-left: 4px; }
  .block { margin: 20px 0; }
}
`;
const filterJs = `const form=document.querySelector('.filter');const select=form.querySelector('select');form.classList.add('ready');select.addEventListener('change',()=>{for(const row of document.querySelectorAll('tr[data-status]'))row.hidden=select.value!=='all'&&row.dataset.status!==select.value;});`;

function index(items, name) {
  const byId = new Map();
  for (const item of items) {
    if (!idPattern.test(item.id ?? '') || byId.has(item.id)) throw Error(`Invalid or duplicate ${name} id`);
    byId.set(item.id,item);
  }
  return byId;
}
function figures(group) {
  return group.length ? `<div class="grid">${group.map(m => `<figure><figcaption>${esc(m.label)}</figcaption>${m.src.startsWith('data:video/') ? `<video src="${m.src}" controls playsinline preload="metadata" aria-label="${esc(m.alt)}"></video>` : `<img src="${m.src}" alt="${esc(m.alt)}">`}</figure>`).join('')}</div>` : '';
}
export function renderReview(report) {
  const {requirements, cases, evidence, base, candidate, lead, findings = [], flow = []} = report;
  if (!base || !candidate) throw Error('Missing base or candidate');
  const reqs = index(requirements,'requirement'), proof = index(evidence,'evidence');
  index(cases,'case');
  const ids = [...reqs.keys(),...proof.keys(),...cases.map(x=>x.id)];
  if (new Set(ids).size !== ids.length || ids.includes('qa')) throw Error('Duplicate report anchor');
  for (const e of evidence) {
    if (e.base !== base || e.candidate !== candidate) throw Error(`Evidence candidate/base mismatch: ${e.id}`);
    for (const m of e.media ?? []) if (!mediaPattern.test(m.src ?? '') || !m.alt || !m.label) throw Error(`Invalid embedded media: ${e.id}`);
  }
  if (lead && (!proof.has(lead) || proof.get(lead).media?.length !== 2 || !proof.get(lead).media.every(m=>m.src.startsWith('data:image/')))) throw Error('Lead requires a matching image pair');
  const totals = Object.fromEntries(Object.keys(status).map(key => [key,0]));
  for (const c of cases) {
    if (!Object.hasOwn(status,c.status) || !reqs.has(c.requirement) || !c.environment || !c.method || !c.expected) throw Error(`Invalid case: ${c.id}`);
    if ((c.evidence ?? []).some(id=>!proof.has(id))) throw Error(`Unknown evidence: ${c.id}`);
    if (['pass','fail'].includes(c.status) && (!c.observed || !(c.evidence ?? []).length)) throw Error(`Missing observed result or evidence: ${c.id}`);
    totals[c.status]++;
  }
  const row = c => `<tr data-status="${c.status}" id="${c.id}"><th scope="row">${c.id} · ${esc(c.title)}<span class="cell-note"><a href="#${c.requirement}">${c.requirement}</a></span></th><td>${esc(c.environment)}<span class="cell-note">${esc(c.method)}</span></td><td>${esc(c.expected)}<span class="cell-note">관찰: ${esc(c.observed || '—')}</span></td><td><span class="badge" data-kind="${c.status}">${status[c.status]}</span></td><td>${(c.evidence ?? []).map(id=>`<a href="#${id}">근거 ${id}</a>`).join(' · ') || '—'}</td></tr>`;
  const rows = [...cases].sort((a,b)=>Object.keys(status).indexOf(a.status)-Object.keys(status).indexOf(b.status)).map(row).join('');
  const representative = lead ? proof.get(lead) : null;
  return `<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>${esc(report.title)} · jing-stack</title><style>${css}</style></head><body><header class="top"><div class="shell"><strong>JING_STACK / QA</strong><span>${esc(report.label)}</span></div></header><main><section class="mast"><div><div class="eyebrow">Verification brief</div><h1>${esc(report.title)}</h1><p class="summary">${esc(report.summary)}</p></div><aside class="action"><div class="eyebrow">검수 판단</div><p><strong>${esc(report.decision)}</strong></p><p>${esc(report.risk)}</p></aside></section><div class="bar" aria-label="QA 상태 요약">${Object.entries(totals).map(([key,n])=>`<span class="pill" data-kind="${key}">${status[key]} <b data-total="${key}">${n}</b></span>`).join('')}</div>
  ${representative ? `<section class="block lead" id="${representative.id}"><div class="block-head"><h2>무엇이 바뀌었나</h2><a href="#qa">QA 항목 보기 ↓</a></div>${figures(representative.media)}<p class="legend">${esc(representative.note)}</p></section>` : ''}
  ${findings.length ? `<section class="block findings"><h3>남은 검증과 발견 사항</h3>${findings.map(f=>`<p><strong>${esc(f.title)}</strong> — ${esc(f.detail)}</p>`).join('')}</section>` : ''}
  <section class="block" id="qa"><div class="block-head"><h2>요구사항과 QA</h2><label class="filter">상태 <select aria-label="QA 상태 필터"><option value="all">전체</option>${Object.entries(status).map(([key,value])=>`<option value="${key}">${value}</option>`).join('')}</select></label></div><ul class="guide">${requirements.map(r=>`<li id="${r.id}"><strong>${r.id}</strong> · ${esc(r.title)}</li>`).join('')}</ul>${flow.length ? `<div class="flow" aria-label="확인한 변경 경로">${flow.map(s=>`<span>${esc(s)}</span>`).join('<span aria-hidden="true" class="arrow">→</span>')}</div>` : ''}<div class="table-wrap"><table><caption>시나리오별 기대·관찰 결과</caption><thead><tr><th scope="col">시나리오</th><th scope="col">환경</th><th scope="col">기대와 관찰</th><th scope="col">상태</th><th scope="col">증거</th></tr></thead><tbody>${rows}</tbody></table></div></section>
  <section class="block"><div class="block-head"><h2>검증 근거</h2><span>이미지·영상·기록</span></div>${evidence.map(e=>e.id===lead ? `<article class="evidence"><h3>${e.id} · ${esc(e.title)}</h3><p><a href="#${e.id}">상단 전후 화면 보기</a></p></article>` : `<article class="evidence" id="${e.id}"><h3>${e.id} · ${esc(e.title)}</h3><p>${esc(e.note)}</p>${figures(e.media ?? [])}</article>`).join('')}</section><details class="meta"><summary>기준 및 후보 식별자</summary><p>기준 <code>${esc(base)}</code><br>후보 <code>${esc(candidate)}</code></p></details><footer>읽기 전용 보고서 · 승인과 게시는 기존 채팅 흐름에서 진행</footer></main><script>${filterJs}</script></body></html>`;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const [input,output] = process.argv.slice(2);
  if (!input || !output) throw Error('Usage: node review-report.mjs report.json report.html');
  await writeFile(output,renderReview(JSON.parse(await readFile(input,'utf8'))),{mode:0o600,flag:'wx'});
}