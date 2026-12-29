// Gallery state is independent of the current detector. Uploads never leave this origin.
export async function responseData(response) {
  const json = await response.json().catch(() => null);
  if (!response.ok || !json) {
    const error = new Error(json?.detail?.message || 'Không nhận được dữ liệu từ máy chủ.');
    error.status = response.status;
    throw error;
  }
  return json;
}
const pageSize = 12;
const groups = ['G1','G2','G3'];
const count = sample => groups.reduce((sum, key) => sum + sample.counts[key], 0);
const fold = text => text.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('đ','d');

function libraryControls(gallery, selectSample) {
  const tools = document.createElement('div');
  tools.className = 'library-tools';
  tools.innerHTML = `
    <div class="library-filters" hidden>
      <select id="sample-class" aria-label="Lớp tham chiếu">
        <option value="">Tất cả lớp</option>
        <option value="G1">G1 · Trống thật</option>
        <option value="narrow">G1 hẹp</option>
        <option value="G2">G2 · Hở giữa</option>
        <option value="G3">G3 · Hở trên</option>
        <option value="all">Đủ ba lớp</option>
      </select>
      <select id="sample-count" aria-label="Số khung tham chiếu">
        <option value="">Số khung</option>
        <option value="none">0 khung</option>
        <option value="few">1–3 khung</option>
        <option value="several">4–9 khung</option>
        <option value="many">Từ 10 khung</option>
      </select>
      <select id="sample-scope" aria-label="Trạng thái chấm ảnh">
        <option value="">Trạng thái</option>
        <option value="scored">Có chấm</option>
        <option value="partial">Có vùng bỏ qua</option>
        <option value="clean">Không bỏ qua</option>
        <option value="full">Không chấm</option>
      </select>
      <button id="sample-reset" type="button">Đặt lại</button>
    </div>
    <div class="library-quick" role="group" aria-label="Thử nhanh ảnh mẫu" hidden></div>
    <p class="library-hint" hidden></p>`;
  const field = gallery.querySelector('.search');
  field.before(tools);
  tools.prepend(field);
  const filters = tools.querySelector('.library-filters');
  const quick = tools.querySelector('.library-quick');
  const hint = tools.querySelector('.library-hint');
  const [group, range, scope] = filters.querySelectorAll('select');
  function populate(samples) {
    if (!samples.length) return;
    filters.hidden = false;
    hint.hidden = false;
    hint.textContent = 'Số khung theo nhãn tham chiếu. G1 hẹp có cạnh ngắn dưới 32 px khi quy cạnh dài ảnh về 640 px.';
    const choices = [
      ['P087', 'G1 hẹp', row => row.narrow_g1 > 0],
      ['P024', 'Đủ ba lớp', row => groups.every(key => row.counts[key] > 0)],
      ['P002', 'Không chấm', row => row.ignore_full_image],
    ];
    const used = new Set();
    const label = document.createElement('strong');
    label.textContent = 'Thử nhanh';
    quick.replaceChildren(label);
    for (const [codeId, text, matches] of choices) {
      const row = samples.find(item => item.id === codeId && matches(item) && !used.has(item.id))
        ?? samples.find(item => !used.has(item.id) && matches(item));
      if (!row) continue;
      used.add(row.id);
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.quick = row.id;
      const code = document.createElement('b');
      code.textContent = row.id;
      button.append(code, text);
      button.onclick = () => selectSample(row);
      quick.append(button);
    }
    quick.hidden = !used.size;
  }
  function matches(row) {
    const total = count(row);
    switch (group.value) {
      case '': break;
      case 'all': if (!groups.every(key => row.counts[key])) return false; break;
      case 'narrow': if (!row.narrow_g1) return false; break;
      default: if (!row.counts[group.value]) return false;
    }
    const bucket = total === 0 ? 'none' : total <= 3 ? 'few' : total <= 9 ? 'several' : 'many';
    if (range.value && range.value !== bucket) return false;
    switch (scope.value) {
      case 'scored': return !row.ignore_full_image;
      case 'partial': return row.ignored > 0;
      case 'clean': return !row.ignore_full_image && !row.ignored;
      case 'full': return row.ignore_full_image;
      default: return true;
    }
  }
  return {filters, hint, populate, matches};
}

