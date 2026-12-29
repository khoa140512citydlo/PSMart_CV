// Read-only Chrome checks for the historical comparison and delayed version switches.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';

const base = 'http://127.0.0.1:'+Number(process.argv[2]||8767);
const mode = 'baseline-'+process.argv[2];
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


  const baseline=async v=>{
    await nav('so-sanh');
    await wait("document.querySelector('#trade-model')","baseline unavailable");
    await tap('#read-results summary');
    const table=await text('.trade-table');
    assert.match(table,/181\s+206\s+\+25/);
    assert.match(table,/57\s+97\s+\+40/);
    assert.match(table,/168\s+143\s+-25/);
    assert.match(table,/13,83%\s+14,86%\s+\+1,03/);
    const example=data.models.yolo11s;
    assert.equal(((example.test.map50_95-example.old_test.map50_95)*100).toFixed(2),'1.03');
    for(const id of ['ssdlite','yolo11n','yolo26n','yolo11s']){
      await select('trade-model',id);
      const t=await text('.trade-table');
      assert.doesNotMatch(t,/NaN|undefined|null|Chưa xác định/);
      assert.equal(await js("document.querySelectorAll('.trade-table tbody tr').length"),6);
      const e=data.models[id];
      const fn=row=>Object.values(row.per_class).find(c=>c.class_id===0).fn;
      const fields=await js("Array.from(document.querySelectorAll('.trade-table tbody tr:nth-child(3) td'),n=>n.innerText)");
      assert.deepEqual(fields.slice(0,2),[fn(e.old_test),fn(e.test)].map(String));
    }
    for(const [w,h] of [[1440,900],[1366,768],[390,844],[320,760]]){
      await size(w,h);await js('document.querySelector("#read-results").scrollIntoView({block:"center"})');await pause(150);
      const bounds=await js("Array.from([document.documentElement,document.getElementById('read-results'),document.querySelector('.trade-table')],x=>x.scrollWidth-x.clientWidth)");
      assert.ok(bounds.every(n=>n<2),JSON.stringify({w,bounds}));
      await screenshot(v+'-'+w+'-baseline.png');
    }
    console.log(v,table);
    audit.push({v,table});
  };
  assert.match(await text('#save-inspection'),/Lưu lượt kiểm tra/);
  assert.match(await text('nav'),/Lịch sử/);
  await js(`(()=>{
    const run=window.fetch;
    window.fetch=async(url,opts)=>{
      if(String(url).includes('/api/detect?model=yolo11s')&&!window.delayed){
        const r=await run(url,{...opts,signal:undefined});
        window.delayed=true;
        await new Promise(done=>setTimeout(done,1200));
        window.arrived=true;
        return r;
      }
      return run(url,opts);
    };
  })()`);
  await select('detector','yolo11s');await wait('window.delayed','delay');
  assert.ok(await js("document.getElementById('save-inspection').disabled"));
  await switchTo('v3');await wait('window.arrived','delayed result');
  await ready();const count=await verify('v3','yolo11s');
  assert.equal(await js("document.querySelectorAll('#photo-view .sv-box').length"),count);
  assert.ok((await text('#threshold')).includes(data.models.yolo11s.old_threshold.toFixed(4).replace('.',',')));
  await click('save-inspection');
  assert.match(await text('#save-context'),/YOLO11s · V3$/);
  await click('save-cancel');await switchTo('v31');await ready();await verify('v31','yolo11s');
  await select('detector','yolo11n');await ready();await verify('v31','yolo11n');
  await nav('lich-su');await wait('document.getElementById("history-search")','history');
  await screenshot('history-landing.png');
  const checks=await js(`(async()=>{
    const {compatible}=await import('/monitor/records.js');
    const a={shelf_code:'A',id:'1',sample_id:'P087'};
    const b={...a,id:'2'};
    return [[a],[a,a],[a,b],[a,{...b,shelf_code:'B'}],[a,{...b,sample_id:null}],[a,{...b,sample_id:'P092'}]].map(compatible);
  })()`);
  assert.deepEqual(checks.map(Boolean),[true,true,false,true,true,true]);audit.push({checks});
  await js('history.back()');await wait("!document.querySelector('#inspection').hidden","back");await ready();
  await baseline('v31');
  await size(1440,900);await nav('kiem-tra');await ready();await switchTo('v3');await ready();await baseline('v3');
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
