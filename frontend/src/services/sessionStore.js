const KEY = "fashionai_live_session";
const REMEMBER_EMAIL_KEY = "fashionai_remember_email";
const CHANGED_EVENT = "fashionai-session-changed";

export function resolveUploadUrl(url) {
  if (!url || typeof url !== "string") return url;
  if (url.startsWith("/uploads/")) {
    try {
      const base = new URL(import.meta.env.VITE_API_BASE_URL || "http://localhost:5000/api/v1");
      return `${base.origin}${url}`;
    } catch {
      return url;
    }
  }
  return url;
}

function notifySessionChanged() {
  globalThis.window?.dispatchEvent(new Event(CHANGED_EVENT));
}

export function readSession() {
  try {
    const session = JSON.parse(sessionStorage.getItem(KEY) || localStorage.getItem(KEY) || "null");
    // Existing sessions also need a stable identity while their first refresh is in flight.
    return session
      ? {
          ...session,
          avatar: resolveUploadUrl(session.avatar),
          clientSessionId: session.clientSessionId || session.refreshToken || session.accessToken,
        }
      : null;
  } catch { return null; }
}

export function writeSession(session, remember = false) {
  const next = {
    ...session,
    avatar: resolveUploadUrl(session.avatar),
    clientSessionId: session.clientSessionId || crypto.randomUUID(),
  };
  const target = remember ? localStorage : sessionStorage;
  const other = remember ? sessionStorage : localStorage;
  target.setItem(KEY, JSON.stringify(next));
  other.removeItem(KEY);
  notifySessionChanged();
  return next;
}

export function clearSession() {
  sessionStorage.removeItem(KEY);
  localStorage.removeItem(KEY);
  localStorage.removeItem("accessToken");
  localStorage.removeItem("refreshToken");
  notifySessionChanged();
}

export function isSessionPersistent() {
  try {
    return sessionStorage.getItem(KEY) === null && localStorage.getItem(KEY) !== null;
  } catch {
    return false;
  }
}

export function getRememberedEmail() {
  try {
    return localStorage.getItem(REMEMBER_EMAIL_KEY) || "";
  } catch {
    return "";
  }
}

export function setRememberedEmail(email) {
  if (!email) return;
  try {
    localStorage.setItem(REMEMBER_EMAIL_KEY, String(email).trim());
  } catch {
    /* Email hint is optional when storage is unavailable. */
  }
}

export function patchSession(updates) {
  const current = readSession();
  if (!current) return null;
  return writeSession({ ...current, ...updates }, isSessionPersistent());
}

export function sessionFromAuthResponse(data) {
  return {
    id: data.userId,
    accountId: data.accountId,
    name: data.fullName,
    email: data.email,
    avatar: resolveUploadUrl(data.avatarUrl),
    role: data.role.toLowerCase(),
    isSuperAdmin: Boolean(data.isSuperAdmin),
    accessToken: data.accessToken,
    refreshToken: data.refreshToken,
    expiresAt: Date.now() + data.expiresIn * 1000,
  };
}