function thumbnail(sample, selected, selectSample) {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'thumbnail';
  btn.dataset.code = sample.id;
  btn.setAttribute('aria-current', String(selected));
  const pic = new Image();
  pic.loading = 'lazy';
  pic.alt = '';
  pic.src = sample.url;
  const code = document.createElement('b');
  code.textContent = sample.id;
  btn.append(pic, code);
  const description = document.createElement('span');
  description.textContent = sample.name;
  description.className = 'sample-name';
  if (!sample.counts || sample.name !== 'Ảnh kệ') btn.append(description);
  if (sample.counts) {
    const total = document.createElement('small');
    total.textContent = sample.ignore_full_image ? 'Không chấm' : count(sample) + ' khung';
    code.append(total);
    if (!sample.ignore_full_image) {
      const counts = document.createElement('span');
      counts.className = 'sample-counts';
      for (const key of groups) {
        const entry = document.createElement('span');
        entry.append(key + ' ');
        const value = document.createElement('strong');
        value.textContent = sample.counts[key];
        entry.append(value);
        counts.append(entry);
      }
      btn.append(counts);
    }
    const notes = [];
    if (sample.narrow_g1) notes.push(sample.narrow_g1 + ' G1 hẹp');
    if (sample.ignored) notes.push(sample.ignored + ' vùng bỏ qua');
    if (notes.length) {
      const note = document.createElement('span');
      note.className = 'sample-note';
      note.textContent = notes.join(' · ');
      btn.append(note);
    }
  }
  btn.onclick = () => selectSample(sample);
  return btn;
}

export function photoSources(open, notify, activeId) {
  const el = id => document.getElementById(id);
  const gallery = el('gallery'), items = el('samples'), search = el('search');
  search.placeholder = 'Tìm theo mã hoặc tên';
  let page = 1, run = 0, timer, lastScroll = 0, selection = 0, indexRequest;
  const controls = libraryControls(gallery, selectSample);
  const reset = el('sample-reset');
  function selectSample(sample) {
    ++selection;
    if (gallery.open) {
      lastScroll = items.scrollTop;
      gallery.close();
    }
    return open(sample);
  }
  // Report links are independent of the current search, page and reference filters.
  async function openByCode(value) {
    const code = String(value).trim().toUpperCase();
    const token = ++selection;
    if (!/^P\d{3}$/.test(code)) return notify('Mã ảnh mẫu không hợp lệ.');
    try {
      const data = await responseData(await fetch('/api/samples?q=' + code));
      if (token !== selection) return;
      const sample = data.samples.find(row => row.id === code);
      if (!sample) return notify('Không tìm thấy ảnh mẫu ' + code + '.');
      return selectSample(sample);
    } catch {
      if (token === selection) notify('Không tải được ảnh mẫu ' + code + '. Vui lòng thử lại.');
    }
  }
  // The index only contains locked validation metadata. Fetch images one page at a time.
  async function loadIndex() {
    try {
      const data = await responseData(await fetch('/api/samples/index'));
      controls.populate(data.samples);
      return data.samples;
    } catch (error) {
      // Older datasets provide only the paginated sample API.
      if (error.status !== 404) {
        controls.hint.hidden = false;
        controls.hint.textContent = 'Chưa tải được thống kê nhãn. Bạn vẫn có thể tìm ảnh theo mã hoặc tên.';
        indexRequest = null;
      }
      return null;
    }
  }
  async function list(target) {
    const q = search.value.trim();
    const rows = await (indexRequest ??= loadIndex());
    if (!rows) return responseData(await fetch('/api/samples?' + new URLSearchParams({page:target,q})));
    const query = fold(q);
    const filtered = rows.filter(row => controls.matches(row) && fold(row.id+' '+row.name).includes(query));
    const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
    const current = Math.min(pages, Math.max(1, target));
    const offset = (current - 1) * pageSize;
    return {page:current,total_pages:pages,
      samples:filtered.slice(offset, offset + pageSize)};
  }
  async function show(target, keep = false) {
    const token = ++run;
    page = target;
    reset.disabled = !search.value && !Array.from(controls.filters.querySelectorAll('select')).some(s => s.value);
    el('sample-summary').textContent = 'Đang tải…';
    items.setAttribute('aria-busy','true');
    try {
      const data = await list(target);
      if (token !== run) return;
      page = data.page;
      el('sample-summary').textContent = '';
      el('pages').textContent = page+' / '+data.total_pages;
      el('sample-prev').disabled = page <= 1;
      el('sample-next').disabled = page >= data.total_pages;
      items.replaceChildren(...data.samples.map(sample => thumbnail(sample, activeId() === sample.id, selectSample)));
      if (!items.children.length) {
        const message = document.createElement('p');
        message.textContent = 'Không tìm thấy ảnh phù hợp.';
        items.append(message);
      }
      items.scrollTop = keep ? lastScroll : 0;
    } catch {
      if (token !== run) return;
      el('sample-summary').textContent = 'Không tải được thư viện';
      const retry = document.createElement('button');
      retry.className='btn'; retry.textContent='Thử lại'; retry.onclick=()=>show(target);
      items.replaceChildren(retry);
    } finally {
      if (token===run) items.setAttribute('aria-busy','false');
    }
  }
  el('use-sample').onclick=()=>{ ++selection; gallery.showModal(); search.focus(); show(page,true); };
  items.addEventListener('scroll',()=>{if (gallery.open) lastScroll=items.scrollTop;});
  gallery.addEventListener('close',()=>{
    if (!gallery.open) { clearTimeout(timer); ++run; }
  });
  search.oninput=()=>{
    clearTimeout(timer);
    ++run;
    page = 1;
    lastScroll = 0;
    items.setAttribute('aria-busy','true');
    timer = setTimeout(()=>show(1),160);
  };
  controls.filters.onchange=()=>{clearTimeout(timer);show(1);};
  reset.onclick=()=>{
    search.value='';
    for (const select of controls.filters.querySelectorAll('select')) select.value='';
    controls.filters.onchange();
    search.focus();
  };
  el('sample-prev').onclick=()=>show(page-1);
  el('sample-next').onclick=()=>show(page+1);
  function handle(file) {
    if (!file) return;
    if (!file.size || file.size>12*1024*1024) return notify('Vui lòng chọn ảnh có dữ liệu và không quá 12 MB.');
    if (!['image/jpeg','image/png','image/webp','application/octet-stream',''].includes(file.type)) {
      return notify('Định dạng chưa được hỗ trợ. Hãy chọn JPG, PNG hoặc WebP.');
    }
    selectSample({file,name:file.name || 'Ảnh vừa chụp'});
  }
  for(const [button,input] of [['pick-photo','photo-input'],['capture','camera-input']]){
    el(button).onclick=()=>el(input).click();
    el(input).onchange=e=>{handle(e.target.files[0]);e.target.value='';};
  }
  const hide=()=>{el('drop-hint').hidden=true;};
  window.addEventListener('dragover',e=>{
    if(!e.dataTransfer.types.includes('Files'))return;
    e.preventDefault();
    if (!document.querySelector('dialog[open]') && !el('desk').hidden) el('drop-hint').hidden=false;
  });
  window.addEventListener('dragleave',e=>{if(!e.relatedTarget)hide();});
  window.addEventListener('drop',e=>{
    e.preventDefault();hide();
    if (!document.querySelector('dialog[open]') && !el('desk').hidden) handle(e.dataTransfer.files[0]);
  });
  return {openByCode};
}

