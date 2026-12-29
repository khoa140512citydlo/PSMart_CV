import {icon} from '/static/icons.js';
import {escape as esc} from '/static/insight.js';
import {glyph} from './glyphs.js';
import {recordPage,pairPage,compatible,when,source,model,photoPath} from './records.js';

const $=id=>document.getElementById(id);
const link=id=>'#lich-su/'+id;
const base='/api/inspections';
const home=`<a id="back-history" class="btn" href="#lich-su">${glyph('back')} Lịch sử</a>`;
// An ordinal can only carry a review forward when it still identifies the same G1.
const signatures=new WeakMap();
export function bindReviews(reviews,model,boxes){
  let previous=signatures.get(reviews);
  if(!previous){previous=new Map();signatures.set(reviews,previous);}
  const current=new Map(boxes.filter(d=>d.class_id===0).map(d=>[d.id,JSON.stringify(d.box)]));
  for(const [id,shape] of previous.get(model)||[]){
    if(current.get(id)!==shape)reviews.delete(model+'-'+id);
  }
  previous.set(model,current);
}
const normalize=s=>s.trim().normalize('NFC').toLocaleLowerCase('vi-VN');

async function request(path='',options={}){
  let res;
  try{res=await fetch(base+path,{cache:'no-store',...options});}
  catch{throw new Error('Không kết nối được máy chủ. Kiểm tra kết nối rồi thử lại.');}
  const body=await res.json().catch(()=>null);
  if(!res.ok||!body){
    const error=new Error(body?.detail?.message||'Không đọc được dữ liệu. Vui lòng thử lại.');
    error.status=res.status;
    throw error;
  }
  return body;
}

const dialogs=`
<dialog id="save-dialog" class="log-modal" aria-labelledby="save-title">
  <form id="save-form">
    <div class="dialog-header"><h2 id="save-title">Lưu lượt kiểm tra</h2><button class="ic" id="dismiss-save" type="button" aria-label="Đóng">${icon('close')}</button></div>
    <div class="commit-preview">
      <img alt="" id="save-preview" width="68" height="68">
      <div><b id="save-source"></b><span id="save-context"></span><span id="save-counts"></span></div>
    </div>
    <label for="shelf-code">Mã kệ <span aria-hidden="true">*</span></label>
    <input id="shelf-code" required maxlength="64" autocomplete="off" list="previous-codes" autofocus placeholder="Ví dụ KỆ-A01" aria-describedby="code-hint">
    <datalist id="previous-codes"></datalist>
    <small id="code-hint">Dùng cùng một mã cho những lần kiểm tra cùng kệ.</small>
    <label for="inspection-note">Ghi chú <span>(không bắt buộc)</span></label>
    <textarea rows="3" id="inspection-note" maxlength="1000" placeholder="Vị trí cần chú ý, góc chụp hoặc vật che…"></textarea>
    <p class="save-info">${icon('info')}<span>Ảnh và toàn bộ khung, kể cả khung đang ẩn, sẽ lưu trên máy chạy ứng dụng. Bạn có thể xóa từng lượt trong Lịch sử.</span></p>
    <p id="save-error" class="log-error" role="alert"></p>
    <div class="dialog-actions">
      <button type="button" class="btn" id="save-cancel">Hủy</button>
      <button type="button" class="btn primary" id="save-again" hidden>Phân tích lại</button>
      <button type="submit" class="btn primary" id="save-confirm">${glyph('save')} Lưu lượt kiểm tra</button>
    </div>
  </form>
</dialog>
<dialog class="log-modal" id="delete-dialog" aria-labelledby="delete-title">
  <h2 id="delete-title">Xóa lượt kiểm tra?</h2>
  <p id="delete-name"></p>
  <p>Ảnh đã lưu, dự đoán và quyết định rà của lượt này sẽ bị xóa vĩnh viễn. Ảnh gốc vẫn được giữ nguyên.</p>
  <p id="delete-error" class="log-error" role="alert"></p>
  <div class="dialog-actions">
    <button id="delete-cancel" class="btn" autofocus>Hủy</button>
    <button id="delete-confirm" class="btn danger">${glyph('trash')} Xóa lượt này</button>
  </div>
</dialog>`;

