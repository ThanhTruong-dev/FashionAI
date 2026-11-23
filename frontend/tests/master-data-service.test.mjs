import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { after, beforeEach, test } from "node:test";
import { pathToFileURL } from "node:url";
import { rolldown } from "../node_modules/rolldown/dist/index.mjs";

const requests = [];
let handler = () => ({ status: 200, body: { success: true, message: "OK", data: { items: [], totalPages: 1, totalCount: 0 }, errors: null } });

const server = createServer((request, response) => {
  let body = "";
  request.on("data", (chunk) => { body += chunk.toString(); });
  request.on("end", () => {
    requests.push({ method: request.method, url: request.url, body });
    const reply = handler(request, body);
    response.writeHead(reply.status, { "Content-Type": "application/json" });
    response.end(JSON.stringify(reply.body));
  });
});

await new Promise((done) => server.listen(0, "127.0.0.1", done));
const tempDir = await mkdtemp(join(tmpdir(), "fashionai-master-data-"));
const servicePath = resolve(import.meta.dirname, "../src/services/masterDataService.js").replaceAll("\\", "/");
const outputPath = join(tempDir, "masterDataService.mjs");

const bundle = await rolldown({
  input: servicePath,
  platform: "node",
  transform: {
    define: {
      "import.meta.env": JSON.stringify({
        VITE_API_BASE_URL: `http://127.0.0.1:${server.address().port}/api/v1`,
      }),
    },
  },
});
await bundle.write({ file: outputPath, format: "esm" });
await bundle.close();

const storage = new Map();
globalThis.localStorage = {
  getItem: (key) => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, String(value)),
  removeItem: (key) => storage.delete(key),
};
globalThis.sessionStorage = globalThis.localStorage;
globalThis.window = { dispatchEvent() {} };

const { getAllMasterData, MAX_MASTER_DATA_PAGE_SIZE, updateMasterData } = await import(pathToFileURL(outputPath).href);

beforeEach(() => {
  requests.length = 0;
  storage.clear();
});

after(async () => {
  server.closeAllConnections();
  await new Promise((done) => server.close(done));
  await rm(tempDir, { recursive: true, force: true });
});

test("getAllMasterData respects backend 100-item limit and merges paginated results", async () => {
  assert.equal(MAX_MASTER_DATA_PAGE_SIZE, 100);
  handler = (request) => {
    const url = new URL(request.url, "http://127.0.0.1");
    const pageNumber = Number(url.searchParams.get("pageNumber"));
    const pageSize = Number(url.searchParams.get("pageSize"));
    assert.ok(pageSize <= 100, `pageSize (${pageSize}) must not exceed backend limit 100`);

    if (pageNumber === 1) {
      return {
        status: 200,
        body: {
          success: true,
          message: "OK",
          data: {
            items: [{ id: 1, groupType: "StyleTag", displayName: "Minimalist", code: "minimalist", displayOrder: 1, isActive: true }],
            totalCount: 2,
            pageNumber: 1,
            pageSize: 100,
            totalPages: 2,
          },
          errors: null,
        },
      };
    }

    return {
      status: 200,
      body: {
        success: true,
        message: "OK",
        data: {
          items: [{ id: 2, groupType: "Occasion", displayName: "Đi làm", code: "di-lam", displayOrder: 2, isActive: true }],
          totalCount: 2,
          pageNumber: 2,
          pageSize: 100,
          totalPages: 2,
        },
        errors: null,
      },
    };
  };

  const result = await getAllMasterData();
  assert.equal(requests.length, 2);
  assert.equal(requests[0].url, "/api/v1/admin/master-data?pageNumber=1&pageSize=100");
  assert.equal(requests[1].url, "/api/v1/admin/master-data?pageNumber=2&pageSize=100");
  assert.equal(result.totalCount, 2);
  assert.deepEqual(result.items.map((item) => item.id), [1, 2]);
});

test("updateMasterData sends PUT with explicit groupType and numeric server id", async () => {
  const updated = { id: 7, groupType: "StyleTag", displayName: "Classic", code: "classic", description: null, displayOrder: 3, isActive: true };
  handler = () => ({ status: 200, body: { success: true, message: "Updated", data: updated, errors: null } });

  const payload = { displayName: "Classic", code: "classic", description: null, displayOrder: 3, isActive: true };
  const result = await updateMasterData("StyleTag", 7, payload);

  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "PUT");
  assert.equal(requests[0].url, "/api/v1/admin/master-data/StyleTag/7");
  assert.deepEqual(JSON.parse(requests[0].body), payload);
  assert.deepEqual(result, updated);
});