// Render the same source coordinates at all sizes, even when a box touches an edge.
export function cropTo(canvas,image,box,detections,labels=false){
  const ctx=canvas.getContext('2d');
  const [x,y,r,b]=box, W=canvas.width,H=canvas.height;
  const ratio=Math.max((r-x)/W,(b-y)/H)*1.85;
  const sx=(x+r-W*ratio)/2,sy=(y+b-H*ratio)/2;
  ctx.fillStyle='#202725'; ctx.fillRect(0,0,W,H);
  ctx.drawImage(image,sx,sy,W*ratio,H*ratio,0,0,W,H);
  const style = getComputedStyle(document.documentElement), tags=[];
  for(const d of detections){
    const [l,t,right,bottom]=d.box;
    const X=(l-sx)/ratio,Y=(t-sy)/ratio,w=(right-l)/ratio,h=(bottom-t)/ratio;
    if (X>W || Y>H || X+w<0 || Y+h<0) continue;
    const color=style.getPropertyValue('--g'+(d.class_id+1));
    ctx.lineWidth=labels?6:5;ctx.strokeStyle='#14201da0';ctx.strokeRect(X,Y,w,h);
    ctx.lineWidth=labels?3:2.5;ctx.strokeStyle=color;ctx.strokeRect(X,Y,w,h);
    if(labels){
      const left=Math.min(W-92,Math.max(0,X));
      const top=Math.min(H-32,Math.max(0,Y-32));
      const position=[[left,top],[left+94,top],[left-94,top],[left,Y+h+2],[left,top+34]]
        .find(([u,v])=>u>=0 && v>=0 && u<=W-92 && v<=H-32 &&
          tags.every(([a,b])=>Math.abs(a-u)>=94 || Math.abs(b-v)>=34));
      if(position)tags.push([...position,color,d]);
    }
  }
  for(const [u,v,color,d] of tags){
    ctx.fillStyle=color;ctx.fillRect(u,v,92,32);
    ctx.fillStyle='#13221d';ctx.font='bold 20px Manrope, sans-serif';ctx.fillText(d.class_code+' · '+d.id,u+6,v+23,80);
  }
}
