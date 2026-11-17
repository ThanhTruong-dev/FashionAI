const targets = await (await fetch('http://localhost:9228/json/list')).json();
const target = targets.find(target => target.url.includes('/community/create'));
if (!target) { console.log(targets.map(t => ({ type: t.type, url: t.url }))); process.exit(0); }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener('open', resolve, { once: true }));
ws.addEventListener('message', event => { const result = JSON.parse(event.data); if (result.id === 1) { console.log(result.result?.result?.value ?? result.error); ws.close(); } });
ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { returnByValue: true, expression: `JSON.stringify({query:document.querySelector('input[placeholder^="Tên, SKU"]')?.value,labels:Array.from(document.querySelectorAll('input[aria-label^="Gắn "],input[aria-label^="Bỏ gắn "]')).map(i=>i.getAttribute('aria-label')),summary:Array.from(document.querySelectorAll('p')).map(p=>p.textContent).filter(t=>t.includes('Tìm thấy')||t.includes('lựa chọn cũ'))})` } }));
