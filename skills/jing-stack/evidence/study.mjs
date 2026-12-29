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

export function publicUrl(url) {
  if (!text(url) || url.length > 512 || !url.startsWith('https://')) return false;
  const match = /^https:\/\/((?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63})(?:\/[\w./~-]*)?$/i.exec(url);
  return match && !/\.(local|internal|localhost|test|invalid|example|arpa)$/i.test(match[1]);
}

function decisions(source, unknown) {
  const pairs = [
    ['선택', source.take],
    ['제외', source.leave],
    ['다시 볼 때', source.revisit],
    ['확인 방법', source.probe],
    ...(unknown === undefined ? [] : [['미확인', unknown]]),
  ];
  return `<dl>${pairs.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`;
}

function renderPerformance(data) {
  if (data === undefined) return '';
  const { fetch, xhr, elapsedMs, appeared } = data ?? {};
  const unavailable = fetch === null && xhr === null;
  if ((!unavailable && !(count(fetch) && count(xhr))) || !count(elapsedMs) || typeof appeared !== 'boolean')
    throw Error('Invalid browser performance observation');
  const requests = unavailable ? '통신 관찰 불가' : `fetch ${fetch}건 · XHR ${xhr}건`;
  return `<p>클릭 시도부터 ${appeared ? '표시 확인' : '관찰 종료(표시 미확인)'}까지 ${elapsedMs}ms · ${requests}</p>
    <p>백그라운드 통신이 포함될 수 있습니다. 이 집계만으로 클릭과 요청의 인과관계, 응답 내용, 서버 지연을 알 수 없습니다.</p>`;
}

