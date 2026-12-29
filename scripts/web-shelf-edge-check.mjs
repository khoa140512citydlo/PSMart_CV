// Run from the project root: node scripts/web-shelf-edge-check.mjs 8768
// QA server only. Generated flat PNGs exercise upload and zero detections.
// These fixtures are never counted as shelf images or detector evaluation evidence.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const port = Number(process.argv[2] || 8768);
assert.ok(Number.isInteger(port) && port > 0 && port < 65536, 'Invalid port');
const base = 'http://127.0.0.1:' + port;
const root = fileURLToPath(new URL('../', import.meta.url));
const prefix = 'QA-' + randomBytes(4).toString('hex').toUpperCase();
const codes = [prefix + '-A', prefix + '-B', prefix + '-A'];
const api = '/api/inspections';

async function load(route) {
  const r = await fetch(base + route, {redirect: 'error', signal: AbortSignal.timeout(10000)});
  assert.equal(r.status, 200, 'Read failed for ' + route);
  return r.json();
}

async function owned() {
  const db = await load(api);
  assert.equal(db.qa, true, 'Refusing to run outside an isolated --qa-dir server.');
  return db.items.filter(row => codes.includes(row.shelf_code));
}

assert.equal((await owned()).length, 0, 'Shelf ID collision');
const dir = path.resolve(root, 'outputs/web_demo/shelf_monitor');
const temp = path.resolve(root, '.cache/tmp');
await mkdir(dir, {recursive: true});
await mkdir(temp, {recursive: true});
const output = await mkdtemp(path.join(dir, new Date().toISOString().replace(/\D/g,'') + '-edge-'));
console.log(output);
const profile = await mkdtemp(path.join(temp, 'chrome-shelf-'));
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-gpu',
  '--disable-background-networking', '--disable-sync', '--disable-extensions',
  '--remote-debugging-port=0', '--user-data-dir=' + profile,
  '--disk-cache-dir=' + path.join(profile, 'cache'), 'about:blank'
], {windowsHide: true, stdio: 'ignore', cwd: root, env: {...process.env, TEMP: temp, TMP: temp}});
let startFailure;
chrome.on('error', error => {startFailure = error;});

async function until(fn, label, timeout = 12000) {
  const deadline = Date.now() + timeout;
  let last;
  do {
    if (startFailure) throw startFailure;
    if (chrome.exitCode !== null) throw Error('Chrome exited prematurely');
    try {
      const value = await fn();
      if (value) return value;
    } catch (e) {
      if (e.code !== 'ENOENT' && !/context.*destroyed|Cannot find context/i.test(e.message)) throw e;
      last = e;
    }
    await pause(100);
  } while (Date.now() < deadline);
  throw Error('Timeout waiting for ' + label + (last ? ': ' + last.message : ''));
}

const log = {codes, fixtures:[], detections:[], messages:[], exceptions:[], checks:[]};
function passed(name) {
  log.checks.push(name);
  console.log(name);
}

