// Exercise the offline dashboard in Chrome without a network server.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { setTimeout as wait } from 'node:timers/promises';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const work = join(root, 'reports', 'course_analysis');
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
  await command('Network.enable');
  await command('Network.setBlockedURLs', {urls:['http://*','https://*']});
  await command('Emulation.setDeviceMetricsOverride',{width:1360,height:950,deviceScaleFactor:1,mobile:false});
  await command('Page.navigate', {url:pathToFileURL(join(work,'dashboard.html')).href});
  let ready=false;
  for(let i=0;i<200&&!ready;i++){
    ready=await value("document.body.dataset.ready==='true'");
    if(!ready)await wait(100);
  }
  assert(ready,'Course Explorer did not render offline');
  const screenshot=await command('Page.captureScreenshot',{format:'png'});
  await writeFile(join(work,'dashboard_preview.png'),Buffer.from(screenshot.data,'base64'));
  const desktop=await value(`(() => {
    const set=(id,v)=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('change'))};
    const count=id=>document.querySelectorAll('#'+id+' tbody tr').length;
    const original=count('forecast-table');
    document.querySelector('#forecast-table button').click();
    const manifest=document.getElementById('trace').textContent.includes('native_source_manifest');
    const sha=/[a-f0-9]{64}/.test(document.getElementById('trace').textContent);
    const comparisons=count('comparison-table');
    const originalModels=count('scores');
    set('benchmark-schedule','native_noaa');
    const noaaModels=count('scores');
    set('benchmark-schedule','legacy');
    const legacyModels=count('scores');
    set('checkpoint-source','NOAA');
    const noaaCheckpoints=count('checkpoints');
    set('track','course');
    set('station','healthyair_1');
    set('source','NOAA');
    const noaaForecasts=[...document.querySelectorAll('#forecast-table tbody tr')].every(r=>r.cells[0].textContent==='NOAA');
    const countHealthy=count('forecast-table');
    document.querySelector('#forecast-table button').click();
    const coreManifest=document.getElementById('trace').textContent.includes('source_manifest');
    set('from','1900-01-01');set('to','1900-01-02');
    const empty=document.getElementById('forecast-table').textContent.includes('Không có dòng');
    set('source','');set('track','native');
    return {original,manifest,sha,comparisons,originalModels,noaaModels,legacyModels,noaaCheckpoints,noaaForecasts,countHealthy,coreManifest,empty};
  })()`);
  assert(desktop.original>0 && desktop.manifest && desktop.sha && desktop.comparisons===2);
  assert(desktop.originalModels===9 && desktop.noaaModels===8 && desktop.legacyModels>0 && desktop.noaaCheckpoints===9);
  assert(desktop.noaaForecasts && desktop.countHealthy>0 && desktop.coreManifest && desktop.empty);
  await command('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  const viewport=await value('({scroll:document.documentElement.scrollWidth, inner:window.innerWidth})');
  assert(viewport.scroll<=viewport.inner+1,JSON.stringify(viewport));
  assert.deepEqual(failures,[]);
  const result={desktop,mobile:viewport,blockedNetwork:true,errors:failures};
  await writeFile(join(work,'dashboard_smoke.json'),JSON.stringify(result,null,2)+'\n','utf8');
  console.log(JSON.stringify(result));
} finally {
  if(socket)socket.close();
  processChrome.kill();
  await stopped;
  assert(dirname(resolve(profile))===resolve(work),'Unexpected browser profile location');
  await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:150});
}
