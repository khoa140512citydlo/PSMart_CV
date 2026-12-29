// Run from the project root: node scripts/web-shelf-monitor-check.mjs 8768
// Use a dedicated instance started with --qa-dir NAME. No production writes.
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
const shelf = 'QA-' + randomBytes(4).toString('hex').toUpperCase();
const api = '/api/inspections';

async function load(route) {
  const r = await fetch(base + route, {redirect: 'error', signal: AbortSignal.timeout(10000)});
  assert.equal(r.status, 200, 'Read failed for ' + route);
  return r.json();
}

async function owned() {
  const db = await load(api);
  assert.equal(db.qa, true, 'Refusing to run outside an isolated --qa-dir server.');
  return db.items.filter(row => row.shelf_code === shelf);
}

assert.equal((await owned()).length, 0, 'Shelf ID collision');
const dir = path.resolve(root, 'outputs/web_demo/shelf_monitor');
const temp = path.resolve(root, '.cache/tmp');
await mkdir(dir, {recursive: true});
await mkdir(temp, {recursive: true});
const output = await mkdtemp(path.join(dir, new Date().toISOString().replace(/\D/g,'') + '-history-'));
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

const log = {shelf, sample: 'P087', models: [], detections: [], layouts: [], exceptions: [], checks: []};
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
  const click = async (sel, twice = false) => {
    await until(() => run(s => {
      const el = window.qaEl?.(s);
      return el && !el.disabled && el.getAttribute('aria-disabled') !== 'true';
    }, sel), 'enabled ' + sel);
    await run((s, twice) => {
      const button = qaEl(s);
      button.scrollIntoView({block:'nearest', inline:'nearest', behavior:'instant'});
      button.click();
      if (twice) button.click();
    }, sel, twice);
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
  const matches = async (sel, part) => until(() => run((s, text) =>
    window.qaEl?.(s)?.innerText.includes(text), sel, part), sel + ' text ' + part);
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
  const capture = async section => {
    for (const [width,height] of [[1440,900],[1366,768],[390,844]]) {
      await resize(width, height);
      await run(() => window.scrollTo({top:0,behavior:'instant'}));
      await settle();
      const stats = await run(() => {
        const doc = document.documentElement;
        const focus = document.activeElement;
        return {viewport:doc.clientWidth, scrollWidth:doc.scrollWidth, height:doc.scrollHeight,
          focus:focus.id || focus.tagName, broken:Array.from(document.images)
            .filter(im => im.loading !== 'lazy' && im.getClientRects().length && im.complete && !im.naturalWidth).length};
      });
      log.layouts.push({section, width, height, ...stats});
      await screenshot(width + '-' + section);
      assert.ok(stats.scrollWidth <= stats.viewport + 1, section + ' overflows at ' + width);
      assert.equal(stats.broken, 0, 'Broken image on ' + section);
    }
    await resize(1440,900);
  };

  const detection = async model => {
    await until(() => run(id => window.qaResult?.model_id === id &&
      document.querySelector('#detector').value === id &&
      document.querySelector('#busy')?.hidden && qaEl('#save-inspection')?.disabled === false,
      model), 'completed detection ' + model, 60000);
    await matches('#file-name', log.sample);
    return run(() => window.qaResult);
  };
  const record = id => '[data-record="' + id + '"]';
  const pair = id => '[data-pair="' + id + '"]';
  const detail = id => '#history-detail[data-id="' + id + '"]';
  const uri = id => api + '/' + encodeURIComponent(id);
  const inspectHistory = async id => {
    if (!await visible('#history-search')) await click('nav a[href="#lich-su"]');
    await wait('#history-search');
    await click('[data-source="sample"]');
    await fill('#history-search', shelf);
    await wait(record(id));
  };
  const save = async (prediction, reviewed, prior) => {
    const note = 'Kiểm thử ' + log.sample + ' · <b>kệ</b> & ảnh minh họa';
    const before = log.detections.length;
    await click('#save-inspection');
    await wait('#save-dialog[open]');
    await fill('#shelf-code', shelf);
    await fill('#inspection-note', note);
    if (!prior) await screenshot('save-dialog');
    assert.equal((await owned()).length, prior);
    await click('#save-confirm', true);
    await wait('#open-saved');
    await until(() => run(() => !qaEl('#save-dialog[open]')), 'save dialog closes');
    const entries = await owned();
    assert.equal(entries.length, prior + 1, 'A double click must save exactly once');
    const item = entries.find(e => e.model_id === prediction.model_id);
    assert.ok(item && item.id);
    const saved = await load(uri(item.id));
    assert.equal(saved.shelf_code, shelf);
    assert.equal(saved.note, note);
    assert.equal(saved.threshold, prediction.threshold);
    assert.equal(saved.training_version, prediction.training_version);
    assert.equal(saved.model_id, prediction.model_id);
    assert.equal(saved.sample_id, log.sample);
    assert.ok(Number.isFinite(Date.parse(saved.created_at)));
    const minimal = rows => rows.map(r => [r.id, r.class_id, r.box, r.confidence]);
    assert.deepEqual(minimal(saved.detections), minimal(prediction.detections));
    if (reviewed) assert.equal(saved.reviews[String(reviewed)], 'flag');
    assert.equal(log.detections.length, before, 'Saving must not rerun inference');
    log.models.push({model:item.model_id, count:saved.detections.length, threshold:item.threshold});
    return saved;
  };

  await resize(1440,900);
  await cdp('Page.navigate', {url:base + '/?training=v31#kiem-tra'});
  const first = await detection('yolo11n');
  assert.equal(first.training_version, 'V3.1');
  assert.equal((await owned()).length, 0);
  await capture('inspection');
  await click('#save-inspection');
  await wait('#save-dialog[open]');
  await fill('#shelf-code', shelf);
  await click('#save-cancel');
  await until(() => run(() => !qaEl('#save-dialog[open]')), 'save cancelled');
  assert.equal((await owned()).length, 0);
  passed('P087 detection, responsive layouts and cancellation');

  const g1 = first.detections.find(d => d.class_id === 0);
  assert.ok(g1, 'P087 should contain a reviewable G1');
  await click('.detection[data-id="' + g1.id + '"]');
  await click('#flag');
  await matches('#progress', 'Cần kiểm tra 1');
  if (await visible('#inspection [data-group="0"]')) await click('#inspection [data-group="0"]');
  const a = await save(first, g1.id, 0);
  await click('#open-saved');
  await wait(detail(a.id));
  await matches(detail(a.id), shelf);
  await matches(detail(a.id), '<b>kệ</b>');
  passed('Double submit, G1 review, literal note and full detector snapshot');

  const beforeHistory = log.detections.length;
  const generation = await run(() => performance.timeOrigin);
  await cdp('Page.reload', {ignoreCache:true});
  await until(() => run(previous => performance.timeOrigin !== previous &&
    document.readyState === 'complete' && (qaEl('#history-detail') || qaEl('#history-search')) != null, generation),
    'history after reload', 25000);
  if (!await visible(detail(a.id))) {
    await inspectHistory(a.id);
    await click(record(a.id));
  }
  await wait(detail(a.id));
  await matches(detail(a.id), '<b>kệ</b>');
  await capture('detail');
  assert.equal(log.detections.length, beforeHistory, 'History triggered inference after reload');
  passed('Saved detail survives reload without detector requests');

  await click('#print-inspection');
  await until(() => run(() => !!window.qaDidPrint), 'print action');
  await cdp('Emulation.setEmulatedMedia', {media:'print'});
  await settle();
  const printText = await run(() => document.body.innerText);
  assert.ok(printText.includes(shelf) && printText.includes('G1'), 'Missing shelf or class in print');
  assert.ok(!await visible('nav a[href="#kiem-tra"]'), 'Page navigation on the print sheet');
  await screenshot('print-preview');
  const {data} = await cdp('Page.printToPDF', {
    printBackground:true, displayHeaderFooter:false, preferCSSPageSize:true,
    paperWidth:210/25.4, paperHeight:297/25.4
  });
  const pdf = Buffer.from(data, 'base64');
  assert.ok(pdf.toString('ascii', 0, 5) === '%PDF-' && pdf.length > 5000, 'Invalid PDF');
  await writeFile(path.join(output, 'P087-inspection.pdf'), pdf);
  log.pdfBytes = pdf.length;
  await cdp('Emulation.setEmulatedMedia', {media:''});
  passed('Print button, print CSS and actual PDF output');

  await click('nav a[href="#kiem-tra"]');
  await wait('#inspection');
  await detection('yolo11n');
  await run(() => {
    const detector = document.querySelector('#detector');
    detector.value = 'yolo11s';
    detector.dispatchEvent(new Event('change', {bubbles:true}));
  });
  const second = await detection('yolo11s');
  const b = await save(second, null, 1);
  assert.notEqual(a.id, b.id);
  assert.ok(a.image_sha256 && a.image_sha256 === b.image_sha256, 'Expected identical source images');
  assert.equal(Object.values(b.reviews).includes('flag'), false, 'Review leaked between models');
  const beforePair = log.detections.length;
  await inspectHistory(b.id);
  await wait(record(a.id));
  await fill('#history-search', shelf + 'ZZ');
  await until(async () => !(await visible(record(b.id))), 'no matches');
  await fill('#history-search', shelf);
  await wait(record(b.id));
  await wait(record(a.id));
  await capture('history');
  await click(pair(b.id));
  await click(pair(a.id));
  await click('#compare-records');
  await wait('#history-pair');
  await wait('#history-pair .pair-warning');
  await settle();
  const warning = await run(() => Array.from(document.querySelectorAll('#history-pair .pair-warning'))
    .filter(e => e.getClientRects().length).map(e => e.innerText).join(' '));
  log.pairWarning = warning;
  assert.match(warning, /cùng (một )?(ảnh|tệp|hình)|trùng|giống nhau|cùng dùng|cùng sử dụng|cùng nguồn ảnh/i);
  assert.match(warning, /mô hình|cấu hình|ngưỡng/i);
  await capture('pair');
  assert.equal(log.detections.length, beforePair);
  passed('History search, two saved snapshots, duplicate-photo and model warnings');

  for (const item of [b,a]) {
    await inspectHistory(item.id);
    await click(record(item.id));
    await wait(detail(item.id));
    await matches(detail(item.id), shelf);
    if (item.id === b.id) {
      await click('#delete-inspection');
      await wait('#delete-cancel');
      await screenshot('confirm-removal');
      await click('#delete-cancel');
      assert.equal((await owned()).length, 2, 'Delete on cancel');
    }
    await wait(detail(item.id));
    assert.ok((await owned()).some(row => row.id === item.id));
    await click('#delete-inspection');
    await wait('#delete-confirm');
    assert.equal((await load(uri(item.id))).shelf_code, shelf);
    await click('#delete-confirm');
    await until(async () => !(await owned()).some(row => row.id === item.id), 'record deletion');
    for (const route of [uri(item.id), uri(item.id) + '/image']) {
      assert.equal((await fetch(base + route, {redirect:'error'})).status, 404);
    }
    await wait('#history-search');
  }
  assert.equal((await owned()).length, 0);
  assert.equal((await fetch(base + '/demo-samples/P087.jpg')).status, 200);
  passed('Cancel and confirm deletion, only own QA snapshots, no source deletion');
  assert.deepEqual(log.exceptions, []);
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
