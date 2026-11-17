import assert from "node:assert/strict";
import { after, beforeEach, test } from "node:test";
import { createTryOnHarness } from "./helpers/tryon-service-harness.mjs";

const harness = await createTryOnHarness("tryOnService.js");
const { generateTryOn2D, getTryOn2DStatus, isGenerativeTryOn2DResult, TRY_ON_2D_CACHE_VERSION } = harness.service;
const generativeResult = { status: "ok", garment_extraction_mode: "mmdit_maskless_vton", result_image_base64: "current-result" };
const compositeResult = { ...generativeResult, garment_extraction_mode: "rmbg14_segformer_pose_composite" };
const input = { personImage: new Blob(["person"], { type: "image/png" }), garmentImage: new Blob(["garment"], { type: "image/png" }) };
const envelope = (data) => ({ success: true, message: "Done", data, errors: null });
const noDirectRequest = () => assert.deepEqual(harness.directCalls, []);
beforeEach(() => harness.reset());
after(() => harness.close());

test("2D sends one authenticated multipart request through .NET and accepts generative output", async () => {
  harness.storage.set("fashionai_live_session", JSON.stringify({ accessToken: "test-session-token" }));
  harness.respond(200, envelope(generativeResult));
  assert.deepEqual(await generateTryOn2D({ ...input, garmentName: "Áo sơ mi", category: "upper" }), generativeResult);
  assert.equal(harness.calls.length, 2);
  assert.equal(harness.calls[1].url, "/api/v1/recommendations/try-on-2d");
  assert.equal(harness.calls[1].headers.authorization, "Bearer test-session-token");
  assert.match(harness.calls[1].headers["content-type"], /multipart\/form-data; boundary=/);
  for (const field of ["personImage", "garmentImage", "garmentName", "category"]) assert.ok(harness.calls[1].body.includes(`name="${field}"`));
  noDirectRequest();
});

test("wrapped provider 503 preserves message, code, status and avoids duplicate generation", async () => {
  const message = "Nhà cung cấp tạo sinh chưa sẵn sàng; vui lòng thử lại sau.";
  harness.respond(503, { success: false, message, data: null, errors: ["try_on_2d_unavailable"] });
  await assert.rejects(generateTryOn2D(input), (error) => error.message === message && error.code === "try_on_2d_unavailable" && error.status === 503 && error.response.status === 503);
  assert.equal(harness.calls.length, 2);
  noDirectRequest();
});

test("current .NET envelope and structured errors retain actionable provider detail", async () => {
  const message = "Mô hình mặc thử chưa được cấu hình.";
  for (const body of [
    { success: false, message, data: null, errors: [message] },
    { success: false, message: "The request could not be completed.", data: null, errors: [{ code: "try_on_2d_not_configured", message }] },
    { title: "try_on_2d_unavailable", detail: message },
    { detail: { code: "try_on_2d_unavailable", message } },
  ]) {
    harness.respond(503, body);
    await assert.rejects(generateTryOn2D(input), (error) => error.message === message);
  }
  noDirectRequest();
});

test("cancelled 2D requests preserve cancellation and cannot start another inference", { timeout: 5000 }, async () => {
  harness.hold();
  const started = harness.nextRequest((call) => call.method === "POST");
  const controller = new AbortController();
  const rejected = assert.rejects(generateTryOn2D({ ...input, signal: controller.signal }), (error) => error.code === "ERR_CANCELED");
  await started;
  controller.abort();
  await rejected;
  assert.equal(harness.calls.length, 2);
  noDirectRequest();
});

test("actual network failures identify the FashionAI connection without sending images directly to AI", async () => {
  harness.drop();
  await assert.rejects(generateTryOn2D(input), /Không kết nối được máy chủ FashionAI/);
  assert.equal(harness.calls.length, 2);
  noDirectRequest();
});

