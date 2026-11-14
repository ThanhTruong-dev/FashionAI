// Real-browser QA for Recommendation Review V3.1 (batch) via Chrome DevTools Protocol.
// Uses the ?qa=1 storage key so the user's real review progress is never touched.
const { spawn } = require('node:child_process');
const fs = require('node:fs'); const path = require('node:path'); const os = require('node:os');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const URL_ = 'http://127.0.0.1:8793/index.html?qa=1';
const PORT = 9337;
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'fai-review-qa-'));
const dl = path.join(tmp, 'downloads'); fs.mkdirSync(dl);
const results = []; const errors = [];
const sleep = ms => new Promise(r => setTimeout(r, ms));
function check(name, ok, detail = '') { results.push({ name, ok: !!ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name} ${detail}`); }

(async () => {
  const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${path.join(tmp, 'profile')}`,
    '--no-first-run', '--no-default-browser-check', '--window-size=1400,1000', 'about:blank'], { stdio: 'ignore' });
  let target;
  for (let i = 0; i < 50 && !target; i++) { await sleep(200); try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find(t => t.type === 'page'); } catch {} }
  const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let seq = 0; const pending = new Map(); const listeners = [];
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } else listeners.forEach(f => f(d)); };
  const send = (method, params = {}) => new Promise(r => { const id = ++seq; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
  const ev = async expr => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result?.exceptionDetails) throw Error(JSON.stringify(r.result.exceptionDetails)); return r.result?.result?.value; };
  listeners.push(d => {
    if (d.method === 'Runtime.exceptionThrown') errors.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
    if (d.method === 'Runtime.consoleAPICalled' && d.params.type === 'error') errors.push(d.params.args.map(a => a.value || a.description).join(' '));
  });
  await send('Runtime.enable'); await send('Page.enable'); await send('DOM.enable');
  await send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: dl, eventsEnabled: true });
  const load = async () => { await send('Page.navigate', { url: URL_ }); for (let i = 0; i < 150; i++) { await sleep(200); if (await ev("document.body?.dataset.appReady||''")) return; } throw Error('app not ready'); };
  const stat = name => ev(`[...document.querySelectorAll('.stat')].find(s=>s.querySelector('span').textContent===${JSON.stringify(name)})?.querySelector('b').textContent`);
  const click = sel => ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});if(!e)return 'missing';if(e.disabled)return 'disabled';e.click();return 'ok';})()`);

  await load();
  await ev("localStorage.removeItem(Object.keys(localStorage).find(k=>k.endsWith('_batch_qa'))||'x')");
  await load();
  check('Trang tải xong, không lỗi khởi động', (await ev("document.getElementById('bootError').hidden")) === true);
  check('Hiển thị 12 thẻ trang đầu', (await ev("document.querySelectorAll('#cards .card').length")) === 12);
  check('Trước khi chạy AI: nút nhãn bị khóa có chủ đích', (await ev("document.querySelector('.choice').disabled")) === true);
  check('Ảnh sản phẩm thật được nhúng', (await ev("document.querySelectorAll('#cards img[data-photo]').length")) > 0);

  const t0 = Date.now(); await click('#runAll');
  for (let i = 0; i < 50 && (await stat('AI đã đánh giá')) !== '395'; i++) await sleep(100);
  check('Nút "AI đánh giá tất cả 395 mẫu" phản hồi', (await stat('AI đã đánh giá')) === '395', `${Date.now() - t0} ms`);
  check('Chưa đánh giá = 0', (await stat('Chưa đánh giá')) === '0');
  check('Thẻ hiện nhãn AI + lý do', /AI đề xuất:/.test(await ev("document.querySelector('.ai-section').textContent")));
  check('Nhãn AI đánh dấu ai_suggested (nhãn yếu)', /ai_suggested/.test(await ev("document.querySelector('.source-note').textContent")));
  check('Nút chạy được bật lại sau khi xong', (await ev("document.getElementById('runAll').disabled")) === false);

  // Correct one label (pick a non-selected choice on card 1).
  const sid = await ev("document.querySelector('.card').dataset.sample");
  await ev("document.querySelector('.card .choice:not(.selected)').click()");
  check('Sửa 1 nhãn → "Tôi đã sửa" = 1', (await stat('Tôi đã sửa')) === '1');
  check('Nhãn sửa có nguồn human_corrected_after_ai', /human_corrected_after_ai/.test(await ev(`document.querySelector('[data-sample="${sid}"] .source-note').textContent`)));
  check('Ô lý do sửa được mở', (await ev(`document.querySelector('[data-sample="${sid}"] textarea').disabled`)) === false);
  await ev(`(()=>{const t=document.querySelector('[data-sample="${sid}"] textarea');t.value='Ghi chú QA';t.dispatchEvent(new Event('change',{bubbles:true}));})()`);
  check('Lưu ghi chú tùy chọn', /ghi chú/.test(await ev("document.getElementById('message').textContent")));

  // Exclude + undo.
  await ev("document.querySelector('.card button[data-action=exclude]').click()");
  check('Hộp thoại loại sản phẩm mở', (await ev("document.getElementById('excludeDialog').open")) === true);
  await click('#excludeDialog [data-exclude=blurred]');
  check('Loại sản phẩm → "Sản phẩm đã loại" = 1', (await stat('Sản phẩm đã loại')) === '1');
  check('Thẻ bị loại được đánh dấu', (await ev("document.querySelectorAll('.card.excluded').length")) >= 1);
  check('Nút hoàn tác loại gần nhất được bật', (await ev("document.getElementById('undoExclude').disabled")) === false);
  await click('#undoExclude');
  check('Hoàn tác loại → 0, nhãn sửa còn nguyên', (await stat('Sản phẩm đã loại')) === '0' && (await stat('Tôi đã sửa')) === '1');
  await ev("document.querySelector('.card button[data-action=exclude]').click()"); await click('#cancelExclude');
  check('Nút Hủy đóng hộp thoại loại', (await ev("document.getElementById('excludeDialog').open")) === false);
  await ev("document.querySelector('.card button[data-action=exclude]').click()"); await click('#excludeDialog [data-exclude=cropped]');
  await click('.card button[data-action=restore]');
  check('Nút "Hoàn tác loại" trên thẻ phản hồi', (await stat('Sản phẩm đã loại')) === '0');

  // Paging / filters.
  await click('#nextPage'); check('Trang tiếp', /^2 \//.test(await ev("document.getElementById('pageInfo').textContent")));
  await click('#prevPage'); check('Trang trước', /^1 \//.test(await ev("document.getElementById('pageInfo').textContent")));
  await ev("(()=>{const f=document.getElementById('filter');f.value='corrected';f.dispatchEvent(new Event('input'));})()");
  check('Lọc "Tôi đã sửa" = 1 thẻ', (await ev("document.querySelectorAll('#cards .card').length")) === 1);
  await ev("(()=>{const f=document.getElementById('filter');f.value='all';f.dispatchEvent(new Event('input'));})()");

  // Full image dialog.
  await click('.card button[data-action=full]');
  check('Xem ảnh gốc mở hộp thoại', (await ev("document.getElementById('imageDialog').open")) === true);
  await click('#zoomImage'); check('Phóng 100% pixel', (await ev("document.getElementById('imageScroll').classList.contains('native')")) === true);
  await click('#closeImage'); check('Đóng ảnh', (await ev("document.getElementById('imageDialog').open")) === false);

  // Export JSON + CSV.
  for (const kind of ['JSON', 'CSV']) {
    await click('#export' + kind);
    check(`Xuất ${kind}: hộp cảnh báo nhãn AI chưa xác minh`, /AI đề xuất chưa được người xác minh/.test(await ev("document.getElementById('exportWarning').textContent")));
    await click('#confirmExport');
    let file; for (let i = 0; i < 40 && !file; i++) { await sleep(150); file = fs.readdirSync(dl).find(f => f.toLowerCase().endsWith('.' + kind.toLowerCase()) && !f.endsWith('.crdownload')); }
    check(`Tải file ${kind}`, !!file, file || '');
  }
  const jsonFile = path.join(dl, fs.readdirSync(dl).find(f => f.endsWith('.json')));
  const csvFile = path.join(dl, fs.readdirSync(dl).find(f => f.endsWith('.csv')));
  const exported = JSON.parse(fs.readFileSync(jsonFile, 'utf8'));
  check('JSON có 395 dòng, 0 human_verified', exported.labels.length === 395 && exported.labels.every(l => l.human_verified === false));
  check('JSON: 394 ai_suggested + 1 human_corrected_after_ai',
    exported.labels.filter(l => l.label_source === 'ai_suggested').length === 394 && exported.labels.filter(l => l.label_source === 'human_corrected_after_ai').length === 1);

  // Auto-save across reload.
  await load();
  check('Tự lưu: tải lại vẫn còn 395 AI + 1 nhãn sửa', (await stat('AI đã đánh giá')) === '395' && (await stat('Tôi đã sửa')) === '1');

  // Import CSV into an empty QA state.
  await ev("localStorage.clear()");
  await load();
  check('Trạng thái QA rỗng sau khi xóa', (await stat('AI đã đánh giá')) === '0');
  const doc = await send('DOM.getDocument'); const node = await send('DOM.querySelector', { nodeId: doc.result.root.nodeId, selector: '#importFile' });
  await send('DOM.setFileInputFiles', { nodeId: node.result.nodeId, files: [csvFile] });
  for (let i = 0; i < 40 && (await stat('AI đã đánh giá')) !== '395'; i++) await sleep(150);
  check('Nhập CSV khôi phục 395 AI + 1 nhãn sửa', (await stat('AI đã đánh giá')) === '395' && (await stat('Tôi đã sửa')) === '1', await ev("document.getElementById('message').textContent"));
  await ev("localStorage.clear()");
  await load();
  const node2 = await send('DOM.querySelector', { nodeId: (await send('DOM.getDocument')).result.root.nodeId, selector: '#importFile' });
  await send('DOM.setFileInputFiles', { nodeId: node2.result.nodeId, files: [jsonFile] });
  for (let i = 0; i < 40 && (await stat('AI đã đánh giá')) !== '395'; i++) await sleep(150);
  check('Nhập JSON khôi phục 395 AI + 1 nhãn sửa', (await stat('AI đã đánh giá')) === '395' && (await stat('Tôi đã sửa')) === '1');

  // Screenshot for the report.
  await ev("window.scrollTo(0,0)");
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  const shotPath = process.argv[2]; if (shotPath) fs.writeFileSync(shotPath, Buffer.from(shot.result.data, 'base64'));
  await ev("document.getElementById('cards').scrollIntoView()");
  const shot2 = await send('Page.captureScreenshot', { format: 'png' });
  if (process.argv[3]) fs.writeFileSync(process.argv[3], Buffer.from(shot2.result.data, 'base64'));

  check('Không có lỗi JavaScript/console trong phiên', errors.length === 0, errors.join(' | '));
  await ev("localStorage.removeItem(Object.keys(localStorage).find(k=>k.endsWith('_batch_qa')))");
  ws.close(); chrome.kill();
  const out = { at: new Date().toISOString(), url: URL_, passed: results.filter(r => r.ok).length, failed: results.filter(r => !r.ok).length, results, errors };
  fs.writeFileSync(path.join(__dirname, 'browser-qa-results.json'), JSON.stringify(out, null, 2));
  console.log(`\nTOTAL ${out.passed} pass / ${out.failed} fail`);
  process.exit(out.failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
