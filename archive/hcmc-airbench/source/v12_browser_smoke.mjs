// Exercise the offline dashboard in Chrome without a network server.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { setTimeout as wait } from 'node:timers/promises';

const root = dirname(fileURLToPath(import.meta.url));
const work = join(root, 'data', 'v12_work');
const profile = await mkdtemp(join(work, 'chrome-smoke-'));
const chrome = process.argv[2];
assert(chrome, 'Pass the Chrome executable path.');
const processChrome = spawn(chrome, ['--headless=new', '--disable-gpu', '--no-first-run', '--disable-background-networking',
  '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank'], { windowsHide: true, stdio: 'ignore' });
const stopped = new Promise(res => processChrome.on('exit', res));
let socket;
try {
  let port;
  for (let step = 0; step < 70 && !port; step++) {
    try { port = (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; }
    catch (error) { if (error.code !== 'ENOENT') throw error; await wait(150); }
  }
  assert(port, 'Chrome debugging endpoint did not start.');
  const pages = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await new Promise((res, rej) => { socket.addEventListener('open', res, { once: true }); socket.addEventListener('error', rej, { once: true }); });
  let id = 0;
  const pending = new Map(), failures = [];
  socket.addEventListener('message', event => {
    const msg = JSON.parse(event.data);
    if (msg.method === 'Runtime.exceptionThrown') failures.push(msg.params.exceptionDetails.text);
    if (msg.id && pending.has(msg.id)) {
      const [res, rej] = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) rej(new Error(msg.error.message)); else res(msg.result);
    }
  });
  function command(method, params = {}) {
    const sequence = ++id;
    return new Promise((res, rej) => {
      pending.set(sequence, [res, rej]);
      socket.send(JSON.stringify({ id: sequence, method, params }));
    });
  }
  async function value(expression) {
    const reply = await command('Runtime.evaluate', { expression, returnByValue: true });
    if (reply.exceptionDetails) throw new Error(reply.exceptionDetails.exception?.description ?? 'Page evaluation error');
    return reply.result.value;
  }
  await command('Runtime.enable');
  await command('Page.navigate', { url: pathToFileURL(join(root, 'releases/v1.2/dashboard.html')).href });
  let ready = false;
  for (let i = 0; i < 90 && !ready; i++) {
    ready = !!(await value("document.querySelector('#grid-table tbody tr')?.textContent"));
    if (!ready) await wait(100);
  }
  assert(ready, 'Dashboard did not render.');
  const desktop = await value(`(() => {
    const text = id => document.getElementById(id).textContent;
    const set = (id, value) => {
      const control = document.getElementById(id);
      control.value = value;
      control.dispatchEvent(new Event('change'));
    };
    const sources = [];
    for (const option of document.getElementById('source').options) {
      set('source', option.value);
      if (document.querySelector('#preview tbody tr')) sources.push(option.value);
    }
    set('quality-kind','verified_label_on_forecast'); set('quality-source','CAMS');
    const camsQuality = document.querySelector('#quality-table tbody tr')?.firstCell?.textContent ??
                        document.querySelector('#quality-table tbody td')?.textContent;
    set('cohort','healthyair'); set('comparison-lead','72');
    const pairedRaw = document.querySelectorAll('#raw-compare tbody tr').length;
    set('verify-site','healthyair_2'); set('verify-lead','24'); set('verify-mode','paired');
    const verification = document.querySelectorAll('#verify-table tbody tr').length;
    const timeOnly = text('bench-table').includes('RF_TIME_ONLY');
    set('suite','V1.1_CAMS'); set('ml-lead','72'); set('fold','pooled');
    const camsBench = text('bench-table').includes('M4') && text('ablation-table').includes('M2_pair');
    const pointPixels = document.getElementById('grid-map').getContext('2d').getImageData(0,0,560,455).data;
    const mapDrawn = pointPixels.filter((_, i) => i%4===3 && pointPixels[i]>0).length > 1000;
    return { sources, camsQuality, pairedRaw, verification, timeOnly, camsBench, mapDrawn,
      mapStations: document.querySelectorAll('#grid-table tbody tr').length,
      sections: document.querySelectorAll('main > section').length };
  })()`);
  assert.deepEqual(desktop.sources, ['OpenAQ', 'HealthyAir', 'IEM', 'NOAA', 'CAMS']);
  assert.equal(desktop.camsQuality, 'CAMS');
  assert.equal(desktop.pairedRaw, 2);
  assert(desktop.verification > 0 && desktop.timeOnly && desktop.camsBench && desktop.mapDrawn);
  assert.equal(desktop.mapStations, 7);
  assert.equal(desktop.sections, 8);
  await command('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  const mobile = await value(`({width:innerWidth, pageWidth:document.documentElement.scrollWidth,
    visibleSections:[...document.querySelectorAll('main section')].filter(s=>s.getBoundingClientRect().width>0).length})`);
  assert.equal(mobile.width, 390);
  assert.equal(mobile.pageWidth, mobile.width);
  assert.equal(mobile.visibleSections, 8);
  assert.deepEqual(failures, []);
  const version = await command('Browser.getVersion');
  const audit = { browser: version.product, offlineFile: true, desktop, mobile, javascriptExceptions: failures.length };
  await writeFile(join(work, 'dashboard_audit.json'), JSON.stringify(audit, null, 2) + '\n', 'utf8');
  console.log(JSON.stringify(audit));
} finally {
  if (socket) socket.close();
  processChrome.kill();
  await Promise.race([stopped, wait(2500)]);
  assert.equal(dirname(resolve(profile)), resolve(work));
  if (processChrome.exitCode !== null || processChrome.signalCode !== null) {
    try { await rm(profile, { recursive: true, force: true, maxRetries: 3 }); }
    catch (error) { if (!['EBUSY', 'EPERM'].includes(error.code)) throw error; }
  }
}
