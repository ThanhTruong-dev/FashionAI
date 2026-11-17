import { act } from "react";
import { createRoot } from "react-dom/client";
import TryOn2DModal from "../src/components/recommendation/TryOn2DModal";
import apiClient from "../src/services/api";
import "../src/index.css";

// Open /tests/tryon-2d-modal.html with Vite. No request leaves the browser:
// only the Axios transport is replaced; the actual modal, hooks and service run.
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const calls = [];
const statusCalls = [];
const pollCalls = [];
const cancellationCalls = [];
let localRuntime = false;
const envelope = (data) => ({ success: true, message: "Synthetic browser fixture", data, errors: null });
apiClient.defaults.adapter = (config) => new Promise((resolve, reject) => {
  const abort = () => reject(Object.assign(new Error("cancelled"), { code: "ERR_CANCELED" }));
  const finish = (callback) => (value) => {
    config.signal?.removeEventListener("abort", abort);
    callback(value);
  };
  const succeed = finish(resolve);
  const fail = finish(reject);
  const call = {
    config,
    resolve: (data) => succeed({ status: 200, statusText: "OK", data: envelope(data), headers: {}, config }),
    reject: (status, data) => fail(Object.assign(new Error(`Request failed with status ${status}`), {
      response: { status, data, headers: {}, config }, config,
    })),
  };
  if (config.signal?.aborted) { abort(); return; }
  config.signal?.addEventListener("abort", abort, { once: true });
  if (config.method === "get" && config.url.endsWith("/status")) {
    statusCalls.push(call);
    call.resolve({ validation_metrics: { local_runtime_configured: localRuntime }, device: localRuntime ? "local_cpu" : "remote" });
  } else if (config.method === "get") {
    pollCalls.push(call);
  } else if (config.method === "delete") {
    cancellationCalls.push(call);
    call.resolve({ job_id: config.url.split("/").at(-1), status: "cancelled" });
  } else {
    calls.push(call);
  }
});
const output = document.getElementById("checks");
const root = createRoot(document.getElementById("modal-root"));
const checks = [];
const assert = (condition, message) => { if (!condition) throw new Error(message); };
const record = (message) => { checks.push(`PASS: ${message}`); output.textContent = checks.join("\n"); };
const image = (color) => {
  const canvas = document.createElement("canvas");
  canvas.width = 4;
  canvas.height = 4;
  const context = canvas.getContext("2d");
  context.fillStyle = color;
  context.fillRect(0, 0, 4, 4);
  return canvas.toDataURL("image/png").split(",")[1];
};
// Synthetic image/metadata fixtures exercise UI behavior, not visual model quality.
const result = (color) => ({
  status: "ok",
  category_used: "upper",
  garment_extraction_mode: "mmdit_maskless_vton",
  model_version: "Synthetic generative contract fixture (not an inference)",
  result_image_base64: image(color),
  warped_garment_base64: image("#ddd"),
  warnings: [],
});
const initialPersonImage = new File(["person-a"], "person.png", { type: "image/png" });
let props = {
  isOpen: true,
  onClose: () => render({ isOpen: false }),
  outfit: { id: "browser-test-outfit", title: "Trang phục thử", image: `data:image/png;base64,${image("#9aa")}` },
  initialPersonImage,
};
const render = async (updates = {}) => {
  props = { ...props, ...updates };
  await act(async () => { root.render(<TryOn2DModal {...props} />); });
};
const settle = async (call, data) => {
  await act(async () => { call.resolve(data); });
};
const upload = async (slot, contents) => {
  const input = document.querySelectorAll('input[type="file"]')[slot];
  const transfer = new DataTransfer();
  // Same name/type/size: identity must still distinguish each replacement.
  transfer.items.add(new File([contents], "person.png", { type: "image/png" }));
  await act(async () => {
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
};
const generate = async () => {
  await act(async () => {
    [...document.querySelectorAll("button")].find((button) => button.textContent.trim() === "Tạo ảnh mặc thử").click();
  });
};
const displayed = (data) => [...document.querySelectorAll("img")].some((img) => img.src === `data:image/png;base64,${data.result_image_base64}`);
const clickButton = async (label) => {
  await act(async () => {
    const button = [...document.querySelectorAll("button")].find((item) => item.textContent.trim() === label);
    assert(button, `Button not found: ${label}`);
    button.click();
  });
};
const waitFor = async (predicate, message) => {
  const deadline = Date.now() + 5000;
  while (!predicate() && Date.now() < deadline) {
    await act(async () => { await new Promise((done) => setTimeout(done, 25)); });
  }
  assert(predicate(), message);
};

async function runRegressionChecks() {
try {
  await render();
  assert(statusCalls.length === 1, "opening should only perform the read-only readiness request");
  assert(calls.length === 0, "opening must not send photos to an external provider");
  assert(document.getElementById("tryon-upload-notice")?.textContent.includes("dịch vụ thử đồ trên Hugging Face"), "destination must be visible before generation");
  await generate();
  assert(calls.length === 1, "explicit generation should start one request");
  assert(statusCalls.length === 2, "generation rechecks readiness without uploading photos twice");
  record("Read-only status GETs do not upload photos; generation requires an explicit click");
  const original = result("#e11");
  await settle(calls[0], original);
  assert(displayed(original), "first image must be displayed");
  assert(document.body.textContent.includes("Ảnh mặc thử AI"), "generative result must be labelled as AI try-on");
  assert(!document.querySelector("details")?.textContent.includes("IDM-VTON"), "result details must not advertise a provider that did not run");
  record("Result label reflects the accepted generative provider contract");

  await render({ isOpen: false });
  await render({ isOpen: true });
  assert(calls.length === 1 && displayed(original), "same inputs should reuse the cached result");
  record("Reopening identical inputs reuses the preview");

  await upload(0, "person-b");
  assert(calls.length === 1 && !displayed(original), "new person must clear cache display without sending photos");
  await generate();
  assert(calls.length === 2, "new person is only sent after an explicit generation click");
  const newer = result("#1e1");
  await settle(calls[1], newer);
  assert(displayed(newer), "second person's result must be visible");
  record("Different person with the same filename cannot reuse another person's preview");

  await upload(0, "person-c");
  await generate();
  const stale = calls.at(-1);
  await upload(0, "person-d");
  assert(stale.config.signal.aborted && calls.at(-1) === stale, "changing person cancels without automatically sending the new photo");
  await generate();
  const current = calls.at(-1);
  assert(stale !== current && stale.config.signal.aborted, "replacing the person must abort the old request");
  const fresh = result("#11e");
  await settle(current, fresh);
  await settle(stale, result("#ee1"));
  assert(displayed(fresh), "late response must not overwrite the current person");
  record("Late response cannot overwrite a newer person image");

  const beforeGarmentChange = calls.length;
  await upload(1, "garment1");
  assert(calls.length === beforeGarmentChange, "changing garment must not automatically send photos");
  await generate();
  const oldGarment = calls.at(-1);
  await act(async () => {
    const select = document.getElementById("tryon-slot-select");
    select.value = "dress";
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
  assert(calls.at(-1) === oldGarment, "changing category must not automatically start generation");
  await generate();
  const dressCall = calls.at(-1);
  assert(oldGarment.config.signal.aborted, "category changes must abort the previous garment request");
  assert(dressCall.config.data.get("category") === "dress", "new request must use the chosen category");
  const dressResult = { ...result("#e1e"), category_used: "dress" };
  await settle(dressCall, dressResult);
  await settle(oldGarment, result("#1ee"));
  assert(displayed(dressResult), "old garment/category response must not replace current selection");
  record("Garment/category changes are isolated from pending responses");

  const preservedPersonSrc = document.querySelector('img[alt="Ảnh gốc của người dùng"]').src;
  const preservedGarmentSrc = document.querySelector('img[alt="Trang phục thử"]').src;
  await generate();
  assert(!displayed(dressResult), "retry must clear the previous result before inference");
  const composite = { ...result("#123"), garment_extraction_mode: "rmbg14_segformer_pose_composite", model_version: "Legacy local composite" };
  await settle(calls.at(-1), composite);
  assert(!displayed(composite) && !displayed(dressResult), "composite output and stale success must remain hidden");
  assert(document.querySelector('[role="alert"]')?.textContent.includes("mô hình tạo sinh"), "composite rejection must explain why no result is shown");
  assert(document.querySelector('img[alt="Ảnh gốc của người dùng"]').src === preservedPersonSrc, "error must keep the person photo");
  assert(document.querySelector('img[alt="Trang phục thử"]').src === preservedGarmentSrc, "error must keep the garment photo");
  assert(document.body.textContent.includes("không bảo đảm có GPU"), "token help must not promise GPU access");
  record("Composite success is rejected with clear guidance and both input photos preserved");

  const previousCallCount = calls.length;
  await act(async () => {
    document.querySelector('[role="alert"] button').click();
  });
  assert(calls.length === previousCallCount + 1, "inline retry must start a fresh request");
  assert(calls.at(-1).config.data.get("personImage").name === "person.png", "retry must send the selected person photo");
  assert(calls.at(-1).config.data.get("garmentImage").name === "person.png", "retry must send the selected garment photo");
  await settle(calls.at(-1), result("#129"));
  assert(!document.querySelector('[role="alert"]'), "successful retry clears the error");
  record("Inline retry reuses the selected input photos and can recover");

  const rejectedOutfit = { ...props.outfit, id: "composite-cache-regression" };
  const beforeOutfitChange = calls.length;
  await render({ outfit: rejectedOutfit });
  assert(calls.length === beforeOutfitChange, "changing outfit must not automatically send photos");
  await generate();
  await settle(calls.at(-1), composite);
  const beforeReopen = calls.length;
  await render({ isOpen: false });
  await render({ isOpen: true });
  assert(calls.length === beforeReopen && !displayed(composite), "reopening rejected output must show no cached composite or automatic upload");
  await generate();
  assert(calls.length === beforeReopen + 1, "retrying rejected output must start a fresh request");
  await settle(calls.at(-1), result("#918"));
  record("Rejected composite results never enter the session cache");

  await upload(0, "person-e");
  await generate();
  const closedCall = calls.at(-1);
  await render({ isOpen: false });
  assert(closedCall.config.signal.aborted, "closing must abort the request");
  await settle(closedCall, result("#777"));
  assert(!document.querySelector('[role="dialog"]'), "late response must not reopen a closed modal");
  record("Closing rejects a late result and keeps the modal closed");

  await render({ isOpen: true, outfit: { ...props.outfit, id: "provider-error-check" } });
  await generate();
  const failedUpload = calls.at(-1);
  await act(async () => failedUpload.reject(503, {
    success: false, message: "Mô hình mặc thử chưa sẵn sàng. Hãy thử lại sau.", data: null,
    errors: ["try_on_2d_unavailable"],
  }));
  assert(document.querySelector('[role="alert"]')?.textContent.includes("Mô hình mặc thử chưa sẵn sàng"), "wrapped provider 503 must retain its clear message");
  assert(!document.querySelector('[role="alert"]')?.textContent.includes("Network Error"), "provider failure must not turn into Network Error");
  assert(calls.at(-1) === failedUpload, "provider failure must not cause another image upload");
  record("Wrapped provider 503 remains readable and cannot trigger another upload");

  const beforeLocalOpen = calls.length;
  localRuntime = true;
  await render({ isOpen: false });
  await render({ isOpen: true, outfit: { ...props.outfit, id: "local-progress-check" } });
  assert(calls.length === beforeLocalOpen, "opening the local modal must only check status");
  const notice = document.getElementById("tryon-upload-notice")?.textContent;
  assert(notice.includes("trên máy này") && notice.includes("CPU"), "local processing notice must identify the local CPU");
  assert(!notice.includes("Hugging Face"), "local processing must not show an external upload notice");
  assert(!document.querySelector('input[aria-label="Hugging Face access token"]'), "local processing must not request a provider token");
  record("Local readiness shows CPU processing guidance without an external-upload notice");

  await generate();
  const localUpload = calls.at(-1);
  assert(localUpload.config.url.endsWith("/try-on-2d/jobs"), "configured local generation must submit a background job");
  const jobId = "1234567890abcdef1234567890abcdef";
  const queued = { job_id: jobId, status: "queued", stage: "starting", completed_steps: 0, total_steps: 20, elapsed_seconds: 0 };
  await settle(localUpload, queued);
  assert(document.body.textContent.includes("Đang chờ xử lý"), "queued job stage must be visible");
  await waitFor(() => pollCalls.length > 0, "queued local job must poll for progress");
  await settle(pollCalls.at(-1), { ...queued, status: "running", stage: "sampling", completed_steps: 3, elapsed_seconds: 185 });
  assert(document.body.textContent.includes("Bước 3/20"), "completed and total denoising steps must be shown");
  assert(document.body.textContent.includes("3 phút 5 giây"), "elapsed processing time must be shown");
  assert(document.querySelector("progress")?.value === 3, "progress element must match the reported step");
  assert(document.body.textContent.includes("Mỗi bước có thể mất vài phút"), "slow CPU processing must have truthful guidance");
  const pollCount = pollCalls.length;
  await waitFor(() => pollCalls.length > pollCount, "running local job must keep polling");
  const generated = { ...result("#7c3"), garment_extraction_mode: "fashn_local_v1_5", model_version: "Synthetic FASHN UI fixture — not model-quality evidence" };
  await settle(pollCalls.at(-1), { ...queued, status: "succeeded", stage: "complete", completed_steps: 20, elapsed_seconds: 220, result: generated });
  assert(displayed(generated), "completed local result must replace the progress panel");
  assert(!document.querySelector("progress"), "completed job must stop showing an active progress bar");
  assert(document.querySelector("details")?.textContent.includes("Synthetic FASHN UI fixture"), "synthetic result provenance must remain visible in details");
  assert(calls.at(-1) === localUpload, "polling must not re-upload either input image");
  record("Local job displays real reported steps/time and renders its labelled synthetic completion result");

  await upload(0, "local-cancel-person");
  await generate();
  const cancelledUpload = calls.at(-1);
  const cancellationJob = { ...queued, job_id: "abcdef1234567890abcdef1234567890" };
  await settle(cancelledUpload, cancellationJob);
  const beforeCancel = cancellationCalls.length;
  const beforeCancelPolls = pollCalls.length;
  await clickButton("Hủy tác vụ");
  assert(cancellationCalls.length === beforeCancel + 1, "cancel must send a DELETE for the CPU job");
  assert(cancellationCalls.at(-1).config.url.endsWith(cancellationJob.job_id), "cancel must target the current job");
  assert(!cancellationCalls.at(-1).config.signal?.aborted, "job cancellation must use an independent request");
  assert(!document.querySelector("progress"), "cancel must clear active progress immediately");
  await act(async () => { await new Promise((done) => setTimeout(done, 1600)); });
  assert(pollCalls.length === beforeCancelPolls, "cancelled job must stop polling");
  assert(calls.at(-1) === cancelledUpload, "cancel must not re-upload photos");
  record("Cancel releases the CPU job with one DELETE and stops polling without another upload");

  await generate();
  const pendingSubmission = calls.at(-1);
  const beforePendingCancel = cancellationCalls.length;
  await render({ isOpen: false });
  await settle(pendingSubmission, { ...queued, job_id: "fedcba0987654321fedcba0987654321" });
  assert(cancellationCalls.length === beforePendingCancel + 1, "closing during submission must cancel the job once its ID arrives");
  assert(!document.querySelector('[role="dialog"]'), "accepted late job must not reopen the modal");
  record("Closing during local submission cancels the accepted job after its ID arrives");

  output.dataset.status = "passed";
  output.textContent += `\n\nAll ${checks.length} browser checks passed.`;
} catch (error) {
  output.dataset.status = "failed";
  output.textContent += `\nFAIL: ${error.message}\n${error.stack}`;
  await act(async () => root.unmount());
}
}

async function runVisualPreview() {
  // Start Vite with tests/vite.visual-qa.config.js; files stay in the repo.
  // The legacy real composite is deliberately rejected: this is an error-state
  // layout preview, never evidence of successful generative inference.
  const assetRoot = `/@fs/${import.meta.env.QA_REPO_ROOT}`;
  const personUrl = `${assetRoot}/ai-service/uploads/body.jpg`;
  const garmentUrl = `${assetRoot}/ai-service/datasets/recommendation_body_shape_v1/images/0798969001.jpg`;
  const resultUrl = `${assetRoot}/artifacts/local-test/tryon-2d-fit/after-result.png`;
  const [personResponse, resultResponse] = await Promise.all([fetch(personUrl), fetch(resultUrl)]);
  if (!personResponse.ok || !resultResponse.ok) throw new Error("Missing local visual QA assets");
  const person = new File([await personResponse.blob()], "body.jpg", { type: "image/jpeg" });
  const resultBlob = await resultResponse.blob();
  const resultBase64 = await new Promise((resolveImage, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolveImage(String(reader.result).split(",")[1]);
    reader.onerror = reject;
    reader.readAsDataURL(resultBlob);
  });
  document.querySelector("h1").hidden = true;
  output.hidden = true;
  document.body.style.background = "#f7f4f3";
  await render({ initialPersonImage: person, outfit: { id: "visual-0798969001", title: "Đầm sơ mi màu be", category: "dress", image: garmentUrl } });
  await generate();
  await settle(calls.at(-1), {
    status: "ok", category_used: "dress",
    garment_extraction_mode: "rmbg14_segformer_pose_composite",
    model_version: "RMBG-1.4 + SegFormer-B2-Clothes + YOLOv8-Pose (Pre-trained Local)",
    result_image_base64: resultBase64, warped_garment_base64: "",
    warnings: ["Ảnh mặc thử chỉ mang tính tham khảo phối đồ, không xác nhận kích cỡ thực tế."], inference_ms: 1200,
  });
  await Promise.all([...document.images].map((imageElement) => imageElement.decode().catch(() => {})));
  await document.fonts.ready;
  if (new URLSearchParams(location.search).get("scroll") === "result") {
    document.querySelector('[role="alert"]')?.scrollIntoView({ block: "start" });
  }
  assert(document.querySelector('[role="alert"]'), "legacy composite visual fixture must show the rejection state");
  output.dataset.status = "visual-rejection-ready";
  document.documentElement.dataset.qaReady = "true";
  document.documentElement.dataset.qaLayout = JSON.stringify({ viewport: innerWidth, body: document.body.scrollWidth, dialog: document.querySelector("[role=dialog]")?.firstElementChild?.getBoundingClientRect().toJSON() });
}

if (new URLSearchParams(location.search).has("visual")) {
  runVisualPreview().catch((error) => { output.hidden = false; output.textContent = error.stack; });
} else {
  runRegressionChecks();
}



