import {api,label} from './training.js';
import {icon} from './icons.js';
import {escape,show} from './insight.js';
import {downloadCSV} from './csv.js';

const colors=['#6a569e','#00775c','#1766ac','#b15816'];
const errors={
  low_score:['Dưới ngưỡng','Có dự đoán khớp cả nhóm lẫn vị trí nhưng điểm thấp hơn ngưỡng.'],
  boundary:['Lệch biên','Khung đúng nhóm, chỉ chồng một phần lên nhãn, chưa đạt IoU 0,50.'],
  wrong_class:['Nhầm nhóm','Vị trí khớp nhưng mô hình chọn sai nhóm.'],
  miss:['Không tìm thấy','Không có ứng viên thuộc các trường hợp trên cho nhãn này.'],
  duplicate:['Khung trùng','Có thêm dự đoán cùng lớp khớp với vị trí đã được tính.'],
  unmatched:['Không khớp nhãn','Không ghép được dự đoán với nhãn theo các tiêu chí trên. Cần xem ảnh để kiểm tra.']
};
const percent=n=>n==null?'Không xác định':show(n);
const gap=(x,y)=>((x-y)*100).toLocaleString('vi-VN',{signDisplay:'exceptZero',minimumFractionDigits:2,maximumFractionDigits:2})+' điểm %';
const total=obj=>Object.values(obj).reduce((a,b)=>a+b,0);
const dot=(i,name)=>`<span class="curve-label"><i style="--series:${colors[i]}"></i>${escape(name)}</span>`;

function learningTable(d,m){
  const policies={A:'Lấy mẫu thường',B:'Cân bằng có giới hạn',C:'Tăng cường ảnh nhẹ',D:'Kết hợp B và C'};
  const a=d.ablation.find(p=>p.policy==='A');
  const chosen=d.ablation.find(p=>p.policy===d.policy);
  const winner=d.models.find(row=>row.id===d.default_model);
  return `<section class="lab-detail">
    <h2>Từ ảnh đã học đến ảnh chưa thấy</h2>
    <p>Chấm lại checkpoint đã chọn trên ${d.train_scored}/${d.train_images} ảnh train và ${d.validation_scored}/${d.validation_images} ảnh validation. Chênh lệch bằng điểm train trừ validation. Khoảng cách lớn gợi ý cần kiểm tra khả năng tổng quát hóa.</p>
    <table><thead><tr><th>Mô hình</th><th>Epoch chọn</th><th>mAP train</th><th>mAP validation</th><th>Chênh lệch</th><th>F1 train</th><th>F1 validation</th></tr></thead>
    <tbody>${d.models.map((q,i)=>`<tr class="${q===m?'highlight':''}"><th scope="row">${dot(i,q.name)}</th>
      <td data-name="Epoch chọn">${q.best_epoch}/${q.epochs_completed}</td>
      <td data-name="mAP train">${show(q.train.map50_95)}</td><td data-name="mAP validation">${show(q.validation.map50_95)}</td>
      <td data-name="Chênh lệch">${gap(q.train.map50_95,q.validation.map50_95)}</td>
      <td data-name="F1 train">${show(q.train.f1)}</td><td data-name="F1 validation">${show(q.validation.f1)}</td></tr>`).join('')}</tbody></table>
    <p class="lab-signal"><b>${escape(winner.name)}</b> được chọn trước khi mở test vì có mAP50–95 cao nhất trên validation (${show(winner.validation.map50_95)}). Bảng dùng kết quả chấm lại, nên có thể lệch nhẹ so với nhật ký từng epoch.</p>
  </section>
  ${d.training_version==='V3.1'?'<p class="study-prompt"><a href="#doi-chung">Xem 9 cấu hình và đối chứng ba seed</a> để biết vì sao chọn cách huấn luyện này.</p>':`<section class="lab-detail">
    <h2>Vì sao chọn cách huấn luyện ${d.policy}?</h2>
    <p>Thử riêng YOLO11n 640 px trong ${a.epochs_completed} epoch mỗi cấu hình. So sánh trên validation trước khi áp dụng một chính sách chung cho cả bốn mô hình.</p>
    <table><thead><tr><th>Cấu hình</th><th>mAP50–95</th><th>F1 micro</th><th>Recall G1</th><th>G1 hẹp</th><th>Recall G2</th><th>Báo nhầm G1</th></tr></thead>
      <tbody>${d.ablation.map(p=>`<tr class="${p===chosen?'highlight':''}"><th scope="row">${p.policy} · ${policies[p.policy]}</th>
        <td data-name="mAP50–95">${show(p.map50_95)}</td><td data-name="F1 micro">${show(p.f1)}</td><td data-name="Recall G1">${show(p.g1_recall)}</td>
        <td data-name="Recall G1 hẹp">${show(p.narrow_recall)}</td><td data-name="Recall G2">${show(p.g2_recall)}</td><td data-name="Báo nhầm G1">${p.g1_fp}</td></tr>`).join('')}</tbody></table>
    <p class="lab-signal">${d.policy} đứng đầu theo mAP50–95, chênh <b>${gap(chosen.map50_95,a.map50_95)}</b> so với A. Recall G2 chỉ đạt ${show(chosen.g2_recall)} trong lượt ngắn này. Chênh lệch nhỏ với một seed chưa đủ để khẳng định hiệu quả ổn định.</p>
  </section>`}`;
}

