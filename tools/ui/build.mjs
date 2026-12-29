// shadcn/ui stays a build dependency. Exported pages work in a disconnected browser.
import { build, transform } from 'esbuild';
import { compile } from 'tailwindcss';
import { createHash } from 'node:crypto';
import { readFile, writeFile, mkdtemp, rm } from 'node:fs/promises';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const dir = dirname(fileURLToPath(import.meta.url));
const read = (name) => readFile(join(dir, name), 'utf8');

async function compileComponents() {
  const tmp = await mkdtemp(join(dir, '.render-'));
  try {
    const outfile = join(tmp, 'views.mjs');
    await build({
      stdin: { contents: "export * from './surfaces'; export * from './feature.tsx';", resolveDir: dir },
      bundle: true,
      format: 'esm',
      packages: 'external',
      platform: 'node',
      outfile,
    });
    return await import(pathToFileURL(outfile));
  } finally {
    await rm(tmp, { recursive: true, force: true });
  }
}

const theme = (await read('node_modules/tailwindcss/theme.css')) + '\n' + (await read('theme.css'));
async function styles(markup) {
  const tokens = Array.from(markup.matchAll(/ class="([^"]+)"/g), (match) =>
    match[1].replaceAll('&#x27;', "'").replaceAll('&gt;', '>').replaceAll('&amp;', '&').split(/\s+/),
  );
  const compiler = await compile(theme);
  const css = compiler.build(Array.from(new Set(tokens.flat())));
  return (await transform(css, { loader: 'css', minify: true, legalComments: 'none' })).code.trim();
}

async function output(name, value) {
  if (process.argv.includes('--check')) {
    if ((await read(name)) !== value) throw Error(name + ' is stale. Run npm run build in tools/ui.');
  } else await writeFile(join(dir, name), value);
  console.log(name, Buffer.byteLength(value), 'B');
}

const { workshop, parts, feature } = await compileComponents();
const page = `<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>같은 패치를 다시 보내도 될까요? · Jing Stack 실습</title><style>${await styles(workshop)}</style></head>
<body>${workshop}</body></html>
`;
await output('workshop.template', page);
const example = '../../skills/jing-search/examples/';
const markup = feature(await read(example + 'baseline.mjs'), await read(example + 'LICENSE'));
async function bundle(file) {
  const result = await build({
    entryPoints: [join(dir, file)],
    bundle: true,
    minify: true,
    write: false,
    format: 'iife',
  });
  return result.outputFiles[0].text.trim();
}
const js = await bundle('feature.mjs');
const hash = createHash('sha256').update(js).digest('base64');
const animation = (await transform(await read('feature.css'), { loader: 'css', minify: true })).code.trim();
await output(
  'feature.template',
  `<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-${hash}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>3D 카드 연출에 필요한 코드 고르기 · Jing Stack 실습</title><style>${await styles(markup)}${animation}</style></head>
<body>${markup}<script>${js}</script></body></html>
`,
);
await output(
  '../../skills/jing-stack/evidence/shadcn.json',
  JSON.stringify({ css: await styles(Object.values(parts).join('\n')), ...parts }, null, 2) + '\n',
);
const kit = '../../skills/jing-stack/';
const license = await read(kit + 'upstream/marked/LICENSE');
await output(kit + 'evidence/pr-editor.js', `/*! ${license} */
${await bundle('pr-editor.mjs')}
`);