test("actual Axios timeout warns that processing may continue and does not retry", { timeout: 5000 }, async () => {
  harness.hold();
  harness.service.setTestTimeout(50);
  await assert.rejects(generateTryOn2D(input), (error) => error.code === "ECONNABORTED" && /Quá thời gian chờ/.test(error.message) && /vẫn đang được xử lý/.test(error.message));
  assert.equal(harness.calls.length, 2);
  noDirectRequest();
});

test("expired authentication and missing configuration give readable errors without bypassing .NET", async () => {
  harness.respond(401, { success: false, message: "Authentication is required.", data: null, errors: [] });
  await assert.rejects(generateTryOn2D(input), /Vui lòng đăng nhập lại/);
  harness.respond(404, { success: false, message: "The requested resource was not found.", data: null, errors: ["The requested resource was not found."] });
  await assert.rejects(generateTryOn2D(input), /Máy chủ chưa cung cấp tính năng mặc thử 2D/);
  noDirectRequest();
});

test("2D status uses only .NET and preserves provider failures", async () => {
  const status = { available: false, provider: "local" };
  harness.respondStatus(200, envelope(status));
  assert.deepEqual(await getTryOn2DStatus(), status);
  harness.respondStatus(503, { success: false, message: "Mô hình đang khởi động.", data: null, errors: ["try_on_2d_unavailable"] });
  await assert.rejects(getTryOn2DStatus(), /Mô hình đang khởi động/);
  assert.equal(harness.calls[0].method, "GET");
  assert.equal(harness.calls[0].url, "/api/v1/recommendations/try-on-2d/status");
  noDirectRequest();
});

test("composite and unidentified results are rejected without another inference", async () => {
  for (const result of [compositeResult, { ...generativeResult, garment_extraction_mode: "unknown" }]) {
    harness.respond(200, envelope(result));
    await assert.rejects(generateTryOn2D(input), (error) => error.code === "TRY_ON_2D_GENERATIVE_REQUIRED");
  }
  noDirectRequest();
});

test("cache validation excludes legacy composites and incomplete generative results", () => {
  assert.equal(TRY_ON_2D_CACHE_VERSION, "generative-v3");
  assert.equal(isGenerativeTryOn2DResult(compositeResult), false);
  assert.equal(isGenerativeTryOn2DResult({ ...generativeResult, is_local_fallback: true }), false);
  assert.equal(isGenerativeTryOn2DResult({ ...generativeResult, result_image_base64: "" }), false);
  assert.equal(isGenerativeTryOn2DResult({ result_image_base64: "old-cached-output" }), false);
  for (const garment_extraction_mode of ["diffusion_inpaint_auto", "yolov8_mask_diffusion_inpaint", "mmdit_maskless_vton", "ootdiffusion_dresscode", "fashn_api_v1_6", "fashn_local_v1_5"]) assert.equal(isGenerativeTryOn2DResult({ ...generativeResult, garment_extraction_mode }), true);
});

const localStatus = { validation_metrics: { local_runtime_configured: true }, device: "local_cpu" };
const jobId = "1234567890abcdef1234567890abcdef";
const jobPath = `/api/v1/recommendations/try-on-2d/jobs/${jobId}`;
const queuedJob = { job_id: jobId, status: "queued", stage: "starting", completed_steps: 0, total_steps: 20, elapsed_seconds: 0 };
const localResult = { ...generativeResult, garment_extraction_mode: "fashn_local_v1_5" };
const response = (data, status = 200) => ({ status, body: envelope(data) });

test("local CPU generation submits once and polls progress until a genuine FASHN result", { timeout: 8000 }, async () => {
  let polls = 0;
  const progress = [];
  harness.route((call) => {
    if (call.url.endsWith("/status")) return response(localStatus);
    if (call.method === "POST") return response(queuedJob, 202);
    polls += 1;
    return response(polls === 1
      ? { ...queuedJob, status: "running", stage: "sampling", completed_steps: 2, elapsed_seconds: 30 }
      : { ...queuedJob, status: "succeeded", stage: "complete", completed_steps: 20, result: localResult });
  });
  assert.deepEqual(await generateTryOn2D({ ...input, onProgress: (job) => progress.push(job) }), localResult);
  assert.deepEqual(progress.map((job) => job.status), ["queued", "running", "succeeded"]);
  assert.equal(progress[1].completed_steps, 2);
  assert.equal(harness.calls.filter((call) => call.method === "POST").length, 1);
  assert.equal(harness.calls.find((call) => call.method === "POST").url, "/api/v1/recommendations/try-on-2d/jobs");
  assert.equal(harness.calls.filter((call) => call.url === jobPath && call.method === "GET").length, 2);
  assert.equal(harness.calls.some((call) => call.method === "DELETE"), false);
  noDirectRequest();
});

