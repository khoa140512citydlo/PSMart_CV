import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';

const base = 'http://127.0.0.1:'+Number(process.argv[2]||8766);
const mode = 'study';
const dataset='policenta_void_3class_v3';
const info=await (await fetch(base+'/api/model')).json();
assert.equal(info.dataset,dataset);
assert.equal(info.models.filter(m=>m.ready).length,4);
const metadata=JSON.parse(await readFile('deliverables/v3/metadata.json','utf8'));
assert.equal(info.model_id,metadata.default_model);
const utc=new Date().toISOString().replace(/\D/g,'');
const output = path.resolve('outputs/web_demo/policenta_v31/'+utc+'-'+mode);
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
  await request('Page.navigate',{url:base});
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
  // A manual flag belongs to the same image, training version and detector.
  await tap('.detection[data-id="1"]');await click('flag');
  assert.match(await text('#progress'),/Cần kiểm tra 1/);
  await switchTo('v3');await ready();await verify('v3','yolo11n');
  assert.match(await text('#progress'),/Cần kiểm tra 0/);
  await switchTo('v31');await ready();await verify('v31','yolo11n');
  assert.match(await text('#progress'),/Cần kiểm tra 1/);
  for(const code of ['P092','P087']){
    await tap('[data-photo='+code+']');
    await wait('document.querySelector("#file-name").textContent.startsWith("'+code+'")','Sample '+code);await ready();
    assert.ok((await text('#progress')).includes('Cần kiểm tra '+(code==='P087'?1:0)));
  }
  for(const v of ['v31','v3']){
    if(v==='v3')await switchTo(v);
    for(const id of ['yolo11n','ssdlite','yolo11s','yolo26n']){
      await select('detector',id);await ready();
      const count=await verify(v,id);
      audit.push({v,id,count});
    }
    await nav('doi-chieu-anh');await tap('[data-mode=all]');
    await wait('document.querySelector("#comp-status").innerText.startsWith("4/4")','no grid');
    await screenshot(v+'-compare.png');
    await nav('kiem-tra');await ready();
  }
  assert.equal(requestedModels.size,8);
  await upload('data/processed/policenta_void_3class_v3/images/val/13d41b78eb81a7c475b70cc5.jpg');
  await wait('document.querySelector("#file-name").textContent.includes("13d41")','no upload');
  await ready();await screenshot('upload-v3.png');
  await js("window.seen={}");
  await switchTo('v31');await ready();await verify('v31','yolo26n');
  assert.match(await text('#file-name'),/13d41/);await screenshot('upload-v31.png');
  console.log('Eight detectors and upload verified');
  for(const v of ['v31','v3','v31']){
    await nav('so-sanh');
    if(await js("document.querySelector('#versions [aria-pressed=true]').dataset.version")!==v)await switchTo(v);
    await wait('document.querySelector("#exp-table tbody td")','no report');
    const prefix=v==='v31'?'/v31':'';
    assert.equal(await js('document.querySelector("#exp-pdf").getAttribute("href")'),prefix+'/charts/baseline_report.pdf');
    const topics=await js("Array.from(document.querySelectorAll('[data-exp-topic]'),b=>b.dataset.expTopic)");
    assert.equal(topics.length,6);
    for(const topic of topics){
      await tap('[data-exp-topic='+topic+']');
      assert.doesNotMatch(await text('#exp-table'),/NaN|undefined|null/);
    }
    await nav('qua-trinh-hoc');await wait('document.querySelector(".lab-head")','no learning');
    await screenshot(v+'-learning.png');
    await tap('[data-pane=errors]');await wait('document.querySelector(".reason")','no errors');
    assert.ok(await js("document.querySelectorAll('[data-example]').length"));
    await screenshot(v+'-errors.png');
    console.log('Verified',v,'learning, errors and all topics');
  }
  await nav('doi-chung');
  await wait("document.querySelector('#study[data-ready]')","Study not ready");
  const files=await js("Array.from(document.querySelectorAll('.study-links a'),a=>a.href)");
  assert.equal(files.length,6);
  for(const url of files){
    const image=await fetch(url);
    assert.equal(image.status,200);
    const filename=new URL(url).pathname.split('/').at(-1);
    assert.deepEqual(Buffer.from(await image.arrayBuffer()),await readFile('deliverables/v31/'+filename));
  }
  const rows=async()=>js("Array.from(document.querySelectorAll('#study-trials tbody tr'),e=>e.innerText)");
  assert.equal((await rows()).length,9);
  const initial=await rows();
  await tap('[data-limit="1"]');
  assert.notDeepEqual(await rows(),initial);
  for(const split of ['validation','test']){
    await tap('[data-split='+split+']');
    for(const k of ['f1','g1','g2','p1','narrow','map50_95']){
      await select('study-field',k);
      assert.equal(await js("document.querySelectorAll('.delta-row[data-id]').length"),4);
      assert.doesNotMatch(await text('#study'),/NaN|undefined|null/);
    }
    await tap('[data-id=yolo11s]');
    const delta=await text('.study-focus p');
    console.log(split,delta);
    if(split==='test')assert.match(delta,/\+1,03/);
    for(const [w,h] of screens){
      await size(w,h);await js('window.scrollTo(0,0)');await pause(120);
      await screenshot(w+'-'+split+'.png');
      const bounds=await js("[document.documentElement.clientWidth,document.documentElement.scrollWidth,...Array.from(document.querySelectorAll('.delta-row,.study-options,.lab-switch'),s=>s.scrollWidth-s.clientWidth)]");
      audit.push({split,w,h,bounds});console.log(w,bounds.join('/'));
      assert.equal(bounds[0],bounds[1]);assert.ok(bounds.slice(2).every(x=>x<2));
    }
  }
  await size(1440,900);
  await request('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:output});
  await click('study-csv');
  await until(async()=> (await readFile(path.join(output,'doi-chung-v31-test.csv'),'utf8')).includes('yolo11s'),'missing report');
  await js('document.querySelector("#study-trials").scrollIntoView({block:"center"})');
  await pause(250);await screenshot('trials.png');
  await switchTo('v3');await wait("document.querySelector('#study[data-ready]')",'study after V3 switch');
  await request('Page.navigate',{url:base+'/?training=v31#doi-chung'});
  await active('v31');await wait("document.querySelector('#study[data-ready]')",'deep link');
  assert.equal(exceptions.length,0);
  await writeFile(path.join(output,'audit.json'),JSON.stringify({audit,exceptions,requests:[...requestedModels]},null,2));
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
