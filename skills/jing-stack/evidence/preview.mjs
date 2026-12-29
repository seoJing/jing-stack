/** Offline PR and blog exports. Only the explicit edit command starts a loopback listener. */
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { ui, fill } from './ui.mjs';
import { esc, line, prose } from './markdown.mjs';

const hash = (s, format = 'hex') => createHash('sha256').update(s).digest(format);
const styles = ui.css + (await readFile(new URL('./preview.css', import.meta.url), 'utf8'));

const editor = await readFile(new URL('./pr-editor.js', import.meta.url), 'utf8');
const themeScript = `
const theme=document.querySelector('#theme');
theme.addEventListener('click',()=>{
  const dark=document.documentElement.classList.toggle('dark');
  theme.setAttribute('aria-pressed',String(dark));
  theme.querySelector('span').textContent=dark?'밝게':'어둡게';
});`;

function page(kind, title, markup) {
  const script = kind === 'pr' ? themeScript + '\n' + editor : themeScript;
  const csp = `default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-${hash(script, 'base64')}'; base-uri 'none'; form-action 'none'`;
  return `<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="${csp}"><meta name="referrer" content="no-referrer">
<title>${esc(title)} · Jing Stack</title><style>${styles}</style></head>
<body class="${kind}">${markup}<script>${script}</script></body></html>`;
}

const icon = (d) =>
  `<svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.4">${d}</svg>`;
const branch = icon(
  '<circle cx="3" cy="3" r="1.65"/><circle cx="3" cy="13" r="1.65"/><circle cx="13" cy="13" r="1.65"/><path d="M3 5v6M13 11V5a2 2 0 0 0-2-2H7m2-2L7 3l2 2"/>',
);
const theme = ui.theme;
const item = (title, value) => `<div class="item"><dt>${title}</dt><dd>${value}</dd></div>`;

