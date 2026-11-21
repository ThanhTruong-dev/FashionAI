import test from "node:test";
import assert from "node:assert/strict";
import { createCheckoutPayment } from "../src/services/checkoutPayment.js";

function fixture() {
  const values = new Map([["checkout", "saved-request"]]);
  const storage = { getItem: (key) => values.get(key), setItem: (key, value) => values.set(key, value) };
  return { values, options: { storageKey: "checkout", packageCode: "inspiration", storage, newId: () => "fresh-request" } };
}

test("a Test/Live conflict creates a fresh request and preserves the chosen package", async () => {
  const { options, values } = fixture();
  const calls = [];
  const result = await createCheckoutPayment({ ...options, createPayment: async (payload) => {
    calls.push(payload);
    if (calls.length === 1) throw { response: { status: 409 } };
    return { id: payload.requestId, amount: 59000 };
  } });
  assert.deepEqual(calls, [
    { requestId: "saved-request", packageCode: "inspiration" },
    { requestId: "fresh-request", packageCode: "inspiration" },
  ]);
  assert.equal(result.requestId, "fresh-request");
  assert.equal(values.get("checkout"), "fresh-request");
});

test("network errors preserve the request ID and do not create another order", async () => {
  const { options, values } = fixture();
  let calls = 0;
  await assert.rejects(createCheckoutPayment({ ...options, createPayment: async () => { calls++; throw new Error("Network unavailable"); } }));
  assert.equal(calls, 1);
  assert.equal(values.get("checkout"), "saved-request");
});

test("an aborted checkout does not replace its request after a conflict", async () => {
  const { options, values } = fixture();
  const controller = new AbortController();
  await assert.rejects(createCheckoutPayment({ ...options, signal: controller.signal, createPayment: async () => {
    controller.abort(); throw { response: { status: 409 } };
  } }));
  assert.equal(values.get("checkout"), "saved-request");
});

test("a repeated conflict stops after one replacement", async () => {
  const { options } = fixture();
  let calls = 0;
  await assert.rejects(createCheckoutPayment({ ...options, createPayment: async () => { calls++; throw { response: { status: 409 } }; } }));
  assert.equal(calls, 2);
});

test("new purchase navigation gets a new request; refreshing it resumes that request", async () => {
  const { options } = fixture();
  let nextId = 0;
  const shared = { ...options, newId: () => `request-${++nextId}`, createPayment: async (payload) => ({ id: payload.requestId }) };
  const previous = await createCheckoutPayment({ ...shared, storageKey: "owner:starter:visit-1" });
  const another = await createCheckoutPayment({ ...shared, storageKey: "owner:starter:visit-2" });
  const refreshed = await createCheckoutPayment({ ...shared, storageKey: "owner:starter:visit-2" });
  assert.notEqual(previous.requestId, another.requestId);
  assert.equal(another.requestId, refreshed.requestId);
});
