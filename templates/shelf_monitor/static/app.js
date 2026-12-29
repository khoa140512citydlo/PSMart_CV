import {initQuickAccess,wireQueue,renderQueue} from './queue.js';
import {explain} from './reading.js';
import {glyph} from './glyphs.js';
import {bindReviews,journal} from './history.js';
import {api,version,dual,label,chooseVersion} from '/static/training.js';
import {downloadCSV} from '/static/csv.js?v=20261213.31';
import {icon} from '/static/icons.js?v=20261213.31';
import {photoSources, responseData, cropTo} from '/static/sources.js?v=20261213.31';
import {createViewer} from '/static/viewer.js?v=20261213.31';
import {initExperiments} from '/static/experiments.js?v=20261213.31';
import {comparison} from '/static/compare.js?v=20261213.31';

const $ = id => document.getElementById(id);
const all = selector => [...document.querySelectorAll(selector)];
const num = (n, digits=1) => Number(n).toFixed(digits).replace('.',',');
const pct = value => num(100*value)+'%';
const fit = () => ({x:.5,y:.5,z:1});
const s = {
  page:'', model:'', models:[], classes:[], photo:null, loading:false, original:false,
  selected:null, groups:new Set(), status:'all', predictions:true, ref:false, view:fit()
};
const mdl = id => s.models.find(m=>m.id===id);
const result = id => s.photo?.results.get(id);
const marker = (id,d) => s.photo?.reviews.get(id+'-'+d.id) || 'pending';
const visible = id => (result(id)?.detections || []).filter(d=> !s.groups.size || s.groups.has(d.class_id));
const sorted = () => visible(s.model).filter(d => s.status==='all' ||
  (d.class_id===0 && marker(s.model,d)===s.status)).sort({
    group:(a,b)=>a.class_id-b.class_id || a.id-b.id,
    confidence:(a,b)=>b.confidence-a.confidence,
    position:(a,b)=>a.box[1]-b.box[1] || a.box[0]-b.box[0],
    id:(a,b)=>a.id-b.id
  }[$('sort').value]);
const remember = new Map();
const viewer = createViewer($('photo-view'), {
  onSelect:d=>choose(s.model,d,false),
  onChange:view=>sync(view,viewer)
});
const compare = comparison({s,mdl,result,visible,choose,sync,paint,ensure,display,num});
let reportController, requestedModel;
let fetchVersion=0, chain=Promise.resolve(), didInit=false, started=false;

