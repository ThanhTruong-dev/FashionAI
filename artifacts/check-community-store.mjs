import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import zlib from 'node:zlib';

const root = process.cwd(), base = 'http://localhost:5055/api/v1';
const id = crypto.randomUUID().replaceAll('-', ''), email = 'qa@fashionai.local', password = crypto.randomUUID();
let server, token, category, initialSettings, settingsChanged = false;
const productIds = [], lookIds = [];
const processes = [];
const env = { ...process.env, ASPNETCORE_ENVIRONMENT: 'Development', ASPNETCORE_URLS: 'http://localhost:5055', Frontend__Origin: 'http://localhost:3010', ConnectionStrings__DefaultConnection: 'Server=localhost;Database=EcommerceSellerStudio;Integrated Security=True;Encrypt=True;TrustServerCertificate=True', CatalogLogin__Email: email, CatalogLogin__Password: password };
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
function start(executable, args, name, overrides = {}) {
  const child = spawn(executable, args, { windowsHide: true, cwd: name === 'community-store-vite' ? path.join(root, 'frontend') : root, env: { ...env, ...overrides } });
  const log = fs.createWriteStream(path.join(root, 'artifacts', name + '.log'));
  child.stdout.pipe(log); child.stderr.pipe(log); processes.push(child); return child;
}
async function request(url, method = 'GET', body, auth = true, expected = 200) {
  const response = await fetch(base + url, { method, headers: { 'Content-Type': 'application/json', ...(auth && token ? { Authorization: `Bearer ${token}` } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) });
  const envelope = await response.json();
  assert.equal(response.status, expected, `${method} ${url}: ${response.status}, ${envelope.message}`);
  assert.equal(envelope.success, expected < 400);
  return envelope.data;
}
async function startApi() {
  server = start('dotnet', [path.join(root, 'backend/FashionAI.API/bin/CatalogMigration/net10.0/FashionAI.API.dll')], 'community-store-api');
  for (let i = 0; i < 60; i++) { try { if ((await fetch(base + '/health')).ok) return; } catch {} await delay(250); }
  throw new Error('API startup timed out');
}
async function stop(child) { if (child && child.exitCode === null && child.signalCode === null) { child.kill(); await Promise.race([new Promise(resolve => child.once('exit', resolve)), delay(4000)]); } }
async function login() { token = (await request('/auth/catalog-login', 'POST', { email, password }, false)).accessToken; }
function png() {
  function chunk(type, bytes) {
    const content = Buffer.concat([Buffer.from(type), bytes]); let crc = 0xffffffff;
    for (const value of content) { crc ^= value; for (let i = 0; i < 8; i++) crc = crc >>> 1 ^ (crc & 1 ? 0xedb88320 : 0); }
    const size = Buffer.alloc(4), sum = Buffer.alloc(4); size.writeUInt32BE(bytes.length); sum.writeUInt32BE((crc ^ 0xffffffff) >>> 0);
    return Buffer.concat([size, content, sum]);
  }
  const header = Buffer.alloc(13); header.writeUInt32BE(1, 0); header.writeUInt32BE(1, 4); header[8] = 8; header[9] = 6;
  return 'data:image/png;base64,' + Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]), chunk('IHDR', header), chunk('IDAT', zlib.deflateSync(Buffer.from([0,18,52,86,255]))), chunk('IEND', Buffer.alloc(0))]).toString('base64');
}

