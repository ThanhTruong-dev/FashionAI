// Temporary same-origin gateway. Existing services and source stay unchanged.
const http = require('node:http');
const { URL } = require('node:url');

const PORT = 8787;
const rewrite = value => value
  .replaceAll('http://localhost:5000', '')
  .replaceAll('http://127.0.0.1:5000', '')
  .replaceAll('http://localhost:8000', '/ai')
  .replaceAll('http://127.0.0.1:8000', '/ai');

http.createServer((req, res) => {
  const pathname = new URL(req.url, 'http://localhost').pathname;
  const isAI = pathname.startsWith('/ai/');
  const isAPI = pathname === '/api' || pathname.startsWith('/api/') || pathname.startsWith('/uploads/');
  const port = isAI ? 8000 : (isAPI ? 5000 : 3000);
  const path = isAI ? req.url.slice(3) : req.url;
  const headers = { ...req.headers, host: `localhost:${port}`, 'accept-encoding': 'identity' };
  delete headers.connection;
  // Requests stay on a single public origin; internal services see their known local origin.
  if (headers.origin) headers.origin = 'http://localhost:3000';
  const upstream = http.request({ hostname: '127.0.0.1', port, path, method: req.method, headers }, response => {
    const outHeaders = { ...response.headers };
    for (const name of ['content-length', 'transfer-encoding', 'connection', 'etag', 'content-security-policy']) delete outHeaders[name];
    outHeaders['cache-control'] = 'no-store';
    if (outHeaders.location) outHeaders.location = rewrite(outHeaders.location);
    const type = String(response.headers['content-type'] || '');
    const text = /javascript|json|text\/|xml|svg/.test(type);
    res.writeHead(response.statusCode || 502, outHeaders);
    if (!text || req.method === 'HEAD') {
      response.pipe(res);
      return;
    }
    const chunks = [];
    response.on('data', chunk => chunks.push(chunk));
    response.on('end', () => res.end(rewrite(Buffer.concat(chunks).toString('utf8'))));
    response.on('error', () => res.destroy());
  });
  upstream.setTimeout(180000, () => upstream.destroy(new Error('Upstream timeout')));
  upstream.on('error', () => {
    if (!res.headersSent) res.writeHead(502, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ error: 'Temporary preview upstream unavailable', port }));
  });
  req.on('aborted', () => upstream.destroy());
  req.pipe(upstream);
}).listen(PORT, '127.0.0.1', () => console.log(`FashionAI temporary gateway http://127.0.0.1:${PORT}`));
