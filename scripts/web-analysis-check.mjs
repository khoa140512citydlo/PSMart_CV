import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';

export async function checkAnalysis({base,js,select,wait,click,nav,ready,text,size,screenshot,tap,exceptions,output,request}){
  const api=await (await fetch(base+'/api/experiments/development')).json();
  const scores=await (await fetch(base+'/api/experiments')).json();
  const audit=[];
  const pct=n=>(100*n).toLocaleString('vi-VN',{minimumFractionDigits:2,maximumFractionDigits:2})+'%';
  const input=id=>js('document.getElementById('+JSON.stringify(id)+').value');
  const pane=name=>tap('[data-pane='+name+']');
  async function layout(page) {
    for(const [w,h] of [[1440,900],[1024,768],[768,1024],[390,844],[320,760]]){
      await size(w,h);
      await js('window.scrollTo(0,0)');
      const result=await js(`(()=>{
        const root=document.documentElement;
        const dialog=document.querySelector('dialog[open]');
        const controls=[...(dialog||document).querySelectorAll('button,select,input,nav a,.exp-download')].filter(b=>b.offsetWidth&&(b.offsetHeight<44||b.offsetWidth<44)).map(b=>[b.id,b.offsetWidth,b.offsetHeight]);
        return [root.scrollWidth-root.clientWidth,controls,dialog?dialog.scrollWidth-dialog.clientWidth:0]
      })()`);
      audit.push([page,w,result]);
      console.log(page,w,JSON.stringify(result));
      assert.deepEqual(result,[0,[],0]);
      if([1440,390,320].includes(w))await screenshot(page+'-'+w+'.png');
    }
    await size(1440,900);
  }
  await js(`window.downloads=[];const nativeClick=HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click=function(){if(!this.href.startsWith('blob:'))return nativeClick.call(this);fetch(this.href).then(r=>r.text()).then(s=>window.downloads.push([this.download,s]))}`);
  await click('export-review');
  await wait('downloads.length===1','inspection CSV');
  assert.equal(await js('downloads[0][1].trim().split("\\n").length'),9);
  await click('profile-link');
  await wait('document.querySelector("#exp-table tbody")','baseline');
  assert.match(await text('.exp-finding'),/78 khe/);
  assert.match(await text('.exp-focus'),/38,81/);
  await js('document.querySelector("#takeaways").scrollIntoView({block:"center"})');
  await pause(160);await screenshot('key-results.png');
  await tap('[data-jump="classes"]');
  assert.equal(await input('exp-group'),'1');
  assert.equal(await input('exp-metric'),'recall');
  assert.match(await text('.exp-finding'),/7 trên 38/);
  await click('exp-topic-overview');
  await click('exp-bar-yolo11n');
  await click('exp-read');
  assert.match(await text('#read-guide'),/215 . 349/);
  await layout('guide');
  await tap('#read-guide button');
  await select('exp-baseline','yolo11s');
  await click('exp-bar-yolo26n');
  assert.match(await text('.exp-finding'),/13 khe/);
  await click('exp-csv');
  await wait('downloads.length===2','baseline CSV');
  assert.match(await js('downloads[1][1]'),/yolo11s","yolo26n/);
  await click('exp-row-yolo11n');
  for(const key of ['overview','quality','classes','errors','latency']){
    await click('exp-topic-'+key);
    for(const metric of await js('[...document.querySelectorAll("#exp-metric option")].map(o=>o.value)')){
      await select('exp-metric',metric);
      const note=await text('.exp-finding');
      assert.ok(note.length>15&&!/undefined|NaN|Infinity/.test(note),key+' '+metric+' '+note);
    }
  }
  await click('exp-topic-confusion');
  assert.match(await text('.exp-focus'),/282.309/);
  await js(`window.nativeFetch=window.fetch;window.fetch=(u,o)=>u==='/api/experiments/development'?Promise.resolve(new Response('',{status:503})):window.nativeFetch(u,o)`);
  await pane('learn');
  await wait('document.querySelector("#development [role=alert]")','verify retry');
  await js('window.fetch=window.nativeFetch');
  await tap('#development button');
  await wait('document.querySelector("#point-range")','learning');
  await layout('learn');
  await click('series-export');
  await wait('downloads.length===3','epoch CSV');
  assert.equal(await js('downloads[2][1].trim().split("\\n").length'),31);
  for(const m of api.models){
    await select('dev-model',m.id);
    assert.equal(Number(await input('point-range')),m.best_epoch);
    assert.equal(await text('.dev-insight .exp-score'),pct(m.learning[m.best_epoch-1]));
    await js('document.getElementById("point-range").focus()');
    await request('Input.dispatchKeyEvent',{type:'keyDown',key:'Home',code:'Home',windowsVirtualKeyCode:36});
    await request('Input.dispatchKeyEvent',{type:'keyUp',key:'Home',code:'Home',windowsVirtualKeyCode:36});
    assert.equal(Number(await input('point-range')),1);
    await click('point-reset');
    assert.equal(Number(await input('point-range')),m.best_epoch);
  }
  await select('dev-model',api.default_model);
  await pane('errors');
  await wait('document.querySelector(".reason")','errors');
  await layout('errors');
  await js('document.querySelector(".error-pair").scrollIntoView()');
  await screenshot('breakdown.png');
  for (const m of api.models){
    await select('dev-model',m.id);
    assert.equal(await text('.dev-insight .exp-score'),pct(m.validation.f1));
    assert.equal(await js('document.querySelectorAll("[data-example]").length'),6);
    await js(`var slider=document.getElementById('point-range');slider.value=1;slider.dispatchEvent(new Event('input'))`);
    assert.match(await text('.dev-insight'),/Không xác định/);
    await click('point-reset');
    assert.ok(Math.abs(Number(await input('point-range'))-m.threshold)<1e-7);
  }
  await select('dev-model','yolo11n');
  await click('series-export');
  await wait('downloads.length===4','threshold CSV');
  const example=api.models.find(m=>m.id==='yolo11n').examples.boundary;
  await tap('[data-example=boundary]');
  await wait('document.querySelector("#notification a")','missing sample focus');
  await ready();
  assert.match(await text('#file-name'),new RegExp(example.code));
  assert.equal(await input('detector'),'yolo11n');
  assert.equal(await js('document.querySelector("#inspection [data-reference]").getAttribute("aria-pressed")'),'true');
  assert.ok(await js('parseInt(document.querySelector("#inspection output").value)>100'));
  await pause(300);await screenshot('example.png');
  await tap('#notification a');
  await wait('!document.querySelector("#experiments").hidden','example return');
  await pane('compare');
  assert.equal(await input('exp-baseline'),'yolo11s');
  await nav('kiem-tra');await ready();
  await select('detector','yolo11s');await ready();
  await click('profile-link');
  await wait('document.querySelector("#exp-bar-yolo11s")?.getAttribute("aria-pressed")==="true"','model link');
  assert.equal(await text('.exp-score'),pct(scores.models.find(m=>m.id==='yolo11s').metrics.g1_narrow.recall));
  const exports=await js('downloads.map(([name,s])=>[name,s.trim().split("\\n").length])');
  for(const [hash,title] of [['qua-trinh-hoc','mAP50'],['nguong-va-loi','Thay đổi ngưỡng']]){
    await request('Page.navigate',{url:base+'/?qa='+hash+'#'+hash});
    await wait('document.querySelector(".lab-head h2")?.textContent.startsWith('+JSON.stringify(title)+')','direct link '+hash);
    assert.equal(await js('window.log.length'),0);
  }
  console.log('CSV',exports);
  assert.deepEqual(exceptions,[]);
  await writeFile(path.join(output,'analysis.json'),JSON.stringify({base,audit,exceptions,exports,models:api.models.map(m=>m.id),example},null,2));
}