function errorTables(m){
  const counts=m.errors;
  return `<section class="lab-detail">
    <h2>Vì sao ${escape(m.name)} dự đoán sai?</h2>
    <p>Đếm trên validation ở ngưỡng đã khóa <b>${show(m.threshold)}</b>, gộp G1–G3. Thanh trượt phía trên chỉ thay đổi đồ thị. Một lần nhầm nhóm có thể tạo cả một khung sót và một khung báo nhầm.</p>
    <div class="error-pair">${['fn','fp'].map(side=>{
      const n=total(counts[side]);
      return `<section><h3>${side==='fn'?'Bỏ sót · FN':'Báo nhầm · FP'}<b>${n} khung</b></h3>
        ${Object.entries(counts[side]).sort((a,b)=>b[1]-a[1]).map(([key,count])=>{
          const [label,desc]=errors[key],x=m.examples[key];
          return `<div class="reason">
            <div><b>${label}</b><span>${count} · ${show(count/n)}</span></div>
            <div class="reason-track"><i style="width:${100*count/n}%"></i></div>
            <p>${desc}</p>
            ${x?.side===side?`<button class="sample-jump" data-example="${key}" aria-label="Xem ảnh ${x.code} · ${label}">${icon('focus')}Xem ${x.code}${icon('next')}</button>`:''}
          </div>`;
        }).join('')}</section>`;
    }).join('')}</div>
    <p class="lab-signal">Chọn mã ảnh để mở đúng mô hình và phóng tới vị trí trong lần chấm. Dự đoán chạy lại có thể lệch nhẹ. Nhãn chỉ bao gồm những Void gốc đã rà.</p>
    <p id="example-warning" role="alert"></p>
  </section>`;
}

