import {icon} from './icons.js';
const missing = "Chưa đo";
const isValue = Number.isFinite;
const format = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const escape = value => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
export const show = (value, unit) => {
  if (!isValue(value)) return missing;
  if (unit === "count") return String(value);
  return unit === "ms" ? `${format.format(value)} ms` : `${format.format(value * 100)}%`;
};


export function finding(ctx){
  const {s,selected:m,baseline:b,spec,g1,narrow,current,report}=ctx;
  const a=g1(m),z=g1(b),n=narrow(m),ref=narrow(b),item=current(m);
  const v=spec.value(m),base=spec.value(b);
  if(!isValue(v))return 'Thiếu số liệu để diễn giải. Hãy xem số khung tham chiếu và dự đoán của nhóm này.';
  const change=(x,y)=>x===y?'bằng mốc':x>y?`nhiều hơn ${x-y}`:`ít hơn ${y-x}`;
  if(spec.unit==='ms'){
    return (s.metric.endsWith('p90')?'Khoảng 90% lượt đo có thời gian không vượt quá ':'Trung vị của các lượt đo là ')+show(v,'ms')+
    (s.metric.startsWith('file')?'. Phép đo có tính thời gian đọc tệp, chưa tính truyền ảnh và vẽ khung trên web.':'. Phép đo bắt đầu sau khi chuẩn bị đầu vào GPU. Thời gian nhận kết quả trên web còn phụ thuộc xử lý ảnh và kết nối.');
  }
  if(s.metric==='narrow'&&n&&ref){
    return m===b?`Đây là mốc so sánh. Tìm đúng ${n.tp} trên ${n.support} khe hẹp, sót ${n.support-n.tp}. Chọn một thanh khác để xem chênh lệch.`:
      `Trong ${n.support} khe hẹp, ${escape(m.name)} tìm đúng ${n.tp}, ${escape(b.name)} tìm đúng ${ref.tp}. ${n.tp===ref.tp?'Hai mô hình phát hiện được số khe bằng nhau.':`Chênh lệch là ${Math.abs(n.tp-ref.tp)} khe.`}`;
  }
  if(s.topic==='errors'||['fn','fp','recallG1'].includes(s.metric)){
    if(!a)return 'Chưa có kết quả G1.';
    if(s.metric==='fp'||s.metric==='pG1')return `Trong ${a.tp+a.fp} khung được báo là G1, có ${a.tp} đúng và ${a.fp} báo nhầm. Phải xem thêm ${a.fn} khung bị sót để biết mô hình có bỏ qua quá nhiều vị trí hay không.`;
    return `Trên ${a.support} khung G1, mô hình nhận ra ${a.tp} và bỏ sót ${a.fn}. ${m!==b&&z?`Số khung báo nhầm ${change(a.fp,z.fp)} so với ${escape(b.name)}.`:'Hãy xem thêm số báo nhầm khi chọn mô hình.'}`;
  }
  if(!item)return 'Chưa có dữ liệu của nhóm này.';
  const {tp,fp,fn,support}=item;
  switch(s.metric){
    case 'precision':return `Có ${tp} trong ${tp+fp} khung dự đoán đúng cả vị trí và nhóm. ${fp} khung còn lại là báo nhầm.`;
    case 'recall':return `Tìm đúng ${tp} trên ${support} khung tham chiếu, còn sót ${fn}. ${s.topic==='classes'?`Với nhóm này, một khung tương ứng ${show(1/support)} tổng số nhãn.`:''}`;
    case 'f1':return `Precision ${show(item.precision)} và Recall ${show(item.recall)} cho F1 ${show(item.f1)}. ${s.topic==='classes'?'Chỉ tính các khung của nhóm đang chọn.':`Điểm micro gộp số khung đúng, nhầm và sót của cả ${report.classes.length} nhóm. Nhóm đông tác động nhiều hơn.`}`;
    case 'map50':
    case 'map':return `${s.topic==='classes'?'AP':'mAP'}50 đạt ${show(item.map50)}. Khi tính trung bình tới IoU 0,95, điểm còn ${show(item.map50_95)}. Khung lệch biên sẽ khó đạt các mức IoU cao. ${s.topic==='classes'?'':'Mỗi nhóm có trọng số bằng nhau.'}`;
    default:return isValue(base)?`Mốc hiện tại là ${show(base,spec.unit)}.`:'';
  }
}

