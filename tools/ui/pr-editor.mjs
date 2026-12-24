import { line, prose } from '../../skills/jing-stack/evidence/markdown.mjs';

const $ = (selector) => document.querySelector(selector);
const tabs = [$('#t-preview'), $('#t-source')];
const editor = $('#raw');
const title = $('#pr-title');
const save = $('#save');
const status = $('#copied');
let original = editor.value;
let originalText = editor.textContent;
let saving = false;
const id = $('#original-id');
let local = document.body.hasAttribute('data-editor');
if (local) {
  $('#save span').textContent = '수정본 저장';
  const origin = $('.origin');
  origin.textContent = origin.textContent.replace('로컬 미리보기', '로컬 편집 · 게시 안 함');
}
const wide = matchMedia('(min-width: 960px)');

function layout() {
  const editing = tabs[1].getAttribute('aria-selected') === 'true';
  $('.layout').classList.toggle('editing', editing);
  $('#source').hidden = !editing;
  $('#preview').hidden = editing && !wide.matches;
}
function activate(tab) {
  for (const item of tabs) {
    item.setAttribute('aria-selected', String(item === tab));
    item.tabIndex = item === tab ? 0 : -1;
  }
  layout();
  tab.focus();
}
if (local) activate(tabs[1]);
wide.addEventListener('change', layout);
for (const tab of tabs) {
  tab.onclick = () => activate(tab);
  tab.onkeydown = (event) => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    activate(event.key === 'Home' ? tabs[0] : event.key === 'End' ? tabs[1] : tabs.find((t) => t !== tab));
  };
}

// A textarea normalizes CRLF. Keep the exact original for title-only edits and copies.
const markdown = () => (editor.value === original ? originalText : editor.value);
function update() {
  const changed = title.value !== title.defaultValue || editor.value !== original;
  $('main > h1').textContent = title.value || '제목 없음';
  $('aside details').hidden = changed;
  let error = '';
  try {
    $('#preview').innerHTML = prose(markdown());
  } catch {
    error = '본문은 비워 둘 수 없으며 최대 512 kB입니다.';
    $('#preview').textContent = error;
  }
  if (!line(title.value)) error = '제목은 앞뒤 공백 없이 한 줄로 입력하세요(최대 512자).';
  save.disabled = saving || !changed || !!error;
  status.textContent = error || (changed ? '저장하지 않은 수정본 · 게시 전 다시 확인하세요.' : '');
}
title.oninput = editor.oninput = update;

const marks = { bold: '**', italic: '_', code: '`', link: '[' };
const prefixes = { heading: '## ', list: '- ', quote: '> ', task: '- [ ] ' };
function format(key) {
  editor.focus();
  const { value, selectionStart: start, selectionEnd: end } = editor;
  const selected = value.slice(start, end);
  if (prefixes[key]) {
    const from = value.slice(0, start).lastIndexOf('\n') + 1;
    const to = selected.endsWith('\n') ? end - 1 : end;
    const lines = value.slice(from, to).split('\n');
    const mark = prefixes[key];
    const remove = lines.every((s) => s.startsWith(mark));
    const replacement = lines.map((s) => (remove ? s.slice(mark.length) : mark + s)).join('\n');
    editor.setRangeText(replacement, from, to, start === end ? 'end' : 'select');
  } else {
    const open = marks[key];
    const close = key === 'link' ? '](https://)' : open;
    const remove =
      start >= open.length &&
      value.slice(start - open.length, start) === open &&
      value.startsWith(close, end);
    if (remove) editor.setRangeText(selected, start - open.length, end + close.length, 'select');
    else {
      editor.setRangeText(open + selected + close, start, end);
      if (key === 'link' && selected) editor.setSelectionRange(end + 3, end + 11);
      else editor.setSelectionRange(start + open.length, end + open.length);
    }
  }
  update();
}
$('.format').onclick = (event) => {
  const button = event.target.closest('[data-format]');
  if (button) format(button.dataset.format);
};
editor.onkeydown = (event) => {
  const key = { b: 'bold', i: 'italic', k: 'link' }[event.key.toLowerCase()];
  if (key && (event.metaKey || event.ctrlKey) && !event.isComposing) {
    event.preventDefault();
    format(key);
  }
};
document.addEventListener('keydown', (event) => {
  if (
    event.key.toLowerCase() === 's' &&
    (event.metaKey || event.ctrlKey) &&
    !event.isComposing &&
    ($('.layout').classList.contains('editing') || !save.disabled)
  ) {
    event.preventDefault();
    save.click();
  }
});
$('#copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText(markdown());
    status.textContent = '본문을 복사했어요.';
  } catch {
    activate(tabs[1]);
    editor.focus();
    editor.select();
    status.textContent = '선택한 원문을 직접 복사하세요.';
  }
};

save.onclick = async () => {
  const draft = { preview: id.textContent, title: title.value, body: markdown() };
  const data = JSON.stringify(draft);
  if (!local) return download(data);
  saving = save.disabled = true;
  status.textContent = '저장 중…';
  let message;
  try {
    const res = await fetch(location.pathname, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: data,
    });
    if (res.status === 409) {
      message = '다른 수정본이 있습니다. 현재 내용을 복사한 뒤 새로고침하세요.';
    } else {
      if (!res.ok) throw Error();
      id.textContent = (await res.json()).preview;
      originalText = draft.body;
      original = originalText.replace(/\r\n?/g, '\n');
      title.defaultValue = draft.title;
      if (title.value === draft.title && editor.value === original)
        message = '저장했습니다. 대화에서 “수정본 반영해 줘”라고 알려 주세요.';
    }
  } catch {
    local = false;
    $('#save span').textContent = '수정본 다운로드';
    message = '저장을 확인하지 못했습니다. 수정본을 내려받아 대화에 첨부하세요.';
  } finally {
    saving = false;
    update();
    if (message) status.textContent = message;
  }
};
function download(data) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([data], { type: 'application/json' }));
  link.download = `pr-edit-${id.textContent.slice(0, 10)}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  status.textContent = '내려받은 수정본을 대화에 첨부하세요. GitHub에는 게시되지 않습니다.';
}
