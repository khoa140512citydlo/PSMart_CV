import assert from 'node:assert/strict';
import path from 'node:path';
import {writeFile} from 'node:fs/promises';
import {setTimeout as pause} from 'node:timers/promises';

export async function checkLibrary({base,js,select,wait,click,ready,text,size,screenshot,tap,exceptions,output,request}) {
  const index=await (await fetch(base+'/api/samples/index')).json();
  const all=index.samples;
  assert.equal(all.length,197);
  const settled=async()=>{await wait("document.querySelector('#samples[aria-busy=false]')",'waiting on gallery');await pause(80)};
  const open=async()=>{await click('use-sample');await settled()};
  const search=async q=>{await js("(()=>{const e=document.querySelector('#search');e.value="+JSON.stringify(q)+";e.dispatchEvent(new Event('input'))})()");await settled()};
  const ids=()=>js("Array.from(document.querySelectorAll('#samples .thumbnail'),x=>x.dataset.code)");
  const tests=[];
  const verify=async name=>{
   const vals=await js("['sample-class','sample-count','sample-scope'].map(id=>document.getElementById(id).value)");
   const [cls,range,scope]=vals;
   const matches=all.filter(({counts,narrow_g1,ignored,ignore_full_image})=>{
    const n=counts.G1+counts.G2+counts.G3;
    return (!cls||(cls==='all'?counts.G1&&counts.G2&&counts.G3:cls==='narrow'?narrow_g1:counts[cls]))
     && (!range||(range==='few'?n>=1&&n<=3:range==='several'?n>=4&&n<=9:range==='none'?!n:n>=10))
     && (!scope||(scope==='full'?ignore_full_image:scope==='partial'?ignored:scope==='clean'?!ignored&&!ignore_full_image:!ignore_full_image));
   });
   const count=matches.length;
   const expected=matches.slice(0,12).map(s=>s.id);
   assert.deepEqual(await ids(),expected);
   assert.equal(await text('#pages'),'1 / '+Math.max(1,Math.ceil(count/12)));
   assert.equal(await text('#sample-summary'),'');
   tests.push({name,vals,count});console.log(name,count);
  };
  const chooseFilter=async(id,value)=>{await select('sample-'+id,value);await settled()};
  const reset=async()=>{await click('sample-reset');await settled()};
  await open();
  await verify('default');
  assert.deepEqual(await js("Array.from(document.querySelectorAll('[data-quick]'),x=>x.dataset.quick)"),['P087','P024','P002']);
  for(const [w,h] of [[1440,900],[1024,768],[768,1024],[390,844],[320,760],[600,480],[865,580]]){
   await size(w,h);
   const audit=await js("(()=>{const g=document.querySelector('#gallery');const small=[...g.querySelectorAll('button,select')].filter(e=>e.offsetWidth&&(e.offsetWidth<44||e.offsetHeight<44)).map(e=>[e.id,e.className,e.offsetWidth,e.offsetHeight]);const clipped=[...g.querySelectorAll('.thumbnail')].filter(e=>e.scrollHeight>e.clientHeight+1);return {clipped:clipped.length,width:g.clientWidth,scroll:g.scrollWidth,overflow:[g,...g.querySelectorAll('#samples,.thumbnail,.library-tools,.library-filters,.library-quick,.pager')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>[e.id,e.className,e.clientWidth,e.scrollWidth]),small};})()");
   console.log('layout',w,audit);await screenshot(w+'-gallery.png');assert.equal(audit.clipped,0);assert.deepEqual(audit.small,[]);assert.deepEqual(audit.overflow,[]);
  }
  await size(1440,900);
  for(const [name,values] of [['class',['G1','G2','G3','all','narrow']],['count',['few','several','many','none']],['scope',['partial','scored','clean','full']]]){
   for(const v of values){await chooseFilter(name,v);await verify(name+'/'+v)}
   await reset();
  }
  await chooseFilter('class','narrow');await chooseFilter('scope','partial');await chooseFilter('count','several');await verify('intersect');
  await screenshot('intersect.png');await size(320,760);await screenshot('intersect-320.png');await size(1440,900);
  await click('sample-next');await settled();const idsBefore=await ids();const pages=await text('#pages');assert.ok(pages.startsWith('2 / '));
  await js('document.querySelector("#samples").scrollTop=100');await pause(100);const scroll=await js('document.querySelector("#samples").scrollTop');assert.ok(scroll>0);
  await tap('[data-quick="P024"]');await wait("document.querySelector('#file-name').textContent.startsWith('P024')",'quick picker failed');await ready();await open();
  assert.deepEqual(await ids(),idsBefore);assert.equal(await text('#pages'),pages);assert.equal(await js("document.querySelector('#samples').scrollTop"),scroll);
  await screenshot('reopen.png');
  await chooseFilter('scope','full');await verify('no results');await screenshot('empty.png');
  await reset();await verify('reset');
  for(const [q,id] of [['ca nhan','P087'],['P041','P041'],['p002','P002']]){await search(q);assert.deepEqual(await ids(),[id]);}
  await screenshot('p002.png');await search('');await verify('clear search');
  await click('sample-next');await settled();assert.equal(await text('#pages'),'2 / 17');
  await request('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await request('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await wait("!document.querySelector('#gallery').open",'escape');
  await open();assert.equal(await text('#pages'),'2 / 17');
  await search('P041');await tap('.thumbnail[data-code="P041"]');await wait("document.querySelector('#file-name').textContent.startsWith('P041')",'select P041');await ready();
  await open();assert.deepEqual(await ids(),['P041']);await reset();await verify('reopen and reset');
  assert.deepEqual(exceptions,[]);
  await writeFile(path.join(output,'gallery.json'),JSON.stringify(tests,null,2));
  console.log('Gallery QA passed',tests.length);
}
