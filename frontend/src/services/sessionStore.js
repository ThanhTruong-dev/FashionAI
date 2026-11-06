const KEY = "fashionai_live_session";
export function readSession() {
  try { return JSON.parse(sessionStorage.getItem(KEY) || localStorage.getItem(KEY) || "null"); } catch { return null; }
}
export function writeSession(session, remember = false) {
  sessionStorage.removeItem(KEY);
  localStorage.removeItem(KEY);
  (remember ? localStorage : sessionStorage).setItem(KEY, JSON.stringify(session));
  return session;
}
export function clearSession() {
  sessionStorage.removeItem(KEY);
  localStorage.removeItem(KEY);
  localStorage.removeItem("accessToken");
  localStorage.removeItem("refreshToken");
}
export function patchSession(updates) {
  const current = readSession();
  if (!current) return null;
  const remember = localStorage.getItem(KEY) !== null;
  return writeSession({ ...current, ...updates }, remember);
}