for(const tag of all('[data-art]'))tag.outerHTML=glyph(tag.dataset.art);
for(const tag of all('[data-i]')) tag.replaceWith(document.createRange().createContextualFragment(icon(tag.dataset.i)));
for(const btn of all('[data-close]')) btn.onclick=()=>btn.closest('dialog').close();
for(const dialog of all('dialog')) dialog.onclick=e=>{
  if(e.target!==dialog)return;
  const r=dialog.getBoundingClientRect();
  if (e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
};
$('help').onclick=()=>$('guide').showModal();
function notify(message=''){
  if(!message)s.badFile=false;
  $('notification').hidden=!message;
  $('notification').firstElementChild.textContent=message;
}
$('notification').lastElementChild.onclick=()=>{notify();paint();};
function fileError(message){
  s.badFile=true;
  notify(message+(s.photo?' Ảnh trước vẫn đang hiển thị. Đóng thông báo để tiếp tục với ảnh đó.':''));
  paint();
}
const book=journal({current:()=>result(s.model), model:()=>s.model, retry:()=>{ensure(s.model,true);paint();}, isBusy:()=>s.loading||s.badFile});
const {openByCode}=photoSources(openPhoto,fileError,()=>s.photo?.id);

$('profile-link').onclick=()=>{requestedModel=s.model;};
async function inspectExample(model,example,label){
  if(!mdl(model)?.ready){
    throw new Error('Mô hình chưa sẵn sàng để mở ví dụ.');
  }
  started=true;
  s.model=model;
  compare.prefer(model);
  location.hash='kiem-tra';
  route();
  const before=fetchVersion;
  await openByCode(example.code);
  if(s.page!=='inspection'||s.model!==model||s.photo?.id!==example.code||fetchVersion!==before+1)return;
  const p=s.photo;
  if(!s.ref)await setReference();
  if(!s.ref||s.photo!==p||s.model!==model||s.page!=='inspection')return;
  if(example.box?.length===4){
    const box=example.box.map((n,i)=>n*(i%2?p.h:p.w));
    const point=[(box[0]+box[2])/2,(box[1]+box[3])/2];
    choose(model,null,false,point);
    viewer.focus(box);
  }
  notify(`${example.code} · ${mdl(model).name} · ${label}. Tâm ngắm chỉ ${example.side==='fn'?'nhãn gốc bị bỏ sót':'dự đoán báo nhầm'} trong lần chấm validation. Nét đứt là nhãn gốc, nét liền là dự đoán chạy lại.`);
  const back=document.createElement('a');
  back.href='#nguong-va-loi';
  back.textContent='Xem lại phân tích';
  $('notification').firstElementChild.append(' ',back);
  $('photo-view').focus({preventScroll:true});
}

$('export-review').onclick=()=>{
  const rows=result(s.model)?.detections;
  if(!rows?.length||s.loading)return;
  const data=[['dataset','training_version','sample','model','threshold','width_px','height_px','box_id','group','confidence','left_px','top_px','right_px','bottom_px','review']];
  for(const d of rows)data.push([s.dataset,dual?label():s.dataset.split('_').at(-1),s.photo.id||'upload',s.model,mdl(s.model).threshold,s.photo.w,s.photo.h,d.id,d.class_code,d.confidence,...d.box,d.class_id===0?marker(s.model,d):'']);
  downloadCSV(`${s.photo.id||'upload'}-${s.model}${dual?'-'+label():''}.csv`,data);
};

async function openPhoto(source){
  const requestId=++fetchVersion;
  s.loading=true;
  notify();
  paint();
  let url;
  try {
    if(!source){
      const data=await responseData(await fetch('/api/samples?q=P087'));
      source=data.samples.find(row=>row.id==='P087');
      if (!source) throw new Error('Chưa có ảnh mẫu. Hãy chọn ảnh để bắt đầu.');
    }
    const file=source.file || await fetch(source.url).then(response=>{
      if (!response.ok) throw new Error('Không thể mở ảnh mẫu. Vui lòng thử lại.');
      return response.blob();
    });
    if (requestId!==fetchVersion) return;
    url=URL.createObjectURL(file);
    const image=new Image();
    image.src=url;
    await image.decode();
    const {naturalWidth:w,naturalHeight:h}=image;
    if (Math.min(w,h)<32 || w*h>24e6) throw new Error('Mỗi cạnh cần ít nhất 32 px và ảnh tối đa 24 triệu pixel.');
    let key=source.id;
    if (!key && crypto.subtle) {
      const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
      key=new Uint8Array(digest).join('.');
    }
    if (requestId!==fetchVersion) return;
    s.photo?.controller.abort();
    if(s.photo) URL.revokeObjectURL(s.photo.url);
    const memo=key?version+':'+key:null;
    const reviews=remember.get(memo) || new Map();
    if (memo) remember.set(memo,reviews);
    s.photo={...source,file,url,image,w,h,key,reviews,results:new Map(),controller:new AbortController()};
    url=null;
    Object.assign(s,{view:fit(),selected:null,ref:false,predictions:true,status:'all'});
    s.groups.clear();
    $('review-filter').value='all';
    $('region-panel').hidden=false;
    $('collapse').setAttribute('aria-expanded','true');
    document.querySelector('.list-scroll').scrollTop=0;
    notify();
  } catch(e) {
    if(requestId===fetchVersion) fileError(e.name==='Error' ? e.message : 'Không đọc được ảnh. Kiểm tra tệp JPG, PNG hoặc WebP.');
  } finally {
    if(url) URL.revokeObjectURL(url);
    if(requestId===fetchVersion){
      s.loading=false;
      runPage();
    }
  }
}

// One active inference per page. A stale response cannot change the displayed model or image.
function ensure(id,retry=false){
  const p=s.photo;
  if(!p || !mdl(id)?.ready || (p.results.has(id)&&!retry))return;
  if(retry&&s.selected?.model===id)s.selected=null;
  p.results.set(id,{pending:true});
  chain=chain.then(async()=>{
    if(s.photo!==p)return;
    if(!needed().includes(id)){p.results.delete(id);return;}
    try{
      const response=await fetch(api('/api/detect?model=')+encodeURIComponent(id),{
        method:'POST',body:p.file,signal:p.controller.signal,
        headers:{'Content-Type':p.file.type || 'application/octet-stream',...(p.id?{'X-Shelf-Sample':p.id}:{})}
      });
      const data=await responseData(response);
      if((dual && (data.training_version==='V3.1')!==(version==='v31'))||data.model_id!==id || data.dataset!==s.dataset || data.threshold!==mdl(id).threshold ||
        data.detections.some(d=>s.classes[d.class_id]?.code!==d.class_code))
        throw new Error('Kết quả không khớp mô hình hoặc phiên bản bộ dữ liệu.');
      if(s.photo!==p)return;
      if(data.image.width!==p.w || data.image.height!==p.h){
        const oriented=new Image();
        oriented.src=data.image.data_url;
        await oriented.decode();
        if(s.photo!==p)return;
        Object.assign(p,{image:oriented,w:data.image.width,h:data.image.height});
      }
      delete data.image.data_url;
      bindReviews(p.reviews,id,data.detections);
      p.results.set(id,data);
    }catch(e){
      if(s.photo!==p)return;
      p.results.set(id,{error:e.status===422||e.status===413||e.status===415?'Lỗi ảnh. '+e.message:
        'Lỗi mô hình. '+(e.status?e.message:'Kiểm tra kết nối với máy chủ.')});
    }
    if(s.photo===p && needed().includes(id))paint();
  }).catch(error=>{console.error(error);notify('Không hiển thị được kết quả. Hãy tải lại trang.');});
}
function needed(){
  return s.page==='compare'?compare.ids():s.page==='inspection'?[s.model]:[];
}
function runPage(){
  for(const id of needed())ensure(id);
  paint();
}
async function setReference(){
  const p=s.photo;
  if(!p?.id)return;
  s.ref=!s.ref;
  paint();
  if(!s.ref || p.reference || p.referencePending)return;
  p.referencePending=true;
  try{
    const ref=await responseData(await fetch('/api/samples/'+p.id+'/reference',{signal:p.controller.signal}));
    if(ref.id!==p.id || ref.dataset!==s.dataset || ref.width!==p.w || ref.height!==p.h)throw new Error();
    p.reference=ref;
  }catch{
    if(p===s.photo){
      s.ref=false;
      notify('Không đọc được nhãn tham chiếu của ảnh này. Vui lòng thử lại.');
    }
  }finally{
    p.referencePending=false;
    if(p===s.photo)paint();
  }
}
for(const b of all('[data-reference]'))b.onclick=setReference;
for(const b of all('[data-predictions]'))b.onclick=()=>{s.predictions=!s.predictions;paint();};
function display(v,id,rows){
  const p=s.photo;
  if(!p)return;
  const selected=s.selected;
  const active=selected?.model===id && rows.some(d=>d.id===selected.d?.id);
  const focused=document.activeElement.matches('.sv-tag:focus-visible') ? document.activeElement : null;
  const owner=focused?.closest('.image-view');
  v.setImage(p.image.src,p.w,p.h);
  v.setView(s.view);
  v.setData({
    detections:s.predictions?rows:[],selectedId:active?selected.d.id:null,
    reference:s.ref?p.reference:null,showBoxes:!s.original,
    point:s.predictions && (s.page==='compare'||!active) ? selected?.point : null
  });
  if(focused && !focused.isConnected){
    const next=owner.querySelector(`.sv-tag[data-id="${focused.dataset.id}"]:not([hidden])`);
    (next||owner).focus({preventScroll:true});
  }
}
function sync(view,origin){
  s.view=view;
  if(origin!==viewer)viewer.setView(view);
  compare.sync(view,origin);
  zoomText();
}
function choose(model,d,focus,point=null){
  if(d){
    const [l,t,r,b]=d.box;
    point=[(l+r)/2,(t+b)/2];
    s.predictions=true;
  }
  if($('notification').querySelector('a'))notify();
  s.selected=point?{model,d,point}:null;
  if(s.page==='inspection'&&d){
    $('region-panel').hidden=false;
    $('collapse').setAttribute('aria-expanded','true');
    if(focus)viewer.focus(d.box);
  }
  paint();
  if(s.page==='inspection'&&d){
    scrollSelection();
    if(focus && matchMedia('(max-width:740px)').matches)$('stage').scrollIntoView({block:'start'});
  }
}
function scrollSelection(){
  const item=$('detections').querySelector('[aria-pressed=true]');
  if(!item)return;
  const area=item.closest('.list-scroll'),bounds=area.getBoundingClientRect(),row=item.getBoundingClientRect();
  if(row.top<bounds.top||row.bottom>bounds.bottom)area.scrollTop+=row.top-bounds.top-(bounds.height-row.height)/2;
}
function initGroups(){
  for(const panel of [...all('[data-groups]'),$('expanded-groups')]){
    const long=panel.id==='expanded-groups';
    for(const c of [{id:-1,code:'Tất cả',name:'nhóm'},...s.classes]){
      const button=document.createElement('button');
      button.dataset.group=c.id;
      button.title=c.code+' '+c.name;
      button.setAttribute('aria-label',button.title);
      if(c.id!==-1)button.style.setProperty('--color','var(--g'+(c.id+1)+')');
      button.innerHTML=`${c.id!==-1?'<i></i>':''}${c.code}${long?' '+c.name+icon('check',16):''}`;
      button.onclick=()=>{
        if(c.id===-1)s.groups.clear();
        else if(s.groups.has(c.id))s.groups.delete(c.id);
        else s.groups.add(c.id);
        if(s.groups.size===s.classes.length)s.groups.clear();
        if(s.status!=='all' && !s.groups.has(0))$('review-filter').value=s.status='all';
        filter();
      };
      panel.append(button);
    }
  }
}
function filter(){
  if(s.selected?.d){
    const id=s.selected.model;
    if(!(s.page==='inspection' && s.model===id ? sorted():visible(id)).includes(s.selected.d))s.selected=null;
  }
  document.querySelector('.list-scroll').scrollTop=0;
  paint();
}
$('filters').onclick=()=>$('filter-dialog').showModal();
$('review-filter').onchange=e=>{
  s.status=e.target.value;
  if(s.status!=='all')s.groups=new Set([0]);
  filter();
};
$('reset').onclick=()=>{s.groups.clear();$('review-filter').value=s.status='all';filter();};
$('sort').onchange=()=>{paint();scrollSelection();};
$('collapse').onclick=()=>{
  $('region-panel').hidden=!$('region-panel').hidden;
  $('collapse').setAttribute('aria-expanded',String(!$('region-panel').hidden));
  scrollSelection();
};
function selectModel(id){
  if(!mdl(id)?.ready)return;
  if($('notification').querySelector('a'))notify();
  s.model=id;
  compare.prefer(id);
  runPage();
  scrollSelection();
}
$('detector').onchange=e=>selectModel(e.target.value);
wireQueue({s,result,marker,choose,filter});
function step(n){
  const rows=sorted(),i=rows.findIndex(d=>s.selected?.model===s.model && d.id===s.selected.d?.id);
  if(rows.length)choose(s.model,rows[i<0?(n>0?0:rows.length-1):(i+n+rows.length)%rows.length],true);
}
$('prev').onclick=()=>step(-1);
$('next').onclick=()=>step(1);
const states={flag:'Cần kiểm tra',reject:'Báo nhầm',pending:'Chưa rà'};
for(const id of ['flag','reject','undo'])$(id).onclick=()=>{
  const d=s.selected?.d;
  if(s.selected?.model!==s.model || d?.class_id!==0 || !sorted().includes(d))return;
  const key=s.model+'-'+d.id;
  if(id==='undo')s.photo.reviews.delete(key);
  else s.photo.reviews.set(key,id);
  if(!sorted().includes(d))s.selected=null;
  paint();
  if(s.selected)scrollSelection();
};
function renderList(rows){
  const data=result(s.model),dets=data?.detections || [];
  const selected=rows.find(d=>s.selected?.model===s.model && s.selected.d?.id===d.id);
  const message=$('list-message');
  message.textContent=!s.photo?'Chọn một ảnh để bắt đầu.':!mdl(s.model)?.ready?'Mô hình chưa sẵn sàng.':
    data?.error?data.error:!data?.detections?'Đang phân tích ảnh…':!dets.length?'0 khung dự đoán. Chưa phát hiện vùng trống G1.':
    !rows.length?'Không có vùng khớp bộ lọc.':'';
  if(data?.error || (dets.length && !rows.length)){
    const button=document.createElement('button');
    button.className='link';button.textContent=data.error?'Thử lại':'Đặt lại bộ lọc';
    button.onclick=()=>{if(data.error){ensure(s.model,true);paint();}else $('reset').click();};
    message.append(button);
  }
  message.hidden=!message.textContent;
  $('count').textContent=data?.detections?rows.length+' / '+dets.length:'';
  const oldFocus=document.activeElement.closest('#detections button')?.dataset.id;
  $('detections').replaceChildren(...rows.map(d=>{
    const item=document.createElement('li'),btn=document.createElement('button'),state=marker(s.model,d);
    btn.className='detection';
    btn.dataset.id=d.id;
    btn.setAttribute('aria-pressed',String(d===selected));
    btn.style.setProperty('--color','var(--g'+(d.class_id+1)+')');
    btn.innerHTML=`<span class="row-no">#${d.id}</span><canvas width="168" height="108" aria-hidden="true"></canvas>
      <span class="row-class"><b>${d.class_code}</b><span>${d.class_name}</span>${state==='pending'?'':'<em>'+states[state]+'</em>'}</span>
      <span class="score">${pct(d.confidence)}<i style="--w:${100*d.confidence}%"></i></span>`;
    cropTo(btn.querySelector('canvas'),s.photo.image,d.box,[d]);
    btn.onclick=()=>choose(s.model,d,true);
    item.append(btn);
    return item;
  }));
  if(oldFocus)$('detections').querySelector(`[data-id="${oldFocus}"]`)?.focus({preventScroll:true});
  const g1=dets.filter(d=>d.class_id===0);
  const count=state=>g1.filter(d=>marker(s.model,d)===state).length;
  $('export-review').disabled=s.loading||!dets.length;
  $('profile-link').hidden=!s.model;
  $('photo-summary').textContent=s.loading?'Đang mở ảnh…':data?.pending?'Đang nhận diện…':!data?.detections?
    'Chọn ảnh để kiểm tra các vị trí trống trên kệ.':g1.length?
    `${g1.length} khung G1 · ${count('pending')?count('pending')+' chưa rà':'Đã rà hết'} · Chỉ G1 cần xác nhận`:
    'Chưa phát hiện vùng trống G1. Kiểm tra thêm chỗ bị che hoặc chói.';
  renderQueue(s,data,g1,count,mdl(s.model));
  for(const btn of all('#region-panel [data-group]')){
    const group=Number(btn.dataset.group);
    if(group<0||s.classes.length>3)continue;
    const n=dets.filter(d=>d.class_id===group).length;
    const badge=btn.querySelector('small')||btn.appendChild(document.createElement('small'));
    badge.textContent=data?.detections?n:'';
    btn.setAttribute('aria-label',btn.title+(data?.detections?' · '+n+' khung':''));
  }
  $('progress').textContent=data?.detections && !g1.length?'Chưa phát hiện vùng trống G1':data?.detections?`Khung G1 · Đã rà ${g1.length-count('pending')}/${g1.length} · Cần kiểm tra ${count('flag')} · Báo nhầm ${count('reject')}`:'';
  $('prev').disabled=$('next').disabled=!rows.length;
  const canReview=selected?.class_id===0;
  $('review-title').textContent=selected?`#${selected.id} · ${selected.class_code} ${selected.class_name}${canReview?' · '+states[marker(s.model,selected)]:''}`:
    s.selected && s.selected.model!==s.model?'Đang soi cùng vị trí từ '+mdl(s.selected.model).name:
    rows.length?'Chọn một khung để soi gần':'Chưa chọn khung';
  $('decisions').hidden=!canReview;
  if(canReview){
    const state=marker(s.model,selected);
    for(const action of ['flag','reject'])$(action).setAttribute('aria-pressed',String(state===action));
    $('undo').disabled=state==='pending';
  }
}
function paint(){
  const p=s.photo;
  if(['experiments','history'].includes(s.page))return;
  const name=p?(p.id?p.id+' · '+p.name:p.name):'Ảnh kệ';
  for(const b of all('[data-photo]'))b.setAttribute('aria-pressed',String(p?.id===b.dataset.photo));
  for(const b of all('[data-detector]'))b.setAttribute('aria-pressed',String(s.model===b.dataset.detector));
  $('file-name').textContent=$('file-name').title=name;
  $('comp-source').textContent=(p?.id?'Policenta · ':'')+name;
  $('dimensions').textContent=p?`${p.w} × ${p.h}`:'';
  $('photo-source').textContent=p?(p.id?'Ảnh mẫu Policenta · Validation':'Ảnh tải lên · Chưa lưu'):'Chưa có ảnh';
  for(const btn of all('[data-group]')){
    const id=Number(btn.dataset.group);
    btn.setAttribute('aria-pressed',String(id===-1?!s.groups.size:s.groups.has(id)));
  }
  $('filters').classList.toggle('on',s.status!=='all');
  for(const b of all('[data-predictions]')){
    b.setAttribute('aria-pressed',String(s.predictions));
    b.innerHTML=icon(s.predictions?'eye':'hidden',17)+'Dự đoán';
  }
  for(const b of all('[data-reference]')){
    b.hidden=!p?.id;
    b.setAttribute('aria-pressed',String(s.ref));
  }
  const ref=p?.reference;
  for(const info of all('[data-reference-info]')){
    info.hidden=!s.ref || s.original;
    info.textContent=!ref?'Đang tải nhãn…':ref.ignore_full_image?'Ảnh không chấm':
      `Nét đứt · ${ref.labels.length} nhãn${ref.ignore_boxes.length?'   /   Gạch chéo · '+ref.ignore_boxes.length+' vùng bỏ qua':''}`;
  }
  $('original').hidden=!s.original;
  zoomText();
  if(s.page==='compare'){
    $('photo-summary').textContent='Các mô hình dùng cùng một ảnh. Số khung nhiều hơn chưa chứng minh nhận diện tốt hơn.';
    compare.render();return;
  }
  const m=mdl(s.model),data=result(s.model),rows=sorted();
  $('detector').value=s.model;
  const loading=s.loading || data?.pending;
  $('busy').hidden=!loading && !!p;
  $('busy').innerHTML=loading?`<span class="spinner"></span>${s.loading?'Đang mở ảnh…':'Đang chạy '+m.name+'…'}`:'Tải ảnh kệ hoặc thử ảnh mẫu';
  $('threshold').textContent=m?.threshold!=null?'Ngưỡng '+num(m.threshold,4)+' · '+m.image_size+' px':'Chưa sẵn sàng';
  $('timing').innerHTML=data?.detections?icon('timer',16)+num(data.inference_ms)+' ms':'';
  $('timing').title='Thời gian suy luận trên ảnh này';
  display(viewer,s.model,rows);
  renderList(rows);
  book.update(data,p,s.model,loading);
}
function zoomText(){
  for(const box of all('[data-zoom]')){
    box.querySelector('output').value=Math.round(100*s.view.z)+'%';
    box.querySelector('[data-tool="minus"]').disabled=s.view.z<=1;
    box.querySelector('[data-tool="plus"]').disabled=s.view.z>=10;
  }
}
function tool(action){
  const current=s.page==='compare'?compare.current():viewer;
  if(action==='fit'){
    s.selected=null;
    current?.fit();
    paint();
  }else current?.zoom(action==='plus'?1.3:1/1.3);
}
for(const element of all('[data-zoom]')){
  for(const [action,title] of [['minus','Thu nhỏ'],['plus','Phóng to'],['fit','Xem toàn kệ']]){
    const b=document.createElement('button');
    b.className='ic';
    b.dataset.tool=action;
    b.title=title;
    b.setAttribute('aria-label',title);
    b.innerHTML=icon(action);
    b.onclick=()=>tool(action);
    element.append(b);
    if(action==='minus')element.append(document.createElement('output'));
  }
}
function toggleFull(){
  const on=$('stage').classList.toggle('fullscreen');
  document.body.classList.toggle('locked',on);
  $('fullscreen').innerHTML=icon(on?'shrink':'expand');
  $('fullscreen').setAttribute('aria-label',on?'Thoát toàn màn hình':'Toàn màn hình');
  $('fullscreen').title=on?'Thoát toàn màn hình (Esc)':'Toàn màn hình (F)';
  for(const el of all('.monitor-top,.titlebar,.rail,.statusline,#shortcuts,#notification'))el.inert=on;
  $('photo-view').focus({preventScroll:true});
}
$('fullscreen').onclick=toggleFull;
function original(held){
  if(s.original===held || !s.photo)return;
  s.original=held;
  if(s.page==='compare')compare.render();
  else display(viewer,s.model,sorted());
  $('original').hidden=!held;
  for(const info of all('[data-reference-info]'))info.hidden=held||!s.ref;
}
window.addEventListener('keydown',e=>{
  if(e.defaultPrevented || e.ctrlKey||e.altKey||e.metaKey || ['history','experiments'].includes(s.page) ||
    document.querySelector('dialog[open]') || e.target.closest('select,input,textarea'))return;
  const k=e.key.toLowerCase();
  if(k===' ' && (!e.target.closest('a,button') || e.target.closest('button')?.matches(':not(:focus-visible)'))){e.preventDefault();original(true);}
  if(e.repeat)return;
  if(k==='escape' && $('stage').classList.contains('fullscreen'))toggleFull();
  else if(k==='f' && s.page==='inspection')toggleFull();
  else if(k==='home'){e.preventDefault();tool('fit');}
  else if(k==='+'||k==='=')tool('plus');
  else if(k==='-')tool('minus');
  else if((k==='a'||k==='b')&&s.page==='compare')compare.flip(k);
});
window.addEventListener('keyup',e=>{if(e.key===' ')original(false);});
window.addEventListener('blur',()=>original(false));

document.querySelector('.skip').onclick=e=>{e.preventDefault();$('main').focus();};
const sideMode=matchMedia('(min-width:1220px)');
function highlightPage(){
  const target=s.page==='history'?'#lich-su':s.page==='inspection'?'#kiem-tra':s.page==='compare'?'#doi-chieu-anh':(sideMode.matches?location.hash:'#so-sanh');
  for(const a of all('nav a')){
    if(a.hash===target)a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
}
sideMode.addEventListener('change',highlightPage);
document.addEventListener('click',e=>{if(e.target.closest('[data-pane]'))highlightPage();});
function route(){
  const pane=({'#so-sanh':'compare','#qua-trinh-hoc':'learn','#nguong-va-loi':'errors','#doi-chung':dual?'study':'compare'})[location.hash];
  const page=/^#lich-su(?:\/|$)/.test(location.hash)?'history':pane?'experiments':location.hash==='#doi-chieu-anh'?'compare':'inspection';
  if(s.page===page&&!pane&&page!=='history')return;
  document.body.dataset.screen=page;
  if($('stage').classList.contains('fullscreen'))toggleFull();
  original(false);
  s.page=page;
  const titles={history:'Lịch sử kiểm tra',inspection:'Giám sát kệ hàng',compare:'Đối chiếu mô hình'};
  highlightPage();
  const title=pane?'Kết quả thực nghiệm':titles[page];
  $('page-title').textContent=title;
  document.title=title+' | PS MART Shelf AI';
  $('desk').hidden=page==='experiments'||page==='history';
  for(const id of ['inspection','compare','experiments','history'])$(id).hidden=id!==page;
  window.scrollTo(0,0);
  if(page==='history'){book.open();return;}
  book.leave();
  if(page==='experiments'){
    if(!didInit){
      didInit=true;
      const panel=$('experiments');
      reportController=initExperiments(panel,inspectExample).then(controller=>{explain(panel);return controller;});
    }
    const focus=requestedModel;
    requestedModel=null;
    reportController.then(report=>{
      if(s.page==='experiments'&&report)report.select(pane,focus);
    });
    return;
  }
  if(!s.models.length)return;
  if(!started && !s.photo){started=true;openPhoto();return;}
  runPage();
  if(page==='inspection')scrollSelection();
}
window.addEventListener('hashchange',route);
route();
// Keep the current photo in this tab. A version switch invalidates every
// outstanding inference and keeps human reviews separate by image and version.
function switchSession(conf){
  const ids=models=>models.filter(m=>m.ready).map(m=>m.id).join('/');
  if(ids(s.models)!==ids(conf.models)){
    // A changed availability set requires rebuilding the comparison viewers.
    location.reload();
    return;
  }
  const previous=s.photo;
  if(previous){
    previous.controller.abort();
    const memo=previous.key ? version+':'+previous.key : null;
    const reviews=remember.get(memo)||new Map();
    if(memo)remember.set(memo,reviews);
    s.photo={...previous,referencePending:false,reviews,controller:new AbortController(),results:new Map()};
    if(!previous.reference)s.ref=false;
  }
  s.models=conf.models;
  s.selected=null;
  $('review-filter').value=s.status='all';
  $('health').textContent=label()+' · '+s.models.filter(m=>m.ready).length+' mô hình sẵn sàng';
  notify();
  const old=$('experiments');
  old.replaceWith(old.cloneNode(false));
  didInit=false;
  reportController=requestedModel=null;
  if(s.page==='experiments')route();
  else if(s.page!=='history')runPage();
}
async function setup(){
  try{
    const config=await responseData(await fetch(api('/api/model')));
    s.dataset=config.dataset;
    document.documentElement.dataset.classCount=config.classes.length;
    s.models=config.models;
    s.classes=config.classes;
    s.model=config.model_id;
    const ready=s.models.filter(x=>x.ready);
    $('health').textContent=(config.training_version||config.dataset.split('_').at(-1).toUpperCase())+' · '+
      (ready.length?ready.length+' mô hình sẵn sàng':'Chưa có mô hình sẵn sàng');
    $('health').className=ready.length?'online':'';
    const select=$('detector');
    for(const m of s.models){
      const option=new Option(m.name+(m.ready?'':' · Chưa sẵn sàng'),m.id);
      option.disabled=!m.ready;
      select.add(option);
    }
    select.value=s.model;
    select.disabled=!ready.length;
    initQuickAccess(config,selectModel,openByCode);
    highlightPage();
    initGroups();
    compare.init();
    chooseVersion(switchSession,notify);
    if(s.page!=='experiments'&&s.page!=='history'){
      if(!s.photo && !s.loading){started=true;openPhoto();}
      else runPage();
    }
  }catch(error){
    $('health').textContent='Mất kết nối';
    notify('Không đọc được cấu hình mô hình. Kiểm tra máy chủ rồi tải lại trang.');
    $('busy').hidden=true;
    console.error(error);
  }
}
setup();