export function journal({current,model:activeModel,retry,isBusy}){
  document.body.insertAdjacentHTML('beforeend',dialogs);
  const save=$('save-dialog'),del=$('delete-dialog'),section=$('history');
  const trigger=$('save-inspection'),saved=$('open-saved'),code=$('shelf-code'),note=$('inspection-note');
  const snapshots=new WeakMap(),removed=new Set();
  let context,draft,sending=false,epoch=0,filter='',tab='upload',chosen=[],message='';
  const valid=c=>c?.data?.inspection_token&&Array.isArray(c.data.detections)&&!c.busy&&!isBusy()
    &&c.data===current()&&c.detector===activeModel()&&document.body.dataset.screen==='inspection';
  const decisions=c=>Object.fromEntries(c.data.detections.filter(d=>d.class_id===0)
    .map(d=>[d.id,c.photo.reviews.get(c.detector+'-'+d.id)]).filter(([,v])=>v==='flag'||v==='reject'));
  function update(data,photo,detector,busy){
    context={data,photo,detector,busy};
    const entry=snapshots.get(data),stored=entry&&!removed.has(entry.id);
    const changed=stored&&JSON.stringify(decisions(context))!==entry.marks;
    const analyze=entry&&(!stored||changed);
    trigger.disabled=!valid(context);
    trigger.hidden=Boolean(stored&&!changed);
    saved.hidden=!trigger.hidden;
    if(stored)saved.href=link(entry.id);
    if(trigger.dataset.mode!==String(Boolean(analyze))){
      trigger.dataset.mode=String(Boolean(analyze));
      trigger.innerHTML=analyze?icon('undo')+' Phân tích lại':glyph('save')+' Lưu lượt kiểm tra';
    }
    trigger.title=analyze?(!stored?'Lượt cũ đã xóa. Chạy lại để tạo lượt mới.':'Bản đã lưu được giữ nguyên. Chạy lại để tạo lượt khác.'):'Lưu toàn bộ kết quả của mô hình này';
    if(data?.sample_id||stored)$('photo-source').textContent=(data.sample_id?'Minh họa Policenta · '+data.sample_id:'Ảnh tải lên')+
      (changed?' · Rà lại chưa lưu':stored?' · Đã lưu':'');
  }
  function refresh(){
    if(context)update(context.data,context.photo,context.detector,context.busy);
  }
  trigger.onclick=()=>{
    if(!valid(context)||sending)return;
    const {data,photo}=context;
    if(snapshots.has(data)){
      const wasSaved=!removed.has(snapshots.get(data).id);
      if(wasSaved&&!confirm('Lượt đã lưu vẫn giữ quyết định cũ. Phân tích lại ảnh để lưu một lượt mới?'))return;
      retry();return;
    }
    draft=context;
    $('save-form').reset();
    $('save-error').textContent='';
    $('save-confirm').hidden=false;
    $('save-again').hidden=true;
    $('save-preview').src=photo.image.src;
    $('save-source').textContent=source(data);
    $('save-context').textContent=model(data)+' · '+(data.training_version||'V3');
    const n=data.detections.filter(d=>d.class_id===0).length;
    $('save-counts').textContent=data.detections.length+' khung · Đã rà '+Object.keys(decisions(context)).length+'/'+n+' G1';
    $('previous-codes').replaceChildren();
    save.showModal();
    request().then(({items})=>{
      if(draft?.data!==data||!save.open)return;
      const codes=new Set(items.filter(x=>x.sample_id===data.sample_id).map(x=>x.shelf_code));
      $('previous-codes').replaceChildren(...[...codes].map(x=>new Option(x,x)));
    }).catch(()=>{});
  };
  $('dismiss-save').onclick=$('save-cancel').onclick=()=>{if(!sending)save.close();};
  save.oncancel=e=>{if(sending)e.preventDefault();};
  save.onclose=()=>{$('save-preview').removeAttribute('src');draft=null;};
  $('save-again').onclick=()=>{save.close();retry();};
  $('save-form').onsubmit=async e=>{
    e.preventDefault();
    if(sending)return;
    const error=$('save-error');
    if(!code.value.trim()){error.textContent='Hãy nhập mã kệ để lưu lượt kiểm tra.';code.focus();return;}
    if(!valid(draft)){error.textContent='Ảnh hoặc mô hình đã đổi. Hãy đóng và kiểm tra lại kết quả.';return;}
    const data=draft.data,reviews=decisions(draft);
    const body=JSON.stringify({inspection_token:data.inspection_token,shelf_code:code.value.trim(),note:note.value.trim(),reviews});
    const lock=value=>{
      sending=value;
      for(const field of $('save-form').elements)field.disabled=value;
      save.setAttribute('aria-busy',String(value));
    };
    lock(true);error.textContent='';
    try{
      const item=await request('',{method:'POST',headers:{'Content-Type':'application/json'},body});
      snapshots.set(data,{id:item.id,marks:JSON.stringify(reviews)});
      tab=item.sample_id?'sample':'upload';filter='';chosen=[];
      save.close();
      if(current()===data){refresh();saved.focus({preventScroll:true});}
    }catch(e){
      error.textContent=e.message;
      if([409,410].includes(e.status)){$('save-confirm').hidden=true;$('save-again').hidden=false;}
    }finally{lock(false);}
  };
  function remove(item){
    $('delete-name').textContent=item.shelf_code+' · '+when(item);
    $('delete-error').textContent='';
    const confirm=$('delete-confirm'),cancel=$('delete-cancel');
    cancel.onclick=()=>del.close();
    del.oncancel=e=>{if(confirm.disabled)e.preventDefault();};
    confirm.onclick=async()=>{
      confirm.disabled=cancel.disabled=true;
      try{
        await request('/'+item.id,{method:'DELETE'});
        removed.add(item.id);
        chosen=chosen.filter(id=>id!==item.id);
        message='Đã xóa lượt kiểm tra và ảnh đã lưu.';
        del.close();
        if(location.hash===link(item.id))location.replace('#lich-su');
      }catch(e){$('delete-error').textContent=e.message;}
      finally{confirm.disabled=cancel.disabled=false;}
    };
    del.showModal();
  }

  function listing({items}){
    items.sort((a,b)=>b.inspected_at.localeCompare(a.inspected_at));
    const group=x=>x.sample_id?'sample':'upload';
    const entries=type=>items.filter(item=>group(item)===type);
    const count=entries(tab).length;
    const segment=(name,title)=>`<button data-source="${name}" aria-pressed="${tab===name}">${title} <span>${entries(name).length}</span></button>`;
    section.innerHTML=`
      <div class="log-heading"><div><h1 tabindex="-1">Lịch sử kiểm tra</h1>
        <p>Các lượt đã lưu trên máy này · Giờ Việt Nam (UTC+7)</p></div>
        <a class="btn primary" href="#kiem-tra">${icon('scan')} Kiểm tra kệ</a>
      </div>
      <div id="log-notice" role="status">${esc(message)}</div>
      <div class="record-panel">
        <div class="log-tools">
          <div class="log-tabs" role="group" aria-label="Nguồn ảnh">
            ${segment('upload','Ảnh tải lên') }${segment('sample','Minh họa Policenta')}
          </div>
          <label class="log-search">${icon('search')}<input id="history-search" aria-label="Tìm theo mã kệ" type="search" autocomplete="off" placeholder="Tìm theo mã kệ" maxlength="64"></label>
        </div>
        <div id="history-list"></div>
        <div class="pair-tools" hidden>
          <p id="pair-tip" role="status"></p>
          <button class="btn primary" id="compare-records" disabled>${icon('compare')} So sánh hai lần kiểm tra</button>
        </div>
      </div>`;
    message='';
    const input=$('history-search'),holder=$('history-list');
    input.value=filter;
    const find=id=>items.find(x=>x.id===id);
    chosen=chosen.filter(id=>find(id)&&group(find(id))===tab);
    function sync(){
      for(const b of section.querySelectorAll('[data-pair]'))b.setAttribute('aria-pressed',String(chosen.includes(b.dataset.pair)));
      const tip=compatible(chosen.map(find));
      $('pair-tip').textContent=tip||'Đã chọn hai lượt của kệ '+find(chosen[0]).shelf_code+'.';
      $('compare-records').disabled=Boolean(tip);
    }
    function render(){
      const results=entries(tab).filter(x=>normalize(x.shelf_code).includes(normalize(filter)));
      section.querySelector('.pair-tools').hidden=!results.length;
      if(!results.length){
        const noResults=count>0;
        const first=tab==='sample'?'Chưa lưu ảnh minh họa':'Chưa có lượt kiểm tra';
        const hint=tab==='sample'?'Mở một ảnh mẫu Policenta và lưu để thử quy trình. Các lượt minh họa được tách khỏi ảnh tải lên.':'Chọn ảnh kệ, rà các vùng G1 rồi bấm “Lưu lượt kiểm tra”. Bạn có thể mở lại ảnh và in phiếu ở đây.';
        holder.innerHTML=`<div class="log-empty">${glyph('store',44)}
          <h2>${noResults?'Không tìm thấy mã kệ':first}</h2><p>${noResults?'Thử nhập một phần mã kệ hoặc kiểm tra lại nguồn ảnh.':hint}</p>
          ${noResults?'<button class="btn" id="clear-search">Xóa bộ lọc</button>':'<a href="#kiem-tra" class="btn">Mở kiểm tra kệ '+glyph('arrow')+'</a>'}
          </div>`;
        if(noResults)$('clear-search').onclick=()=>{input.value=filter='';render();input.focus();};
        return;
      }
      holder.innerHTML=`
        <div class="log-columns" aria-hidden="true"><span>Ảnh và mã kệ</span><span>Thời điểm kiểm tra</span><span>Mô hình</span><span>G1 dự đoán</span><span>Cần kiểm tra</span><span></span><span>Chọn</span></div>
        ${results.map(x=>`<div class="log-row">
          <a data-record="${x.id}" href="${link(x.id)}">
            <span class="log-key"><img loading="lazy" src="${photoPath(x)}?thumbnail=true" alt="" width="69" height="54"><span><b>${esc(x.shelf_code)}</b>
            <small>${x.sample_id?'Policenta · '+esc(x.sample_id):'Ảnh tải lên'}</small></span></span>
            <time datetime="${x.inspected_at}">${when(x)}</time>
            <span class="log-model">${esc(model(x))}<small>${esc(x.training_version)}</small></span>
            <span class="log-gaps">${x.counts.G1} <small>G1</small></span>
            <span class="log-todo"><span class="${x.counts.flag?'todo':'no-todo'}">${x.counts.flag} <small>cần kiểm tra</small></span></span>
            ${icon('next')}
          </a>
          <button aria-label="Chọn kệ ${esc(x.shelf_code)} lúc ${when(x)} để so sánh" data-pair="${x.id}" aria-pressed="false"><span>${icon('check',15)}</span></button>
        </div>`).join('')}`;
      sync();
    }
    for(const b of section.querySelectorAll('[data-source]'))b.onclick=()=>{
      if(tab===b.dataset.source)return;
      tab=b.dataset.source;filter='';chosen=[];
      listing({items});section.querySelector('[data-source="'+tab+'"]').focus({preventScroll:true});
    };
    input.oninput=()=>{filter=input.value;chosen=[];render();};
    holder.onclick=e=>{
      const b=e.target.closest('[data-pair]');
      if(!b)return;
      const id=b.dataset.pair;
      if(chosen.includes(id))chosen=chosen.filter(x=>x!==id);
      else if(chosen.length===2){$('pair-tip').textContent='Hãy bỏ chọn một trong hai lượt trước khi chọn lượt khác.';return;}
      else chosen.push(id);
      sync();
    };
    $('compare-records').onclick=()=>{if(!compatible(chosen.map(find)))location.hash=link(chosen.join('/'));};
    render();
  }
  function leave(){
    epoch++;
    if(del.open)del.close();
    if(save.open&&!sending)save.close();
  }
  async function open(){
    leave();
    const seq=epoch;
    section.innerHTML='<p class="log-loading" role="status">Đang mở lịch sử…</p>';
    const keys=location.hash.split('/').slice(1);
    try{
      if(keys.length>2||keys.some(id=>!/^[0-9a-f]{32}$/.test(id)))throw new Error('Liên kết lượt kiểm tra không hợp lệ.');
      if(!keys.length){
        const data=await request();
        if(seq!==epoch)return;
        listing(data);
      }else{
        const rows=await Promise.all(keys.map(key=>request('/'+key)));
        if(seq!==epoch)return;
        const [item]=rows;
        tab=item.sample_id?'sample':'upload';
        if(rows.length===1){
          recordPage(section,item,home,()=>remove(item));
        }else{
          const issue=compatible(rows);
          if(issue)throw new Error(issue);
          chosen=keys;
          pairPage(section,rows,home);
        }
      }
    }catch(e){
      if(seq!==epoch)return;
      section.innerHTML=`<div class="log-empty"><h1 tabindex="-1">Không mở được lịch sử</h1><p role="alert">${esc(e.message)}</p>
        <div class="log-buttons">${keys.length?home:''}<button class="btn" id="log-retry">Thử lại</button></div></div>`;
      $('log-retry').onclick=open;
    }
    section.querySelector('h1')?.focus({preventScroll:true});
  }
  return {update,open,leave};
}