test("aborting while a local job waits sends one independent DELETE and no more polling", { timeout: 5000 }, async () => {
  harness.route((call) => call.url.endsWith("/status") ? response(localStatus) : response(queuedJob, call.method === "POST" ? 202 : 200));
  const controller = new AbortController();
  const deleted = harness.nextRequest((call) => call.method === "DELETE");
  await assert.rejects(generateTryOn2D({ ...input, signal: controller.signal, onProgress: () => controller.abort() }), (error) => error.code === "ERR_CANCELED");
  await deleted;
  assert.equal(harness.calls.filter((call) => call.method === "DELETE").length, 1);
  assert.equal(harness.calls.some((call) => call.url === jobPath && call.method === "GET"), false);
  noDirectRequest();
});

test("closing during submission still cancels the accepted CPU job when its ID arrives", { timeout: 5000 }, async () => {
  harness.route((call) => {
    if (call.url.endsWith("/status")) return response(localStatus);
    if (call.method === "POST") return { ...response(queuedJob, 202), delay: 100 };
    return response({ ...queuedJob, status: "cancelled" });
  });
  const posted = harness.nextRequest((call) => call.method === "POST");
  const controller = new AbortController();
  const rejected = assert.rejects(generateTryOn2D({ ...input, signal: controller.signal }), (error) => error.code === "ERR_CANCELED");
  await posted;
  const deleted = harness.nextRequest((call) => call.method === "DELETE");
  controller.abort();
  await rejected;
  await deleted;
  assert.equal(harness.calls.filter((call) => call.method === "POST").length, 1);
  assert.equal(harness.calls.filter((call) => call.method === "DELETE").length, 1);
  noDirectRequest();
});

test("a failed CPU job preserves its reason without falling through to external inference", async () => {
  harness.route((call) => call.url.endsWith("/status") ? response(localStatus) : response({ ...queuedJob, status: "failed", message: "Máy không đủ bộ nhớ để chạy mô hình." }, 202));
  await assert.rejects(generateTryOn2D(input), (error) => error.code === "TRY_ON_2D_JOB_FAILED" && error.message === "Máy không đủ bộ nhớ để chạy mô hình.");
  assert.equal(harness.calls.filter((call) => call.method === "POST").length, 1);
  assert.equal(harness.calls.some((call) => call.method === "DELETE"), false);
  noDirectRequest();
});

test("lost polling connection releases CPU work without another generation", { timeout: 5000 }, async () => {
  harness.route((call) => {
    if (call.url.endsWith("/status")) return response(localStatus);
    if (call.method === "POST") return response(queuedJob, 202);
    if (call.method === "GET") return { drop: true };
    return response({ ...queuedJob, status: "cancelled" });
  });
  const deleted = harness.nextRequest((call) => call.method === "DELETE");
  await assert.rejects(generateTryOn2D(input), /Không kết nối được máy chủ FashionAI/);
  await deleted;
  assert.equal(harness.calls.filter((call) => call.method === "POST").length, 1);
  noDirectRequest();
});

test("local success must still contain a genuine generative image", async () => {
  harness.route((call) => call.url.endsWith("/status") ? response(localStatus) : response({ ...queuedJob, status: "succeeded", result: compositeResult }, 202));
  await assert.rejects(generateTryOn2D(input), (error) => error.code === "TRY_ON_2D_GENERATIVE_REQUIRED");
  noDirectRequest();
});
