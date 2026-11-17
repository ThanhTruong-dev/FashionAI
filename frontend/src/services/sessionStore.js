const KEY = "fashionai_live_session";
const CHANGED_EVENT = "fashionai-session-changed";

function notifySessionChanged() {
  globalThis.window?.dispatchEvent(new Event(CHANGED_EVENT));
}

export function readSession() {
  try {
    const session = JSON.parse(sessionStorage.getItem(KEY) || localStorage.getItem(KEY) || "null");
    // Existing sessions also need a stable identity while their first refresh is in flight.
    return session ? { ...session, clientSessionId: session.clientSessionId || session.refreshToken || session.accessToken } : null;
  } catch { return null; }
}

export function writeSession(session, remember = false) {
  const next = { ...session, clientSessionId: session.clientSessionId || crypto.randomUUID() };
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

export function patchSession(updates) {
  const current = readSession();
  if (!current) return null;
  const remember = sessionStorage.getItem(KEY) === null && localStorage.getItem(KEY) !== null;
  return writeSession({ ...current, ...updates }, remember);
}

export function sessionFromAuthResponse(data) {
  return {
    id: data.userId,
    accountId: data.accountId,
    name: data.fullName,
    email: data.email,
    avatar: data.avatarUrl,
    role: data.role.toLowerCase(),
    accessToken: data.accessToken,
    refreshToken: data.refreshToken,
    expiresAt: Date.now() + data.expiresIn * 1000,
  };
}
