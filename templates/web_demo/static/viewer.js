// One coordinate system for the displayed pixels, hit testing and linked viewports.
// The fitted image can be letterboxed. Store its center as fractions of the source.
const clamp = (n, lo, hi) => Math.min(Math.max(n, lo), hi);
const fitView = () => ({ x: 0.5, y: 0.5, z: 1 });
const px = n => `${n}px`;
const node = (tag, css, text) => {
  const el = document.createElement(tag);
  el.className = css;
  if (text != null) el.textContent = text;
  return el;
};
const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 1 });

function bound({ x, y, z }) {
  z = clamp(z, 1, 10);
  const half = 0.5 / z;
  return { x: clamp(x, half, 1 - half), y: clamp(y, half, 1 - half), z };
}

function project(width, height, image, view) {
  const scale = Math.min(width / image.w, height / image.h) * view.z;
  const w = image.w * scale, h = image.h * scale;
  return { w, h, left: width / 2 - view.x * w, top: height / 2 - view.y * h, scale };
}

function overlap(a, b) {
  return Math.max(0, Math.min(a.r, b.r) - Math.max(a.l, b.l)) *
    Math.max(0, Math.min(a.b, b.b) - Math.max(a.t, b.t));
}

// Try both corners and both sides of each visible box. Aim to leave shelf gaps clear.
// Use a compact tag and omit crowded tags before covering a more important label.
function placeTag(rect, w, h, width, height, taken, boxes, priority) {
  const { l, r, t, b } = rect;
  const candidates = [
    [l, t - h - 2], [r - w, t - h - 2], [l, b + 2], [r - w, b + 2],
    [r + 2, t], [l - w - 2, t], [r + 2, b - h], [l - w - 2, b - h],
    [l + 2, t + 2], [r - w - 2, b - h - 2],
  ];
  let winner = null, score = Infinity;
  for (const [x, y] of candidates) {
    const left = clamp(x, 3, width - w - 3), top = clamp(y, 3, height - h - 3);
    const area = { l: left - 1, t: top - 1, r: left + w + 1, b: top + h + 1 };
    if (!priority && taken.some(item => overlap(item, area))) continue;
    const penalty = boxes.reduce((sum, box) => sum + overlap(box, area), 0) + Math.abs(left - x) + Math.abs(top - y);
    if (penalty < score) {
      winner = { left, top, area };
      score = penalty;
      if (!penalty) break;
    }
  }
  if (winner) taken.push(winner.area);
  return winner;
}

function crop(image, [x1, y1, x2, y2]) {
  const canvas = node('canvas', 'sv-crop');
  canvas.width = 112;
  canvas.height = 88;
  canvas.setAttribute('aria-hidden', 'true');
  if (!image.naturalWidth) return canvas;
  const ratio = Math.max((x2 - x1) / 112, (y2 - y1) / 88) * 1.8;
  const w = 112 * ratio, h = 88 * ratio;
  const left = (x1 + x2 - w) / 2, top = (y1 + y2 - h) / 2;
  canvas.getContext('2d').drawImage(image, left, top, w, h, 0, 0, 112, 88);
  return canvas;
}

