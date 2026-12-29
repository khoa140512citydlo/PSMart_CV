import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';

const base = 'http://127.0.0.1:'+Number(process.argv[2]||8767);
const mode = 'review-queue-'+process.argv[2];
const dataset='policenta_void_3class_v3';
const info=await (await fetch(base+'/api/model')).json();
assert.equal(info.dataset,dataset);
assert.equal(info.models.filter(m=>m.ready).length,4);
const metadata=JSON.parse(await readFile('deliverables/v3/metadata.json','utf8'));
assert.equal(info.model_id,metadata.default_model);
const utc=new Date().toISOString().replace(/\D/g,'');
const output = path.resolve('outputs/web_demo/shelf_monitor/'+utc+'-'+mode);
await mkdir(output, { recursive: true });console.log(output);
const profile = await mkdtemp(path.resolve('.cache/tmp/chrome-'));
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', '--disable-gpu', '--disable-background-networking', '--no-first-run',
  '--no-default-browser-check', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank',
], { windowsHide: true, stdio: 'ignore', env: { ...process.env, TEMP: path.resolve('.cache/tmp'), TMP: path.resolve('.cache/tmp') } });

async function until(fn, message) {
  for (let attempt = 0; attempt < 300; attempt++) {
    try {
      const value = await fn();
      if (value) return value;
    } catch (error) {
      if (attempt === 299) throw error;
    }
    await pause(150);
  }
  throw new Error(message);
}

