import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';

const base = 'http://127.0.0.1:'+Number(process.argv[2]||8766);
const mode = process.argv[3]||'layout';
const dataset='policenta_void_3class_v3';
const info=await (await fetch(base+'/api/model')).json();
assert.equal(info.dataset,dataset);
assert.equal(info.models.filter(m=>m.ready).length,4);
const metadata=JSON.parse(await readFile('deliverables/v3/metadata.json','utf8'));
assert.equal(info.model_id,metadata.default_model);
const utc=new Date().toISOString().replace(/\D/g,'');
const output = path.resolve('outputs/web_demo/policenta_v3/'+utc+'-'+mode);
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
      if (url.pathname === '/api/detect') requestedModels.add(url.searchParams.get('model'));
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
  if (mode==='resilience') {
    await request('Page.addScriptToEvaluateOnNewDocument',{source:`
    const wrapped=window.fetch;
    window.failOnce=true;window.fetch=async(url,opts)=>{
      if(url==='/api/model'){
        let status=await (await wrapped(url,opts)).json();
        status.models.find(m=>m.id==='yolo26n').ready=false;
        status.model_id='yolo11n';
        status.report_models=[];
        return Response.json(status);
      }
      if(url==='/api/experiments')return Response.json({detail:'Fixture thiếu checkpoint'},{status:503});
      if(url.includes('model=ssdlite') && window.failOnce){
        window.failOnce=false;
        return Response.json({detail:{message:'Mất kết nối khi kiểm thử.'}},{status:503});
      }
      if(url.includes('/api/detect') && window.lag){
        const r=await wrapped(url,{...opts,signal:undefined});const json=await r.json();
        window.lag=false;
        await new Promise(accept=>setTimeout(accept,1300));
        window.wasLate=true;
        return Response.json(json);
      }
      return wrapped(url,opts);
    }`});
  }
  await request('Page.navigate',{url:base});
  const tap=sel=>js('document.querySelector('+JSON.stringify(sel)+').click()');
  const nav=hash=>tap('nav a[href="#'+hash+'"]');
  const text=sel=>js('document.querySelector('+JSON.stringify(sel)+')?.innerText');
  const ready=()=>wait("document.querySelector('#busy').hidden && document.querySelector('#timing').innerText.includes('ms')",'no result');
  await ready();
  if(mode==='library'){
    const {checkLibrary}=await import('./web-library-check.mjs');
    await checkLibrary({base,js,select,wait,click,ready,text,size,screenshot,tap,exceptions,output,request});
  }else if(mode==='analysis'){
    const {checkAnalysis}=await import('./web-analysis-check.mjs');
    await checkAnalysis({base,js,select,wait,click,nav,ready,text,size,screenshot,tap,exceptions,output,request});
  }else if(mode==='layout'){
  assert.equal(await js("document.querySelector('#detector').value"),metadata.default_model);
  const screens=[[1528,738],[1440,900],[1280,720],[1220,768],[1024,768],[768,1024],[390,844],[320,760]];
  const audit=[];
  const record=async section=>{
    for(const [w,h] of screens){
      await size(w,h);await js('window.scrollTo(0,0)');await pause(180);
      const stats=await js(`[document.documentElement.scrollWidth,document.documentElement.scrollHeight,
        [...document.querySelectorAll('button,select,nav a')].filter(e=>e.offsetWidth&& (e.offsetWidth<44||e.offsetHeight<44)).map(e=>[e.className||e.id,e.offsetWidth,e.offsetHeight]).slice(0,6)]`);
      const viewport=await js('document.documentElement.clientWidth');
      assert.equal(stats[0],viewport);assert.equal(stats[2].length,0);
      audit.push({section,width:w,height:h,viewport,scrollWidth:stats[0],shortControls:stats[2]});
      console.log(section,w,JSON.stringify(stats));
      await screenshot(w+'-'+section+'.png');
    }
  };
  await record('inspection');
  await size(1528,738);
  assert.equal(await js("document.querySelectorAll('#model-choices button:enabled').length"),4);
  assert.equal(await js("document.querySelector('#model-choices [aria-pressed=true]').textContent.startsWith('YOLO11n')"),true);
  for(const model of ['yolo11s','yolo26n','ssdlite','yolo11n']){
    await tap('[data-detector='+model+']');await ready();
    assert.equal(await js("document.querySelector('#model-choices [aria-pressed=true]').dataset.detector"),model);
    assert.equal(await js("document.getElementById('detector').value"),model);
  }
  for(const code of ['P092','P041','P087']){
    await tap('[data-photo='+code+']');await wait("document.getElementById('file-name').textContent.startsWith('"+code+"')",'sample via sidebar '+code);
    await ready();
  }
  await nav('qua-trinh-hoc');await wait('document.querySelector(".lab-head")','learning via sidebar');
  assert.equal(await js('document.querySelector("nav a[aria-current]").hash'),'#qua-trinh-hoc');
  await tap('[data-pane=errors]');await wait('document.querySelector(".reason")','errors via pane');
  assert.equal(await js('document.querySelector("nav a[aria-current]").hash'),'#nguong-va-loi');
  await nav('kiem-tra');await ready();
  await size(1440,900);await nav('doi-chieu-anh');
  await wait('document.querySelector("#comp-status").innerText.startsWith("2/2")','no pair');
  await record('compare');
  await size(1440,900);await tap('[data-mode=all]');
  await wait('document.querySelector("#comp-status").innerText.startsWith("4/4")','no grid');
  await screenshot('all.png');
  await nav('so-sanh');await wait('document.querySelector("#exp-table tbody td")','no table');
  await record('experiments');
  console.log(JSON.stringify({exceptions,models:[...requestedModels],sizes:await js('Object.fromEntries(Object.entries(seen).map(([k,v])=>[k,v.detections.length]))')}));
  assert.equal(exceptions.length,0);
  await writeFile(path.resolve(output,'layout.json'),JSON.stringify({audit,exceptions,models:[...requestedModels]},null,2));
  }else if(mode==='flows'){
  const logs=[];
  const log=(...values)=>{logs.push(values);console.log(...values)};
  const key=async(key,code,down=true)=>request("Input.dispatchKeyEvent",{type:down?"keyDown":"keyUp",key,code,windowsVirtualKeyCode:({Escape:27,Tab:9,Space:32,KeyF:70,KeyB:66,KeyA:65})[code]});
  const press=async(k,c=k)=>{await key(k,c);await key(k,c,false);await pause(70)};
  const mouse=async(x,y)=>{
    for(const type of ['mousePressed','mouseReleased'])await request("Input.dispatchMouseEvent",{type,x,y,button:'left',clickCount:1});
  };
  const check=async (root,model)=>{
    const stats=await js(`(()=>{
      const el=document.querySelector('${root}'),image=el.querySelector('.sv-photo').getBoundingClientRect(),d=seen['${model}'];
      const boxes=[...el.querySelectorAll('.sv-box')];let err=0;
      for(const box of boxes){
        const rect=box.getBoundingClientRect(),actual=d.detections.find(v=>v.id===Number(box.dataset.id)).box;
        const test=actual.map((value,i)=>i%2?image.top+value*image.height/d.image.height:image.left+value*image.width/d.image.width);
        [rect.left,rect.top,rect.right,rect.bottom].forEach((n,i)=>err=Math.max(err, Math.abs(n-test[i])));
      }
      return {model:d.model_id,expected:d.detections.length,shown:boxes.length,err};
    })()`);
    assert.equal(stats.shown,stats.expected);assert.ok(stats.err<.12,JSON.stringify(stats));log('Geometry',stats);
  };
  const choose=async id=>{await select('detector',id);await ready();};
  const sample=async id=>{
    await click('use-sample');
    await js(`(()=>{const e=document.querySelector('#search');e.value='${id}';e.dispatchEvent(new Event('input'))})()`);
    await wait(`document.querySelector('#samples[aria-busy=false] [data-code="${id}"]') && document.querySelectorAll('.thumbnail').length===1`,'no sample '+id);
    await tap(`[data-code="${id}"]`);
    await wait(`document.querySelector('#file-name').textContent.startsWith('${id}')`,'stale photo');
    await ready();
  };
  const upload=async filename=>{
    const {root}=await request('DOM.getDocument');
    const {nodeId}=await request('DOM.querySelector',{nodeId:root.nodeId,selector:'#photo-input'});
    await request('DOM.setFileInputFiles',{nodeId,files:[path.resolve(filename)]});
  };
  const testfile=async(filename)=>{
    await upload(filename);
    const name=path.basename(filename);
    await wait(`document.querySelector('#file-name').textContent==='${name}'`,'upload failed');
    await ready();
    assert.ok(await js('document.querySelector("#stage [data-reference]").hidden'));
    log('Upload',name,await text('#dimensions'),await text('#count'));
  };
  const total=()=>js("document.querySelectorAll('#detections li').length");
  if(info.model_id!=='yolo11n')await choose('yolo11n');
  assert.match(await text('#file-name'),/P087/);
  const count=await total();
  assert.equal(await js('document.querySelector("#detector").value'),'yolo11n');
  await check('#photo-view','yolo11n');
  await press('Tab');assert.ok(await js('!!document.querySelector(":focus-visible")'));
  await js('document.activeElement.blur()');await click('help');await press('Escape');assert.equal(await js('!!document.querySelector("dialog[open]")'),false);
  await tap('#inspection [data-group="0"]');
  await tap('#inspection [data-group="2"]');
  assert.equal(await total(),await js('seen.yolo11n.detections.filter(d=>[0,2].includes(d.class_id)).length'));
  await select('sort','confidence');
  await tap('#inspection [data-group="-1"]');
  const empty=await js('[0,1,2].find(i=>!seen.yolo11n.detections.some(d=>d.class_id===i))');
  if(empty!==undefined) {await tap(`#inspection [data-group="${empty}"]`);
  assert.match(await text('#list-message'),/Không có vùng khớp/);await tap('#list-message button');}
  assert.equal(count,await total());
  const narrow=await js('seen.yolo11n.detections.filter(d=>d.class_id===0).sort((a,b)=>Math.max(a.box[2]-a.box[0],a.box[3]-a.box[1])-Math.max(b.box[2]-b.box[0],b.box[3]-b.box[1]))[0].id');
  await tap(`.detection[data-id="${narrow}"]`);
  assert.ok(await js('parseInt(document.querySelector("#stage output").value)>100'));
  await click('flag');assert.match(await text('#progress'),/Cần kiểm tra 1/);
  await click('filters');await select('review-filter','flag');await press('Escape');
  assert.equal(await total(),1);await click('filters');await click('reset');await press('Escape');
  await click('undo');assert.match(await text('#progress'),/Cần kiểm tra 0/);
  await click('reject');assert.match(await text('#progress'),/Báo nhầm 1/);await click('undo');
  await click('next');await click('prev');
  await tap(`.detection[data-id="${narrow}"]`);await click('flag');await pause(180);
  await screenshot('selected.png');await check('#photo-view','yolo11n');
  await js('document.querySelector("#photo-view").focus()');await key(' ','Space');
  assert.equal(await js('document.querySelectorAll("#photo-view .sv-box").length'),0);
  await key(' ','Space',false);await check('#photo-view','yolo11n');
  await press('f','KeyF');await pause(100);assert.ok(await js('document.querySelector("#stage").classList.contains("fullscreen")'));
  await press('Escape');
  const keep=await js('document.querySelector("#photo-view .sv-plane").style.cssText');
  await choose('yolo26n');assert.equal(await js('document.querySelector("#photo-view .sv-plane").style.cssText'),keep);
  assert.equal(await js('!!document.querySelector("#photo-view .sv-active")'),false);
  assert.match(await text('#progress'),/Cần kiểm tra 0|Chưa phát hiện vùng trống G1/);
  await choose('yolo11n');assert.match(await text('#progress'),/Cần kiểm tra 1/);
  await click('undo');
  await nav('doi-chieu-anh');await select('model-a','yolo11n');await select('model-b','yolo26n');
  await wait('document.querySelector("#comp-status").innerText.startsWith("2/2") && document.querySelectorAll("#crops canvas").length===2','crops');
  await pause(200);await screenshot('linked.png');
  assert.equal(await js('document.querySelectorAll("#comp-grid article:not([hidden])").length'),2);
  for(const id of ['yolo11n','yolo26n'])await check(`[data-model="${id}"]`,id);
  await js('window.scrollTo(0,document.body.scrollHeight)');await pause(130);await screenshot('linked-crops.png');await js('window.scrollTo(0,0)');
  await press('b','KeyB');assert.equal(await js('document.querySelector("#comp-grid article:not([hidden])").dataset.model'),'yolo26n');
  await press('a','KeyA');assert.equal(await js('document.querySelector("#comp-grid article:not([hidden])").dataset.model'),'yolo11n');
  await tap('[data-mode=all]');await wait('document.querySelector("#comp-status").textContent.startsWith("4/4")','4 models');
  assert.equal(await js('document.querySelectorAll("#crops canvas").length'),4);
  assert.equal(await js('new Set(log).size'),4);
  await nav('kiem-tra');await choose('yolo26n');await tap('#stage [data-tool=fit]');await pause(200);
  for(const w of [320,390,768,1024,1440]){await size(w,w<500?820:900);await check('#photo-view','yolo26n');}
  const findOverlap=()=>js(`(()=>{
    const groups=[],boxes=seen[document.querySelector('#detector').value].detections;
    for(const a of boxes)for(const b of boxes)if(a.id<b.id){
      const [l,t,r,bot]=a.box.map((v,i)=>(i<2?Math.max:Math.min)(v,b.box[i]));
      if((r-l)>1 && (bot-t)>1)groups.push([a.id,b.id,(l+r)/2,(t+bot)/2,(r-l)*(bot-t)]);
    }
    return groups.sort((a,b)=>b[4]-a[4])[0]||null;
  })()`);
  let pair,source;
  for(let code of ['P087','P041','P040','P007','P003','P001','P013','P023','P036','P055']){
    if(code!=='P087')await sample(code);
    for(let model of ['yolo26n','yolo11s','yolo11n','ssdlite']){
      await choose(model);await tap('#stage [data-tool=fit]');await pause(120);
      pair=await findOverlap();if(pair){source=[code,model];break}
    }
    if(pair)break;
  }
  assert.ok(pair,'No overlapping model outputs');
  const [x,y]=await js(`(()=>{let r=document.querySelector('#photo-view .sv-photo').getBoundingClientRect();return [r.x+r.width*${pair[2]}/416,r.y+r.height*${pair[3]}/416]})()`);
  await mouse(x,y);await pause(160);
  const options=await js('[...document.querySelectorAll(".sv-popup .sv-choice")].map(b=>Number(b.dataset.id))');
  log('Overlap',source,pair,options);
  for(const id of pair.slice(0,2))assert.ok(options.includes(id));
  await screenshot('overlap.png');
  await tap(`.sv-popup .sv-choice[data-id="${pair[1]}"]`);
  assert.equal(await js('Number(document.querySelector("#photo-view .sv-active").dataset.id)'),pair[1]);
  await sample('P087');await choose('yolo26n');
  await tap('#stage [data-tool=fit]');await tap('#stage [data-reference]');
  await wait('document.querySelector("#photo-view .sv-reference")','no reference');await pause(150);await screenshot('reference.png');
  await tap('#stage [data-predictions]');assert.equal(await js('document.querySelectorAll("#photo-view .sv-box").length'),0);
  await tap('#stage [data-predictions]');
  await click('use-sample');
  await js("(()=>{const e=document.querySelector('#search');e.value='';e.dispatchEvent(new Event('input'))})()");
  await wait('document.querySelectorAll(".thumbnail").length===12','gallery');
  await click('sample-next');await wait('document.querySelector("#pages").textContent.startsWith("2 /")','pagination');
  await pause(330);await screenshot('gallery.png');await press('Escape');await click('use-sample');
  await wait("document.querySelector('#samples[aria-busy=false]')",'gallery reopened');
  assert.equal(await text('#pages'),'2 / 17');await press('Escape');
  await sample('P041');await check('#photo-view','yolo26n');await pause(130);await screenshot('p041.png');
  await select('detector','ssdlite');await select('detector','yolo11s');await choose('yolo11n');
  await check('#photo-view','yolo11n');
  await sample('P087');await tap('#stage [data-reference]');
  await wait('document.querySelector("#photo-view .sv-ignore")','no ignore');
  assert.equal(await js('document.querySelectorAll("#photo-view .sv-ignore").length'),4);
  await screenshot('ignored.png');
  await sample('P002');await tap('#stage [data-reference]');await wait('document.querySelector("#photo-view .sv-unscored:not([hidden])")','not ignored');
  await testfile('data/processed/policenta_void_3class_v3/images/val/13d41b78eb81a7c475b70cc5.jpg');
  await check('#photo-view','yolo11n');await screenshot('upload.png');
  // Synthetic files exercise input handling only. Generate them inside this QA run.
  const fixtures=path.join(output,'fixtures');
  await mkdir(fixtures);
  const makeBlank=async(w,h)=>Buffer.from(await js(`(()=>{
    const canvas=document.createElement('canvas');canvas.width=${w};canvas.height=${h};
    const context=canvas.getContext('2d');context.fillStyle='#c7c7c7';context.fillRect(0,0,canvas.width,canvas.height);
    return canvas.toDataURL('image/jpeg').split(',')[1];
  })()`),'base64');
  const landscape=await makeBlank(480,256);
  const orientation6=Buffer.from('ffe1002245786966000049492a0008000000010012010300010000000600000000000000','hex');
  await writeFile(path.join(fixtures,'qa_broken.jpg'),'bad fixture');
  await writeFile(path.join(fixtures,'qa_wide.jpg'),await makeBlank(512,250));
  await writeFile(path.join(fixtures,'qa_exif6.jpg'),Buffer.concat([landscape.subarray(0,2),orientation6,landscape.subarray(2)]));
  await upload(path.join(fixtures,'qa_broken.jpg'));await wait('!document.querySelector("#notification").hidden','bad file');
  log('Broken file',await text('#notification'));
  for(const [file,dim] of [['qa_exif6.jpg','256 × 480'],['qa_wide.jpg','512 × 250']]){
    await testfile(path.join(fixtures,file));
    assert.equal(await text('#dimensions'),dim);
    assert.deepEqual(await js('[seen.yolo11n.image.width,seen.yolo11n.image.height]'),dim.split(' × ').map(Number));
    if(!await total())assert.match(await text('#list-message'),/Chưa phát hiện/);
    await screenshot(file+'.png');
  }
  await sample('P092');
  await check('#photo-view','yolo11n');
  for(const id of [1,2]){
    const target=await js('seen.yolo11n.detections.find(d=>d.class_id==='+id+')?.id');
    assert.ok(target!==undefined);
    await tap('.detection[data-id="'+target+'"]');
    const before=await text('#progress');
    for(const name of ['flag','reject','undo']){
      assert.equal(await js('document.getElementById("'+name+'").getClientRects().length'),0);
      await click(name);
      assert.equal(await text('#progress'),before);
    }
    log('Only G1 can be reviewed','P092','G'+(id+1),target,before);
  }
  await screenshot('p092.png');
  await sample('P087');
  await nav('so-sanh');await wait('document.querySelector("#exp-table tbody")','experiments');
  await select('exp-baseline','yolo11n');
  for(const topic of ['overview','quality','classes','errors','confusion','latency']){
    await tap('[data-exp-topic='+topic+']');
    const download=await js("fetch(document.querySelector('#chart-png').href).then(r=>[r.status,r.headers.get('Content-Type')])");
    assert.ok(download[0]===200&&download[1].startsWith('image/png'));await pause(260);
    await screenshot(topic+'.png');
  }
  const pdf=await js("fetch(document.querySelector('#exp-pdf').href).then(r=>[r.status,r.headers.get('Content-Type')])");
  assert.ok(pdf[0]===200&&pdf[1].startsWith('application/pdf'));
  await js('history.back()');await wait('!document.querySelector("#inspection").hidden','back');
  assert.match(await text('#file-name'),/P087/);
  assert.equal(await js('localStorage.length'),0);
  log('Post requests',await js('log'));log('Exceptions',exceptions);
  assert.equal(exceptions.length,0);
  await writeFile(path.resolve(output,'flows.json'),JSON.stringify(logs,null,2));

  }else if(mode==='resilience'){
  const logs=[];
  const log=(...args)=>{logs.push(args);console.log(...args)};
  assert.ok(await js("document.querySelector('#detector option[value=yolo26n]').disabled"));
  log('Unavailable',await text('#health'));
  await nav('doi-chieu-anh');await tap('[data-mode=all]');
  await wait('document.querySelector("#comp-status").innerText.startsWith("2/3")','partial failure');
  assert.equal(await js('document.querySelectorAll("#comp-grid .busy .btn").length'),1);
  await screenshot('injected-failure.png');
  await tap('#comp-grid .busy .btn');
  await wait('document.querySelector("#comp-status").innerText.startsWith("3/3")','retry');
  assert.equal(await js('log.length'),3);
  log('Retry success',await js('log'));
  await nav('kiem-tra');
  const sample=async id=>{
    await click('use-sample');await js(`(()=>{const e=document.getElementById('search');e.value='${id}';e.dispatchEvent(new Event('input'));})()`);
    await wait(`document.querySelector('#samples[aria-busy=false] [data-code="${id}"]') && document.querySelectorAll('.thumbnail').length===1`,'search');
    await tap(`[data-code="${id}"]`);
    await wait(`document.querySelector('#file-name').textContent.startsWith('${id}')`,'no sample');
  };
  await js('window.lag=true');await sample('P003');await wait('!window.lag','request');
  await sample('P041');await ready();
  await wait('window.wasLate','late response');
  assert.match(await text('#file-name'),/P041/);
  assert.equal(await js('document.querySelectorAll("#photo-view .sv-box").length===seen.yolo11n.detections.length'),true);
  log('Late previous image ignored',await text('#file-name'),await text('#count'));
  await js('window.lag=true;window.wasLate=false');
  await select('detector','ssdlite');await wait('!window.lag','request');
  await select('detector','yolo11s');await ready();
  assert.equal(await js("document.querySelector('#detector').value"),'yolo11s');
  assert.equal(await js('document.querySelectorAll("#photo-view .sv-box").length===seen.yolo11s.detections.length'),true);
  log('Rapid model switching',await text('#threshold'));
  await sample('P087');await ready();await select('detector','yolo11n');await ready();
  await size(390,844);await tap('#collapse');assert.ok(await js("document.querySelector('#region-panel').hidden"));await click('collapse');
  await js('document.querySelector("#progress").scrollIntoView({block:"end"})');await pause(130);await screenshot('mobile-list.png');
  await js('document.querySelector("#detections").parentNode.scrollTop=1e4');await pause(130);await screenshot('mobile-list-end.png');
  const overlap=await js(`(()=>{const r=document.querySelector('#next').getBoundingClientRect(),b=document.querySelector('.list-scroll').getBoundingClientRect();return r.y<b.bottom})()`);
  log('List extends into review buttons',overlap);assert.equal(overlap,false);
  await js('document.querySelector(".detection").click()');await pause(120);await screenshot('mobile-zoom.png');
  await nav('doi-chieu-anh');await wait('document.querySelector("#comp-status").innerText.startsWith("3/3")','all');
  for(const w of [320,390,768,1024,1440]){
    await size(w,w===320?750:860);
    for(const mode of ['pair','ab','all']){
      await tap('[data-mode='+mode+']');await pause(50);
      const widths=await js('[document.documentElement.clientWidth,document.documentElement.scrollWidth]');
      assert.ok(widths[1]<=widths[0],mode+' '+w+': '+widths);
      if(w<=390){
        await click('comp-settings');await pause(60);
        const clash=await js("Array.from(document.querySelectorAll('#comp-grid article:not([hidden]),.compare-controls,#comp-filters')).filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>[el.id,el.scrollWidth,el.clientWidth])");
        log(w,mode,'horizontal overflow in controls',clash);assert.deepEqual(clash,[]);
        if(mode==='ab')await screenshot('mobile-settings-'+w+'.png');
        await click('comp-settings');
      }
    }
  }
  await tap('[data-mode=ab]');await tap('[data-side=b]');assert.equal(await js("document.querySelector('[data-side=b]').getAttribute('aria-pressed')"),'true');
  await js('history.back()');await wait('!document.querySelector("#inspection").hidden','back');
  assert.equal(exceptions.length,0);
  log('Exceptions',exceptions);
  await writeFile(path.resolve(output,'resilience.json'),JSON.stringify(logs,null,2));

  }else throw Error("Unknown test mode");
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
