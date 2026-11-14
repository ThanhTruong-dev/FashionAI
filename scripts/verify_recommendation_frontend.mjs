// Execute the actual React API service and Axios interceptors with real HTTP.
// Browser storage is replaced only in this Node test process; APIs are not mocked.
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import { rolldown } from '../frontend/node_modules/rolldown/dist/index.mjs';
process.on('uncaughtException', error => { console.error(error.message); process.exit(1); });

const base = process.env.FASHIONAI_TEST_API;
assert.equal(base, 'http://localhost:15001/api/v1');
assert.ok(process.env.FASHIONAI_TEST_SESSION);
const out = resolve('artifacts/local-test/recommendation-final/frontend-service.mjs');
await mkdir(resolve('artifacts/local-test/recommendation-final'), { recursive: true });
const bundle = await rolldown({
  input: resolve('frontend/src/services/recommendService.js'), platform: 'node',
  transform: { define: { 'import.meta.env': JSON.stringify({
    VITE_API_BASE_URL: base, VITE_USE_REAL_API: 'true', VITE_FLAG_RECOMMENDATION_API: 'true',
  }) } },
});
await bundle.write({ file: out, format: 'esm' });
await bundle.close();
function storage() {
  const items = new Map();
  return { getItem: k => items.get(k) ?? null, setItem: (k, v) => items.set(k, String(v)), removeItem: k => items.delete(k) };
}
globalThis.localStorage = storage();
globalThis.sessionStorage = storage();
sessionStorage.setItem('fashionai_live_session', process.env.FASHIONAI_TEST_SESSION);
globalThis.window = { dispatchEvent() {} };
const { getRecommendations } = await import(pathToFileURL(out).href);
const results = {};
for (const [name, extra] of [['json', {}], ['measurements_multipart', { bust: 90, waist: 70, hip: 100 }]]) {
  const result = await getRecommendations({ budgetMin: 0, budgetMax: 2000000, topN: 3, ...extra });
  assert.equal(result.engineVersion, 'recommendation_3.5_ml_rf_v1');
  assert.equal(result.outfits.length, 3);
  assert.equal(new Set(result.outfits.map(o => o.id)).size, 3);
  assert.equal(result.isMock, false);
  const images = [];
  for (const outfit of result.outfits) {
    const response = await fetch(outfit.image_url);
    assert.equal(response.status, 200);
    const bytes = Buffer.from(await response.arrayBuffer());
    assert.ok(bytes.length > 1000);
    images.push({ id: outfit.id, source: outfit.items[0].catalogSource,
      image_url: outfit.image_url, http_status: response.status,
      sha256: createHash('sha256').update(bytes).digest('hex') });
  }
  assert.equal(new Set(images.map(i => i.sha256)).size, 3);
  results[name] = { returned_count: result.outfits.length, engine: result.engineVersion, is_mock: result.isMock, images };
}
console.log(JSON.stringify({ status: 'PASS', actual_frontend_service: true, results }));
