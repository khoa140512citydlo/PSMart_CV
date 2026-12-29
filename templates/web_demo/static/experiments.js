import {api,dual,label} from './training.js';
import {takeaways,finding,helpText,show,escape} from './insight.js?v=20261213.31';
import {downloadCSV} from './csv.js?v=20261213.31';
import { icon } from "./icons.js";

const topics = {
  overview: ["Tổng quan", "/baseline-comparison.png"],
  quality: ["Chất lượng", "/charts/baseline_quality.png"],
  classes: ["Từng nhóm", "/charts/baseline_classes.png"],
  errors: ["Lỗi G1", "/charts/baseline_g1_errors.png"],
  confusion: ["Ma trận nhầm lẫn", "/charts/baseline_confusion.png"],
  latency: ["Tốc độ", "/charts/baseline_latency.png"],
};
const missing = "Chưa đo";
const isValue = Number.isFinite;
const format = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function difference(current, baseline, spec, compact = false) {
  if (!isValue(current) || !isValue(baseline)) return "";
  const value = Number(((current - baseline) * (spec.unit === "percent" ? 100 : 1)).toFixed(2));
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  const number = spec.unit === "count" ? Math.abs(value) : format.format(Math.abs(value));
  const unit = spec.unit === "percent" ? (compact ? "điểm %" : "điểm phần trăm")
    : spec.unit === "count" ? "khung" : "ms";
  const tone = value === 0 || spec.neutral ? "same" : (value > 0) !== spec.lower ? "gain" : "loss";
  return `<span class="exp-diff exp-${tone}">${sign}${number} ${unit}</span>`;
}

function options(items, current) {
  return items.map(([id, label]) =>
    `<option value="${escape(id)}"${String(id) === String(current) ? " selected" : ""}>${escape(label)}</option>`
  ).join("");
}

function picker(id, label, items, current) {
  return `<div class="exp-picker">
    <select id="exp-${id}" aria-label="${label}">${options(items, current)}</select>
    ${icon("chevron-down")}
  </div>`;
}