// The slider uses physical coordinates. Snap to the closest measured operating point,
// including for irregularly sampled thresholds. Never interpolate a score.
function interactiveChart(host,d,m,learn) {
  const curve=learn?[]:[...m.curve].reverse();
  const epochs=Math.max(...d.models.map(q=>q.learning.length));
  const xs=learn?Array.from({length:epochs},(_,i)=>i+1):curve.map(p=>p.threshold);
  const locked=learn?m.best_epoch-1:xs.indexOf(m.threshold);
  const lines=learn?d.models.map((q,i)=>({name:q.name,ys:q.learning,color:i,primary:q===m})):
    [['precision','Precision',2],['recall','Recall',3],['f1','F1 micro',1]].map(([k,name,color])=>({name,color,ys:curve.map(p=>p[k]),primary:k==='f1'}));
  const cap=learn?Math.ceil(Math.max(...d.models.flatMap(q=>q.learning))*5)/5:1;
  const xpos=x=>100*(x-xs[0])/(xs.at(-1)-xs[0]);
  const ypos=y=>100-100*y/cap;
  const graph=host.querySelector('.line-area');
  const range=host.querySelector('#point-range');
  const ticks=learn?[1,5,10,15,20,25].filter(v=>v<epochs).concat(epochs):[0,.2,.4,.6,.8,1];
  const tag=x=>learn?'Epoch '+x:show(x);
  const ys=Array.from({length:5},(_,i)=>i*cap/4);
  graph.innerHTML=`
    ${ys.map(y=>`<span class="h-grid" style="top:${ypos(y)}%"><span>${Math.round(y*100)}%</span></span>`).join('')}
    ${ticks.map(x=>`<span class="v-tick" style="left:${xpos(x)}%">${learn?x:Math.round(x*100)+'%'}</span>`).join('')}
    <svg class="data-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      ${[...lines].sort((a,b)=>Number(a.primary)-Number(b.primary)).map(l=>`<path vector-effect="non-scaling-stroke" fill="none" stroke="${colors[l.color]}" stroke-width="${l.primary?3:1.9}" d="${l.ys.map((y,i)=>y==null?'':`${l.ys[i-1]==null?'M':'L'}${xpos(xs[i])},${ypos(y)}`).join(' ')}"/>`).join('')}
    </svg>
    <div class="kept-point" style="left:${xpos(xs[locked])}%"></div><div class="inspect-point"></div>
    ${lines.map(l=>`<i class="series-point" style="--series:${colors[l.color]}"></i>`).join('')}`;
  const points=graph.querySelectorAll('.series-point');
  const side=host.querySelector('.dev-insight');
  let position;
  function display(i){
    position=i;
    const x=xs[i],pct=xpos(x)+'%';
    const dotText=lines.map(l=>`<div>${dot(l.color,l.name)}<b>${percent(l.ys[i])}</b></div>`).join('');
    range.value=String(x);
    range.setAttribute('aria-valuetext',tag(x)+' · '+lines.map(l=>l.name+' '+percent(l.ys[i])).join(', '));
    host.querySelector('#point-label').textContent=learn?x+' / '+epochs:tag(x);
    graph.querySelector('.inspect-point').style.left=pct;
    lines.forEach((l,k)=>{
      const y=l.ys[i];
      points[k].hidden=y==null;
      points[k].style.left=pct;
      if(y!=null)points[k].style.top=ypos(y)+'%';
    });
    const current=learn?m.learning[i]:curve[i].f1;
    const anchor=learn?m.learning[locked]:curve[locked].f1;
    const info=learn?`Epoch ${m.best_epoch} được chọn theo mAP50–95 validation. Mỗi epoch là một lượt học theo lịch lấy mẫu của tập train.`:
      `Ngưỡng ${show(m.threshold)} đã được chọn theo F1 micro trên validation. ${i===locked?'Hạ ngưỡng để giữ thêm khung điểm thấp. Quan sát cả Precision và Recall khi thay đổi.':curve[i].precision==null?'Không có dự đoán ở mức này nên chưa xác định được Precision.':`So với ngưỡng đã chọn, Recall chênh ${gap(curve[i].recall,curve[locked].recall)}.`}`;
    side.innerHTML=`<h3>${escape(m.name)}<span>${learn?tag(x):'Ngưỡng '+tag(x)}</span></h3>
      <div class="exp-score">${percent(current)}</div>
      <div>${learn?'mAP50–95':'F1 micro'} · ${current==null?'Không có số đo':i===locked?'Mốc đã chọn':gap(current,anchor)+' so với mốc'}</div>
      <div class="readouts">${dotText}</div>
      <p class="exp-finding">${info}</p>`;
  }
  const nearest=x=>xs.reduce((best,n,i)=>Math.abs(n-x)<Math.abs(xs[best]-x)?i:best,0);
  range.min=xs[0];range.max=xs.at(-1);range.step=learn?'1':'any';
  range.oninput=()=>display(nearest(range.valueAsNumber));
  range.onkeydown=e=>{
    const step={ArrowLeft:-1,ArrowDown:-1,ArrowRight:1,ArrowUp:1,Home:-xs.length,End:xs.length,PageUp:10,PageDown:-10}[e.key];
    if(step){e.preventDefault();display(Math.max(0,Math.min(xs.length-1,position+step)));}
  };
  graph.onclick=e=>{
    const b=graph.getBoundingClientRect();
    display(nearest(xs[0]+(e.clientX-b.left)/b.width*(xs.at(-1)-xs[0])));
  };
  host.querySelector('#point-reset').onclick=()=>display(locked);
  host.querySelector('#series-export').onclick=()=>downloadCSV(label()+'-'+(learn?'epoch.csv':m.id+'-validation.csv'),
    [[learn?'epoch':'threshold',...lines.map(l=>l.name),m.id+'_selected'],...xs.map((x,i)=>[x,...lines.map(l=>l.ys[i]),Number(i===locked)])]);
  display(locked);
}

