import {icon} from '/static/icons.js';
import {escape as esc} from '/static/insight.js';

const missing='Chưa xác định';
const fmt=new Intl.NumberFormat('vi-VN',{minimumFractionDigits:2,maximumFractionDigits:2});
const g1=row=>Object.values(row?.per_class||{}).find(c=>c.class_id===0);
const metrics=[
  ['TP · G1 đúng',r=>g1(r)?.tp],
  ['FP · Báo nhầm',r=>g1(r)?.fp],
  ['FN · Bỏ sót',r=>g1(r)?.fn],
  ['Recall G1',r=>g1(r)?.recall,true],
  ['Recall G1 hẹp',r=>r?.g1_narrow?.recall,true],
  ['mAP50–95',r=>r?.map50_95,true]
];
const number=(n,pct)=>Number.isFinite(n)?(pct?fmt.format(n*100)+'%':String(n)):missing;
const difference=(a,b,pct)=>{
  if(!Number.isFinite(a)||!Number.isFinite(b))return missing;
  const d=b-a;
  return (d>0?'+':'')+(pct?fmt.format(d*100)+' đpt':String(d));
};
const names={ssdlite:'SSDLite320',yolo11n:'YOLO11n',yolo11s:'YOLO11s',yolo26n:'YOLO26n'};
let cached;
async function study(){
  const res=await fetch('/v31/api/study',{cache:'no-store'});
  if(!res.ok)throw Error();
  const data=await res.json();
  if(!data.models||data.choice?.arm!==data.arm||!Number.isInteger(data.seed))throw Error();
  return data;
}
export async function explain(root){
  const lead=root.querySelector('#official .baseline-lead');
  if(!lead||root.querySelector('#read-results'))return;
  const box=document.createElement('details');
  box.id='read-results';
  box.innerHTML=`<summary>${icon('info')} <b>Cách đọc kết quả</b><span class="trade-example">So sánh phát hiện đúng, báo nhầm và bỏ sót</span>${icon('next')}</summary>
    <div class="reading">
      <div><h3>Hai mốc so sánh</h3>
        <p><b>SSDLite320</b> là mô hình mốc mặc định ở biểu đồ bên dưới. Đường đứt thay đổi theo lựa chọn “Mốc so sánh”.</p>
        <p><b>E0</b> là cấu hình huấn luyện lại. So sánh E0 → E2a trên validation. Đối chiếu V3 → V3.1 trên test lịch sử. YOLO11n đã được chọn bằng validation trước khi mở test.</p>
        <p>Recall cho biết tỷ lệ khung thật tìm được. mAP50–95 tổng hợp chất lượng phát hiện qua các mức khớp khung, không phải tỷ lệ ảnh nhận đúng.</p>
        <a href="#doi-chung">Xem đối chứng ba seed ${icon('next',16)}</a>
      </div>
      <div class="trade-table" aria-live="polite">Đang kiểm tra số liệu…</div>
    </div>`;
  lead.after(box);
  const target=box.querySelector('.trade-table');
  try{
    cached??=study();
    const data=await cached;
    if(!box.isConnected)return;
    const models=Object.keys(names).filter(id=>data.models[id]?.seed===data.seed);
    if(!models.length)throw Error();
    const example=data.models.yolo11s;
    const a=g1(example?.old_test),b=g1(example?.test);
    if(example?.seed===data.seed&&[a?.tp,a?.fp,b?.tp,b?.fp].every(Number.isFinite)){
      box.querySelector('.trade-example').textContent=`YOLO11s · V3 → V3.1 trên test lịch sử · G1 đúng ${a.tp} → ${b.tp} · Báo nhầm ${a.fp} → ${b.fp}`;
    }
    target.innerHTML=`<div class="trade-toolbar"><label for="trade-model">Test lịch sử · Seed ${data.seed}</label>
      <select id="trade-model">${models.map(id=>`<option value="${id}" ${id==='yolo11s'?'selected':''}>${names[id]}</option>`).join('')}</select></div>
      <table><thead><tr><th>Chỉ số</th><th>V3</th><th>V3.1</th><th>Chênh lệch</th></tr></thead><tbody></tbody></table>
      <p class="trade-note"></p><small>Đpt là điểm phần trăm, tính trước khi làm tròn. Bảng này dùng một seed, tách riêng với trung bình ba seed của YOLO11n.</small>`;
    const select=target.querySelector('select');
    select.onchange=()=>{
      const {old_test:old,test:current}=data.models[select.value];
      target.querySelector('tbody').innerHTML=metrics.map(([title,get,pct])=>{
        const before=get(old),after=get(current);
        return `<tr><th scope="row">${esc(title)}</th><td>${number(before,pct)}</td><td>${number(after,pct)}</td><td>${difference(before,after,pct)}</td></tr>`;
      }).join('');
      const first=g1(old),last=g1(current);
      function change(n){return n>0?'tăng '+n:n<0?'giảm '+Math.abs(n):'giữ nguyên';}
      target.querySelector('.trade-note').textContent=[first?.fp,last?.fp,first?.fn,last?.fn].every(Number.isFinite)
        ?`So với V3, số G1 bỏ sót ${change(last.fn-first.fn)}, số báo nhầm ${change(last.fp-first.fp)}.`:missing;
    };
    select.onchange();
  }catch{
    cached=null;
    target.textContent=missing+'. Không đọc được số liệu đối chứng đã xác minh.';
  }
}