// Compute all views from the same measured fields. Never round until presentation.
function measures(report, s) {
  const type = report.classes[s.group];
  const perClass = (model, group) => model.metrics.per_class?.[`${group.code} ${group.name}`];
  const g1 = m => perClass(m, report.classes[0]);
  const current = m => s.topic === "classes" ? perClass(m, type) : m.metrics;
  const narrow = m => m.metrics.g1_narrow;
  const matrix = m => m.metrics.confusion_matrix?.true_by_predicted;
  const metrics = {};
  function add(id, label, title, value, description, unit = "percent", lower = false) {
    metrics[id] = { id, label, title, value, description, unit, lower };
  }
  const ap = s.topic === "classes" ? "AP" : "mAP";
  add("narrow", "Recall G1 hẹp", "Recall G1 hẹp", m => narrow(m)?.recall,
    `Tỷ lệ tìm đúng khe G1 có cạnh ngắn dưới ${report.narrow_short_side} px khi quy cạnh dài ảnh về ${report.narrow_reference_long_side} px.`);
  add("recallG1", "Recall G1", "Recall G1", m => g1(m)?.recall, "Tỷ lệ khung trống thật được phát hiện đúng.");
  add("f1", "F1", "F1", m => current(m)?.f1, "Trung bình điều hòa của Precision và Recall tại ngưỡng đã chọn.");
  add("map", ap + "50–95", ap + "50–95", m => current(m)?.map50_95,
    ap === "AP" ? "Độ chính xác trung bình của nhóm tại 10 mức IoU từ 0,50 đến 0,95."
      : `Trung bình AP trên ${report.classes.length} nhóm và 10 mức IoU từ 0,50 đến 0,95.`);
  add("map50", ap + "50", ap + "50", m => current(m)?.map50,
    ap === "AP" ? "Độ chính xác trung bình của nhóm tại IoU 0,50." : `Trung bình AP trên ${report.classes.length} nhóm tại IoU 0,50.`);
  add("precision", "Precision", "Precision", m => current(m)?.precision,
    "Tỷ lệ dự đoán đúng trong các khung được tính điểm.");
  add("recall", "Recall", "Recall", m => current(m)?.recall, "Tỷ lệ khung tham chiếu được phát hiện đúng.");
  add("tp", "Đúng G1", "Phát hiện đúng G1", m => g1(m)?.tp, "Số khung trống thật được tìm đúng.", "count");
  add("fn", "Bỏ sót G1", "Bỏ sót G1", m => g1(m)?.fn, "Số khung trống thật chưa được tìm đúng.", "count", true);
  add("fp", "Báo nhầm G1", "Báo nhầm G1", m => g1(m)?.fp,
    "Số dự đoán G1 không ghép được với khung G1 tham chiếu.", "count", true);
  add("pG1", "Precision G1", "Precision G1", m => g1(m)?.precision, "Tỷ lệ dự đoán trống thật chính xác.");
  add("fG1", "F1 G1", "F1 G1", m => g1(m)?.f1, "Trung bình điều hòa của Precision và Recall riêng nhóm G1.");
  for (const [scope, key, short, full, desc] of [
    ["end_to_end_ms", "file", "Tệp", "Tệp đến khung", "Từ đọc tệp đến khi có tọa độ khung trên CPU."],
    ["model_ms", "model", "Mô hình", "Mô hình", "Suy luận và hậu xử lý, tính từ đầu vào đã chuẩn bị trên GPU."],
  ]) {
    for (const [stat, title, brief] of [["median", "trung vị", "P50"], ["p90", "P90", "P90"]]) {
      add(key + stat, `${short} · ${brief}`, `${full} · ${title}`, m => m.latency?.[scope]?.[stat],
        desc, "ms", true);
    }
  }
  for (const [i, group] of report.classes.entries()) {
    const id = "pred" + i;
    add(id, "Đoán " + group.code, group.name, m => matrix(m)?.[s.row]?.[i], "", "count");
    metrics[id].neutral = true;
  }
  return { metrics, narrow, g1, current, matrix };
}

const columns = {
  overview: ["narrow", "f1", "map", "recallG1", "fn", "fp", "filemedian"],
  quality: ["f1", "precision", "recall", "map50", "map"],
  classes: ["recall", "precision", "f1", "map50", "map"],
  errors: ["fn", "fp", "tp", "recallG1", "pG1", "fG1"],
  latency: ["filemedian", "filep90", "modelmedian", "modelp90"],
};

function topicColumns(report, topic) {
  return topic === "confusion" ? report.classes.map((_, i) => "pred" + i) : columns[topic];
}

function rank(models, spec, ascending) {
  return [...models].sort((a, b) => {
    const left = spec.value(a), right = spec.value(b);
    if (!isValue(left) || !isValue(right)) return Number(isValue(right)) - Number(isValue(left));
    return ascending ? left - right : right - left;
  });
}

function axis(maxValue, unit) {
  // Start every bar at zero, and use four evenly spaced tick intervals.
  const max = unit === "percent" ? maxValue * 100 : maxValue;
  const magnitude = 10 ** Math.floor(Math.log10((max || 1) / 4));
  const tick = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(step => step * magnitude * 4 >= max) ?? 10;
  const delta = unit === "count" ? Math.ceil(tick * magnitude) : tick * magnitude;
  const ceiling = unit === "percent" ? Math.min(100, delta * 4) : delta * 4;
  const labels = [0, 1, 2, 3, 4].map(i => (i * ceiling / 4).toLocaleString("vi-VN", { maximumFractionDigits: 3 })
    + (unit === "percent" ? "%" : ""));
  return { labels, max: unit === "percent" ? ceiling / 100 : ceiling };
}

