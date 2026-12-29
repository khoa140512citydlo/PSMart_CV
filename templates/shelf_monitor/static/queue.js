import {glyph} from './glyphs.js';
const $=id=>document.getElementById(id);
const all=selector=>[...document.querySelectorAll(selector)];

export function initQuickAccess(config,selectModel,openByCode){
  for(const m of config.models){
    const b=document.createElement('button');
    b.type='button';
    b.dataset.detector=m.id;
    b.disabled=!m.ready;
    b.textContent=m.name;
    const state=document.createElement('span');
    state.textContent=m.ready?m.image_size+' px':'Chưa sẵn sàng';
    b.append(state);
    b.onclick=()=>selectModel(m.id);
    $('model-choices').append(b);
  }
  if(config.dataset!=='policenta_void_3class_v3')return;
  $('shortcuts').hidden=false;
  $('browse-photos').onclick=()=>$('use-sample').click();
  for(const [code,title] of [['P087','Khe hẹp'],['P092','Nhiều vùng trống'],['P041','Kệ nhìn nghiêng'],['P055','Ảnh mẫu Policenta'],['P013','Ảnh mẫu Policenta'],['P023','Ảnh mẫu Policenta']]){
    const b=document.createElement('button');
    b.dataset.photo=code;b.title=code+' · '+title;b.setAttribute('aria-label',b.title);
    b.innerHTML=`<img src="/demo-samples/${code}.jpg" loading="lazy" alt="" width="84" height="72"><span><strong>${code}</strong></span>`;
    b.onclick=()=>openByCode(code);
    $('quick-photos').append(b);
  }
}

export function wireQueue({s,result,marker,choose,filter}){
  // The shortcut moves within this detector result only. The reviewer still decides each G1.
  $('review-next').onclick=()=>{
    const g1=result(s.model)?.detections?.filter(d=>d.class_id===0) || [];
    if(!g1.length||s.loading)return;
    const pending=g1.filter(d=>marker(s.model,d)==='pending');
    const list=pending.length?pending:g1;
    const i=s.selected?.model===s.model?list.indexOf(s.selected?.d):-1;
    const target=list[(i+1)%list.length];
    if((s.groups.size&&!s.groups.has(0))||!['all',marker(s.model,target)].includes(s.status)){
      s.groups.clear();
      $('review-filter').value=s.status='all';
    }
    choose(s.model,target,true);
  };
  for(const button of all('[data-mark]'))button.onclick=()=>{
    const mark=button.dataset.mark;
    s.status=s.status===mark?'all':mark;
    s.groups=s.status==='all'?new Set():new Set([0]);
    $('review-filter').value=s.status;
    $('region-panel').hidden=false;
    $('collapse').setAttribute('aria-expanded','true');
    filter();
  };
}

export function renderQueue(s,data,boxes,count,model){
  const n=boxes.length,done=n-count('pending');
  const ready=Boolean(!s.loading&&Array.isArray(data?.detections)&&model?.ready);
  const has=ready&&n>0;
  $('checked-arc').style.visibility=has&&done?'visible':'hidden';
  const active=has&&boxes.includes(s.selected?.d);
  const reviewed=has&&n===done;
  $('active-engine').textContent=model?.name||'Chưa chọn mô hình';
  $('review-amount').textContent=has?done+'/'+n:'—';
  $('checked-arc').setAttribute('stroke-dasharray',(has?100*done/n:0)+' 100');
  $('round-status').textContent=!ready?data?.error||!model?.ready?'Chưa có kết quả':'Đang phân tích…':
    !n?'Chưa phát hiện vùng trống G1':reviewed?'Đã rà hết '+n+' khung':`Đã rà ${done} trên ${n} khung`;
  const next=$('review-next');
  next.hidden=ready&&!n;
  next.disabled=!has;
  const label=reviewed?'Xem lại':active||done?'Rà tiếp':'Rà G1';
  if(next.dataset.action!==label){
    next.dataset.action=label;
    next.innerHTML=label+glyph('arrow',17);
  }
  next.title=reviewed?'Xem lần lượt từng khung G1':'Phóng to vùng G1 chưa rà tiếp theo';
  for(const b of all('[data-mark]')){
    const total=count(b.dataset.mark);
    b.querySelector('b').textContent=ready?total:'—';
    b.disabled=!has;
    b.setAttribute('aria-pressed',String(s.status===b.dataset.mark));
  }
}
