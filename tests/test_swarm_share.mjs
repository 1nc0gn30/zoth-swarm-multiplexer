import assert from 'node:assert/strict';
import test from 'node:test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const CADRES = ['All', 'Architects', 'Code', 'Security', 'Creative', 'Swarm'];

function run(cases, builder) {
  const script = `
    const S = require('./swarm_share.js');
    const out = [];
    ${cases}
    ${builder}
    console.log(JSON.stringify(out));
  `;
  const raw = execFileSync('node', ['-e', script], { cwd: ROOT, encoding: 'utf8' });
  return JSON.parse(raw.trim().split('\n').pop());
}

test('parseSwarmHash resolves cadres/agents and rejects hostile input', () => {
  const results = run(`
    const T = [
      ['#cadre=Security', 'Security', null],
      ['#agent=VIGIL', null, 'VIGIL'],
      ['#cadre=Code&agent=NEXUS', 'Code', 'NEXUS'],
      ['#agent=nexus', null, 'NEXUS'],
      ['#cadre=All', 'All', null],
      ['#cadre=Nope', null, null],
      ['#cadre=Security<script>', null, null],
      ['#agent=x'.repeat(40), null, null],
      ['#agent=a=b', null, null],
      ['', null, null],
      ['#', null, null],
    ];
    for (const [input, wantC, wantA] of T) {
      const got = S.parseSwarmHash(input, ${JSON.stringify(CADRES)});
      out.push([got.cadre, got.agent]);
      if (got.cadre !== wantC || got.agent !== wantA) { console.error('FAIL ' + input); process.exit(1); }
    }
  `, ``);
  assert.equal(results.length, 11);
});

test('buildSwarmHash emits shareable hashes and omits defaults', () => {
  const results = run(`
    out.push(S.buildSwarmHash({ cadre: 'Security', agent: null }));
    out.push(S.buildSwarmHash({ cadre: 'All', agent: null }));
    out.push(S.buildSwarmHash({ cadre: 'Code', agent: 'nexus' }));
    out.push(S.buildSwarmHash({ cadre: 'Evil<script>', agent: null }));
    out.push(S.buildSwarmHash({}));
  `, ``);
  assert.deepEqual(results, ['#cadre=Security', '', '#cadre=Code&agent=NEXUS', '', '']);
});

test('describeSwarmSelection narrates the shared deck scope', () => {
  const results = run(`
    const C = ${JSON.stringify(CADRES)};
    out.push(S.describeSwarmSelection({ cadre: 'Security', agent: 'vigil' }, C));
    out.push(S.describeSwarmSelection({ cadre: 'Code', agent: null }, C));
    out.push(S.describeSwarmSelection({ cadre: 'All', agent: null }, C));
    out.push(S.describeSwarmSelection({}, C));
    out.push(S.describeSwarmSelection({ cadre: 'Nope', agent: null }, C));
    out.push(S.describeSwarmSelection({ cadre: 'Nope', agent: 'nexus' }, C));
    out.push(S.describeSwarmSelection({ cadre: 'Security<script>', agent: null }, C));
  `, ``);
  assert.deepEqual(results, [
    'Security cadre · Agent VIGIL',
    'Code cadre · all agents',
    'All agents · full deck',
    'All agents · full deck',
    'All agents · full deck',
    'All cadres · Agent NEXUS',
    'All agents · full deck',
  ]);
});

test('both deck pages wire swarm_share.js without secret or egress sinks', () => {
  for (const rel of ['index.html', 'public/index.html', 'swarm_share.js', 'public/swarm_share.js']) {
    assert.ok(fs.existsSync(path.join(ROOT, rel)), `missing ${rel}`);
  }
  const root = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
  const pub = fs.readFileSync(path.join(ROOT, 'public/index.html'), 'utf8');
  const share = fs.readFileSync(path.join(ROOT, 'swarm_share.js'), 'utf8');
  const pubShare = fs.readFileSync(path.join(ROOT, 'public/swarm_share.js'), 'utf8');
  assert.equal(share, pubShare, 'root/public swarm_share.js mirrors diverged');
  for (const [name, src] of [['root', root], ['public', pub]]) {
    for (const needle of ['swarm_share.js', 'applySwarmDeepLink', 'syncSwarmHash', 'copy-link', 'Copy Deck Link', 'deep-flash', 'describeSwarmSelection', 'Copy deck link: ']) {
      assert.ok(src.includes(needle), `${name} index.html missing: ${needle}`);
    }
    assert.ok(!/fetch\(|XMLHttpRequest|EventSource\(/.test(
      src.slice(src.indexOf('syncSwarmHash'), src.indexOf('syncSwarmHash') + 2000)
    ), `${name}: deep-link block must not add network calls`);
  }
  assert.ok(!/localStorage|clipboard|apiKey\s*[:=]/i.test(share), 'share module must stay DOM- and secret-free');
});
