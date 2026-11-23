import { createServer } from "node:http";
import { mkdtemp, readdir, rm, rmdir, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { rolldown } from "../../node_modules/rolldown/dist/index.mjs";

// Real HTTP to a local .NET-shaped API; a second listener detects forbidden direct AI calls.
export async function createTryOnHarness(serviceFile) {
  let reply;
  let notifyRequest;
  let route;
  let statusReply;
  const calls = [];
  const directCalls = [];
  const primary = createServer((request, response) => {
    const call = { method: request.method, url: request.url, headers: request.headers, body: "" };
    calls.push(call);
    if (notifyRequest?.match(call)) {
      notifyRequest.done();
      notifyRequest = null;
    }
    request.on("data", (chunk) => { call.body += chunk.toString(); });
    request.on("end", () => {
      const current = route ? route(call) : (serviceFile === "tryOnService.js" && call.url.endsWith("/status") ? statusReply : reply);
      const send = () => {
        if (current.drop) request.socket.destroy();
        else if (!current.hold) {
          response.writeHead(current.status, { "Content-Type": "application/json" });
          response.end(JSON.stringify(current.body));
        }
      };
      if (current.delay) setTimeout(send, current.delay);
      else send();
    });
  });
  const direct = createServer((request, response) => {
    directCalls.push(request.url);
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ status: "ok", result_image_base64: "forbidden-direct-result" }));
  });
  const listen = (server) => new Promise((done) => server.listen(0, "127.0.0.1", done));
  await Promise.all([listen(primary), listen(direct)]);
  const outputDir = await mkdtemp(join(tmpdir(), "fashionai-tryon-service-"));
  const entry = join(outputDir, "entry.mjs");
  const servicePath = resolve(import.meta.dirname, "../../src/services", serviceFile).replaceAll("\\", "/");
  const apiPath = resolve(import.meta.dirname, "../../src/services/api.js").replaceAll("\\", "/");
  // Shorten the real Axios timeout only for an explicitly selected timeout test.
  await writeFile(entry, `export * from ${JSON.stringify(servicePath)};\nimport apiClient from ${JSON.stringify(apiPath)};\nlet timeout;\nexport function setTestTimeout(value) { timeout = value; }\napiClient.interceptors.request.use(config => { if (timeout) config.timeout = timeout; return config; });\n`);
  const bundle = await rolldown({
    input: entry,
    platform: "node",
    transform: { define: { "import.meta.env": JSON.stringify({
      VITE_API_BASE_URL: `http://127.0.0.1:${primary.address().port}/api/v1`,
      VITE_AI_SERVICE_URL: `http://127.0.0.1:${direct.address().port}`,
    }) } },
  });
  const outputPath = join(outputDir, "service.mjs");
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
  const service = await import(pathToFileURL(outputPath).href);
  return {
    service,
    calls,
    directCalls,
    storage,
    respond(status, body) { reply = { status, body }; },
    respondStatus(status, body) { statusReply = { status, body }; },
    route(handler) { route = handler; },
    hold() { reply = { hold: true }; },
    drop() { reply = { drop: true }; },
    nextRequest(match = () => true) { return new Promise((done) => { notifyRequest = { done, match }; }); },
    reset() {
      route = null;
      statusReply = { status: 200, body: { success: true, message: "Done", data: { validation_metrics: { local_runtime_configured: false } }, errors: null } };
      calls.length = 0;
      directCalls.length = 0;
      storage.clear();
      service.setTestTimeout(undefined);
    },
    async close() {
      primary.closeAllConnections();
      direct.closeAllConnections();
      await Promise.all([
        new Promise((done) => primary.close(done)),
        new Promise((done) => direct.close(done)),
      ]);
      for (const name of await readdir(outputDir)) await rm(join(outputDir, name), { force: true });
      await rmdir(outputDir);
    },
  };
}

