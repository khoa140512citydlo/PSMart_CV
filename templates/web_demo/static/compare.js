import {createViewer} from './viewer.js';
import {cropTo} from './sources.js';

const $=id=>document.getElementById(id);
export function comparison({s,mdl,result,visible,choose,sync,paint,ensure,display,num}){
  const mobile=matchMedia('(max-width:740px)');
  const panels=new Map(),grid=$('comp-grid');
  let mode=mobile.matches?'ab':'pair', active='a', pair={}, ready=[];
  const ids=()=>mode==='all'?ready.map(m=>m.id):[...new Set([pair.a,pair.b].filter(Boolean))];
  const current=()=>panels.get(mode==='ab'?pair[active]:ids()[0])?.v;
  function change(){
    if(s.page!=='compare')return;
    ids().forEach(id=>ensure(id));
    paint();
  }
  function flip(side){
    if(!pair[side])return;
    active=side;mode='ab';change();
  }
  function prefer(id){
    if(!mdl(id)?.ready)return;
    if(pair.b===id)pair.b=pair.a;
    pair.a=id;active='a';
  }
  function init(){
    ready=s.models.filter(m=>m.ready);
    pair.a=ready.find(m=>m.id===s.model)?.id || ready[0]?.id;
    pair.b=ready.find(m=>m.id==='yolo26n' && m.id!==pair.a)?.id || ready.find(m=>m.id!==pair.a)?.id;
    for(const side of ['a','b']){
      const select=$('model-'+side);
      for(const m of s.models){
        const option=new Option(m.name+(m.ready?'':' · Chưa sẵn sàng'),m.id);
        option.disabled=!m.ready;
        select.add(option);
      }
      select.onchange=()=>{
        const other=side==='a'?'b':'a';
        if(pair[other]===select.value)pair[other]=pair[side];
        pair[side]=select.value;active=side;change();
      };
      const button=document.createElement('button');
      button.dataset.side=side;
      button.onclick=()=>flip(side);
      $('ab-switch').append(button);
    }
    if(!pair.b)mode='all';
    for(const button of document.querySelectorAll('[data-mode]')){
      button.disabled=!pair.b && button.dataset.mode!=='all';
      button.onclick=()=>{mode=button.dataset.mode;change();};
    }
    $('comp-settings').onclick=()=>{
      const open=document.querySelector('.compare-controls').classList.toggle('expanded');
      $('comp-settings').setAttribute('aria-expanded',String(open));
    };
    mobile.addEventListener('change',()=>{
      if(!pair.b)return;
      if(mobile.matches && mode==='pair')mode='ab';
      else if(!mobile.matches && mode==='ab' && s.page!=='compare')mode='pair';
      change();
    });
    $('clear-point').onclick=()=>choose(null,null);
    for(const {id,name} of ready){
      const card=document.createElement('article');
      card.dataset.model=id;
      card.className='panel comp-card';
      card.innerHTML=`<header><h3>${name}</h3><span></span></header>
        <div class="image-layout"><div class="image-view" aria-label="Ảnh kệ với ${name}"></div><div class="busy" role="status"></div></div>
        <footer><span></span><span></span></footer>`;
      grid.append(card);
      const v=createViewer(card.querySelector('.image-view'),{
        onSelect:d=>choose(id,d,false),
        onFocusPoint:point=>choose(id,null,false,point),
        onChange:view=>sync(view,v)
      });
      panels.set(id,{card,v});
    }
  }
  function crops(models){
    const pick=s.selected;
    $('focus-guide').hidden=!!pick;
    $('clear-point').hidden=!pick;
    $('coords').textContent=pick?(pick.d?mdl(pick.model).name+' #'+pick.d.id+' · ':'')+pick.point.map(Math.round).join(', ')+' px':'';
    $('crops').replaceChildren();
    if(!pick)return;
    const [x,y]=pick.point;
    const radius=Math.min(s.photo.w,s.photo.h)*.055;
    const box=pick.d?.box||[x-radius,y-radius,x+radius,y+radius];
    for(const id of models){
      const row=document.createElement('div');
      const data=result(id),dets=visible(id);
      const at=dets.filter(({box:[l,t,r,b]})=>x>=l&&x<=r&&y>=t&&y<=b);
      const labels=at.map(d=>'#'+d.id+' '+d.class_code+' · '+num(100*d.confidence)+'%');
      row.innerHTML=`<b>${mdl(id).name}</b><canvas width="496" height="280"></canvas><span></span>`;
      const canvas=row.querySelector('canvas');
      cropTo(canvas,s.photo.image,box,s.predictions&&!s.original?dets:[],true);
      if(!s.original){
        const ctx=canvas.getContext('2d');
        ctx.beginPath();ctx.arc(canvas.width/2,canvas.height/2,8,0,2*Math.PI);
        ctx.strokeStyle='#172620';ctx.lineWidth=6;ctx.stroke();
        ctx.strokeStyle='white';ctx.lineWidth=3;ctx.stroke();
      }
      row.lastChild.textContent=data?.error?'Chưa có kết quả':!data?.detections?'Đang chạy…':
        labels.join(' • ') || (s.groups.size?'Chưa có khung phù hợp tại điểm soi':'Chưa có khung tại điểm soi');
      $('crops').append(row);
    }
  }
  function render(){
    const models=ids();
    grid.dataset.layout=mode;
    $('comp-settings').classList.toggle('on',s.ref||s.groups.size>0||!s.predictions);
    $('ab-switch').hidden=mode!=='ab';
    document.querySelector('.pair-choices').hidden=mode==='all';
    for(const btn of document.querySelectorAll('[data-mode]'))btn.setAttribute('aria-pressed',String(mode===btn.dataset.mode));
    for(const btn of $('ab-switch').children){
      const side=btn.dataset.side;
      $('model-'+side).value=pair[side]||'';
      btn.textContent=side.toUpperCase()+' · '+(mdl(pair[side])?.name||'');
      btn.setAttribute('aria-pressed',String(active===side));
    }
    const done=models.filter(id=>result(id)?.detections).length;
    $('comp-status').textContent=s.loading?'Đang mở ảnh…':!models.length?'Chưa có mô hình sẵn sàng':
      !s.photo?'Chưa có ảnh':`${done}/${models.length} mô hình${mobile.matches?'':' đã có kết quả'}`;
    for(const [id,{card,v}] of panels){
      card.hidden=!models.includes(id) || (mode==='ab' && pair[active]!==id);
      card.style.order=models.indexOf(id);
      if(card.hidden)continue;
      const data=result(id),m=mdl(id),rows=visible(id);
      const busy=card.querySelector('.busy');
      busy.hidden=!!data?.detections && !s.loading;
      busy.replaceChildren();
      if(data?.error){
        const retry=document.createElement('button');
        retry.className='btn';retry.textContent='Thử lại';
        retry.onclick=()=>{ensure(id,true);paint();};
        busy.append(data.error,retry);
      }else if(!busy.hidden){
        busy.innerHTML='<span class="spinner"></span>'+(s.loading?'Đang mở ảnh…':s.photo?'Đang phân tích…':'Chọn ảnh kệ');
      }
      const all=data?.detections;
      card.querySelector('header span').innerHTML=all?
        `<b>Khung G1 · ${all.filter(d=>d.class_id===0).length}</b> ${rows.length}/${all.length} vùng`:'';
      card.querySelector('footer span').textContent='Ngưỡng '+num(m.threshold,4)+' · '+m.image_size+' px';
      card.querySelector('footer span:last-child').textContent=all?num(data.inference_ms)+' ms':'';
      display(v,id,rows);
    }
    crops(models);
  }
  return {init,prefer,current,ids,flip,render,sync(view,origin){
    for(const {v,card} of panels.values())if(v!==origin&&!card.hidden)v.setView(view);
  }};
}
