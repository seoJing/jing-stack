/** One local draft per session. No arbitrary file routes or GitHub credentials. */
import { randomUUID } from 'node:crypto';
import { createServer } from 'node:http';
import { mkdir, rename, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { applyEdit, readText, renderPr } from './preview.mjs';

export async function serve(metaPath, bodyPath, output) {
  const root = resolve(output);
  const route = '/' + randomUUID();
  const load = async () => {
    // Capture both paths before another save can advance the snapshot.
    const [meta, body] = await Promise.all([readText(metaPath), readText(bodyPath)]);
    const info = JSON.parse(meta);
    return { info, body, ...renderPr(info, body) };
  };
  await load();
  await mkdir(root, { mode: 0o700 });
  let busy = false;
  let origin;
  const server = createServer(async (req, res) => {
    function send(status, data = '', type = 'text/plain') {
      res.writeHead(status, {
        'Content-Type': type + '; charset=utf-8',
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
      });
      res.end(data);
    }
    if ('http://' + req.headers.host !== origin || req.url !== route) return send(404);
    if (req.method === 'GET') {
      try {
        const { html } = await load();
        return send(
          200,
          html
            .replace("default-src 'none';", "default-src 'none'; connect-src 'self';")
            .replace('<body class="pr">', '<body class="pr" data-editor>'),
          'text/html',
        );
      } catch {
        return send(500, '초안을 다시 열 수 없습니다.');
      }
    }
    if (
      req.method !== 'POST' ||
      req.headers.origin !== origin ||
      req.headers['content-type'] !== 'application/json'
    )
      return send(403);
    const chunks = [];
    let size = 0;
    try {
      for await (const chunk of req) {
        size += chunk.length;
        if (size > 3_100_000) return send(413);
        chunks.push(chunk);
      }
    } catch {
      return send(400);
    }
    if (busy) return send(409);
    busy = true;
    try {
      const edit = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(Buffer.concat(chunks)));
      const { info, body, id } = await load();
      if (edit?.preview !== id) return send(409);
      const directory = join(root, randomUUID());
      const saved = await applyEdit(info, body, edit, directory);
      // Publish the pointer only after the entire new set exists. Keep previous snapshots intact.
      const pending = join(directory, 'latest.tmp');
      await writeFile(pending, JSON.stringify(saved) + '\n', { flag: 'wx', mode: 0o600 });
      await rename(pending, join(root, 'latest.json'));
      metaPath = join(directory, 'pr.json');
      bodyPath = join(directory, 'body.md');
      send(200, JSON.stringify({ preview: saved.preview }), 'application/json');
    } catch (error) {
      send(error.code ? 500 : 400);
    } finally {
      busy = false;
    }
  });
  server.listen(0, '127.0.0.1', () => {
    origin = `http://127.0.0.1:${server.address().port}`;
    console.log(JSON.stringify({ url: origin + route, latest: join(root, 'latest.json') }));
  });
  setTimeout(() => server.close(), 120 * 60_000).unref();
}