let ws,saveFailure;
try {
  const portFile = path.join(profile, 'DevToolsActivePort');
  const port = await until(async () => (await readFile(portFile, 'utf8')).split('\n')[0], 'Chrome did not start');
  const tabs = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  ws = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, { once: true });
    ws.addEventListener('error', reject, { once: true });
  });
  let counter = 0;
  const replies = new Map();
  const exceptions = [];
  const requestedModels = new Set();
  ws.addEventListener('message', ({ data }) => {
    const event = JSON.parse(data);
    if (event.method === 'Runtime.exceptionThrown') {exceptions.push(event.params.exceptionDetails.text);console.error(event.params.exceptionDetails.exception?.description)}
    if (event.method === 'Network.requestWillBeSent' && event.params.request.method === 'POST') {
      const url = new URL(event.params.request.url);
      if (url.pathname.endsWith('/api/detect')) requestedModels.add(url.pathname+'/'+url.searchParams.get('model'));
    }
    if (event.id && replies.has(event.id)) {
      replies.get(event.id)(event);
      replies.delete(event.id);
    }
  });
  const request = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++counter;
    const timeout = setTimeout(() => reject(new Error(`CDP timeout: ${method}`)), 30000);
    replies.set(id, event => {
      clearTimeout(timeout);
      if (event.error) reject(new Error(event.error.message));
      else resolve(event.result);
    });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const js = async (expression) => {
    const result = await request('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description ?? result.exceptionDetails.text);
    return result.result.value;
  };
  const wait = (expression, message) => until(() => js(expression), message);
  const click = id => js(`document.getElementById(${JSON.stringify(id)}).click()`);
  const select = (id, value) => js(`(() => {
      const select = document.getElementById(${JSON.stringify(id)});
      select.value = ${JSON.stringify(value)};
      select.dispatchEvent(new Event('change', { bubbles: true }));
    })()`);
  async function screenshot(name) {
    const shot = await request('Page.captureScreenshot', { format: 'png' });
    await writeFile(path.join(output, name), Buffer.from(shot.data, 'base64'));
  }

  saveFailure=()=>screenshot('failure.png');
  await request('Page.enable');
  await request('Runtime.enable');
  await request('Network.enable');

  const size = async(width,height)=>{await request('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});await pause(220)};
  await size(1440,900);
  await request('Page.addScriptToEvaluateOnNewDocument',{source:`
  window.seen={};window.log=[];const realFetch=window.fetch;window.fetch=async(url,opts)=>{
   const r=await realFetch(url,opts);
   if(String(url).includes('/api/detect') && r.ok){const d=await r.clone().json();window.log.push(d.model_id);window.seen[d.model_id]=d;}
   return r;
  }`});
  await request('Page.navigate',{url:base+'/?training=v31#kiem-tra'});
  const tap=sel=>js('document.querySelector('+JSON.stringify(sel)+').click()');
  const nav=hash=>tap('nav a[href="#'+hash+'"]');
  const text=sel=>js('document.querySelector('+JSON.stringify(sel)+')?.innerText');
  const ready=()=>wait("document.querySelector('#busy').hidden && document.querySelector('#timing').innerText.includes('ms')",'no result');
  await ready();
  const upload=async filename=>{
    const {root}=await request('DOM.getDocument');
    const {nodeId}=await request('DOM.querySelector',{nodeId:root.nodeId,selector:'#photo-input'});
    await request('DOM.setFileInputFiles',{nodeId,files:[path.resolve(filename)]});
  };
  const data=JSON.parse(await readFile('deliverables/v31/study.json','utf8'));
  const screens=[[1440,900],[1220,768],[1024,768],[768,1024],[390,844],[320,760]];
  const audit=[];
  const active=async v=>wait("document.querySelector('#versions [aria-pressed=true]')?.dataset.version==='"+v+"'","Version "+v);
  await active('v31');
  const verify=async (v,model)=>{
    const current=data.models[model];
    const threshold=v==='v31'?current.threshold:current.old_threshold;
    await wait('window.seen["'+model+'"]?.threshold==='+threshold,'Wrong threshold '+v+' '+model);
    const item=await js('seen["'+model+'"]');
    assert.equal(item.training_version??'V3',v==='v31'?'V3.1':'V3');
    assert.equal(item.dataset,dataset);
    return item.detections.length;
  };
  const switchTo=async version=>{
    await tap('[data-version='+version+']');
    await active(version);
  };


  const total=await js("seen.yolo11n.detections.filter(d=>d.class_id===0).length");
  const amount=async n=>assert.equal(await text('#review-amount'),n+'/'+total);
  await amount(0);
  for (const [w,h] of [[1920,885],[1536,688],[1440,900],[1366,768],[1120,790],[1024,768],[768,1024],[390,844],[320,760]]){
    await size(w,h);await pause(130);
    const stats=await js(`(()=>{
      const $=x=>document.querySelector(x),d=document.documentElement;
      const panel=$('#quick-photos'),stage=$('#stage').getBoundingClientRect();
      const button=$('#review-next').getBoundingClientRect(),save=$('#save-inspection').getBoundingClientRect();
      const film=[...panel.querySelectorAll('button')].filter(b=>b.offsetWidth);
      const overflow=[...document.querySelectorAll('.titlebar,#model-choices,.triage,.round-head,.rail,.model-pick,.nav-inner')].filter(b=>b.offsetWidth&&b.scrollWidth>b.clientWidth+1).map(b=>b.id||b.className);
      return {width:d.clientWidth,scroll:d.scrollWidth,stage:Math.round(stage.width),film:film.length,visibleFilm:film.every(b=>b.offsetHeight>=44&&b.querySelector('img').naturalWidth>0),overflow,
        nextBottom:button.bottom,saveTop:save.top,filmOverflow:panel.scrollHeight-panel.clientHeight};
    })()`);
    console.log(w,JSON.stringify(stats));audit.push({w,h,...stats});
    assert.equal(stats.width,stats.scroll);
    assert.deepEqual(stats.overflow,[]);
    if(w<=740)assert.ok(stats.nextBottom<=stats.saveTop,'Next button covered on mobile');
    if(w>=1120){assert.equal(stats.film,6);assert.equal(stats.visibleFilm,true);assert.ok(stats.filmOverflow<2)}
    await screenshot(w+'-inspection.png');
  }
  await size(1440,900);
  const ids=[];
  for(let i=1;i<=total;i++){
    await click('review-next');
    const id=await js("Number(document.querySelector('.detection[aria-pressed=true]').dataset.id)");
    assert.ok(!ids.includes(id));ids.push(id);
    assert.ok(await js("seen.yolo11n.detections.some(d=>d.id==="+id+"&&d.class_id===0)"));
    await click(i===1?'flag':'reject');
    await amount(i);
    if(i===1)await screenshot('checked.png');
  }
  assert.equal(await text('#review-next'),'Xem lại');
  await tap('[data-mark=flag]');
  assert.equal(await js('document.querySelectorAll(".detection").length'),1);
  await tap('[data-mark=reject]');assert.equal(await js('document.querySelectorAll(".detection").length'),total-1);
  await tap('[data-mark=pending]');assert.equal(await js('document.querySelectorAll(".detection").length'),0);
  await click('review-next');await click('undo');await amount(total-1);
  await switchTo('v3');await ready();await verify('v3','yolo11n');
  assert.match(await text('#review-amount'),/^0\//);
  await switchTo('v31');await ready();await verify('v31','yolo11n');await amount(total-1);
  await size(390,844);await click('review-next');await pause(200);await screenshot('mobile-review.png');
  await click('flag');await amount(total);
  await size(1440,900);
  for(const code of ['P055','P013','P023','P087']){
    await tap('[data-photo='+code+']');
    await wait('document.getElementById("file-name").textContent.startsWith("'+code+'")','photo');await ready();
  }
  await amount(total);assert.equal(exceptions.length,0);
  await writeFile(path.join(output,'audit.json'),JSON.stringify({audit,ids,exceptions,requests:[...requestedModels]},null,2));
  console.log('Verified',mode);
} catch(e){
  if(ws?.readyState===WebSocket.OPEN && saveFailure)await saveFailure().catch(()=>{});
  throw e;
} finally {
  if (ws?.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ id: 999999, method: 'Browser.close' }));
    await pause(500);
  }
  if (chrome.exitCode === null) chrome.kill();
}
