import { createHash } from 'node:crypto';
const esc = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const lineLabels = { caller: '호출부', implementation: '구현', test: '테스트' };
const digest = (s) => typeof s === 'string' && /^[a-f0-9]{64}$/.test(s);
const text = (s) => typeof s === 'string' && s.trim();
const identifier = (s) => typeof s === 'string' && /^[a-zA-Z0-9][\w.-]{0,79}$/.test(s);
const count = (n) => Number.isSafeInteger(n) && n >= 0;

function renderObservation(note) {
  if (note === undefined) return '';
  if (
    !text(note?.method) ||
    !text(note.limit) ||
    !Array.isArray(note.steps) ||
    !note.steps.length ||
    note.steps.length > 12 ||
    !note.steps.every((row) => text(row?.action) && text(row?.result))
  )
    throw Error('Incomplete observation notes');
  return `<section class="observation"><h3>별도 화면 관찰 기록</h3><p>${esc(note.method)}</p>
    <dl>${note.steps.map((s) => `<dt>${esc(s.action)}</dt><dd>${esc(s.result)}</dd>`).join('')}</dl>
    <p>${esc(note.limit)}</p></section>`;
}

function productDetails(product, anchors, hasLicense) {
  const { name, url, entry, focus, connections, identity, omitted, unknown, files, bytes, tests } = product;
  const ids = new Set(anchors.map((a) => a.id));
  if (
    !text(name) ||
    !text(url) ||
    !/^https:\/\/[A-Za-z0-9.-]+\.[A-Za-z]{2,63}(?:\/[\w./~-]*)?$/.test(url) ||
    !identifier(entry) ||
    !ids.has(entry) ||
    !identifier(focus) ||
    !text(unknown) ||
    ![omitted?.nodes, omitted?.edges, files, bytes].every(count) ||
    files < 1 ||
    bytes < 1 ||
    product.scope !== 'source-only' ||
    identity?.role !== 'identity' ||
    !Array.isArray(connections) ||
    !connections.length ||
    ids.size !== anchors.length ||
    ![...ids].every(identifier) ||
    !connections.every(
      (pair) => Array.isArray(pair) && pair.length === 2 && pair.every((key) => ids.has(key)),
    ) ||
    tests !== (anchors.some((n) => n.role === 'test') ? 'located' : 'not-located')
  )
    throw Error('Invalid product evidence');
  const path = connections.map(([a, b]) => `<code>${esc(a)} → ${esc(b)}</code>`).join(' · ');
  return `<p><a href="${esc(url)}" target="_blank" rel="noreferrer noopener">${esc(name)} ↗</a> ·
    ${esc(focus)} · 파일 ${files}개 · ${bytes.toLocaleString('en-US')} B · 선택한 구간 ${anchors.length}개 · 제외 ${omitted.nodes}개</p>
    <p>소스에서 서비스 주소를 확인했습니다. 배포 버전과의 일치는 미확인입니다.
    ${tests === 'located' ? '원본 테스트 위치를 찾았습니다.' : '이 범위의 원본 테스트는 찾지 못했습니다.'}
    ${hasLicense ? '' : '코드 사용 조건 미확인 · 원문 추출 제외'}</p>
${renderObservation(product.observation)}
    <details><summary>확인한 연결 ${connections.length}개</summary><p>${path}</p>
    <p>연결한 두 구간에서 공통 식별자를 확인했습니다. 실행 순서와 분기 조건은 원문에서 확인하세요.</p></details>`;
}