export function helpText(ctx){
  const {report,selected,g1,baseline}=ctx;
  const a=g1(selected),m=selected.metrics;
  const example=a?`<section><h3>Ví dụ G1 của ${escape(selected.name)} trên test</h3>
    <p>Trong ${a.support} vị trí trống thật, có <b>${a.tp} khung đúng (TP)</b> và <b>${a.fn} khung bỏ sót (FN)</b>. Mô hình còn báo nhầm <b>${a.fp} khung (FP)</b>.</p>
    <dl class="formula">
    <dt>Precision</dt><dd>${a.tp} / ${a.tp+a.fp} = <b>${show(a.precision)}</b><br>Trong các cảnh báo, bao nhiêu là đúng?</dd>
    <dt>Recall</dt><dd>${a.tp} / ${a.support} = <b>${show(a.recall)}</b><br>Trong các vị trí cần tìm, phát hiện được bao nhiêu?</dd>
    <dt>F1</dt><dd>2 × TP / (2 × TP + FP + FN) = <b>${show(a.f1)}</b><br>F1 giảm khi báo nhầm hoặc bỏ sót tăng.</dd></dl>
    <p>Trên tất cả các nhóm, F1 micro dùng tổng ${m.tp} TP, ${m.fp} FP, ${m.fn} FN và đạt <b>${show(m.f1)}</b>.</p></section>`:'';
  return `<div class="dialog-header"><h2 id="reading-title">Cách đọc kết quả</h2><button class="ic" aria-label="Đóng giải thích" type="button">${icon('close')}</button></div>
    <section><h3>Baseline là mốc để đo mức thay đổi</h3>
      <p>Ban đầu dùng SSDLite320, một mô hình gọn với đầu vào 320 px. Mốc đang chọn là <b>${escape(baseline.name)}</b>. Mỗi chênh lệch bằng điểm của mô hình trừ điểm của mốc, tính trước khi làm tròn. Ví dụ từ 40% lên 50% là thêm 10 điểm phần trăm.</p>
      <p>Các mô hình dùng cùng bộ ảnh. Kích thước đầu vào và cách xử lý ảnh có thể khác nhau, nên chênh lệch thể hiện cả cấu hình. Đổi mốc chỉ thay cách so sánh.</p></section>
    <section><h3>Khi nào một khung được tính đúng?</h3>
      <div class="iou-demo"><svg viewBox="0 0 158 96" role="img" aria-label="Hai khung 100 nhân 60 lệch ngang 20. IoU bằng hai phần ba.">
        <rect x="18" y="18" width="100" height="60" fill="#e7f2f0"/>
        <rect x="38" y="18" width="100" height="60" fill="#ffefc6"/>
        <rect x="38" y="18" width="80" height="60" fill="#9edec8"/>
        <rect x="18" y="18" width="100" height="60" fill="none" stroke="#065246" stroke-width="2" stroke-dasharray="5 3"/>
        <rect x="38" y="18" width="100" height="60" fill="none" stroke="#a45804" stroke-width="2"/>
        <text x="78" y="53" font-size="13" text-anchor="middle" fill="#123734">Phần giao</text></svg>
      <p>IoU là diện tích giao chia diện tích hợp của hai khung. Ví dụ minh họa có IoU bằng 80/120 ≈ 0,67. Hai khung khớp ở mức 0,50 nhưng trượt ở 0,75.</p></div>
      <p>Precision, Recall và F1 dùng ngưỡng tin cậy riêng đã chọn trên validation. Một dự đoán đúng cần trùng lớp và khớp một nhãn chưa ghép ở IoU ≥ 0,50. Vùng bỏ qua được xử lý theo quy tắc chấm của bộ dữ liệu.</p></section>
    ${example}
    <section><h3>Vì sao mAP thường thấp hơn F1?</h3>
      <p>AP tổng hợp đường Precision–Recall khi quét nhiều ngưỡng tin cậy. mAP50 lấy trung bình AP của ${report.classes.length} nhóm tại IoU 0,50. mAP50–95 còn lấy trung bình trên 10 mức IoU cách nhau 0,05. Điểm này đòi hỏi cả xếp hạng dự đoán lẫn biên khung chính xác.</p>
      <p>F1 và mAP đo những khía cạnh khác nhau. Cả hai đều không biểu thị tỷ lệ ảnh được nhận diện đúng hoàn toàn.</p></section>
    <section><h3>Ma trận và bảng G1 có thể khác nhau</h3><p>Ma trận ghép theo vị trí trước khi xem lớp. Bảng G1 chỉ ghép dự đoán G1 với nhãn G1. Khi các khung chồng nhau, hai cách có thể chọn cặp khác nhau. Ma trận chỉ chứa cặp đã ghép nên cần xem riêng số khung sót và dư.</p></section>`;
}

