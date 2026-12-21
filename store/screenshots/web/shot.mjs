// Full-page screenshots via CDP with chrome-headless-shell (Node 24 global WebSocket).
// usage: node shot.mjs <outdir> <prefix> <path> [<path> ...]   (each path shot at 1440 and 390)
// Env: BASE (default http://localhost:8765), CHROME (a chrome-headless-shell or Chrome binary;
// default: Google Chrome). Also reports console errors and failed requests per page.
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';

import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const CH = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const BASE = process.env.BASE || 'http://localhost:8765';
const WORK = mkdtempSync(join(tmpdir(), 'shot-'));
const [outdir, prefix, ...paths] = process.argv.slice(2);
mkdirSync(outdir, { recursive: true });
const port = 9400 + Math.floor(Math.random() * 400);
const proc = spawn(CH, ['--headless', '--disable-gpu', '--hide-scrollbars', `--remote-debugging-port=${port}`,
  '--headless=new', `--user-data-dir=${join(WORK, 'profile')}`, 'about:blank'],
  { env: { ...process.env, TMPDIR: WORK }, stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let targets;
for (let i = 0; i < 150; i++) {
  try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); if (targets.some((t) => t.type === 'page')) break; } catch {} await sleep(200);
}
const page = targets.find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pending = new Map(); const events = [];
ws.addEventListener('message', (m) => {
  const d = JSON.parse(m.data);
  if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } else events.push(d);
});
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Page.enable'); await send('Network.enable'); await send('Runtime.enable'); await send('Log.enable');
const problems = [];
for (const p of paths) {
  for (const [w, label] of [[1440, 'desktop'], [390, 'mobile']]) {
    events.length = 0;
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: 900, deviceScaleFactor: 1, mobile: w < 500 });
    await send('Page.navigate', { url: BASE + p });
    await sleep(2500);
    for (const e of events) {
      if (e.method === 'Network.responseReceived' && e.params.response.status >= 400) problems.push(`${p} ${label}: ${e.params.response.status} ${e.params.response.url}`);
      if (e.method === 'Network.loadingFailed') problems.push(`${p} ${label}: failed ${e.params.errorText}`);
      if (e.method === 'Runtime.exceptionThrown') problems.push(`${p} ${label}: JS ${e.params.exceptionDetails.text}`);
    }
    // lazy images: scroll through so they load before checking
    await send('Runtime.evaluate', { expression: 'document.querySelectorAll("img[loading=lazy]").forEach(i => i.loading = "eager")' });
    await sleep(1200);
    let info;
    for (let k = 0; k < 6 && !info; k++) {
      const ev = await send('Runtime.evaluate', { expression: 'JSON.stringify({h: document.documentElement.scrollHeight, sw: document.documentElement.scrollWidth, broken: [...document.images].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)})', returnByValue: true });
      const v = ev.result && ev.result.result && ev.result.result.value;
      if (v) info = JSON.parse(v); else { console.error('eval retry', JSON.stringify(ev).slice(0, 200)); await sleep(800); }
    }
    if (info.sw > w) problems.push(`${p} ${label}: horizontal overflow ${info.sw}px`);
    if (info.broken.length) problems.push(`${p} ${label}: broken images ${info.broken.join(', ')}`);
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: Math.min(info.h, 24000), deviceScaleFactor: 1, mobile: w < 500 });
    await sleep(600);
    const shot = await send('Page.captureScreenshot', { format: 'png' });
    const name = `${outdir}/${prefix}${p.replace(/\//g, '_').replace(/^_|_$/g, '') || 'root'}-${label}.png`;
    writeFileSync(name, Buffer.from(shot.result.data, 'base64'));
    console.log(name, info.h);
  }
}
console.log(problems.length ? 'PROBLEMS:\n' + problems.join('\n') : 'no problems');
ws.close(); proc.kill('SIGKILL');
process.exit(0);