const oid = (value) => typeof value === 'string' && /^[\da-f]{40}(?:[\da-f]{24})?$/.test(value);
const fingerprint = (value) => typeof value === 'string' && /^[\da-f]{64}$/.test(value);
function metadata(data) {
  const fields = ['repo', 'author', 'title', 'base', 'head', 'commit'];
  const names = [...fields, 'baseSha', 'candidate', 'draft', 'example', 'review'];
  if (
    !data ||
    Object.keys(data).some((k) => !names.includes(k)) ||
    fields.some((k) => !line(data[k])) ||
    !/^[a-z0-9][a-z0-9-]*\/[\w.-]+$/i.test(data.repo) ||
    /\/\.{1,2}$/.test(data.repo) ||
    !(oid(data.baseSha) || (data.example === true && data.baseSha == null)) ||
    !(fingerprint(data.candidate) || (data.example === true && data.candidate == null)) ||
    data.head === data.base ||
    [data.head, data.base].some(
      (b) =>
        b.startsWith('-') ||
        b === '@' ||
        /[~^:?*[\s\\]|\.{2}|@\{|\.$/.test(b) ||
        b.split('/').some((part) => !part || part.startsWith('.') || part.endsWith('.lock')),
    ) ||
    typeof data.draft !== 'boolean' ||
    ('example' in data && typeof data.example !== 'boolean')
  )
    throw Error(
      'Invalid PR metadata. Check the repository, branch pair, title, commit, draft flag and fingerprints.',
    );
  const meta = Object.fromEntries(names.map((k) => [k, data[k] ?? null]));
  meta.example = data.example === true;
  if ('review' in data) {
    const { rounds, original, changes } = data.review ?? {};
    if (
      !Number.isInteger(rounds) ||
      rounds < 1 ||
      rounds > 20 ||
      !fingerprint(original) ||
      !meta.candidate ||
      (rounds === 1) !== (original === meta.candidate) ||
      !line(changes, 1000) ||
      Object.keys(data.review).length !== 3
    )
      throw Error('Include the verified first candidate, round count and a concise local change summary.');
    meta.review = { rounds, original, changes };
  }
  return meta;
}

function reviewSummary(meta) {
  if (!meta.review) return '';
  const { rounds, original, changes } = meta.review;
  return item(
    `${meta.example ? '모의 ' : ''}OCR ${rounds}회 · ${rounds === 1 ? '첫 검토 통과' : '수정 후 통과'}`,
    `${esc(changes)}<code>${original.slice(0, 10)}${rounds > 1 ? ' → ' + meta.candidate.slice(0, 10) : ''}</code>`,
  );
}

function composer(title, body, rendered) {
  return `<div class="bar" role="tablist" aria-label="본문 표시 방식">
        <button role="tab" type="button" id="t-preview" aria-selected="true" aria-controls="preview">미리보기</button>
        <button role="tab" type="button" id="t-source" aria-selected="false" aria-controls="source" tabindex="-1">Markdown 편집</button>
      </div>
      <div class="panes">
        <div role="tabpanel" id="source" aria-labelledby="t-source" hidden>
          <label for="pr-title">PR 제목</label>
          <input id="pr-title" value="${esc(title)}" autocomplete="off">
          ${ui.format}
          <textarea id="raw" aria-label="PR 본문" autocomplete="off" spellcheck="false">
${esc(body).replaceAll('\r', '&#13;')}</textarea>
        </div>
        <div role="tabpanel" id="preview" aria-labelledby="t-preview" class="prose" tabindex="0">${rendered}</div>
      </div>
      <div class="actions"><span id="copied" role="status"></span>${ui.copy}${ui.saveDraft}</div>`;
}

export function renderPr(input, body) {
  const meta = metadata(input);
  const rendered = prose(body);
  const [owner, repo] = meta.repo.split('/');
  const avatar = `<span class="avatar" aria-hidden="true">${esc(Array.from(meta.author)[0].toUpperCase())}</span>`;
  const document = (id) =>
    page(
      'pr',
      meta.title,
      `
<header class="site"><div class="repo">${ui.brand}<span class="slash">/</span><span>${esc(owner)}</span><span class="slash">/</span><strong>${esc(repo)}</strong></div>
<div class="tools"><span class="origin">${!meta.candidate ? '검토 전 초안 · ' : meta.example ? '예제 · ' : ''}로컬 미리보기</span>${theme}</div></header>
<div class="repo-tab">${branch} Pull requests</div>
<main>
  <h1>${esc(meta.title)}</h1>
  <div class="merge">
    ${fill(meta.draft ? ui.status : ui.accent, branch + (meta.draft ? 'Draft' : 'Open 예정'))}
    <strong>${esc(meta.author)}</strong>
    <span class="branches"><code>${esc(meta.base)}</code><span role="img" aria-label="병합 방향">←</span><code>${esc(meta.head)}</code></span>
  </div>
  <div class="layout">
    <div class="timeline">${avatar}<div class="thread">
      <div class="byline"><strong>${esc(meta.author)}</strong> <span>PR 본문</span>${ui.author}</div>
      ${composer(meta.title, body, rendered)}
    </div></div>
    <aside><h2>게시 전 확인</h2>
      <dl>${reviewSummary(meta)}${item('저장소', esc(meta.repo))}${item('커밋 메시지', esc(meta.commit))}
      ${item('대상', meta.draft ? '초안 PR' : '일반 PR')}
      ${item('기준 커밋', `<code>${meta.baseSha ?? '미확정'}</code>`)}
      ${item('검토 대상', `<code>${meta.candidate ?? '검토 전'}</code>`)}</dl>
      <details><summary>미리보기 식별자</summary><code id="original-id">${id}</code></details>
    </aside>
  </div>
  <footer><strong>Jing Stack</strong> · 게시 전 2차 확인용입니다. 원격 이미지와 HTML은 불러오지 않으며 GitHub에서 보이는 결과와 차이가 있을 수 있습니다.</footer>
</main>`,
    );
  const id = hash(JSON.stringify(['jing-pr-v2', meta, body, document('')]));
  return { html: document(id), id };
}

export function renderPost(markdown) {
  const match = /^# ([^\n]+)\n+/.exec(markdown.replaceAll('\r\n', '\n'));
  if (!match || !match[1].trim()) throw Error('Start the Markdown article with # and a title.');
  const title = match[1].trim();
  const toc = [];
  const article = prose(markdown.replaceAll('\r\n', '\n').slice(match[0].length), toc);
  return page(
    'post',
    title,
    `<header class="site"><div class="repo">${ui.brand}<span class="slash">/</span>글 미리보기</div>${theme}</header>
    <main><article><h1>${esc(title)}</h1><div class="prose">${article}</div></article>
    ${toc.length ? `<nav aria-label="글 목차"><strong>목차</strong>${toc.map((e) => `<a href="#${e.id}">${esc(e.title)}</a>`).join('')}</nav>` : ''}</main>
    <footer>비공개 초안 · 원문 Markdown을 수정해 다시 내보낼 수 있습니다.</footer>`,
  );
}

export const readText = async (file) =>
  new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(await readFile(file));
const save = (path, html) => writeFile(path, html, { mode: 0o600, flag: 'wx' });

// The editor owns only the title and body. Never merge untrusted fields into the publishing metadata.
export async function applyEdit(info, body, edit, directory) {
  if (edit?.preview !== renderPr(info, body).id) throw Error('This edit belongs to a different preview.');
  if (
    Object.keys(edit).length !== 3 ||
    typeof edit.body !== 'string' ||
    !edit.body.isWellFormed() ||
    typeof edit.title !== 'string' ||
    !edit.title.isWellFormed()
  )
    throw Error('Invalid edit.');
  const next = { ...info, title: edit.title };
  const { id, html } = renderPr(next, edit.body);
  if (id === edit.preview) throw Error('No changes.');
  await mkdir(directory, { mode: 0o700 });
  await save(join(directory, 'pr.json'), JSON.stringify(next, null, 2) + '\n');
  await save(join(directory, 'body.md'), edit.body);
  await save(join(directory, 'pr.html'), html);
  return { directory, preview: id, example: !!info.example };
}

async function main(args) {
  if (args[0] === 'edit' && args.length === 4) {
    const { serve } = await import('./edit.mjs');
    return serve(...args.slice(1));
  }
  if (args[0] === 'apply' && args.length === 5) {
    const [, meta, md, edits, out] = args;
    const result = await applyEdit(
      JSON.parse(await readText(meta)),
      await readText(md),
      JSON.parse(await readText(edits)),
      out,
    );
    console.log(JSON.stringify(result));
    return;
  }
  if (args[0] === 'blog' && args.length === 3) return save(args[2], renderPost(await readText(args[1])));
  if (args[0] !== 'pr' || ![4, 8].includes(args.length))
    throw Error(
      'Use pr meta.json body.md preview.html [--check APPROVED --verified verification.json] or edit meta.json body.md NEW_DIR or apply meta.json body.md edits.json NEW_DIR or blog draft.md preview.html',
    );
  const [, metaPath, bodyPath, output, check, approved, flag, proofPath] = args;
  const info = JSON.parse(await readText(metaPath));
  const { html, id } = renderPr(info, await readText(bodyPath));
  if (args.length === 8) {
    if (check !== '--check' || flag !== '--verified' || info.example)
      throw Error('Use a real preview and a current gate result.');
    const proof = JSON.parse(await readText(proofPath));
    if (
      proof.verified !== true ||
      proof.base !== info.baseSha ||
      proof.branch !== info.head ||
      proof.candidate !== info.candidate ||
      proof.review?.rounds !== info.review?.rounds ||
      proof.review?.original !== info.review?.original ||
      (proof.commit != null && (!oid(proof.commit) || proof.message !== info.commit)) ||
      approved !== id ||
      (await readText(output)) !== html
    )
      throw Error('Preview mismatch or example. Do not publish.');
    console.log(
      JSON.stringify({
        matches: true,
        preview: id,
        commit: proof.commit ?? null,
        candidate: info.candidate,
        repo: info.repo,
        base: info.base,
        head: info.head,
      }),
    );
  } else {
    await save(output, html);
    console.log(JSON.stringify({ preview: id, example: !!info.example, candidate: info.candidate }));
  }
}
if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  main(process.argv.slice(2)).catch((err) => {
    console.error(err.message);
    process.exitCode = 1;
  });
}
