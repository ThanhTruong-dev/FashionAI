import assert from "node:assert/strict";
import { after, beforeEach, test } from "node:test";
import { createServer } from "node:http";
import { mkdir, writeFile, unlink, rmdir } from "node:fs/promises";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import { rolldown } from "../node_modules/rolldown/dist/index.mjs";

const outputDir = resolve(import.meta.dirname, "../../artifacts/local-test/audit-fixes-20261117/auth/frontend-test-runtime");
await mkdir(outputDir, { recursive: true });
let handler;
const calls = [];
const server = createServer(async (request, response) => {
  const call = { url: request.url, headers: request.headers, body: "" };
  calls.push(call);
  for await (const chunk of request) call.body += chunk;
  await handler(call, response);
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));
const entry = join(outputDir, "entry.mjs");
const output = join(outputDir, "bundle.mjs");
await writeFile(entry, `export { default as api } from ${JSON.stringify(resolve(import.meta.dirname, "../src/services/api.js").replaceAll("\\", "/"))};\nexport * from ${JSON.stringify(resolve(import.meta.dirname, "../src/services/sessionStore.js").replaceAll("\\", "/"))};\n`);
const bundle = await rolldown({ input: entry, platform: "node", transform: { define: { "import.meta.env": JSON.stringify({ VITE_API_BASE_URL: `http://127.0.0.1:${server.address().port}/api/v1` }) } } });
await bundle.write({ file: output, format: "esm" });
await bundle.close();
const service = await import(pathToFileURL(output).href);
const { api, readSession, writeSession, clearSession, patchSession, sessionFromAuthResponse } = service;
const createStorage = () => {
  const values = new Map();
  return { getItem: (key) => values.get(key) ?? null, setItem: (key, value) => values.set(key, String(value)), removeItem: (key) => values.delete(key), clear: () => values.clear() };
};
globalThis.localStorage = createStorage();
globalThis.sessionStorage = createStorage();
globalThis.window = new EventTarget();
let expiredEvents = 0;
window.addEventListener("fashionai-session-expired", () => { expiredEvents += 1; });
const key = "fashionai_live_session";
const authResponse = (overrides = {}) => ({ userId: "user-a", accountId: 1, fullName: "User A", email: "a@example.test", avatarUrl: null, role: "Shopper", accessToken: "access-new", refreshToken: "refresh-new", expiresIn: 900, ...overrides });
const login = (remember = false, overrides = {}) => writeSession({ ...sessionFromAuthResponse(authResponse({ accessToken: "access-old", refreshToken: "refresh-old" })), ...overrides }, remember);
const reply = (response, status, data = null) => {
  response.writeHead(status, { "Content-Type": "application/json" });
  response.end(JSON.stringify({ success: status === 200, message: status === 200 ? "OK" : "Unauthorized", data, errors: null }));
};
const refreshCalls = () => calls.filter((call) => call.url === "/api/v1/auth/refresh");
const deferred = () => {
  let resolve;
  const promise = new Promise((done) => { resolve = done; });
  return { promise, resolve };
};
beforeEach(() => {
  calls.length = 0;
  expiredEvents = 0;
  localStorage.clear();
  sessionStorage.clear();
  handler = (_call, response) => reply(response, 200, { ok: true });
});
after(async () => {
  server.closeAllConnections();
  await new Promise((done) => server.close(done));
  await Promise.all([unlink(entry), unlink(output)]);
  await rmdir(outputDir);
});

for (const remember of [false, true]) {
  test(`expired access refreshes before request and preserves ${remember ? "local" : "session"} storage`, async () => {
    const initial = login(remember, { expiresAt: Date.now() - 1000, fashionProfile: { style: "classic" } });
    handler = (call, response) => {
      if (call.url.endsWith("/auth/refresh")) {
        assert.equal(call.headers.authorization, undefined);
        assert.deepEqual(JSON.parse(call.body), { refreshToken: "refresh-old" });
        reply(response, 200, authResponse({ role: "Merchant" }));
      } else {
        assert.equal(call.headers.authorization, "Bearer access-new");
        reply(response, 200, { ok: true });
      }
    };
    assert.deepEqual((await api.get("/account")).data, { ok: true });
    assert.equal(refreshCalls().length, 1);
    const refreshed = readSession();
    assert.equal(refreshed.refreshToken, "refresh-new");
    assert.equal(refreshed.role, "merchant");
    assert.equal(refreshed.clientSessionId, initial.clientSessionId);
    assert.deepEqual(refreshed.fashionProfile, { style: "classic" });
    assert.ok(refreshed.expiresAt > Date.now());
    assert.ok((remember ? localStorage : sessionStorage).getItem(key));
    assert.equal((remember ? sessionStorage : localStorage).getItem(key), null);
    patchSession({ name: "Updated" });
    assert.ok((remember ? localStorage : sessionStorage).getItem(key));
  });
}