function barChart(ctx) {
  const { s, spec, models, baseline, narrow } = ctx;
  const sorted = rank(models, spec, spec.lower);
  const values = models.map(spec.value).filter(isValue);
  if (!values.length) return `<p class="exp-no-data">${missing}</p>`;
  const scale = axis(Math.max(...values), spec.unit);
  const baselineValue = spec.value(baseline);
  const width = value => (value * 100 / scale.max).toFixed(5) + "%";
  return `<div class="exp-plot" role="group" aria-label="${spec.title}">
    ${sorted.map(m => {
      const value = spec.value(m);
      const hasCount = s.metric === "narrow" && isValue(narrow(m)?.support) && isValue(narrow(m)?.tp);
      const delta = difference(value, baselineValue, spec).replace(/<[^>]+>/g, "");
      const hint = m === baseline ? "Mốc đối chiếu" : delta ? `${delta} so với ${baseline.name}` : missing;
      return `<button type="button" data-exp-model="${escape(m.id)}" id="exp-bar-${escape(m.id)}"
        class="exp-bar" data-base="${m === baseline}" aria-pressed="${m.id === s.model}" title="${escape(hint)}">
        <span class="exp-bar-name">${escape(m.name)}</span>
        <span class="exp-track">
          ${isValue(value) ? `<span class="exp-fill" style="width:${width(value)}"></span>` : ""}
          ${isValue(baselineValue) ? `<i style="left:${width(baselineValue)}"></i>` : ""}
        </span>
        <span class="exp-bar-value">${show(value, spec.unit)}${hasCount ? `<small>${narrow(m).tp}/${narrow(m).support}</small>` : ""}</span>
      </button>`;
    }).join("")}
    <div class="exp-ticks" aria-hidden="true">${scale.labels.map(label => `<span>${label}</span>`).join("")}</div>
  </div>`;
}