// Read the test table descriptively. Model selection stays fixed by validation.
export function takeaways(ctx){
  const {report,models,g1}=ctx;
  if(report.dataset!=='policenta_void_3class_v3')return '';
  const group=report.classes[1];
  const g2=m=>m.metrics.per_class[group.code+' '+group.name];
  if(!models.every(m=>g1(m)&&g2(m)))return '';
  const most=f=>models.reduce((a,b)=>f(a)>=f(b)?a:b);
  const find=most(m=>g1(m).tp),quiet=most(m=>-g1(m).fp),rare=most(m=>g2(m).tp);
  const f1=[...models].sort((a,b)=>b.metrics.f1-a.metrics.f1);
  const name=m=>`<b>${escape(m.name)}</b>`;
  const rows=[
    ['Bỏ sót G1','errors','fn',find,`${name(find)} tìm đúng ${g1(find).tp}/${g1(find).support} vị trí trống thật. Còn ${g1(find).fn} vị trí bị bỏ sót và ${g1(find).fp} khung báo nhầm.`],
    ['Báo nhầm G1','errors','fp',quiet,`${name(quiet)} có ${g1(quiet).fp} báo nhầm. So với ${name(find)}, số báo nhầm giảm ${g1(find).fp-g1(quiet).fp} nhưng số vị trí bị bỏ sót tăng ${g1(quiet).fn-g1(find).fn}.`],
    ['F1 toàn bộ','quality','f1',f1[0],`${name(f1[0])} đạt ${show(f1[0].metrics.f1)}, hơn ${name(f1[1])} ${((f1[0].metrics.f1-f1[1].metrics.f1)*100).toFixed(2).replace('.',',')} điểm phần trăm. Một seed chưa đủ để kết luận chênh lệch nhỏ này ổn định.`],
    ['Giới hạn G2','classes','recall',rare,`Ngay cả ${name(rare)}, mô hình tìm được nhiều G2 nhất, cũng chỉ nhận ra ${g2(rare).tp}/${g2(rare).support} khung hở giữa. G2 vẫn khó với cả bốn mô hình.`]
  ];
  return `<section id="takeaways" class="lab-detail">
    <h2>Đọc kết quả theo mục tiêu</h2>
    <p>Nhận xét từ tập test ở ngưỡng riêng của từng mô hình. Mô hình mặc định đã được chọn từ validation trước khi chấm test.</p>
    ${rows.map(([title,topic,key,m,body])=>`<div class="takeaway">
      <h3>${title}</h3><div>${body}</div><button data-jump="${topic}" data-field="${key}" data-focus="${m.id}" aria-label="Xem biểu đồ ${title}">Xem biểu đồ ${icon('next')}</button>
    </div>`).join('')}
  </section>`;
}
