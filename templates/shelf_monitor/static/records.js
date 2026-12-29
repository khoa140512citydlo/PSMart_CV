import {icon} from '/static/icons.js';
import {escape as esc} from '/static/insight.js';
import {glyph} from './glyphs.js';

const date=new Intl.DateTimeFormat('vi-VN',{day:'2-digit',month:'2-digit',year:'numeric',timeZone:'Asia/Ho_Chi_Minh'});
const clock=new Intl.DateTimeFormat('vi-VN',{hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23',timeZone:'Asia/Ho_Chi_Minh'});
export function when(item){
  const d=new Date(item.inspected_at);
  return clock.format(d)+' · '+date.format(d);
}
export const model=x=>x.model||x.model_id;
export const source=x=>x.sample_id?'Minh họa Policenta · '+x.sample_id:'Ảnh tải lên';
export const photoPath=x=>'/api/inspections/'+x.id+'/image';
function threshold(x){
  if(!Number.isFinite(x.threshold))return 'Chưa xác định';
  const full=String(x.threshold).replace('.',',');
  const short=x.threshold.toFixed(4).replace('.',',');
  return `<span class="threshold-brief" title="Ngưỡng gốc ${full}">${short}</span><span class="threshold-exact">${full}</span>`;
}
const duration=x=>Number.isFinite(x.inference_ms)?x.inference_ms.toFixed(1).replace('.',',')+' ms':'Chưa xác định';
const colors=['#ffc037','#49ccff','#78e7a9'];
const tags=['Trống thật','Hở giữa','Hở trên'];
const review={flag:'Cần kiểm tra',reject:'Báo nhầm'};
function annotated(x){
  // The API returns xyxy pixels in the same oriented coordinate system as the saved JPEG.
  const w=x.width,h=x.height,unit=Math.min(w,h)/430;
  const occupied=[];
  let lines='',labels='';
  for(const d of x.detections){
    const [l,t,r,b]=d.box,color=colors[d.class_id];
    const rect=`x="${l}" y="${t}" width="${r-l}" height="${b-t}" fill="none" vector-effect="non-scaling-stroke"`;
    lines+=`<rect ${rect} stroke="#10201b" stroke-width="4"/><rect ${rect} stroke="${color}" stroke-width="2"/>`;
    const text=d.class_code+' · '+d.id;
    const tw=(6.25*text.length+10)*unit,th=20*unit;
    const choices=[[l,t-th-2*unit],[r-tw,t-th-2*unit],[l,b+2*unit],[r+2*unit,t],[l-tw-2*unit,t],[l,t]];
    let pos;
    for(const [px,py] of choices){
      if(py<0||py+th>h)continue;
      const left=Math.max(0,Math.min(w-tw,px));
      if(!occupied.some(([a,c,m])=>a<left+tw&&a+m>left&&c<py+th&&c+th>py)){pos=[left,py];break;}
    }
    if(!pos)continue;
    const [a,c]=pos;
    occupied.push([a,c,tw]);
    labels+=`<g><rect x="${a}" y="${c}" width="${tw}" height="${th}" rx="${4*unit}" fill="${color}" stroke="#122b24" stroke-width="${unit}"/><text x="${a+tw/2}" y="${c+14*unit}" font-size="${11*unit}" font-weight="750" text-anchor="middle" fill="#081c1a">${esc(text)}</text></g>`;
  }
  return `<div class="record-stage">
    <img width="${w}" height="${h}" src="${photoPath(x)}" alt="Ảnh kệ ${esc(x.shelf_code)}">
    <svg viewBox="0 0 ${w} ${h}" aria-hidden="true">${lines}${labels}</svg>
  </div>`;
}
const missed=x=>x.counts.G1?'':`<p class="rec-missing">${x.detections.length?'':'0 khung dự đoán. '}Chưa phát hiện vùng trống G1. Hãy kiểm tra lại các vùng bị che, mờ hoặc chói.</p>`;
function photo(x){
  return `<figure class="record-photo">
    ${annotated(x)}
    <figcaption>${tags.map((title,i)=>`<span><i style="background:${colors[i]}"></i>G${i+1} <em>${title}</em> <b>${x.counts['G'+(i+1)]}</b></span>`).join('')}</figcaption>
  </figure>`;
}
function table(x){
  const g1=x.detections.filter(d=>d.class_id===0);
  if(!g1.length)return missed(x);
  return `<table class="record-table"><thead><tr><th>Khung</th><th>Độ tin cậy</th><th>Quyết định</th></tr></thead>
  <tbody>${g1.map(d=>`<tr><td>G1 · #${d.id}</td><td>${(d.confidence*100).toFixed(1).replace('.',',')}%</td>
  <td><span class="decision ${x.reviews[d.id]||'pending'}">${review[x.reviews[d.id]]||'Chưa rà'}</span></td></tr>`).join('')}</tbody></table>`;
}
function watchPhoto(root,button){
  const imgs=[...root.querySelectorAll('.record-stage img')];
  if(button)button.disabled=true;
  for(const img of imgs)img.decode().then(()=>{
    img.dataset.ready='1';
    if(button&&imgs.every(im=>im.dataset.ready))button.disabled=false;
  }).catch(()=>{
    const stage=img.parentElement;
    stage.textContent='Không đọc được ảnh đã lưu. Tải lại trang để thử lại.';
    stage.classList.add('broken');
  });
}
export function recordPage(root,x,home,remove){
  const g1=x.counts,done=g1.reject+g1.flag;
  root.innerHTML=`<article id="history-detail" data-id="${x.id}">
    <div class="log-actions paper-hide">${home}<div class="log-buttons">
      <button class="btn remove-link" id="delete-inspection">${glyph('trash')} Xóa lượt</button>
      <button class="btn primary" id="print-inspection" disabled>${glyph('print')} In phiếu / Lưu PDF</button>
    </div></div>
    <div class="record-head">
      <div><p class="rec-kicker">PS MART Shelf AI · Phiếu kiểm tra kệ</p>
      <h1 tabindex="-1">${esc(x.shelf_code)}</h1></div>
      <div><strong>${esc(source(x))}</strong><time datetime="${x.inspected_at}">${when(x)} (UTC+7)</time></div>
    </div>
    <div class="record-body">
      <div class="record-panel">
        <div class="record-meta"><b>${esc(model(x))} · ${esc(x.training_version)}</b><span>Ngưỡng ${threshold(x)}</span><span>${duration(x)}</span><span>${x.width} × ${x.height} px</span></div>
        ${photo(x)}
      </div>
      <div class="record-panel decisions">
        <div class="record-subhead"><h2>Kết quả rà G1</h2><span>Đã rà ${done}/${g1.G1}</span></div>
        <div class="rec-counts"><div><b>${g1.flag}</b> Cần kiểm tra</div><div><b>${g1.reject}</b> Báo nhầm</div><div><b>${g1.G1-done}</b> Chưa rà</div></div>
        ${table(x)}
        <h3>Ghi chú</h3><p class="rec-note">${esc(x.note||'Không có ghi chú.')}</p>
        <p class="rec-limit">Khung dự đoán hỗ trợ rà ảnh. Mô hình có thể bỏ sót hoặc báo nhầm và chưa xác định được mặt hàng hay lượng tồn kho.</p>
      </div>
    </div>
    <p class="rec-id">Mã lượt ${x.id} · Lưu lúc ${when({...x,inspected_at:x.created_at})} (UTC+7)</p>
  </article>`;
  document.title='Phiếu kiểm tra '+x.shelf_code+' | PS MART Shelf AI';
  const print=root.querySelector('#print-inspection');
  watchPhoto(root,print);
  print.onclick=()=>window.print();
  root.querySelector('#delete-inspection').onclick=remove;
}

export function compatible(rows){
  if(!rows.length)return 'Chọn hai lượt cùng mã kệ và cùng nguồn ảnh để so sánh.';
  if(rows.length===1)return 'Đã chọn 1/2. Chọn thêm một lượt của kệ '+rows[0].shelf_code+'.';
  const [a,b]=rows;
  if(a.id===b.id)return 'Cần hai lượt khác nhau để so sánh.';
  if(a.shelf_code!==b.shelf_code)return 'Hai lượt khác mã kệ. Hãy chọn hai lượt cùng mã kệ.';
  if(Boolean(a.sample_id)!==Boolean(b.sample_id))return 'Hai lượt khác nguồn. Không thể ghép ảnh tải lên với ảnh minh họa.';
  if(a.sample_id&&a.sample_id!==b.sample_id)return 'Hai ảnh mẫu có thể là hai kệ khác nhau. Chỉ đối chiếu các lượt cùng mã ảnh mẫu.';
  return '';
}

export function pairPage(root,rows,home){
  const [a,b]=[...rows].sort((x,y)=>x.inspected_at.localeCompare(y.inspected_at)||x.created_at.localeCompare(y.created_at));
  const names=['Lần trước','Lần sau'];
  const reasons=[];
  if(a.image_sha256===b.image_sha256)reasons.push('Hai lượt dùng cùng một ảnh. Đây chỉ là minh họa thao tác, không thể hiện thay đổi trên kệ.');
  if(a.sample_id&&a.image_sha256!==b.image_sha256)reasons.push('Đây là ảnh minh họa Policenta.');
  const diff=['mô hình','phiên bản','ngưỡng'].filter((_,i)=>{const key=['model_id','training_version','threshold'][i];return a[key]!==b[key];});
  if(diff.length)reasons.push('Hai lượt khác '+new Intl.ListFormat('vi-VN').format(diff)+'. Chỉ đối chiếu trực quan.');
  function card(item,i){
    return `<div class="record-panel pair-card" id="snapshot-${i}">
      <div class="pair-head"><div><h2>${names[i]}</h2><time datetime="${item.inspected_at}">${when(item)}</time></div>
        <a class="btn" href="#lich-su/${item.id}">Xem phiếu ${glyph('arrow',16)}</a>
      </div>
      ${photo(item)}
      <div class="record-meta"><b>${esc(model(item))} · ${esc(item.training_version)}</b><span>Ngưỡng ${threshold(item)}</span></div>
      <div class="pair-summary"><strong>${item.counts.G1} G1 dự đoán</strong><b>${item.counts.flag} cần kiểm tra</b><span>${item.counts.reject} báo nhầm</span></div>
      ${missed(item)}
    </div>`;
  }
  root.innerHTML=`<article id="history-pair" data-side="0">
    <div class="log-actions">${home}<span>${esc(source(a))} · UTC+7</span></div>
    <div class="pair-title"><p class="rec-kicker">So sánh hai lần kiểm tra</p><h1 tabindex="-1">Kệ ${esc(a.shelf_code)}</h1></div>
    ${reasons.length?`<p class="pair-warning">${icon('info')} <span>${reasons.join(' ')}</span></p>`:''}
    <p class="pair-limit">Ảnh chưa căn chỉnh. Số khung chỉ có ý nghĩa trong từng ảnh. G1 giảm chưa đủ để kết luận đã bổ sung hàng.</p>
    <div class="switch-snap" role="group" aria-label="Xem ảnh từng lượt">
      ${[a,b].map((r,i)=>`<button data-side-index="${i}" aria-pressed="${i===0}" aria-controls="snapshot-${i}">
        <b>${names[i]}</b><span>${when(r)}</span><span>${esc(model(r))} · ${esc(r.training_version)}</span>
        <span>${r.counts.G1} G1 · ${r.counts.flag} cần kiểm tra</span></button>`).join('')}
    </div>
    <div class="pair-grid">${card(a,0)}${card(b,1)}</div>
  </article>`;
  watchPhoto(root);
  const controls=root.querySelectorAll('[data-side-index]');
  for(const b of controls)b.onclick=()=>{
    root.querySelector('#history-pair').dataset.side=b.dataset.sideIndex;
    for(const btn of controls)btn.setAttribute('aria-pressed',String(btn===b));
  };
}