function matrixChart(ctx) {
  const { report, s, selected, matrix } = ctx;
  const rows = matrix(selected);
  if (!rows) return `<p>${missing}</p>`;
  return `<table class="exp-matrix">
    <caption>Hàng là nhãn thật, cột là dự đoán. Màu đậm hơn khi tỷ lệ trong hàng cao hơn.</caption>
    <thead><tr><th aria-label="Nhãn thật và dự đoán"></th>${report.classes.map(g =>
      `<th scope="col" title="${escape(g.name)}">${escape(g.code)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((row,i) => {
      const sum = row.reduce((a,b) => a + b, 0);
      return `<tr><th scope="row">${escape(report.classes[i].code)}</th>${row.map((count,j) => {
        const fraction = sum ? count / sum : 0;
        const level = Math.round(Math.sqrt(fraction) * 8);
        const label = `${report.classes[i].code} dự đoán thành ${report.classes[j].code}, ${count} khung`;
        return `<td><button type="button" id="exp-cell-${i}-${j}" data-exp-cell="${i}-${j}"
          aria-pressed="${s.row === i && s.col === j}" class="exp-heat-${level}"
          aria-label="${escape(label)}" title="${escape(label)}">${count}</button></td>`;
      }).join("")}</tr>`;
    }).join("")}</tbody>
  </table>`;
}

function inspector(ctx) {
  const { report, s, selected, baseline, spec, metrics, matrix, narrow } = ctx;
  const cell = s.topic === "confusion";
  const lines = {
    overview: ["fn", "fp", "filemedian"], quality: ["precision", "recall", "f1", "map"],
    classes: ["precision", "recall", "map"], errors: ["tp", "fn", "fp"],
    latency: ["filemedian", "filep90", "modelmedian", "modelp90"],
  };
  let note = "";
  const value = spec.value(selected);
  if (cell) {
    const rows = matrix(selected);
    const r = rows?.[s.row];
    const sum = r?.reduce((a,b) => a+b, 0);
    const left = report.classes[s.row], right = report.classes[s.col];
    note = `<p class="exp-cell-note">Nhãn thật <strong>${escape(left.code)} · ${escape(left.name)}</strong><br>
      Dự đoán <strong>${escape(right.code)} · ${escape(right.name)}</strong></p>
      <p>${sum ? `${show(value/sum,"percent")} trong ${sum} cặp ghép thuộc hàng ${escape(left.code)}` : "Chưa có cặp ghép trong hàng này"}</p>`;
    const loc = selected.metrics.localization;
    if (loc && rows) {
      const correct = rows.reduce((n, row, i) => n + row[i], 0);
      note += `<p>Định vị · ${loc.tp} cặp ghép, ${loc.fp} dư, ${loc.fn} sót<br>
        Precision ${show(loc.precision)} · Recall ${show(loc.recall)} · F1 ${show(loc.f1)}</p>
        <p>${loc.tp ? `Đúng lớp trong các cặp ghép · ${correct}/${loc.tp} (${show(correct/loc.tp)})` : "Chưa có cặp ghép để xét lớp"}</p>`;
    }
  }
  const offset = selected === baseline ? "Mốc đối chiếu" :
    difference(value, spec.value(baseline), spec) || missing;
  const info = s.metric === "narrow" && isValue(narrow(selected)?.tp)
    ? `${narrow(selected).tp}/${narrow(selected).support} khe hẹp`
    : cell ? `${report.classes[s.row].code} → ${report.classes[s.col].code}` : spec.title;
  return `<aside class="exp-focus" aria-live="polite" aria-atomic="true" aria-label="Chi tiết đang xem">
    <h3>${escape(selected.name)}<span>${escape(info)}</span></h3>
    <div class="exp-score">${show(value, spec.unit)}${spec.unit === "count" && isValue(value) ? " khung" : ""}</div>
    <div>${offset}${selected !== baseline && offset !== missing ? ` so với ${escape(baseline.name)}` : ""}</div>
    ${cell ? note : `<p class="exp-finding">${finding(ctx)}</p><dl>${lines[s.topic].filter(id => id !== spec.id).map(id => {
      const item = metrics[id];
      return `<div><dt>${id === "filemedian" ? "Tệp đến khung · P50" : item.label}</dt>
        <dd>${show(item.value(selected), item.unit)}${selected!==baseline?difference(item.value(selected),item.value(baseline),item,true):''}</dd></div>`;
    }).join("")}</dl>`}
  </aside>`;
}

function resultTable(ctx) {
  const { report, s, metrics, baseline, models } = ctx;
  const cols = topicColumns(report, s.topic).map(id => metrics[id]);
  const sortSpec = metrics[s.sort];
  const order = s.ascending ? "ascending" : "descending";
  const direction = s.ascending ? "Sắp giảm dần" : "Sắp tăng dần";
  const groups = s.topic === "classes" ? ` · ${report.classes[s.group].code}` :
    s.topic === "confusion" ? ` · Nhãn thật ${report.classes[s.row].code}` : "";
  const sorted = rank(models, sortSpec, s.ascending);
  const cellMarkup = (m, item) => {
    const value = item.value(m);
    const delta = (m === baseline || !isValue(value)) ? "" : difference(value, item.value(baseline), item, true);
    return `<td role="cell" data-col="${item.id}">
      <span class="exp-mobile-label" aria-hidden="true">${item.label}</span>
      <span>${show(value, item.unit)}</span>${delta}
    </td>`;
  };
  return `<section class="exp-table-panel" aria-labelledby="exp-heading">
    <div class="exp-table-title">
      <h2 id="exp-heading">Bảng đối chiếu${escape(groups)}</h2>
      <p>Chênh lệch so với ${escape(baseline.name)}${s.topic === "overview" ? " · Tệp P50 đo trên validation" : ""}</p>
    </div>
    <div class="exp-mobile-sort">
      <label for="exp-sort">Sắp theo</label>
      ${picker("sort", "Sắp xếp bảng theo", cols.map(m => [m.id, m.label]), s.sort)}
      <button type="button" id="exp-reverse" aria-label="${direction}">${icon(s.ascending ? "arrow-up" : "arrow-down")}</button>
    </div>
    <table id="exp-table" role="table" aria-labelledby="exp-heading">
      <thead role="rowgroup"><tr role="row">
        <th role="columnheader" scope="col">Mô hình</th>
        ${cols.map(item => {
          const active = s.sort === item.id;
          const title = active ? direction : item.lower ? "Sắp tăng dần" : "Sắp giảm dần";
          return `<th role="columnheader" aria-label="${escape(item.label)}" scope="col" ${active ? `aria-sort="${order}"` : ""}>
            <button type="button" id="exp-sort-${item.id}" data-exp-sort="${item.id}" title="${title}">
              ${item.label}${icon((active ? s.ascending : item.lower) ? "arrow-up" : "arrow-down")}
            </button>
          </th>`;
        }).join("")}
      </tr></thead>
      <tbody role="rowgroup">${sorted.map(m =>
        `<tr role="row" data-model="${escape(m.id)}" class="${m.id === s.model ? "exp-selected" : ""}">
          <th role="rowheader" scope="row">
            <span><button type="button" id="exp-row-${m.id}" data-exp-model="${m.id}" aria-pressed="${m.id===s.model}">${escape(m.name)}</button>${m === baseline ? '<small class="exp-mark">Mốc</small>' : ""}</span>
            <small>${isValue(m.image_size) ? m.image_size + " px" : missing} · Ngưỡng ${show(m.threshold, "percent")}</small>
          </th>
          ${cols.map(item => cellMarkup(m, item)).join("")}
        </tr>`
      ).join("")}</tbody>
    </table>
  </section>`;
}

function metricPanel(ctx) {
  const { report, s, models, metrics, spec, baseline, current, selected, g1, narrow } = ctx;
  const cell = s.topic === "confusion";
  let sample = models[0].metrics.support;
  if (s.topic === "classes") sample = current(selected)?.support;
  else if (s.metric === "narrow") sample = narrow(selected)?.support;
  else if (s.topic === "errors" || s.metric === "recallG1" || ["fp","fn"].includes(s.metric)) sample = g1(selected)?.support;
  const latency = spec.unit === "ms";
  const source = latency
    ? (isValue(report.latency_images) ? `${report.latency_images} ảnh validation` : missing)
    : (isValue(sample) ? `${sample} khung chuẩn` : missing);
  const absent = s.topic === "classes" && s.metric === "precision" && models.some(m => !isValue(spec.value(m)))
    ? " Thiếu Precision khi không có dự đoán thuộc nhóm được chấm tại ngưỡng đã chọn."
    : sample === 0 ? " Không có khung chuẩn cho chỉ số này." : "";
  const description = cell
    ? "Chỉ gồm các cặp khớp vị trí ở IoU ≥ 0,50 trước khi xét lớp. Chọn một ô để đối chiếu giữa các mô hình."
    : `${spec.description}`;
  const selectModel = picker("model", "Mô hình cho ma trận", models.map(m => [m.id, m.name]), s.model);
  const selectGroup = s.topic !== "classes" ? "" :
    picker("group", "Nhóm tham chiếu", report.classes.map((g,i) => [i, `${g.code} · ${g.name}`]), s.group);
  const selector = cell ? selectModel : picker("metric", "Chỉ số trên biểu đồ", topicColumns(report, s.topic).map(id =>
    [id, metrics[id].title]), s.metric);
  return `<div class="exp-chart-panel">
    <div class="exp-chart-main">
      <div class="exp-chart-toolbar">
        ${selectGroup}${selector}
        ${cell ? "" : `<div class="exp-markers"><span>${source}</span>${isValue(spec.value(baseline)) ?
          `<span class="exp-key">Mốc ${escape(baseline.name)} · ${show(spec.value(baseline),spec.unit)}</span>` : ""}</div>`}
      </div>
      <p class="exp-explain">${description}${absent}</p>
      ${cell ? matrixChart(ctx) : barChart(ctx)}
      <div class="chart-tip">${icon('info')}<span>${cell?'Chỉ tính các cặp đã ghép. Xem số bỏ sót riêng ở mục Lỗi G1.':`Chọn thanh để xem phân tích. ${spec.lower?'Giảm':'Tăng'} ${spec.title} là tốt hơn.${spec.unit==='percent'?' Chênh lệch tính theo điểm phần trăm.':''}`}</span></div>
    </div>
    ${inspector(ctx)}
  </div>`;
}

function setup(container, report, openExample) {
  const v3=report.dataset==='policenta_void_3class_v3';
  const models = report.models;
  const first = id => models.find(m => m.id === id) || models[0];
  const s = {
    baseline: first("ssdlite").id, model: first(report.default_model).id, topic: "overview",
    metric: "narrow", group: 0, row: 0, col: 0, sort: "narrow", ascending: false,
  };
  const choices = Object.entries(topics).map(([key, [label]]) => [key, label]);
  const count = value => isValue(value) ? value : missing;
  container.innerHTML = `<div class="exp-shell">
    <header class="exp-heading">
      <div>
        <h1>Kết quả thực nghiệm</h1>
        <p>${escape(report.source)} · ${escape(report.training_version||report.dataset.split('_').at(-1).toUpperCase())} · ${models.length} mô hình · Seed ${count(report.seed)}</p>
      </div>
      <div class="exp-actions">
        <button id="exp-read" class="exp-download" aria-haspopup="dialog">${icon('help')} Cách đọc</button>
        <a id="chart-png" download class="exp-download">${icon("download")}PNG gốc</a>
        <button id="exp-csv" class="exp-download" title="Tải bảng đang xem">${icon("download")}CSV</button>
        <a id="exp-pdf" href="${api('/charts/baseline_report.pdf')}" download class="exp-download" title="Tải báo cáo của phiên bản đang xem">${icon("download")}Báo cáo PDF</a>
      </div>
    </header>
    <div class="lab-top">
      ${v3?`<div class="lab-switch" role="group" aria-label="Phần phân tích">
        <button data-pane="compare" aria-pressed="true">${icon('chart')}Baseline</button>
        <button data-pane="learn" aria-pressed="false">${icon('layers')}Quá trình học</button>
        <button data-pane="errors" aria-pressed="false">${icon('sliders')}Ngưỡng và lỗi</button>
        ${dual?'<button data-pane="study" aria-pressed="false">Đối chứng V3.1</button>':''}
      </div>`:''}
      <div class="lab-baseline">
        <label for="exp-baseline">Mốc so sánh</label>
        ${picker("baseline", "Mốc đối chiếu", models.map(m=>[m.id,m.name]), s.baseline)}
      </div>
    </div>
    <dialog id="read-guide" aria-labelledby="reading-title"></dialog>
    <div id="official">
      <p class="baseline-lead">Dùng <strong id="exp-marker"></strong> làm baseline trên cùng <b>${count(report.scored_images)}/${count(report.test_images)} ảnh test</b> được chấm. Đường đứt là mốc. Tốc độ đo riêng trên validation.</p>
    <div class="exp-layout">
      <div class="exp-topics" role="group" aria-label="Chủ đề thực nghiệm">
        ${choices.map(([key, label]) =>
          `<button type="button" id="exp-topic-${key}" data-exp-topic="${key}">${label}</button>`).join("")}
      </div>
      <div class="exp-topic-mobile">
        <label for="exp-topic">Biểu đồ</label>${picker("topic", "Chủ đề thực nghiệm", choices, s.topic)}
      </div>
      <div class="exp-content"></div>
    </div>
    <div id="observations"></div>
    <div class="exp-notes">
      ${icon("info")}
      <div>
        <p>${isValue(report.validation_scored) ? report.validation_scored + "/" : ""}${count(report.validation_images)} ảnh validation để chọn ngưỡng · Đầu vào vuông · Seed ${count(report.seed)}
          · Tập test có ${count(report.ignored_images)} ảnh bỏ qua</p>
        <p>${isValue(report.latency_images) ? `Đo tốc độ trên ${report.latency_images} ảnh validation · ${escape(report.device || missing)}
          · ${escape(report.precision || missing)} · Batch ${count(report.batch)}` : "Độ trễ · Chưa đo"}.
          P50 là trung vị, P90 là phân vị 90. Thời gian xử lý ảnh đang mở được tính riêng.</p>
        <p>${escape(report.dataset)} · Kết quả trên Policenta chưa chứng minh hiệu quả tại cửa hàng.</p>
        <p>Chỉ rà các Void gốc. Vùng chưa được gán nhãn có thể làm tăng số báo nhầm.</p>
      </div>
    </div>
    <p class="source-note">PNG và PDF là tài liệu gốc. CSV xuất bảng đang xem cùng tên mốc và các giá trị trước khi làm tròn.</p>
    </div>
    <div id="development" hidden></div><div id="study" hidden></div>
  </div>`;
  const el=id=>container.querySelector('#'+id);
  let active='compare', dev, context;
  const content = container.querySelector(".exp-content");
  function render(restoreId) {
    const { metrics, ...helpers } = measures(report,s);
    const spec = metrics[s.topic === "confusion" ? "pred" + s.col : s.metric];
    const ctx = { report, models, s, spec, metrics, ...helpers, baseline:first(s.baseline), selected:first(s.model) };
    context=ctx;
    el('exp-marker').textContent=ctx.baseline.name;
    const png = container.querySelector("#chart-png");
    png.href = api(topics[s.topic][1]);
    png.title = `Tải biểu đồ gốc · ${topics[s.topic][0]}`;
    container.querySelector("#exp-topic").value = s.topic;
    container.querySelectorAll("[data-exp-topic]").forEach(el => {
      el.setAttribute("aria-pressed", String(el.dataset.expTopic === s.topic));
    });
    content.innerHTML = metricPanel(ctx) + resultTable(ctx);
    if (restoreId) document.getElementById(restoreId)?.focus({preventScroll:true});
  }
  const guide=el('read-guide');
  el('exp-read').onclick=()=>{
    guide.innerHTML=helpText(context);
    guide.querySelector('button').onclick=()=>guide.close();
    guide.showModal();
    guide.scrollTop=0;
  };
  guide.onclick=e=>{if(e.target===guide&&e.target.closest('dialog')){
    const b=guide.getBoundingClientRect();
    if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)guide.close();
  }};
  el('exp-csv').onclick=()=>{
    const {metrics}=context;
    const cols=topicColumns(report,s.topic).map(id=>metrics[id]);
    const group=s.topic==='classes'?report.classes[s.group].code:s.topic==='confusion'?report.classes[s.row].code:'';
    const rows=rank(models,metrics[s.sort],s.ascending).map(m=>[
      report.dataset,report.training_version||report.dataset.split('_').at(-1),report.seed,s.baseline,m.id,m.image_size,m.threshold,group,...cols.map(c=>c.value(m))
    ]);
    downloadCSV(`${report.dataset}-${report.training_version||"baseline"}-${s.topic}.csv`,[['dataset','training_version','seed','baseline','model','size_px','threshold','true_group',
      ...cols.map(c=>c.id+'_'+(c.unit==='percent'?'ratio':c.unit)+(c.unit==='ms'?'_val':'_test'))],...rows]);
  };
  async function pane(name){
    active=name;
    const compare=name==='compare';
    el('official').hidden=!compare;
    el('development').hidden=compare||name==='study';
    el('study').hidden=name!=='study';
    el('exp-pdf').href=api('/charts/baseline_report.pdf',name==='study'?'v31':undefined);
    for(const x of container.querySelectorAll('[data-pane]'))x.setAttribute('aria-pressed',String(x.dataset.pane===name));
    for(const x of container.querySelectorAll('.lab-baseline,#chart-png,#exp-csv'))x.hidden=!compare;
    if(compare){render();return;}
    if(name==='study'){
      const panel=el('study');
      if(!panel.dataset.ready){
        try{
          const {loadStudy}=await import('./study.js');
          await loadStudy(panel);
        }catch{
          panel.innerHTML='<div class="exp-message" role="alert">Chưa xác minh được đối chứng V3.1. <button class="exp-download">Thử lại</button></div>';
          panel.querySelector('button').onclick=()=>pane('study');
        }
      }
      return;
    }
    const host=el('development');
    if(!dev){
      host.innerHTML='<p class="exp-message" role="status">Đang kiểm tra nhật ký và điểm validation…</p>';
      try{
        const {createDevelopment}=await import('./development.js?v=20261213.31');
        dev??=createDevelopment(host,report,id=>{s.model=id;render();},openExample);
      }catch{
        host.innerHTML='<p class="exp-message" role="alert">Không thể mở phần phân tích. Hãy thử lại.</p>';
        return;
      }
    }
    if(active===name)dev.show(name,s.model);
  }
  for(const btn of container.querySelectorAll('[data-pane]'))btn.onclick=()=>{
    const next=btn.dataset.pane;
    history.replaceState(history.state,'',{compare:'#so-sanh',learn:'#qua-trinh-hoc',errors:'#nguong-va-loi',study:'#doi-chung'}[next]);
    pane(next);
  };
  function resetOrder() {
    s.sort = s.metric;
    s.ascending = Boolean(measures(report,s).metrics[s.sort].lower);
  }
  function changeTopic(topic) {
    s.topic = topic;
    s.metric = topicColumns(report, topic)[0];
    s.row = s.col = 0;
    resetOrder();
  }
  container.addEventListener("change", e => {
    const el = e.target;
    switch (el.id) {
      case "exp-baseline": s.baseline = el.value; break;
      case "exp-group": s.group = Number(el.value); break;
      case "exp-metric": s.metric = el.value; resetOrder(); break;
      case "exp-topic": changeTopic(el.value); break;
      case "exp-model": s.model = el.value; break;
      case "exp-sort":
        s.sort = el.value;
        s.ascending = Boolean(measures(report,s).metrics[s.sort].lower);
        break;
      default: return;
    }
    render(el.id);
  });
  container.addEventListener("click", e => {
    const el = e.target.closest("button");
    if (!el) return;
    if(el.closest('#study'))return;
    const {expTopic, expModel, expSort, expCell} = el.dataset;
    if(el.dataset.jump){
      changeTopic(el.dataset.jump);
      s.model=el.dataset.focus;
      s.metric=el.dataset.field;
      if(s.topic==='classes')s.group=1;
      resetOrder();
      render('exp-bar-'+s.model);
      container.querySelector('.exp-layout').scrollIntoView({block:'start'});
      return;
    }
    if (expTopic) changeTopic(expTopic);
    else if (expModel) s.model = expModel;
    else if (expCell) {
      [s.row,s.col] = expCell.split("-").map(Number);
      s.sort = "pred" + s.col;
      s.ascending = false;
    } else if (el.id === "exp-reverse" || expSort === s.sort) s.ascending = !s.ascending;
    else if (expSort) {
      s.sort = expSort;
      s.ascending = Boolean(measures(report,s).metrics[s.sort].lower);
    } else return;
    render(el.id);
  });
  render();
  el('observations').innerHTML=takeaways(context);
  return (name,model)=>{
    if(model&&models.some(m=>m.id===model)){
      changeTopic('overview');
      s.model=model;
      pane('compare');
    }else if(v3&&name!==active)pane(name);
  };
}

export async function initExperiments(container, openExample) {
  let focus,selection;
  async function load(){
    container.innerHTML='<p class="exp-message" role="status">Đang kiểm tra kết quả thực nghiệm…</p>';
    try {
      const response=await fetch(api("/api/experiments"),{cache:"no-store"});
      const report=await response.json();
      if(container.isConnected===false)return;
      if(!response.ok||!report.models?.length)throw new Error("No verified data");
      focus=setup(container,report,openExample);
      if(selection)focus(...selection);
    } catch {
      container.innerHTML='<div class="exp-message"><p role="alert">Chưa thể tải số liệu thực nghiệm đã xác minh.</p><button type="button" class="exp-download">Thử lại</button></div>';
      container.querySelector("button").addEventListener("click",load,{once:true});
    }
  }
  await load();
  return {select(name,id){selection=[name,id];focus?.(name,id);}};
}