let ws, screenshot;
try {
  const debug = await until(async () => (await readFile(path.join(profile, 'DevToolsActivePort'), 'utf8')).trim().split(/\s+/)[0], 'Chrome');
  const tabs = await (await fetch('http://127.0.0.1:' + debug + '/json/list')).json();
  ws = new WebSocket(tabs.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, {once: true});
    ws.addEventListener('error', reject, {once: true});
  });
  const replies = new Map();
  let seq = 0;
  ws.addEventListener('message', ({data}) => {
    const e = JSON.parse(data);
    if (e.method === 'Runtime.exceptionThrown') {
      const info = e.params.exceptionDetails;
      log.exceptions.push(info.exception?.description || info.text);
      console.error(log.exceptions.at(-1));
    }
    if (e.method === 'Network.requestWillBeSent') {
      const url = new URL(e.params.request.url);
      if (url.pathname.endsWith('/api/detect')) log.detections.push(url.pathname + url.search);
    }
    if (e.id && replies.has(e.id)) {
      replies.get(e.id)(e);
      replies.delete(e.id);
    }
  });
  const cdp = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq;
    const timer = setTimeout(() => reject(Error('CDP timeout: ' + method)), 30000);
    replies.set(id, e => {
      clearTimeout(timer);
      if (e.error) reject(Error(e.error.message));
      else resolve(e.result);
    });
    ws.send(JSON.stringify({id, method, params}));
  });
  const run = async (fn, ...args) => {
    const expression = '(' + fn.toString() + ')(...' + JSON.stringify(args) + ')';
    const e = await cdp('Runtime.evaluate', {expression, returnByValue:true, awaitPromise:true});
    if (e.exceptionDetails) throw Error(e.exceptionDetails.exception?.description || e.exceptionDetails.text);
    return e.result.value;
  };
  screenshot = async filename => {
    const shot = await cdp('Page.captureScreenshot', {format:'png'});
    await writeFile(path.join(output, filename + '.png'), Buffer.from(shot.data, 'base64'));
  };
  for (const name of ['Runtime','Network','Page']) await cdp(name + '.enable');

  // Observe the actual detector responses. Discard image bytes and temporary save tokens.
  // Print the real document via CDP instead of opening a native Windows print dialog.
  await cdp('Page.addScriptToEvaluateOnNewDocument', {source: '(' + (() => {
    window.print = () => {window.qaDidPrint = true;};
    const real = window.fetch.bind(window);
    window.fetch = async (...args) => {
      const response = await real(...args);
      if (response.ok && new URL(response.url).pathname.endsWith('/api/detect')) {
        const {model_id, threshold, training_version, detections} = await response.clone().json();
        window.qaResult = {model_id, threshold, training_version, detections};
      }
      return response;
    };
    window.qaEl = sel => Array.from(document.querySelectorAll(sel)).find(el =>
      el.getClientRects().length && getComputedStyle(el).visibility === 'visible' &&
      !el.closest('[hidden], [inert], dialog:not([open])'));
  }).toString() + ')()'});

  const visible = sel => run(s => !!window.qaEl?.(s), sel);
  const wait = sel => until(() => visible(sel), sel);
  const click = async sel => {
    await until(() => run(s => {
      const el = window.qaEl?.(s);
      return el && !el.disabled && el.getAttribute('aria-disabled') !== 'true';
    }, sel), 'enabled ' + sel);
    await run(s => {
      const button = qaEl(s);
      button.scrollIntoView({block:'nearest', inline:'nearest', behavior:'instant'});
      button.click();
    }, sel);
  };
  const fill = async (sel, value) => {
    await wait(sel);
    await run((s, v) => {
      const el = qaEl(s);
      el.focus();
      el.value = v;
      el.dispatchEvent(new Event('input', {bubbles:true}));
      el.dispatchEvent(new Event('change', {bubbles:true}));
    }, sel, value);
  };
  const resize = async (width, height) => {
    await cdp('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
    await pause(220);
  };
  const settle = () => run(async () => {
    await document.fonts.ready;
    await Promise.all(Array.from(document.images)
      .filter(im => im.getClientRects().length && im.loading !== 'lazy')
      .map(im => im.decode().catch(() => {})));
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  });

  const record = id => '[data-record="' + id + '"]';
  const pair = id => '[data-pair="' + id + '"]';
  const detail = id => '#history-detail[data-id="' + id + '"]';
  const uri = id => api + '/' + encodeURIComponent(id);
  const upload = (name, kind, fill) => run(async (name, kind, fill) => {
    const input = document.querySelector('#photo-input');
    const transfer = new DataTransfer();
    let bytes = 'intentionally invalid test image';
    if (kind === 'image/png') {
      const canvas = document.createElement('canvas');
      canvas.width = 640;
      canvas.height = 480;
      const context = canvas.getContext('2d');
      context.fillStyle = fill;
      context.fillRect(0, 0, canvas.width, canvas.height);
      bytes = await new Promise(resolve => canvas.toBlob(resolve, kind));
    }
    transfer.items.add(new File([bytes], name, {type:kind}));
    window.qaResult = null;
    input.files = transfer.files;
    input.dispatchEvent(new Event('change', {bubbles:true}));
  }, name, kind, fill);

  await resize(1440, 900);
  await cdp('Page.navigate', {url:base + '/?training=v31#kiem-tra'});
  await until(() => run(() => window.qaResult?.model_id === 'yolo11n' &&
    document.querySelector('#busy')?.hidden), 'initial sample', 60000);

  const initial = log.detections.length;
  for (const [file, type] of [['broken.jpg','image/jpeg'], ['unsupported.heic','image/heic']]) {
    await upload(file, type);
    await wait('#notification');
    const message = await run(() => qaEl('#notification').innerText);
    assert.equal(await run(() => qaEl('#save-inspection').disabled),true);
    assert.match(message, /định dạng|đọc được ảnh|không thể|không hợp lệ|hỗ trợ/i);
    assert.match(message, /JPG|PNG|WebP/i);
    log.messages.push({file, message});
    await screenshot('invalid-' + file.split('.')[1]);
    await click('#notification button');
    await until(async () => !await visible('#notification'), 'notification dismissal');
  }
  assert.equal(log.detections.length, initial);
  assert.equal((await owned()).length, 0);
  passed('Corrupt JPEG and unsupported HEIC MIME rejected before inference');

  const colors = ['#e7e7e7', '#ffffff', '#19272b', '#355857', '#858585', '#000000'];
  async function saveBlank(index) {
    const code = codes[index];
    let empty;
    while (colors.length) {
      const color = colors.shift();
      const filename = 'QA-' + color.slice(1) + '.png';
      await upload(filename, 'image/png', color);
      const result = await until(() => run(name => {
        if (qaEl('#file-name')?.textContent !== name || !document.querySelector('#busy').hidden) return null;
        return window.qaResult;
      }, filename), 'real detector on ' + filename, 60000);
      log.fixtures.push({filename, model:result.model_id, threshold:result.threshold,
        count:result.detections.length});
      if (result.detections.length === 0) {empty = result; break;}
    }
    assert.ok(empty, 'No flat image yielded a real zero-box result');
    await until(() => run(() => /Chưa phát hiện/.test(qaEl('#inspection').innerText)), 'zero-box message');
    assert.equal((await owned()).length, index);
    if (index === 0) {
      await settle();
      await screenshot('no-detections');
    }
    const before = log.detections.length;
    const ids=new Set((await owned()).map(r=>r.id));
    await click('#save-inspection');
    await wait('#save-dialog[open]');
    await fill('#shelf-code', code);
    await fill('#inspection-note', 'Ảnh trơn kiểm thử giao diện, không phải dữ liệu kệ hàng.');
    assert.equal((await owned()).length, index);
    await click('#save-confirm');
    await wait('#open-saved');
    const records = await owned();
    assert.equal(records.length, index + 1);
    const item = records.find(row => !ids.has(row.id) && row.shelf_code === code);
    assert.ok(item && item.id);
    const saved = await load(uri(item.id));
    assert.equal(saved.shelf_code, code);
    assert.equal(saved.model_id, empty.model_id);
    assert.equal(saved.threshold, empty.threshold);
    assert.equal(saved.sample_id, null);
    assert.equal(saved.width, 640);
    assert.equal(saved.height, 480);
    assert.deepEqual(saved.detections, []);
    assert.deepEqual(saved.reviews, {});
    assert.deepEqual(['G1','G2','G3','flag','reject'].map(k => item.counts[k]), [0,0,0,0,0]);
    assert.equal(log.detections.length, before);
    return item.id;
  }

  const history = async id => {
    if (!await visible('#history-search')) await click('nav a[href="#lich-su"]');
    await wait('#history-search');
    await click('[data-source="upload"]');
    await fill('#history-search', prefix);
    await wait(record(id));
  };
  const blocked = async label => {
    const reason = await until(() => run(() => {
      const btn = document.querySelector('#compare-records');
      if (!btn || !(btn.disabled || btn.getAttribute('aria-disabled') === 'true')) return false;
      return qaEl('#pair-tip')?.innerText.trim();
    }), 'disabled comparison and hint on ' + label);
    assert.equal(await visible('#history-pair'), false);
    log.messages.push({label, reason});
    await screenshot(label);
    return reason;
  };

  const a = await saveBlank(0);
  await click('#open-saved');
  await wait(detail(a));
  await settle();
  await screenshot('empty-detail');
  await click('#print-inspection');
  await until(() => run(() => !!window.qaDidPrint), 'print action for zero detections');
  await cdp('Emulation.setEmulatedMedia', {media:'print'});
  await settle();
  const printText = await run(() => document.body.innerText);
  assert.ok(printText.includes(codes[0]) && printText.includes('G1'));
  assert.doesNotMatch(printText, /NaN|undefined|\bnull\b/);
  assert.equal(await visible('nav a[href="#kiem-tra"]'), false);
  await screenshot('empty-print');
  const {data} = await cdp('Page.printToPDF', {
    printBackground:true, displayHeaderFooter:false, preferCSSPageSize:true,
    paperWidth:210/25.4, paperHeight:297/25.4
  });
  const pdf = Buffer.from(data, 'base64');
  assert.equal(pdf.toString('ascii', 0, 5), '%PDF-');
  assert.ok(pdf.length > 5000);
  await writeFile(path.join(output, 'zero-detections.pdf'), pdf);
  log.pdfBytes = pdf.length;
  await cdp('Emulation.setEmulatedMedia', {media:''});
  passed('Real blank PNG, zero detections, saved snapshot and A4 PDF');

  await history(a);
  await click(pair(a));
  await blocked('single-selection');
  await click(pair(a));
  await blocked('same-record-toggle');
  passed('No comparison with one or repeated record');

  await click('nav a[href="#kiem-tra"]');
  await wait('#inspection');
  const b = await saveBlank(1);
  await history(a);
  await wait(pair(b));
  await click(pair(a));
  const peerEnabled = await run(s => {
    const el = qaEl(s);
    return el && !el.disabled && el.getAttribute('aria-disabled') !== 'true';
  }, pair(b));
  if (peerEnabled) await click(pair(b));
  const mismatch = await blocked('different-shelves');
  assert.match(mismatch, /kệ/i);
  passed('Mismatched shelf codes cannot open a pair');

  await click('nav a[href="#kiem-tra"]');
  await wait('#inspection');
  const c = await saveBlank(2);
  const first = await load(uri(a)), later = await load(uri(c));
  assert.notEqual(first.image_sha256,later.image_sha256);
  assert.ok(first.inspected_at < later.inspected_at);
  const beforePair = log.detections.length;
  await history(c);
  await click(pair(c));
  await click(pair(a));
  await click('#compare-records');
  await wait('#history-pair');
  await settle();
  assert.equal(await visible('.pair-warning'),false);
  const snapshots = await run(()=>[0,1].map(i=>{
    const p=document.getElementById('snapshot-'+i);
    return [p.querySelector('img').getAttribute('src'),p.querySelector('time').dateTime];
  }));
  assert.deepEqual(snapshots,[[uri(a)+'/image',first.inspected_at],[uri(c)+'/image',later.inspected_at]]);
  await resize(390,844);
  assert.ok(await visible('#snapshot-0'));
  assert.equal(await visible('#snapshot-1'),false);
  await click('[data-side-index="1"]');
  await wait('#snapshot-1');
  assert.equal(await visible('#snapshot-0'),false);
  await settle();
  await screenshot('mobile-later');
  await click('[data-side-index="0"]');
  await wait('#snapshot-0');
  assert.equal(await visible('#snapshot-1'),false);
  await resize(1440,900);
  assert.ok(await visible('#snapshot-1'));
  assert.equal(log.detections.length,beforePair);
  passed('Two distinct test files, chronological order, mobile switching without new inference');
  for (const [index,id] of [a,b,c].entries()) {
    await history(id);
    await click(record(id));
    await wait(detail(id));
    const expected = codes[index];
    assert.ok(await run((s, code) => qaEl(s).innerText.includes(code), detail(id), expected));
    assert.ok((await owned()).some(row => row.id === id && row.shelf_code === expected));
    await click('#delete-inspection');
    await wait('#delete-confirm');
    assert.equal((await load(uri(id))).shelf_code, expected);
    await click('#delete-confirm');
    await until(async () => !(await owned()).some(row => row.id === id), 'record deleted');
    for (const route of [uri(id), uri(id) + '/image']) {
      assert.equal((await fetch(base + route, {redirect:'error'})).status, 404);
    }
    await wait('#history-search');
  }
  assert.equal((await owned()).length, 0);
  assert.deepEqual(log.exceptions, []);
  passed('Deleted only the three generated QA records and their images');
  log.success = true;
} catch (e) {
  log.failure = String(e);
  if (ws?.readyState === WebSocket.OPEN && screenshot) await screenshot('failure').catch(() => {});
  throw e;
} finally {
  if (ws?.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({id:999999,method:'Browser.close'}));
    await pause(400);
  }
  if (chrome.exitCode === null) chrome.kill();
  await writeFile(path.join(output, 'audit.json'), JSON.stringify(log,null,2));
}