test("concurrent 401 responses share one refresh and delayed 401 reuses its new token", async () => {
  login(true);
  const allRequests = deferred();
  let protectedStarted = 0;
  handler = async (call, response) => {
    if (call.url.endsWith("/auth/refresh")) {
      await allRequests.promise;
      reply(response, 200, authResponse());
    } else if (call.headers.authorization === "Bearer access-old") {
      protectedStarted += 1;
      if (protectedStarted === 3) allRequests.resolve();
      if (call.url.endsWith("/slow")) await new Promise((done) => setTimeout(done, 80));
      reply(response, 401);
    } else reply(response, 200, { url: call.url });
  };
  const results = await Promise.all([api.get("/one"), api.get("/two"), api.get("/slow")]);
  assert.equal(results.length, 3);
  assert.equal(refreshCalls().length, 1);
  assert.equal(calls.length, 7);
  assert.equal(expiredEvents, 0);
});

test("a second 401 is never refreshed or replayed again", async () => {
  login();
  handler = (call, response) => reply(response, call.url.endsWith("/auth/refresh") ? 200 : 401, call.url.endsWith("/auth/refresh") ? authResponse() : null);
  await assert.rejects(api.get("/account"));
  assert.equal(refreshCalls().length, 1);
  assert.equal(calls.length, 3);
  assert.equal(readSession(), null);
  assert.equal(expiredEvents, 1);
});

test("failed refresh clears only its current session and emits one expiry event", async () => {
  login(true, { expiresAt: 1 });
  handler = (_call, response) => reply(response, 401);
  await Promise.all([assert.rejects(api.get("/one")), assert.rejects(api.get("/two"))]);
  assert.equal(refreshCalls().length, 1);
  assert.equal(readSession(), null);
  assert.equal(expiredEvents, 1);
});

for (const replace of [false, true]) {
  for (const refreshStatus of [200, 401]) {
    test(`${replace ? "another login" : "logout"} during ${refreshStatus} refresh is never overwritten or cleared`, async () => {
      login(true, { expiresAt: 1 });
      const started = deferred();
      const release = deferred();
      handler = async (_call, response) => { started.resolve(); await release.promise; reply(response, refreshStatus, authResponse()); };
      const rejected = assert.rejects(api.get("/account"));
      await started.promise;
      clearSession();
      const replacement = replace ? login(false, { id: "user-b", accessToken: "access-b", refreshToken: "refresh-b" }) : null;
      release.resolve();
      await rejected;
      assert.deepEqual(readSession(), replacement);
      assert.equal(calls.length, 1);
      assert.equal(expiredEvents, 0);
    });
  }
}

test("late 401 from the previous login cannot replay using the next login", async () => {
  login();
  const started = deferred();
  const release = deferred();
  handler = async (_call, response) => { started.resolve(); await release.promise; reply(response, 401); };
  const rejected = assert.rejects(api.get("/account"));
  await started.promise;
  const next = login(true, { accessToken: "next-login", refreshToken: "next-refresh" });
  release.resolve();
  await rejected;
  assert.deepEqual(readSession(), next);
  assert.equal(calls.length, 1);
  assert.equal(expiredEvents, 0);
});

test("auth requests never send bearer credentials or refresh", async () => {
  login(true, { expiresAt: 1 });
  handler = (call, response) => { assert.equal(call.headers.authorization, undefined); reply(response, 401); };
  await assert.rejects(api.post("/auth/login", { email: "wrong@example.test", password: "wrong" }));
  assert.equal(refreshCalls().length, 0);
  assert.ok(readSession());
  assert.equal(expiredEvents, 0);
});

test("legacy access-only sessions expire cleanly on 401", async () => {
  sessionStorage.setItem(key, JSON.stringify({ id: "user-a", accessToken: "legacy-access" }));
  handler = (_call, response) => reply(response, 401);
  await assert.rejects(api.get("/account"));
  assert.equal(refreshCalls().length, 0);
  assert.equal(readSession(), null);
  assert.equal(expiredEvents, 1);
});
