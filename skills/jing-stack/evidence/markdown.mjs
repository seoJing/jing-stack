import { Marked } from '../upstream/marked/marked.mjs';

export const esc = (s) =>
  s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
export const line = (value, limit = 512) =>
  typeof value === 'string' &&
  value &&
  value === value.trim() &&
  value.length <= limit &&
  !/[\p{Cc}\p{Cf}]/u.test(value);

export function prose(source, toc = null) {
  if (!source.trim() || source.includes('\0') || new TextEncoder().encode(source).length > 512_000)
    throw Error('Use nonempty UTF-8 Markdown of at most 512 kB.');
  const renderer = {
    html({ text }) {
      return esc(text);
    },
    image({ text }) {
      return `<span class="image-note">[이미지 · ${esc(text || '대체 텍스트 없음')}]</span>`;
    },
    link({ href, tokens }) {
      const label = this.parser.parseInline(tokens);
      const url = URL.parse(href);
      return url && url.protocol === 'https:' && !url.username && !url.password
        ? `<a href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">${label}</a>`
        : `<span class="image-note">${label}</span>`;
    },
    heading({ tokens, depth, text }) {
      const content = this.parser.parseInline(tokens);
      if (!toc || depth !== 2) return `<h${depth}>${content}</h${depth}>`;
      const id = `part-${toc.length + 1}`;
      toc.push({ id, title: text.replace(/[*_`]/g, '') });
      return `<h2 id="${id}">${content}</h2>`;
    },
  };
  return new Marked({ gfm: true, renderer }).parse(source);
}