async function browserCheck(product, look) {
  start('C:/Program Files/nodejs/node.exe', [path.join(root, 'frontend/node_modules/vite/bin/vite.js'), '--host', 'localhost', '--port', '3010'], 'community-store-vite', { VITE_API_BASE_URL: base });
  const edge = start('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', ['--headless', '--disable-gpu', '--no-first-run', '--remote-debugging-port=9228', '--window-size=1440,1100', '--user-data-dir=' + path.join(root, 'artifacts/community-store-browser'), 'about:blank'], 'community-store-browser');
  for (let i = 0; i < 60; i++) { try { if ((await fetch('http://localhost:3010')).ok && (await fetch('http://localhost:9228/json/version')).ok) break; } catch {} await delay(250); }
  const target = await (await fetch('http://localhost:9228/json/new?about:blank', { method: 'PUT' })).json();
  const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(resolve => ws.addEventListener('open', resolve, { once: true }));
  let sequence = 0; const pending = new Map(), browserErrors = [];
  ws.addEventListener('message', event => { const message = JSON.parse(event.data); if (message.id) { const pair = pending.get(message.id); pending.delete(message.id); if (message.error) pair.reject(new Error(message.error.message)); else pair.resolve(message.result); } else if (message.method === 'Runtime.exceptionThrown') browserErrors.push(message.params.exceptionDetails.text); });
  const send = (method, params = {}) => new Promise((resolve, reject) => { const commandId = ++sequence; pending.set(commandId, { resolve, reject }); ws.send(JSON.stringify({ id: commandId, method, params })); });
  const evaluate = async expression => { const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text); return result.result.value; };
  const wait = async expression => { for (let i = 0; i < 80; i++) { if (await evaluate(expression)) return; await delay(150); } throw new Error('Browser condition timed out: ' + expression.slice(0, 150)); };
  const navigate = async url => { await send('Page.navigate', { url: 'http://localhost:3010' + url }); };
  const screenshot = async name => { await delay(800); const { data } = await send('Page.captureScreenshot', { captureBeyondViewport: true, format: 'png' }); fs.writeFileSync(path.join(root, 'artifacts', name + '.png'), Buffer.from(data, 'base64')); };
  const setValue = (selector, value) => evaluate(`(()=>{const input=document.querySelector(${JSON.stringify(selector)});const setter=Object.getOwnPropertyDescriptor(input.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype,'value').set;setter.call(input,${JSON.stringify(String(value))});input.dispatchEvent(new Event(input.tagName==='SELECT'?'change':'input',{bubbles:true}));})()`);
  try {
    await send('Page.enable'); await send('Runtime.enable');
    await navigate('/community/catalog'); await wait(`Array.from(document.querySelectorAll('h3')).some(e=>e.textContent===${JSON.stringify(product.name)})`);
    await evaluate(`Array.from(document.querySelectorAll('h3')).find(e=>e.textContent===${JSON.stringify(product.name)}).closest('article').querySelector('button').click()`);
    await wait(`!!document.querySelector('dialog[open]')`);
    assert(await evaluate(`Array.from(document.querySelectorAll('dialog a')).some(a=>a.href===${JSON.stringify(product.storeUrl)}&&a.target==='_blank'&&a.rel.includes('noopener'))`));
    await screenshot('community-product-detail');
    await evaluate(`document.querySelector('dialog button[aria-label="Đóng chi tiết"]').click()`);
    await navigate('/community/looks'); await wait(`document.body.textContent.includes(${JSON.stringify(look.title)})`);
    await evaluate(`document.querySelector('button[aria-label^="Ghim"]').click()`); await wait(`!!document.querySelector('dialog[open]')`);
    await evaluate(`document.querySelector('dialog button[aria-label="Đóng chi tiết"]').click()`);
    // Sign in through the actual inline React form, then create a look by placing a pin.
    await evaluate(`document.querySelector('details summary').click()`);
    await setValue('input[type="email"]', email); await setValue('input[type="password"]', password);
    await evaluate(`document.querySelector('details form').requestSubmit()`);
    await wait(`Array.from(document.querySelectorAll('button')).some(b=>b.textContent==='Đăng ảnh phối đồ')`);
    await evaluate(`Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Đăng ảnh phối đồ').click()`);
    await setValue('input[maxlength="150"]', 'UI pin test ' + id);
    await evaluate(`(async()=>{const canvas=document.createElement('canvas');canvas.width=canvas.height=100;canvas.getContext('2d').fillRect(0,0,100,100);const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));const transfer=new DataTransfer();transfer.items.add(new File([blob],'look.jfif',{type:'image/jpeg'}));const input=document.querySelector('input[type=file]');input.files=transfer.files;input.dispatchEvent(new Event('change',{bubbles:true}));})()`);
    await wait(`!!document.querySelector('[role="button"][tabindex="0"]')`);
    await setValue('select', product.id);
    await evaluate(`(()=>{const target=document.querySelector('[role="button"][tabindex="0"]');const box=target.getBoundingClientRect();target.dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:box.left+box.width*.25,clientY:box.top+box.height*.4}));})()`);
    await wait(`document.body.textContent.includes('1. ${product.name}')`);
    await evaluate(`Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Lưu ảnh và ghim').closest('form').requestSubmit()`);
    await wait(`!document.querySelector('input[maxlength="150"]') && document.body.textContent.includes(${JSON.stringify('UI pin test ' + id)})`);
    const created = (await request('/catalog/looks')).find(item => item.title === 'UI pin test ' + id); assert(created); lookIds.push(created.id);
    assert(Math.abs(created.pins[0].x - .25) < .01 && Math.abs(created.pins[0].y - .4) < .01);
    await screenshot('community-tagged-looks');
    await navigate('/merchant/inventory'); await wait(`document.body.textContent.includes(${JSON.stringify(product.sku)})`); await screenshot('merchant-inventory');
    await navigate('/merchant/data'); await wait(`!!document.querySelector('input[value="${initialSettings.storeName}"]') || document.body.textContent.includes('Cửa hàng và quy tắc gợi ý')`); await screenshot('merchant-data-settings');
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await navigate('/community/catalog'); await wait(`Array.from(document.querySelectorAll('h3')).some(e=>e.textContent===${JSON.stringify(product.name)})`);
    assert(await evaluate('document.documentElement.scrollWidth <= 390'), 'Mobile catalog overflows'); await screenshot('community-catalog-mobile');
    await evaluate(`Array.from(document.querySelectorAll('h3')).find(e=>e.textContent===${JSON.stringify(product.name)}).closest('article').querySelector('button').click()`);
    await wait(`!!document.querySelector('dialog[open]')`);
    assert(await evaluate(`document.querySelector('dialog').scrollWidth <= document.querySelector('dialog').clientWidth + 1`), 'Mobile product details overflow');
    await screenshot('community-product-mobile');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false });
    await evaluate(`(()=>{const key='fashionai-community-state';const state=JSON.parse(localStorage.getItem(key));state.draft={caption:'Picker test',style:'Classic',productIds:['legacy-mock-product',${JSON.stringify('catalog:' + product.id)}],photos:[],hashtags:[]};localStorage.setItem(key,JSON.stringify(state));})()`);
    await navigate('/community/create');
    await wait(`!!document.querySelector('input[placeholder^="Tên, SKU"]') && document.body.textContent.includes('Tìm thấy')`);
    const expectedCatalog = await request('/catalog/products');
    assert(await evaluate(`document.querySelectorAll('input[aria-label^="Gắn "],input[aria-label^="Bỏ gắn "]').length===${expectedCatalog.length}`), 'Product picker contains non-catalog products');
    assert(await evaluate(`document.body.textContent.includes('lựa chọn cũ')`));
    await setValue('input[placeholder^="Tên, SKU"]', product.sku.toLowerCase());
    try { await wait(`document.querySelectorAll('input[aria-label^="Gắn "],input[aria-label^="Bỏ gắn "]').length===1`); }
    catch (error) {
      console.error('Picker debug:', await evaluate(`JSON.stringify({query:document.querySelector('input[placeholder^="Tên, SKU"]').value,labels:Array.from(document.querySelectorAll('input[aria-label^="Gắn "],input[aria-label^="Bỏ gắn "]')).map(i=>i.getAttribute('aria-label'))})`));
      await screenshot('community-picker-debug'); throw error;
    }
    assert(await evaluate(`document.querySelector('input[aria-label^="Bỏ gắn "]').getAttribute('aria-label')===${JSON.stringify('Bỏ gắn ' + product.name)}`));
    assert(await evaluate(`Array.from(document.querySelectorAll('a')).some(a=>a.href===${JSON.stringify(product.storeUrl)})`));
    await evaluate(`Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Bỏ lựa chọn cũ').click()`);
    await wait(`!document.body.textContent.includes('lựa chọn cũ')`);
    await screenshot('community-create-real-product-picker');
    await send('Network.enable');
    await send('Network.setBlockedURLs', { urls: ['*api/v1/catalog/products*'] });
    await navigate('/community/create');
    await wait(`document.body.textContent.includes('Không thể kết nối backend')`);
    assert(await evaluate(`document.querySelectorAll('input[aria-label^="Gắn "],input[aria-label^="Bỏ gắn "]').length===0`), 'Mock products used after API failure');
    await send('Network.setBlockedURLs', { urls: [] });
    assert.equal(browserErrors.length, 0, browserErrors.join('; '));
    console.log('PASS browser: real product picker, SKU search, stale mock draft warning/removal, genuine product link, no mock fallback on API failure, detail/pins/login/publishing, inventory/settings, mobile layout, no runtime exceptions.');
  } finally { ws.close(); await stop(edge); }
}