function sourceCard(source, i, proof) {
  const { repo, revision, anchors, product } = source;
  if (
    !text(repo) ||
    !text(revision) ||
    !(repo === 'local' || /^[\w-]+\/[\w-][\w.-]*$/.test(repo)) ||
    !/^[0-9a-f]{40}(?:[0-9a-f]{24})?$/.test(revision) ||
    !Array.isArray(anchors) ||
    !(product ? ['caller', 'implementation'] : Object.keys(lineLabels)).every((role) =>
      anchors.some((a) => a.role === role),
    ) ||
    !['observed', 'take', 'leave', 'revisit', 'probe'].every((key) => text(source[key]))
  )
    throw Error('Incomplete source trace');
  const ref = (path, title, fragment = '') => {
    if (!text(path) || path.split('/').some((part) => ['.', '..', ''].includes(part)))
      throw Error('Invalid source path');
    if (repo === 'local') return `<code>${title}</code>`;
    const link = `https://github.com/${repo}/blob/${revision}/${path.split('/').map(encodeURIComponent).join('/')}${fragment}`;
    return `<a rel="noreferrer noopener" target="_blank" href="${esc(link)}">${title} ↗</a>`;
  };
  const noLicense = product && source.license == null && source.licenseSha256 == null;
  const context = product ? productDetails(product, anchors, !noLicense) : '';
  const refs = (product ? [product.identity, ...anchors] : anchors).map(
    ({ role, path, start, end, sha256, id }, index) => {
      const identity = product && index === 0;
      if (
        !digest(sha256) ||
        !text(role) ||
        !(identity ? role === 'identity' : Object.hasOwn(lineLabels, role)) ||
        !Number.isSafeInteger(start) ||
        !Number.isSafeInteger(end) ||
        start < 1 ||
        end < start ||
        end - start >= 60
      )
        throw Error('Invalid line reference');
      const label = identity ? '서비스 주소' : (product ? esc(id) + ' · ' : '') + lineLabels[role];
      return ref(path, `${label} · ${esc(path)} L${start}–${end}`, `#L${start}-L${end}`);
    },
  );
  if (!noLicense && (repo !== 'local' || source.license)) {
    if (!digest(source.licenseSha256)) throw Error('Missing license source');
    refs.push(ref(source.license, '라이선스'));
  }
  for (const entry of proof.filter((e) => e.source === sourceKey(source))) {
    refs.push(`<a href="#${esc(entry.id)}">이 작업에서 확인 · ${esc(entry.title)}</a>`);
  }
  const pairs = [
    ['선택', source.take],
    ['제외', source.leave],
    ['다시 볼 때', source.revisit],
    ['확인 방법', source.probe],
    ...(product ? [['미확인', product.unknown]] : []),
  ];
  return `<details class="study-row" ${i === 0 ? 'open' : ''}><summary>${product ? esc(product.focus) + ' · ' : ''}${esc(repo)} <code>${revision.slice(0, 8)}</code></summary>
    ${context}<p>${esc(source.observed)}</p><dl>${pairs.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
    <div class="refs">${refs.join('')}</div></details>`;
}

const sourceKey = (s) => s.repo + '@' + s.revision + (s.product ? '#' + s.product.focus : '');

export function renderStudy(study, proof = [], standalone = false) {
  const tagged = proof.filter((e) => e.source !== undefined);
  if (study === undefined && !tagged.length && !standalone) return '';
  if (tagged.some((e) => !study?.sources?.some((s) => sourceKey(s) === e.source)))
    throw Error('Evidence references a missing source revision');
  if (study?.schema !== 1 || !text(study.question) || !text(study.local) || !study.sources?.length)
    throw Error('Invalid source study');
  const title = standalone ? 'h1' : 'h2';
  return `<section class="block study"><div class="block-head"><${title}>${esc(study.question)}</${title}>
    <span>코드 선례 ${study.sources.length}건</span></div><p>${esc(study.local)}</p>
    ${study.sources.map((entry, i) => sourceCard(entry, i, tagged)).join('')}</section>`;
}

export function renderScope(scope, base, candidate) {
  if (scope === undefined) return '';
  if (
    scope.base !== base ||
    scope.candidate !== candidate ||
    !text(scope.branch) ||
    !Array.isArray(scope.paths) ||
    !scope.paths.length ||
    !scope.paths.every(text) ||
    !Number.isSafeInteger(scope.bytes) ||
    scope.limit !== 100000 ||
    scope.bytes < 1 ||
    scope.bytes > scope.limit
  )
    throw Error('Preflight does not match this report');
  const images = Object.keys(scope.local_images ?? {});
  const { branch, paths, bytes, limit, max_rounds, window_minutes } = scope;
  const plan = [branch, paths, images, bytes, limit, max_rounds, window_minutes];
  if (
    !Number.isSafeInteger(max_rounds) ||
    max_rounds < 1 ||
    max_rounds > 20 ||
    !Number.isSafeInteger(window_minutes) ||
    window_minutes < 1 ||
    window_minutes > 1440 ||
    createHash('sha256').update(JSON.stringify(plan)).digest('hex') !== scope.review_plan
  )
    throw Error('Inconsistent review budget or file list. Run preflight again.');
  return `<section class="scope"><h2>외부 검토 범위</h2>
    <p>실제 검토를 승인하면 Claude Code 구독으로 아래 파일의 텍스트 패치와 수정본, 파일별 지문, OCR 규칙, 검토 지시문을 Anthropic에 전송합니다. 보고서와 화면 자료는 로컬에 남습니다.</p>
    <p><strong>첫 검토 포함 최대 ${max_rounds}회</strong> · 준비 시점부터 ${window_minutes}분 이내에 시작합니다. 같은 파일에서 확인한 지적의 수정본만 다시 검토합니다.</p>
    <details open><summary>${esc(scope.branch)} · ${scope.paths.length}개 파일 · 첫 입력 ${scope.bytes.toLocaleString('en-US')} B</summary>
    <ul>${scope.paths.map((path) => `<li><code>${esc(path)}</code></li>`).join('')}</ul>
    ${images.length ? `<p>로컬에서만 검사하는 이미지 · ${images.map(esc).join(', ')}</p>` : ''}</details>
    <p>이 HTML은 읽기 전용입니다. 정확한 만료 시각과 검토 범위를 채팅에서 확인하세요.</p></section>`;
}