export function createViewer(host, { onChange = () => {}, onSelect = () => {}, onFocusPoint = () => {} } = {}) {
  const controller = new AbortController();
  const listen = (el, name, fn, options) => el.addEventListener(name, fn, { signal: controller.signal, ...options });
  const stage = node('div', 'sv-stage');
  const plane = node('div', 'sv-plane');
  const photo = node('img', 'sv-photo');
  const tags = node('div', 'sv-tags');
  const crosshair = node('div', 'sv-point');
  const status = node('span', 'sv-unscored', 'Ảnh không chấm');
  photo.alt = 'Ảnh kệ hàng';
  photo.draggable = false;
  plane.append(photo);
  stage.append(plane, tags, crosshair, status);
  stage.hidden = crosshair.hidden = status.hidden = true;
  host.append(stage);
  host.tabIndex = 0;
  host.setAttribute('role', 'group');
  if (!host.hasAttribute('aria-label')) host.setAttribute('aria-label', 'Ảnh kệ hàng');
  host.setAttribute('aria-description', 'Phím cộng hoặc trừ để thu phóng, mũi tên để di chuyển, Home để xem toàn kệ.');

  let image = null, view = fitView(), frame = null, popup = null;
  let overlays = [], detections = [], showBoxes = true, reference = null, point = null, selectedId = null;
  const fingers = new Map();
  let gesture = null;

  function removePopup(restore = false) {
    if (!popup) return;
    popup.remove();
    popup = null;
    if (restore) host.focus({ preventScroll: true });
  }

  function choose(items, pos) {
    removePopup();
    if (items.length === 1) {
      onSelect(items[0]);
      return;
    }
    popup = node('div', 'sv-popup');
    popup.setAttribute('role', 'group');
    popup.setAttribute('aria-label', 'Chọn khung chồng lấn');
    const head = node('div', 'sv-popup-head', `${items.length} khung chồng nhau`);
    const close = node('button', 'sv-close', '×');
    close.type = 'button';
    close.setAttribute('aria-label', 'Đóng danh sách khung');
    close.onclick = () => removePopup(true);
    head.append(close);
    popup.append(head);
    for (const d of items) {
      const button = node('button', 'sv-choice');
      button.type = 'button';
      button.dataset.id = d.id;
      button.style.setProperty('--sv-color', `var(--g${d.class_id + 1})`);
      button.append(crop(photo, d.box), node('b', '', `${d.class_code} · ${d.id}`), node('span', '', percent.format(d.confidence)));
      button.onclick = () => {
        removePopup(true);
        onSelect(d);
      };
      popup.append(button);
    }
    stage.append(popup);
    const w = popup.offsetWidth, h = popup.offsetHeight;
    popup.style.left = px(clamp(pos.x + (pos.x + w + 18 <= stage.clientWidth ? 12 : -w - 12), 6, stage.clientWidth - w - 6));
    popup.style.top = px(clamp(pos.y - h / 2, 6, stage.clientHeight - h - 6));
    popup.querySelector('.sv-choice').focus({ preventScroll: true });
  }

  function addOverlay(kind, d) {
    const isDetection = kind === 'box';
    const rect = node('span', `sv-rect sv-${kind}`);
    const tag = node(isDetection ? 'button' : 'span', 'sv-tag');
    const label = kind === 'ignore' ? 'Bỏ qua' : isDetection ? `${d.class_code} · ${d.id}` : `TC ${d.class_code}`;
    tag.append(node('span', 'sv-text', label));
    const color = kind === 'ignore' ? '#f7f8fa' : `var(--g${d.class_id + 1})`;
    const [l, t, r, b] = d.box;
    rect.setAttribute('aria-hidden', 'true');
    Object.assign(rect.style, {
      left: `${100*l/image.w}%`, top: `${100*t/image.h}%`,
      width: `${100*(r-l)/image.w}%`, height: `${100*(b-t)/image.h}%`,
    });
    const active = isDetection && selectedId === d.id;
    for (const el of [rect, tag]) {
      el.style.setProperty('--sv-color', color);
      if (isDetection) el.dataset.id = d.id;
      el.classList.toggle('sv-active', active);
      el.classList.toggle('sv-dim', isDetection && selectedId != null && !active);
    }
    if (isDetection) {
      tag.type = 'button';
      tag.setAttribute('aria-pressed', String(active));
      tag.setAttribute('aria-label', `Khung ${d.id}, ${d.class_code} ${d.class_name}, ${percent.format(d.confidence)}`);
      tag.onclick = e => {
        // Pointer release has already dispatched the hit test, including overlapping rectangles.
        if (!e.detail) onSelect(d);
      };
      tag.onfocus = () => rect.classList.add('sv-highlight');
      tag.onblur = () => rect.classList.remove('sv-highlight');
    } else {
      tag.classList.add('sv-guide');
    }
    plane.append(rect);
    tags.append(tag);
    overlays.push({ tag, rect, active, d, kind });
  }

  function rebuild() {
    removePopup();
    overlays = [];
    while (plane.lastChild !== photo) plane.lastChild.remove();
    tags.replaceChildren();
    status.hidden = !(showBoxes && reference?.ignore_full_image);
    if (image && showBoxes) {
      const selected = detections.find(d => d.id === selectedId);
      if (selected) addOverlay('box', selected);
      for (const d of detections) if (d !== selected) addOverlay('box', d);
      for (const d of reference?.labels || []) addOverlay('reference', d);
      for (const box of reference?.ignore_boxes || []) addOverlay('ignore', { box });
    }
    draw();
  }

  function draw() {
    const width = stage.clientWidth, height = stage.clientHeight;
    if (!image || !width || !height) {
      frame = null;
      return;
    }
    frame = project(width, height, image, view);
    const { left, top, w, h, scale } = frame;
    Object.assign(plane.style, { left: px(left), top: px(top), width: px(w), height: px(h) });
    stage.classList.toggle('sv-zoomed', view.z > 1);
    crosshair.hidden = !(showBoxes && point);
    if (!crosshair.hidden) {
      crosshair.style.left = px(left + point[0] * scale);
      crosshair.style.top = px(top + point[1] * scale);
    }
    const visible = [], areas = [], taken = [];
    for (const item of overlays) {
      const [x1, y1, x2, y2] = item.d.box;
      const area = { l: Math.max(0, left + x1 * scale), t: Math.max(0, top + y1 * scale),
        r: Math.min(width, left + x2 * scale), b: Math.min(height, top + y2 * scale) };
      const hidden = area.l >= area.r || area.t >= area.b || (item.kind === 'ignore' && reference?.ignore_full_image);
      item.tag.hidden = hidden;
      if (!hidden) {
        visible.push({ item, area });
        areas.push(area);
      }
    }
    const compact = width < 500 || height < 340;
    tags.classList.toggle('sv-compact', compact);
    for (const { item, area } of visible) {
      const tag = item.tag;
      const tw = (compact ? 40 : 48) + (item.d.id >= 100 || item.kind !== 'box' ? 8 : 0);
      const th = compact ? 18 : 22;
      const placement = placeTag(area, tw, th, width, height, taken, areas, item.active);
      if (!placement) {
        tag.hidden = true;
        continue;
      }
      const touchWidth = Math.max(44, tw);
      const x = clamp(placement.left - (touchWidth - tw) / 2, 0, width - touchWidth);
      const y = clamp(placement.top - (44 - th) / 2, 0, height - 44);
      Object.assign(tag.style, { left: px(x), top: px(y), width: px(touchWidth) });
      Object.assign(tag.firstChild.style, { left: px(placement.left - x), top: px(placement.top - y), width: px(tw), height: px(th) });
      item.label = placement.area;
    }
  }

  function setView(next) {
    if (next.x === view.x && next.y === view.y && next.z === view.z && frame) return;
    removePopup();
    view = bound(next);
    draw();
  }

  function update(next) {
    setView(next);
    onChange({ ...view });
  }

  // Keep the point under the pointer fixed, or move it with the midpoint of a pinch.
  function zoomAt(base, from, to, z) {
    const width = stage.clientWidth, height = stage.clientHeight;
    const src = project(width, height, image, base);
    const factor = clamp(z, 1, 10) / base.z;
    update({ z, x: (from.x - src.left - (to.x - width / 2) / factor) / src.w,
      y: (from.y - src.top - (to.y - height / 2) / factor) / src.h });
  }

  function local(e) {
    const r = stage.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }

  function tap(pos, touch) {
    if (!frame) return;
    const { x, y } = pos;
    const sx = (x - frame.left) / frame.scale, sy = (y - frame.top) / frame.scale;
    const pad = (touch ? 5 : 1) / frame.scale;
    const candidates = showBoxes ? detections.filter(({ box: [l, t, r, b] }) =>
      sx >= l - pad && sx <= r + pad && sy >= t - pad && sy <= b + pad) : [];
    if (candidates.length) return choose(candidates, pos);
    const label = overlays.find(({ kind, tag, label: p }) =>
      kind === 'box' && !tag.hidden && x >= p.l && x <= p.r && y >= p.t && y <= p.b);
    if (label) return onSelect(label.d);
    if (touch) {
      const near = overlays.filter(({ kind, tag }) => kind === 'box' && !tag.hidden)
        .filter(({ tag }) => x >= tag.offsetLeft && x <= tag.offsetLeft + tag.offsetWidth &&
          y >= tag.offsetTop && y <= tag.offsetTop + tag.offsetHeight);
      if (near.length) return choose(near.map(item => item.d), pos);
    }
    if (sx >= 0 && sy >= 0 && sx <= image.w && sy <= image.h) {
      if (view.z > 1) update({ x: sx / image.w, y: sy / image.h, z: view.z });
      onFocusPoint([sx, sy]);
    }
  }

  function measureGesture() {
    const [a, b] = fingers.values();
    if (!b) return { center: a, distance: 1 };
    return { center: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 },
      distance: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) };
  }

  listen(document, 'pointerdown', e => {
    if (popup && !popup.contains(e.target)) removePopup();
  }, { capture: true });
  listen(document, 'focusin', e => {
    if (popup && !popup.contains(e.target)) removePopup();
  });
  listen(stage, 'pointerdown', e => {
    if (!frame || e.button !== 0 || popup?.contains(e.target) || fingers.size >= 2) return;
    if (e.isTrusted) stage.setPointerCapture(e.pointerId);
    host.focus({ preventScroll: true });
    fingers.set(e.pointerId, local(e));
    gesture = { ...measureGesture(), view, moved: fingers.size > 1 };
  });
  listen(stage, 'pointermove', e => {
    if (!fingers.has(e.pointerId) || !frame) return;
    fingers.set(e.pointerId, local(e));
    const { center, distance } = measureGesture();
    const start = gesture.center;
    if (!gesture.moved && Math.hypot(center.x - start.x, center.y - start.y) < 4) return;
    gesture.moved = true;
    stage.classList.add('sv-moving');
    if (fingers.size > 1 || gesture.view.z > 1)
      zoomAt(gesture.view, start, center, gesture.view.z * distance / gesture.distance);
  });
  function endGesture(e) {
    if (!fingers.delete(e.pointerId)) return;
    if (fingers.size) {
      gesture = { ...measureGesture(), view, moved: true };
      return;
    }
    stage.classList.remove('sv-moving');
    if (e.type === 'pointerup' && !gesture.moved) tap(local(e), e.pointerType !== 'mouse');
    gesture = null;
  }
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) listen(stage, event, endGesture);
  // A touch already selected on pointerup. A compatibility click at the same location
  // could hit a newly opened popup, especially when it fills a narrow viewport.
  listen(stage, 'touchend', e => {
    if (e.cancelable && !popup?.contains(e.target)) e.preventDefault();
  }, { passive: false });
  listen(stage, 'wheel', e => {
    if (!frame || popup?.contains(e.target) || !e.deltaY) return;
    if (document.documentElement.scrollHeight > innerHeight + 1 &&
        !host.contains(document.activeElement) && !e.ctrlKey) return;
    if (view.z === 1 && e.deltaY > 0 && !e.ctrlKey) return;
    e.preventDefault();
    const pos = local(e);
    const units = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? stage.clientHeight : 1;
    zoomAt(view, pos, pos, view.z * Math.exp(-clamp(e.deltaY * units, -300, 300) * 0.002));
  }, { passive: false });

  listen(host, 'keydown', e => {
    if (popup) {
      if (e.key === 'Escape') {
        e.stopPropagation();
        e.preventDefault();
        removePopup(true);
      }
      return;
    }
    if (!frame || e.ctrlKey || e.altKey || e.metaKey) return;
    const step = e.shiftKey ? 120 : 44;
    const next = { ...view };
    switch (e.key) {
      case 'Home': Object.assign(next, fitView()); break;
      case '+': case '=': next.z *= 1.25; break;
      case '-': next.z /= 1.25; break;
      case 'ArrowLeft': next.x -= step / frame.w; break;
      case 'ArrowRight': next.x += step / frame.w; break;
      case 'ArrowUp': next.y -= step / frame.h; break;
      case 'ArrowDown': next.y += step / frame.h; break;
      default: return;
    }
    if (view.z === 1 && e.key.startsWith('Arrow')) return;
    e.preventDefault();
    e.stopPropagation();
    if (e.target !== host) host.focus({ preventScroll: true });
    update(next);
  });
  const observer = new ResizeObserver(() => {
    removePopup();
    draw();
  });
  observer.observe(stage);

  return {
    setImage(src, width, height) {
      if (image && image.src === src && image.w === width && image.h === height) return;
      image = src && width && height ? { src, w: width, h: height } : null;
      stage.hidden = !image;
      if (image) photo.src = src;
      else photo.removeAttribute('src');
      view = fitView();
      fingers.clear();
      gesture = null;
      stage.classList.remove('sv-moving');
      rebuild();
    },
    setData(data) {
      ({ detections = [], selectedId = null, reference = null, showBoxes = true, point = null } = data);
      rebuild();
    },
    setView,
    fit: () => update(fitView()),
    zoom: factor => update({ ...view, z: view.z * factor }),
    focus([l, t, r, b]) {
      if (!image) return;
      const fraction = Math.max((r - l) / image.w, (b - t) / image.h);
      update({ x: (l + r) / 2 / image.w, y: (t + b) / 2 / image.h, z: clamp(0.35 / fraction, 1, 5) });
    },
    destroy() {
      controller.abort();
      observer.disconnect();
      stage.remove();
    },
  };
}