function renderObservation(note, screen = false) {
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
    ${renderPerformance(note.performance)}<p>${screen ? '관찰 한계 · ' : ''}${esc(note.limit)}</p></section>`;
}

function screenCard(ui) {
  if (
    !publicUrl(ui?.url) || !identifier(ui.focus) || ui.observation?.steps?.length !== 1 ||
    !['name', 'unknown', 'take', 'leave', 'revisit', 'probe'].every((key) => text(ui[key]))
  )
    throw Error('Invalid public screen observation');
  return `<details open class="study-row"><summary>${esc(ui.name)} · ${esc(ui.focus)}</summary>
    <p>화면 출처 <a href="${esc(ui.url)}" target="_blank" rel="noreferrer noopener">${esc(ui.url)} ↗</a></p>
    ${renderObservation(ui.observation, true)}${decisions(ui, ui.unknown)}</details>`;
}

function renderTraffic(traffic, anchors, local) {
  if (traffic === undefined) return '';
  const { node, method, responses } = traffic ?? {};
  if (
    !anchors.some((a) => a.id === node && ['caller', 'implementation'].includes(a.role)) ||
    !['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'].includes(method) ||
    !Array.isArray(responses)
  )
    throw Error('Invalid traffic observation');
  const seen = new Set();
  let total = 0;
  const rows = responses.map((row) => {
    const { status, count: hits } = row ?? {};
    if (
      (status !== null && (!count(status) || status < 100 || status > 599)) ||
      seen.has(status) || !count(hits) || !hits || total + hits > 100
    )
      throw Error('Invalid traffic counts');
    seen.add(status);
    total += hits;
    return `${status === null ? '상태 미확인' : 'HTTP ' + status} ${hits}건`;
  });
  let click = '';
  if (traffic.ui !== undefined) {
    const { button, result, appeared, blocked } = traffic.ui ?? {};
    if (
      !local || !['GET', 'POST'].includes(method) || button === result ||
      ![button, result].every((id) => text(id) && /^[a-zA-Z0-9_-]{1,64}$/.test(id)) ||
      typeof appeared !== 'boolean' || typeof blocked !== 'boolean'
    )
      throw Error('Invalid local click observation');
    click = `<p>로컬 버튼 <code>${esc(button)}</code> 1회 클릭 · <code>${esc(result)}</code> 숨김 → ${appeared ? '표시 확인' : '표시 미확인'} · 범위 밖 요청 차단 ${blocked ? '있음' : '없음'}</p>`;
  }
  return `<section class="observation"><h3>통신 관찰</h3>${click}<p>대조 구간 <code>${esc(node)}</code> · ${method} · ${rows.join(' · ') || '일치 기록 없음'}</p>
    <p>선택한 기록만 집계했습니다. 해당 코드가 요청을 보냈는지는 확인되지 않았습니다. 건수만으로 응답 내용, 요청 순서, 지연이나 화면 결과를 알 수 없습니다.</p></section>`;
}

function productDetails(product, anchors, hasLicense, repo) {
  const { name, url, entry, focus, connections, identity, omitted, unknown, files, bytes, tests } = product;
  const ids = new Set(anchors.map((a) => a.id));
  const local = repo === 'local' && text(url) && /^\/[\w./~-]{0,255}$/.test(url) &&
    !url.includes('//') && !url.split('/').some((part) => part === '.' || part === '..');
  if (
    !text(name) ||
    (!local && !publicUrl(url)) ||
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
  const origin = local ? `로컬 테스트 앱 · ${esc(name)} <code>${esc(url)}</code>`
    : `<a href="${esc(url)}" target="_blank" rel="noreferrer noopener">${esc(name)} ↗</a>`;
  return `<p>${origin} ·
    ${esc(focus)} · 파일 ${files}개 · ${bytes.toLocaleString('en-US')} B · 선택한 구간 ${anchors.length}개 · 제외 ${omitted.nodes}개</p>
    <p>${local ? '소스에서 테스트 경로를 확인했습니다. 실행 버전과의 일치는 미확인입니다.' : '소스에서 서비스 주소를 확인했습니다. 배포 버전과의 일치는 미확인입니다.'}
    ${tests === 'located' ? '원본 테스트 위치를 찾았습니다.' : '이 범위의 원본 테스트는 찾지 못했습니다.'}
    ${hasLicense ? '' : '코드 사용 조건 미확인 · 원문 추출 제외'}</p>
${renderObservation(product.observation)}${renderTraffic(product.traffic, anchors, local)}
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
  const context = product ? productDetails(product, anchors, !noLicense, repo) : '';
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
  return `<details class="study-row" ${i === 0 ? 'open' : ''}><summary>${product ? esc(product.focus) + ' · ' : ''}${esc(repo)} <code>${revision.slice(0, 8)}</code></summary>
    ${context}<p>${esc(source.observed)}</p>${decisions(source, product?.unknown)}
    <div class="refs">${refs.join('')}</div></details>`;
}

const sourceKey = (s) => s.repo + '@' + s.revision + (s.product ? '#' + s.product.focus : '');

export function renderStudy(study, proof = [], standalone = false) {
  const tagged = proof.filter((e) => e.source !== undefined);
  if (study === undefined && !tagged.length && !standalone) return '';
  if (tagged.some((e) => !study?.sources?.some((s) => sourceKey(s) === e.source)))
    throw Error('Evidence references a missing source revision');
  if (study?.schema !== 1 || !text(study.question) || !text(study.local) || !Array.isArray(study.sources) ||
      (!study.sources.length && !study.ui) || (study.ui && study.sources.some((s) => s.product)))
    throw Error('Invalid source study');
  const title = standalone ? 'h1' : 'h2';
  const screen = study.ui === undefined ? '' : screenCard(study.ui);
  const evidence = screen ? '화면 관찰 1건' : `코드 선례 ${study.sources.length}건`;
  const comparison = screen && study.sources.length ? '<h3>별도 구현 비교</h3><p>참고 화면의 내부 구현은 미확인입니다.</p>' : '';
  return `<section class="block study"><div class="block-head"><${title}>${esc(study.question)}</${title}>
    <span>${evidence}</span></div><p>${esc(study.local)}</p>
    ${screen}${comparison}${study.sources.map((entry, i) => sourceCard(entry, i, tagged)).join('')}</section>`;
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