export function createDevelopment(host,report,onModel,openExample){
  let data,request,seq=0;
  async function fetchData(){
    const res=await fetch(api('/api/experiments/development'),{cache:'no-store'});
    if(!res.ok)throw new Error();
    const d=await res.json();
    if(d.split!=='val'||d.dataset!==report.dataset||d.seed!==report.seed||d.validation_scored!==report.validation_scored||
      d.models.length!==report.models.length||!d.models.every(m=>report.models.some(r=>r.id===m.id&&r.threshold===m.threshold)&&
      m.curve.some(p=>p.threshold===m.threshold)&&m.learning.length===m.epochs_completed))throw new Error();
    return d;
  }
  async function showPane(page,id){
    const turn=++seq;
    if(!data)host.innerHTML='<p class="exp-message" role="status">Đang đối chiếu nhật ký với báo cáo…</p>';
    try{
      const d=data??await(request??=fetchData());
      if(seq!==turn)return;
      data=d;
      const m=d.models.find(row=>row.id===id);
      const learn=page==='learn';
      const name=learn?'Epoch':'Ngưỡng tin cậy';
      host.innerHTML=`<div class="research">
        <div class="lab-head"><div><h2>${learn?'mAP50–95 qua từng epoch':'Thay đổi ngưỡng tin cậy'}</h2>
          <p>Validation · ${d.validation_scored}/${d.validation_images} ảnh được chấm · ${learn?'Nhật ký huấn luyện':'Gộp G1–G3, IoU ≥ 0,50'}</p></div>
          <div class="lab-controls"><div class="exp-picker"><select id="dev-model" aria-label="Mô hình phân tích">
          ${d.models.map(q=>`<option value="${q.id}" ${q===m?'selected':''}>${escape(q.name)}</option>`).join('')}</select>
          ${icon('chevron-down')}</div>
          <button class="ic" id="series-export" title="Tải các điểm trên đồ thị dạng CSV" aria-label="Tải các điểm trên đồ thị dạng CSV">${icon('download')}</button></div>
        </div>
        <div class="exp-chart-panel">
          <div class="plot-area">
            <div class="line-area" aria-hidden="true"></div>
            <div class="slide-tools">
              <label for="point-range">${name} <b id="point-label"></b></label>
              <input type="range" id="point-range" aria-describedby="slide-tip">
              <button id="point-reset">${icon('undo')}Về mốc</button>
            </div>
            <p id="slide-tip">Chọn điểm trên đồ thị hoặc dùng phím mũi tên. Nét đứt là mốc đã chọn. ${learn?'Đường đậm là mô hình đang xem.':`Đồ thị rút gọn còn ${m.curve.length} ngưỡng đã đo. Thao tác này giữ nguyên ngưỡng nhận diện và kết quả test.`}</p>
          </div>
          <aside class="exp-focus dev-insight" aria-live="polite" aria-atomic="true"></aside>
        </div>
      </div>
      ${learn?learningTable(d,m):errorTables(m)}`;
      host.querySelector('#dev-model').onchange=e=>{
        const model=e.target.value;
        onModel(model);
        showPane(page,model).then(()=>host.querySelector('#dev-model')?.focus({preventScroll:true}));
      };
      interactiveChart(host,d,m,learn);
      for(const btn of host.querySelectorAll('[data-example]')){
        btn.onclick=async()=>{
          const kind=btn.dataset.example;
          try{await openExample(m.id,m.examples[kind],errors[kind][0]);}
          catch(e){
            if(turn===seq)host.querySelector('#example-warning').textContent=e.message;
          }
        };
      }
    }catch(e){
      if(seq!==turn)return;
      data=null;request=null;
      host.innerHTML=`<div class="exp-message"><p role="alert">Chưa xác minh được dữ liệu validation. Bảng baseline vẫn xem được.</p><button class="btn">Thử lại</button></div>`;
      host.querySelector('button').onclick=()=>showPane(page,id);
    }
  }
  return {show:showPane};
}
