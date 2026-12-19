import { spawnSync } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { homedir, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const args = process.argv.slice(2);
let command;
if (args.length === 1 && args[0] === '--version') {
  command = args;
} else if (args.length === 4 && args[0] === 'judge' && args.slice(1).every((path) => path && !path.startsWith('-'))) {
  const [reference, again, candidate] = args.slice(1).map((path) => resolve(path));
  command = ['grade', 'judge', '--reference', reference, '--again', again, '--candidate', candidate, '--json'];
} else {
  console.error('Usage: npm run reticle -- --version | judge <reference.json> <again.json> <candidate.json>');
  process.exit(2);
}

// Only the offline, file-reading judge is allowed. Do not expose arbitrary Reticle flags or credentials.
const sandbox = await mkdtemp(join(tmpdir(), 'jing-stack-reticle-'));
try {
  const result = spawnSync('npm', [
    'exec', '--yes', '--ignore-scripts', '--no-audit', '--no-fund',
    '--package=@reticlehq/server@3.10.7', '--', 'reticle', ...command,
  ], {
    cwd: sandbox,
    env: {
      PATH: process.env.PATH,
      HOME: sandbox,
      USERPROFILE: sandbox,
      RETICLE_STATE_DIR: sandbox,
      RETICLE_TELEMETRY: '0',
      DO_NOT_TRACK: '1',
      npm_config_cache: process.env.npm_config_cache || join(homedir(), '.npm'),
      npm_config_offline: process.env.npm_config_offline ?? 'false',
      npm_config_userconfig: join(sandbox, 'npmrc'),
      npm_config_globalconfig: join(sandbox, 'global-npmrc'),
    },
    stdio: 'inherit',
  });
  if (result.error) throw result.error;
  process.exitCode = result.status ?? 2;
} finally {
  await rm(sandbox, { recursive: true, force: true });
}