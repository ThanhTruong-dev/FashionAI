import assert from "node:assert/strict";
import { after, beforeEach, test } from "node:test";
import { createServer } from "node:http";
import { mkdir, writeFile, unlink, rmdir } from "node:fs/promises";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import { createRequire } from "node:module";
import { rolldown } from "../node_modules/rolldown/dist/index.mjs";

const requireFromFrontend = createRequire(import.meta.url);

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
await writeFile(entry, `export * as React from ${JSON.stringify(requireFromFrontend.resolve("react").replaceAll("\\", "/"))};\nexport { renderToStaticMarkup } from ${JSON.stringify(requireFromFrontend.resolve("react-dom/server").replaceAll("\\", "/"))};\nexport { default as api, revokeSession } from ${JSON.stringify(resolve(import.meta.dirname, "../src/services/api.js").replaceAll("\\", "/"))};\nexport * from ${JSON.stringify(resolve(import.meta.dirname, "../src/services/sessionStore.js").replaceAll("\\", "/"))};\nexport * from ${JSON.stringify(resolve(import.meta.dirname, "../src/services/onboardingService.js").replaceAll("\\", "/"))};\nexport { listProducts, apiError } from ${JSON.stringify(resolve(import.meta.dirname, "../src/services/products.js").replaceAll("\\", "/"))};\nexport { AuthContext, AuthProvider } from ${JSON.stringify(resolve(import.meta.dirname, "../src/contexts/AuthContext.jsx").replaceAll("\\", "/"))};\n`);
const bundle = await rolldown({ input: entry, platform: "node", transform: { define: { "import.meta.env": JSON.stringify({ VITE_API_BASE_URL: `http://127.0.0.1:${server.address().port}/api/v1`, VITE_USE_REAL_API: "true" }) } } });
await bundle.write({ file: output, format: "esm" });
await bundle.close();
const service = await import(pathToFileURL(output).href);
const secondTab = await import(pathToFileURL(output).href + "?tab=second");
const { React, renderToStaticMarkup, api, revokeSession, readSession, writeSession, clearSession, patchSession, sessionFromAuthResponse, linkGoogle, signInGoogle, enrollMerchant, listProducts, apiError, AuthContext, AuthProvider } = service;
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
      handler = async (call, response) => {
        if (call.url.endsWith("/auth/logout")) { reply(response, 200, {}); return; }
        started.resolve(); await release.promise; reply(response, refreshStatus, authResponse());
      };
      const rejected = assert.rejects(api.get("/account"));
      await started.promise;
      clearSession();
      const replacement = replace ? login(false, { id: "user-b", accessToken: "access-b", refreshToken: "refresh-b" }) : null;
      release.resolve();
      await rejected;
      assert.deepEqual(readSession(), replacement);
      assert.equal(calls.length, refreshStatus === 200 ? 2 : 1);
      if (refreshStatus === 200) assert.deepEqual(JSON.parse(calls[1].body), { refreshToken: "refresh-new" });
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

test("logout clears local state and revokes only its refresh session on the server", async () => {
  login(true);
  const refreshToken = readSession().refreshToken;
  clearSession();
  handler = (call, response) => {
    assert.equal(call.url, "/api/v1/auth/logout");
    assert.equal(call.headers.authorization, undefined);
    assert.deepEqual(JSON.parse(call.body), { refreshToken });
    reply(response, 200, {});
  };
  await revokeSession(refreshToken);
  assert.equal(readSession(), null);
  assert.equal(calls.length, 1);
});

test("logout also revokes the replacement created by an in-flight refresh", async () => {
  login(true, { expiresAt: 1 });
  const started = deferred();
  const release = deferred();
  handler = async (call, response) => {
    if (call.url.endsWith("/auth/refresh")) {
      started.resolve();
      await release.promise;
      reply(response, 200, authResponse());
    } else reply(response, 200, {});
  };
  const request = assert.rejects(api.get("/account"));
  await started.promise;
  const oldRefresh = readSession().refreshToken;
  clearSession();
  await revokeSession(oldRefresh);
  release.resolve();
  await request;
  const revoked = calls.filter((call) => call.url.endsWith("/auth/logout")).map((call) => JSON.parse(call.body).refreshToken);
  assert.deepEqual(revoked, ["refresh-old", "refresh-new"]);
  assert.equal(readSession(), null);
  assert.equal(calls.filter((call) => call.url.endsWith("/account")).length, 0);
});

