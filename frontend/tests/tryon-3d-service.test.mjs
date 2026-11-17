import assert from "node:assert/strict";
import { after, beforeEach, test } from "node:test";
import { createTryOnHarness } from "./helpers/tryon-service-harness.mjs";

const harness = await createTryOnHarness("tryOn3DService.js");
const { generateTryOn3D, getTryOn3DStatus } = harness.service;
const input = { garmentImage: new Blob(["garment"], { type: "image/png" }) };
const noDirectRequest = () => assert.deepEqual(harness.directCalls, []);
beforeEach(() => harness.reset());
after(() => harness.close());

test("3D sends one authenticated multipart request through .NET and preserves texture metadata", async () => {
  harness.storage.set("fashionai_live_session", JSON.stringify({ accessToken: "test-session-token" }));
  const data = { status: "ok", texture_atlas_base64: "atlas", category_used: "upper", fit_metadata: { waist: 0.4 } };
  harness.respond(200, { success: true, message: "Done", data, errors: null });
  assert.deepEqual(await generateTryOn3D({ ...input, bodyShape: "pear", garmentName: "Áo sơ mi", category: "upper" }), data);
  assert.equal(harness.calls.length, 1);
  assert.equal(harness.calls[0].url, "/api/v1/recommendations/try-on-3d");
  assert.equal(harness.calls[0].headers.authorization, "Bearer test-session-token");
  for (const field of ["garmentImage", "garmentName", "category", "bodyShape"]) assert.ok(harness.calls[0].body.includes(`name="${field}"`));
  noDirectRequest();
});

test("wrapped 3D provider failure retains message and code with no directAI request", async () => {
  const message = "Dịch vụ dựng trang phục 3D chưa sẵn sàng.";
  harness.respond(503, { success: false, message, data: null, errors: ["try_on_3d_unavailable"] });
  await assert.rejects(generateTryOn3D(input), (error) => error.message === message && error.code === "try_on_3d_unavailable" && error.status === 503);
  assert.equal(harness.calls.length, 1);
  noDirectRequest();
});

test("3D cancellation cannot start another model request or return stale data", { timeout: 5000 }, async () => {
  harness.hold();
  const started = harness.nextRequest();
  const controller = new AbortController();
  const rejected = assert.rejects(generateTryOn3D({ ...input, signal: controller.signal }), (error) => error.code === "ERR_CANCELED");
  await started;
  controller.abort();
  await rejected;
  assert.equal(harness.calls.length, 1);
  noDirectRequest();
});

test("3D connection failure gives a local API message without bypassing the proxy", async () => {
  harness.drop();
  await assert.rejects(generateTryOn3D(input), /Không kết nối được máy chủ FashionAI/);
  assert.equal(harness.calls.length, 1);
  noDirectRequest();
});

test("3D timeout reports the wait limit and never duplicates inference", { timeout: 5000 }, async () => {
  harness.hold();
  harness.service.setTestTimeout(50);
  await assert.rejects(generateTryOn3D(input), (error) => error.code === "ECONNABORTED" && /Quá thời gian chờ tạo kết quả mặc thử 3D/.test(error.message));
  assert.equal(harness.calls.length, 1);
  noDirectRequest();
});

test("3D cannot bypass an expired authenticated session", async () => {
  harness.respond(401, { success: false, message: "Authentication is required.", data: null, errors: [] });
  await assert.rejects(generateTryOn3D(input), /Vui lòng đăng nhập lại/);
  noDirectRequest();
});

test("3D status and configuration failures also stay on the .NET API", async () => {
  const data = { available: true };
  harness.respond(200, { success: true, message: "Done", data, errors: null });
  assert.deepEqual(await getTryOn3DStatus(), data);
  harness.respond(404, { success: false, message: "The requested resource was not found.", data: null, errors: [] });
  await assert.rejects(getTryOn3DStatus(), /Máy chủ chưa cung cấp tính năng mặc thử 3D/);
  assert.equal(harness.calls[0].method, "GET");
  assert.equal(harness.calls[0].url, "/api/v1/recommendations/try-on-3d/status");
  noDirectRequest();
});
