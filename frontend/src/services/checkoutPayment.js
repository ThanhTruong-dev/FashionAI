// Keep retries of an uncertain request idempotent. Only an explicit conflict
// proves that the saved identifier belongs to an incompatible checkout.
export async function createCheckoutPayment({
  storageKey, packageCode, signal, createPayment,
  storage = window.sessionStorage,
  newId = () => crypto.randomUUID(),
}) {
  let requestId = storage.getItem(storageKey);
  if (!requestId) {
    requestId = newId();
    storage.setItem(storageKey, requestId);
  }
  try {
    const order = await createPayment({ requestId, packageCode }, signal);
    return { order, requestId };
  } catch (error) {
    if (signal?.aborted || error.response?.status !== 409) throw error;
    requestId = newId();
    storage.setItem(storageKey, requestId);
    const order = await createPayment({ requestId, packageCode }, signal);
    return { order, requestId };
  }
}
