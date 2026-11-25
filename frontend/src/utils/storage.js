function resolveStorage() {
  try {
    return typeof globalThis !== "undefined" && globalThis.localStorage
      ? globalThis.localStorage
      : null;
  } catch {
    return null;
  }
}

export function getStorageItem(key, fallback = null) {
  const storage = resolveStorage();
  if (!storage) return fallback;
  try {
    const value = storage.getItem(key);
    return value === null ? fallback : value;
  } catch {
    return fallback;
  }
}

export function setStorageItem(key, value) {
  const storage = resolveStorage();
  if (!storage) return false;
  try {
    storage.setItem(key, String(value));
    return true;
  } catch {
    return false;
  }
}

export function setStorageItemStrict(key, value) {
  const storage = resolveStorage();
  if (!storage) throw new Error("Trình duyệt không hỗ trợ lưu trữ cục bộ.");
  storage.setItem(key, String(value));
}

export function removeStorageItem(key) {
  const storage = resolveStorage();
  if (!storage) return false;
  try {
    storage.removeItem(key);
    return true;
  } catch {
    return false;
  }
}

export function readJsonStorage(key, fallback = null) {
  const raw = getStorageItem(key);
  if (raw === null) return fallback;
  try {
    return JSON.parse(raw);
  } catch {
    return fallback;
  }
}

export function writeJsonStorage(key, value) {
  try {
    return setStorageItem(key, JSON.stringify(value));
  } catch {
    return false;
  }
}
