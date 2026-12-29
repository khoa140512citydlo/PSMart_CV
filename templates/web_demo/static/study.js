import {escape,show} from './insight.js';
import {downloadCSV} from './csv.js';
import {icon} from './icons.js';

const labels={ssdlite:'SSDLite320',yolo11n:'YOLO11n',yolo11s:'YOLO11s',yolo26n:'YOLO26n'};
const recipe={E0:'Cấu hình gốc',E1:'Duyệt đủ mỗi ảnh',E2a:'Warmup 3 epoch',E2b:'Lịch cosine',
  E3:'Thử lại biến đổi',E4:'Gấp đôi weight decay',E5:'Tăng trọng số G2',E6:'Bảo vệ khe hẹp',E7:'Kết hợp'};
const indicators={
  map50_95:['mAP50–95',r=>r.map50_95],
  f1:['F1 micro',r=>r.f1],
  g1:['Recall G1',r=>Object.values(r.per_class)[0].recall],
  narrow:['Recall G1 hẹp',r=>r.g1_narrow.recall],
  g2:['Recall G2',r=>Object.values(r.per_class)[1].recall],
  p1:['Precision G1',r=>Object.values(r.per_class)[0].precision],
};
const number=(x,n=2)=>x==null?'Chưa xác định':x.toLocaleString('vi-VN',{minimumFractionDigits:n,maximumFractionDigits:n});
const delta=x=>x==null?'—':(x>0?'+':'')+number(x*100);
const change=(a,b)=>a==null||b==null?null:b-a;
const tone=n=>n==null||n===0?'neutral':n>0?'gain':'loss';
const pairs=(data,split,k)=>Object.values(data.models).map(r=>{
  const val=split==='validation', old=val?r.base_validation:r.old_test, next=r[split];
  const a=indicators[k][1](old), b=indicators[k][1](next);
  return {id:r.name,a,b,d:change(a,b),old,next};
});
const table=(caption,head,rows)=>`<div class="study-scroll" tabindex="0" role="region" aria-label="${caption}">
<table class="study-table"><caption class="sr-only">${caption}</caption><thead><tr>${head.map(v=>`<th scope="col">${v}</th>`).join('')}</tr></thead>
<tbody>${rows.map(([label,cells,active])=>`<tr class="${active?'pick':''}"><th scope="row">${label}</th>${cells.map(t=>`<td>${t}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;

function paired(data){
  const stats=data.choice.statistics;
  const values=data.choice.pairs.map(r=>[`Seed ${r.seed}`,[show(r.base_ap),show(r.candidate_ap),delta(r.delta_ap),show(r.base_narrow),show(r.candidate_narrow),delta(r.delta_narrow)]]);
  for(const [label,key] of [['Trung bình','mean'],['Độ lệch chuẩn mẫu','stdev']]){
    values.push([label,['base_ap','candidate_ap','delta_ap','base_narrow','candidate_narrow','delta_narrow'].map(id=>
      id.startsWith('delta')?(key==='mean'?delta(stats[id][key]):number(100*stats[id][key])):show(stats[id][key])),key==='mean']);
  }
  const winners=data.choice.pairs.filter(r=>r.delta_ap>0).length;
  return `<section class="study-block">
    <h2>Warmup có hiệu quả khi đổi seed?</h2>
    <p>YOLO11n · 179 ảnh validation. E2a tăng dần tốc độ học trong 3 epoch đầu, còn E0 dùng lịch học gốc. Cùng một seed giữ cố định thứ tự ảnh và biến đổi để so sánh theo cặp.</p>
    ${table('Kiểm chứng ba seed',['Lần huấn luyện','mAP E0','mAP E2a','Δ điểm %','G1 hẹp E0','G1 hẹp E2a','Δ điểm %'],values)}
    <p class="study-callout">mAP50–95 tăng ở <b>${winners}/3 seed</b>. Mức chênh trung bình là <b>${delta(stats.delta_ap.mean)} điểm phần trăm</b>, độ lệch chuẩn của chênh lệch là ${number(stats.delta_ap.stdev*100)} điểm. Ba seed chưa đủ để kết luận mức tăng ổn định.</p>
    <p>Hai cột G1 hẹp đo Recall trên 216 khe với tối đa 184 báo nhầm G1. Đây là phép so sánh ở mức báo nhầm giới hạn, tách riêng khỏi ngưỡng F1 của website.</p>
  </section>`;
}

function experiments(data,limited){
  const rows=Object.values(data.ablations).map(r=>{
    const b=r.budget,v=r.validation,top=r.arm===data.arm, g=Object.values(v.per_class);
    const title=`<b>${escape(r.arm)}</b><span>${escape(recipe[r.arm])}</span>`;
    return [title, [show(v.map50_95),show(v.f1),`${g[1].tp}/${g[1].support}`,number(limited?b.threshold:r.threshold,4),
      limited?b.tp:g[0].tp,limited?b.fp:v.g1_false_alerts,`${(limited?b.g1_narrow:v.g1_narrow).tp}/${v.g1_narrow.support}`], top];
  });
  return table('So sánh thay đổi trên YOLO11n',['Cấu hình','mAP50–95','F1 micro','G2 đúng','Ngưỡng G1','G1 đúng','G1 báo nhầm','G1 hẹp đúng'],rows)+
    `<p class="scope-info">${limited?'Bốn cột cuối dùng ngưỡng riêng cho G1, ưu tiên Recall trong giới hạn 184 báo nhầm. F1 và G2 vẫn được tính tại ngưỡng chung.':'Mỗi cấu hình chọn ngưỡng chung tối đa hóa F1 micro trên validation.'} mAP được tính trước khi lọc bằng ngưỡng vận hành.</p>`;
}

function renderComparison(host,data,split,k,selected){
  const rows=pairs(data,split,k);
  const peak=Math.max(.0001,...rows.map(r=>Math.abs(r.d||0)));
  const range=Math.ceil(peak*1000)/1000;
  const val=split==='validation';
  const anchor=val?'E0':'V3', newer=val?data.arm:'V3.1';
  const changes=rows.filter(r=>r.d!=null&&r.d>0);
  const metric=indicators[k][0];
  host.innerHTML=`<div class="delta-main">
    <div class="delta-description"><b>${metric}</b><span>${val?'179 ảnh validation · 817 khung':'106 ảnh test · 533 khung'} · Seed 42</span></div>
    <div class="delta-row delta-head"><span>Mô hình</span><span>${anchor}</span><span>${newer}</span><span class="axis-title"><i>−${number(range*100,1)}</i><i>0</i><i>+${number(range*100,1)}</i></span><span>Δ điểm %</span></div>
    ${rows.map(r=>`<button type="button" class="delta-row ${tone(r.d)}" data-id="${r.id}" aria-pressed="${r.id===selected}">
      <span>${labels[r.id]}</span><span>${show(r.a)}</span><strong>${show(r.b)}</strong>
      <span aria-hidden="true" class="delta-track"><i style="width:${50*Math.abs(r.d||0)/range}%"></i></span>
      <b>${delta(r.d)}</b></button>`).join('')}
    <p>Chênh lệch = ${newer} trừ ${anchor}, tính trên số chưa làm tròn. Chọn mô hình để xem các khung G1.</p>
    </div><aside aria-live="polite" class="study-focus"></aside>`;
  function focus(id){
    selected=id;
    const r=rows.find(r=>r.id===id);
    const g1=q=>Object.values(q.per_class)[0];
    const a=g1(r.old), b=g1(r.next);
    for(const btn of host.querySelectorAll('[data-id]'))btn.setAttribute('aria-pressed',String(btn.dataset.id===id));
    host.querySelector('aside').innerHTML=`<h3>${labels[id]}</h3>
      <p><b>${delta(r.d)}</b> điểm %</p>
      <span>${metric} · ${anchor} → ${newer}</span>
      <dl>${[['Đúng G1',a.tp,b.tp],['Báo nhầm G1',a.fp,b.fp],['Bỏ sót G1',a.fn,b.fn],['Đúng G1 hẹp',r.old.g1_narrow.tp,r.next.g1_narrow.tp]].map(([l,x,y])=>`<div><dt>${l}</dt><dd>${x} → <b>${y}</b></dd></div>`).join('')}</dl>
      <small>${changes.length}/4 mô hình tăng ${metric}. Số khung tính theo ngưỡng riêng đã chọn trên validation.</small>`;
  }
  focus(selected);
  return focus;
}

export async function loadStudy(host){
  host.innerHTML='<p class="exp-message" role="status">Đang đối chiếu các lượt huấn luyện…</p>';
  const res=await fetch('/v31/api/study',{cache:'no-store'});
  if(!res.ok)throw new Error();
  const data=await res.json();
  if(!data.models||data.choice?.pairs?.length!==3||data.arm!==data.choice.arm)throw new Error();
  let split='validation',metric='map50_95',chosen=data.default_model;
  host.innerHTML=`<section class="study-block">
    <div class="study-title"><h2>V3.1 thay đổi được gì?</h2>
    <button class="exp-download" id="study-csv">${icon('download')} CSV đối chứng</button></div>
    <p class="study-scope"></p>
    <div class="study-tools">
      <div role="group" aria-label="Tập đánh giá" class="study-options">
        <button data-split="validation">Validation</button><button data-split="test">Test</button>
      </div>
      <select aria-label="Chỉ số đối chứng" id="study-field">${Object.entries(indicators).map(([id,[name]])=>`<option value="${id}">${name}</option>`).join('')}</select>
    </div><div class="delta-chart"></div><p class="study-explain" aria-live="polite"></p>
  </section>
  ${paired(data)}
  <section class="study-block"><h2>Tác dụng của từng thay đổi</h2>
    <p>YOLO11n · Seed 42 · Validation. Mỗi dòng từ E1 đến E6 thay đổi một yếu tố so với E0. E7 kết hợp warmup và tăng trọng số G2. Hàng tô màu là cấu hình đã chọn.</p>
    <div class="study-options" role="group" aria-label="Cách chọn ngưỡng G1"><button aria-pressed="true" data-limit="0">Ngưỡng F1</button><button aria-pressed="false" data-limit="1">Tối đa 184 báo nhầm</button></div>
    <div id="study-trials"></div>
    <p class="study-callout">Ưu tiên mAP50–95 cao hơn và giữ Recall G1 hẹp ở mức báo nhầm giới hạn. E2a và E5 qua sàng lọc. E2a có mAP cao hơn nên được kiểm chứng thêm trên hai seed.</p></section>
    <section class="study-block">
    <h2>Độ trễ mỗi ảnh</h2><p>40 ảnh validation, batch 1, FP32. P95 là thời gian mà khoảng 95% số lượt đo không vượt quá. Thời gian toàn bộ tính từ khi đọc ảnh đến lúc nhận khung trên CPU.</p>
    ${table('Thời gian theo mili giây',['Mô hình','Mạng P50','Mạng P95','Toàn bộ P50','Toàn bộ P95','VRAM đỉnh khi học'],Object.values(data.models).map(r=>[labels[r.name],
      [...['model_ms','end_to_end_ms'].flatMap(field=>['median','p95'].map(q=>number(r.latency[field][q])+' ms')),number(r.vram_mib,0)+' MiB']]))}
    </section>
    <section class="study-block"><h2>Biểu đồ cho báo cáo</h2>
    <p>Tải từng hình PNG từ báo cáo V3.1. Các biểu đồ này dùng dữ liệu train và validation.</p>
    <div class="study-links">${Object.entries({ablation:'Từng thay đổi',seeds:'Ba seed',epochs:'Đường học',transfer:'Bốn mô hình',sizes:'Kích thước khe',error_types:'Các loại lỗi'}).map(([key,title])=>
      `<a class="exp-download" href="/v31/charts/baseline_${key}.png" download>${icon('download')}${title}</a>`).join('')}</div>
    </section>`;
  const chart=host.querySelector('.delta-chart');
  const buttons=host.querySelectorAll('[data-split]');
  const update=()=>{
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.split===split)));
    host.querySelector('.study-scope').textContent=split==='validation'?
     'So sánh từng mô hình với chính nó khi chuyển từ E0 sang E2a (warmup 3 epoch). Trên trang Baseline, mốc mặc định là mô hình SSDLite320.' :
     'So sánh V3 đã công bố với V3.1 trên cùng tập test từng dùng ở V2 và V3. Đây là đối chiếu lịch sử. Mô hình trình diễn đã được chọn trên validation.';
    const summary=host.querySelector('.study-explain');
    summary.textContent=split==='test'?
      'YOLO11s tìm thêm 25 vùng G1 và báo nhầm thêm 40 vùng. YOLO11n giảm 28 báo nhầm nhưng bỏ sót thêm 20 vùng G1. Chưa có ảnh âm toàn cảnh được xác nhận để đo mức báo nhầm trên kệ đầy.' :
      'E0 là mốc huấn luyện lại theo công thức V3. E2a tăng dần tốc độ học trong 3 epoch đầu. Ở seed 42, mAP50–95 tăng trên 3 trong 4 mô hình. Bảng ba seed bên dưới cho thấy mức tăng của YOLO11n thay đổi giữa các lượt.';
    const focus=renderComparison(chart,data,split,metric,chosen);
    chart.querySelectorAll('[data-id]').forEach(b=>b.onclick=()=>focus(chosen=b.dataset.id));
  };
  buttons.forEach(b=>b.onclick=()=>{split=b.dataset.split;update();});
  host.querySelector('#study-field').onchange=e=>{metric=e.target.value;update();};
  function trials(limited){
    host.querySelector('#study-trials').innerHTML=experiments(data,limited);
    for(const b of host.querySelectorAll('[data-limit]'))b.setAttribute('aria-pressed',String(Boolean(+b.dataset.limit)===limited));
  }
  host.querySelectorAll('[data-limit]').forEach(b=>b.onclick=()=>trials(Boolean(+b.dataset.limit)));
  host.querySelector('#study-csv').onclick=()=>{
    const head=['split','model','seed','from_version','to_version','metric','from_ratio','to_ratio','delta_pp','old_G1_FP','new_G1_FP','old_G1_FN','new_G1_FN'];
    const rows=Object.keys(indicators).flatMap(k=>pairs(data,split,k).map(({id,a,b,d,old,next})=>[split,id,42,split==='test'?'V3':'E0',split==='test'?'V3.1':data.arm,k,a,b,d==null?null:d*100,old.g1_false_alerts,next.g1_false_alerts,Object.values(old.per_class)[0].fn,Object.values(next.per_class)[0].fn]));
    downloadCSV('doi-chung-v31-'+split+'.csv',[head,...rows]);
  };
  trials(false);
  update();
  host.dataset.ready='true';
}