try {
  await startApi(); await login(); initialSettings = await request('/catalog/settings');
  category = await request('/categories', 'POST', { name: 'QA category ' + id, fashionCatalog: true, isActive: true }, true, 201);
  assert(category.slug.startsWith('fashion-'));
  const original = { name: 'QA product ' + id, sku: 'QA-' + id, price: 123000, stock: 3, categoryId: category.id, description: 'Test style and tags', status: 'Đang bán', style: 'Classic', marketplace: 'Shopee', storeUrl: 'https://shopee.vn/qa-product-' + id, imageUrl: png(), imageUsageConfirmed: true, color: '#123456', tags: ['qa-' + id, 'capsule'] };
  const product = await request('/products', 'POST', original, true, 201); productIds.push(product.id);
  const hiddenDraft = { ...original, name: 'Hidden ' + id, sku: 'HIDDEN-' + id, tags: ['hidden-only-' + id], status: 'Tạm ẩn' };
  const hidden = await request('/products', 'POST', hiddenDraft, true, 201); productIds.push(hidden.id);
  const publicProducts = await request('/catalog/products?query=' + id, 'GET', undefined, false);
  assert.deepEqual(publicProducts.map(p => p.id), [product.id]); assert.deepEqual(publicProducts[0].tags, original.tags);
  const tagResults = await request('/catalog/products?tag=' + encodeURIComponent('qa-' + id), 'GET', undefined, false); assert(tagResults.some(p => p.id === product.id));
  await request(`/products/${product.id}/stock`, 'PATCH', { stock: 8, expectedStock: 3 }, false, 401);
  assert.equal((await request(`/products/${product.id}/stock`, 'PATCH', { stock: 8, expectedStock: 3 })).stock, 8);
  await request(`/products/${product.id}/stock`, 'PATCH', { stock: 9, expectedStock: 3 }, true, 409);
  await request(`/products/${product.id}/stock`, 'PATCH', { stock: -1, expectedStock: 8 }, true, 400);
  const suggestions = await request('/catalog/suggestions?color=%23123456&query=' + id, 'GET', undefined, false);
  assert.equal(suggestions.source, 'metadata-and-color'); assert.equal(suggestions.products[0].product.id, product.id);
  await request('/catalog/settings', 'PUT', initialSettings, false, 401);
  const savedSettings = await request('/catalog/settings', 'PUT', { ...initialSettings, storeName: 'QA store ' + id, lowStockThreshold: 10, recommendationLimit: 2 }); settingsChanged = true;
  await request('/catalog/settings', 'PUT', initialSettings, true, 409);
  assert((await request('/catalog/suggestions')).products.length <= 2);
  const lookBody = { title: 'QA look ' + id, caption: 'Capsule outfit', imageUrl: png(), pins: [{ productId: product.id, x: .25, y: .4 }] };
  await request('/catalog/looks', 'POST', lookBody, false, 401);
  await request('/catalog/looks', 'POST', { ...lookBody, pins: [{ productId: product.id, x: 1.2, y: .4 }] }, true, 400);
  await request('/catalog/looks', 'POST', { ...lookBody, pins: [{ productId: hidden.id, x: .2, y: .2 }] }, true, 400);
  let look = await request('/catalog/looks', 'POST', lookBody, true, 201); lookIds.push(look.id); assert.equal(look.storeName, savedSettings.storeName);
  await request(`/products/${product.id}`, 'DELETE', undefined, true, 409);
  look = await request(`/catalog/looks/${look.id}`, 'PUT', { ...lookBody, pins: [{ productId: product.id, x: .75, y: .6 }] }); assert.equal(look.pins[0].x, .75);
  const otherProduct = await request(`/products/${hidden.id}`, 'PUT', { ...hiddenDraft, status: 'Đang bán' });
  look = await request(`/catalog/looks/${look.id}`, 'PUT', { ...lookBody, pins: [{ productId: product.id, x: .75, y: .6 }, { productId: otherProduct.id, x: .1, y: .2 }] }); assert.equal(look.pins.length, 2);
  look = await request(`/catalog/looks/${look.id}`, 'PUT', { ...lookBody, pins: [{ productId: product.id, x: .75, y: .6 }] }); assert.equal(look.pins.length, 1);
  execFileSync('sqlcmd', ['-S','localhost','-d','EcommerceSellerStudio','-E','-C','-b','-Q',`IF NOT EXISTS(SELECT 1 FROM CatalogLookPins WHERE LookId=${look.id} AND ProductId=${product.id} AND X=0.75 AND Y=0.6) THROW 50001, 'Pin not persisted', 1;`], { stdio: 'pipe' });
  await stop(server); await startApi(); await login();
  assert.equal((await request('/catalog/looks')).find(l => l.id === look.id).pins[0].x, .75);
  assert.equal((await request(`/products/${product.id}`)).stock, 8);
  await browserCheck(product, look);
  console.log('PASS API/SQL: category creation, tags, hidden-product filtering, color/tag recommendations, protected writes, atomic inventory and stale-write conflict, settings revision conflict, pin validation/add/move/remove, SQL persistence, API restart.');
} catch (error) {
  console.error('CHECK FAILED:', error.message); throw error;
} finally {
  try {
    if (server?.exitCode === null && token) {
      const publicLooks = await request('/catalog/looks');
      for (const item of publicLooks.filter(l => l.title.includes(id))) if (!lookIds.includes(item.id)) lookIds.push(item.id);
      for (const lookId of lookIds.reverse()) await request('/catalog/looks/' + lookId, 'DELETE');
      for (const productId of productIds.reverse()) await request('/products/' + productId, 'DELETE');
      if (category) await request('/categories/' + category.id, 'DELETE');
      if (settingsChanged) { const settings = await request('/catalog/settings'); await request('/catalog/settings', 'PUT', { ...initialSettings, revision: settings.revision }); }
    }
  } finally { for (const child of processes.reverse()) await stop(child); }
}