test("two remembered tabs serialize refresh and reuse the replacement session", async () => {
  login(true, { expiresAt: 1 });
  const originalNavigator = Object.getOwnPropertyDescriptor(globalThis, "navigator");
  const lockTails = new Map();
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { locks: {
    request(name, callback) {
      const previous = lockTails.get(name) || Promise.resolve();
      const next = previous.catch(() => {}).then(callback);
      lockTails.set(name, next);
      return next;
    },
  } } });
  handler = (call, response) => {
    if (call.url.endsWith("/auth/refresh")) reply(response, 200, authResponse());
    else {
      assert.equal(call.headers.authorization, "Bearer access-new");
      reply(response, 200, { ok: true });
    }
  };
  try {
    const responses = await Promise.all([api.get("/one"), secondTab.api.get("/two")]);
    assert.equal(responses.length, 2);
    assert.equal(refreshCalls().length, 1);
    assert.equal(readSession().refreshToken, "refresh-new");
    assert.equal(expiredEvents, 0);
  } finally {
    if (originalNavigator) Object.defineProperty(globalThis, "navigator", originalNavigator);
    else delete globalThis.navigator;
  }
});

test("Google account link sends bearer token and refreshes expired session, while onboarding sign-in stays anonymous", async () => {
  login(true, { expiresAt: 1 });
  handler = (call, response) => {
    if (call.url === "/api/v1/auth/refresh") {
      assert.equal(call.headers.authorization, undefined);
      reply(response, 200, authResponse());
      return;
    }
    if (call.url === "/api/v1/auth/google/link") {
      assert.equal(call.headers.authorization, "Bearer access-new");
      assert.deepEqual(JSON.parse(call.body), { credential: "google-id-token" });
      reply(response, 200, { linked: true });
      return;
    }
    if (call.url === "/api/v1/onboarding/google") {
      assert.equal(call.headers.authorization, undefined);
      reply(response, 401);
      return;
    }
    reply(response, 500);
  };
  const linked = await linkGoogle("google-id-token");
  assert.deepEqual(linked, { linked: true });
  assert.equal(refreshCalls().length, 1);

  await assert.rejects(signInGoogle("untrusted-token", true));
  assert.equal(refreshCalls().length, 1);
  assert.equal(readSession().accessToken, "access-new");
  assert.equal(expiredEvents, 0);
});

test("AuthProvider exposes acceptLogin to persist enrolled Merchant session and revoke superseded Shopper session", async () => {
  login(true);
  const holder = {};
  renderToStaticMarkup(
    React.createElement(
      AuthProvider,
      null,
      React.createElement(AuthContext.Consumer, null, (value) => {
        holder.current = value;
        return null;
      }),
    ),
  );
  const captured = holder.current;
  assert.equal(typeof captured?.acceptLogin, "function");

  handler = (call, response) => {
    if (call.url === "/api/v1/users/me/merchant-registration") {
      assert.equal(call.headers.authorization, "Bearer access-old");
      reply(response, 200, authResponse({ role: "Merchant", accessToken: "merchant-access", refreshToken: "merchant-refresh" }));
      return;
    }
    if (call.url === "/api/v1/auth/logout") {
      assert.deepEqual(JSON.parse(call.body), { refreshToken: "refresh-old" });
      reply(response, 200, {});
      return;
    }
    reply(response, 500);
  };

  const enrolled = await enrollMerchant({ shopName: "Studio A", legalName: "Owner A", contactPhone: "0901234567", acceptContract: true, contractVersion: "studio-2026-11-12-v1" });
  const updated = captured.acceptLogin(enrolled, localStorage.getItem(key) !== null);
  await new Promise((done) => setTimeout(done, 20));
  assert.equal(updated.role, "merchant");
  assert.equal(readSession().role, "merchant");
  assert.equal(readSession().accessToken, "merchant-access");
  assert.equal(readSession().refreshToken, "merchant-refresh");
  assert.ok(localStorage.getItem(key));
  assert.equal(sessionStorage.getItem(key), null);
  assert.equal(calls.filter((call) => call.url === "/api/v1/auth/logout").length, 1);
});

test("merchant studio listProducts calls authenticated /products/mine without catalogAccessToken", async () => {
  login(false, { role: "merchant" });
  handler = (call, response) => {
    assert.equal(call.url, "/api/v1/products/mine");
    assert.equal(call.headers.authorization, "Bearer access-old");
    reply(response, 200, [{ id: 101, name: "Linen Shirt", isActive: true }]);
  };
  const products = await listProducts();
  assert.equal(products.length, 1);
  assert.equal(products[0].id, 101);
  assert.match(apiError({ response: { status: 403 } }), /quyền/i);
});
