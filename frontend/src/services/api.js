import axios from "axios";
import { readSession, clearSession, patchSession, sessionFromAuthResponse } from "./sessionStore";
import { errorMessage } from "./apiErrors";

const options = { baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:5000/api/v1", timeout: Number(import.meta.env.VITE_API_TIMEOUT) || 60000 };
const apiClient = axios.create(options);
// Refresh has no auth interceptors, so its own 401 cannot recursively refresh.
const refreshClient = axios.create(options);
let pendingRefresh = null;
const isAuthRequest = (config) => {
  const path = config?.url?.split("?")[0] || "";
  if (/(?:^|\/)auth\/google\/link\/?$/.test(path)) return false;
  return /(?:^|\/)(?:auth(?:\/|$)|onboarding\/google\/?$|password-reset(?:\/|$))/.test(path);
};
const sessionChangedError = () => Object.assign(new Error("Phiên đăng nhập đã thay đổi."), { code: "ERR_CANCELED" });
const isSameSession = (current, expected) => Boolean(current && expected && current.clientSessionId === expected.clientSessionId);

function expireSession(expected) {
  const current = readSession();
  if (!isSameSession(current, expected) || current.refreshToken !== expected.refreshToken || current.accessToken !== expected.accessToken) return;
  clearSession();
  globalThis.window?.dispatchEvent(new Event("fashionai-session-expired"));
}

function refreshSession(expected) {
  const current = readSession();
  if (!isSameSession(current, expected)) return Promise.reject(sessionChangedError());
  if (current.accessToken !== expected.accessToken) return Promise.resolve(current);
  if (pendingRefresh?.clientSessionId === current.clientSessionId && pendingRefresh.refreshToken === current.refreshToken) return pendingRefresh.promise;
  if (!current.refreshToken) {
    expireSession(current);
    return Promise.reject(new Error("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."));
  }
  const refresh = { clientSessionId: current.clientSessionId, refreshToken: current.refreshToken };
  const performRefresh = async () => {
      // Another tab may have completed a rotation while this tab waited for its lock.
      const latestBeforeRefresh = readSession();
      if (!isSameSession(latestBeforeRefresh, current)) throw sessionChangedError();
      if (latestBeforeRefresh.accessToken !== current.accessToken || latestBeforeRefresh.refreshToken !== current.refreshToken)
        return latestBeforeRefresh;
      const response = await refreshClient.post("/auth/refresh", { refreshToken: current.refreshToken });
      const envelope = response.data;
      const data = envelope?.success === true ? envelope.data : null;
      if (!data?.accessToken || !data.refreshToken || !data.role || !(data.expiresIn > 0) || (current.id && data.userId !== current.id)) {
        throw new Error(envelope?.message || "Không thể gia hạn phiên đăng nhập.");
      }
      if (refresh.revokeOnComplete) {
        await refreshClient.post("/auth/logout", { refreshToken: data.refreshToken }, { timeout: 5000 });
        throw sessionChangedError();
      }
      const latest = readSession();
      if (!isSameSession(latest, current) || latest.refreshToken !== current.refreshToken) {
        await refreshClient.post("/auth/logout", { refreshToken: data.refreshToken }, { timeout: 5000 });
        throw sessionChangedError();
      }
      return patchSession(sessionFromAuthResponse(data));
  };
  refresh.promise = (async () => {
    try {
      const locks = globalThis.navigator?.locks;
      return await (locks?.request
        ? locks.request(`fashionai-refresh:${current.clientSessionId}`, performRefresh)
        : performRefresh());
    } catch (error) {
      expireSession(current);
      error.message = errorMessage(error);
      throw error;
    } finally {
      if (pendingRefresh === refresh) pendingRefresh = null;
    }
  })();
  pendingRefresh = refresh;
  return refresh.promise;
}

apiClient.interceptors.request.use(async (config) => {
  if (isAuthRequest(config)) {
    config.headers.delete("Authorization");
    return config;
  }
  let session = readSession();
  if (config._authSessionId && config._authSessionId !== session?.clientSessionId) throw sessionChangedError();
  if (session?.refreshToken && session.expiresAt <= Date.now() && !config._authRetried) session = await refreshSession(session);
  if (session && !isSameSession(readSession(), session)) throw sessionChangedError();
  if (session?.accessToken) config.headers.Authorization = `Bearer ${session.accessToken}`;
  else config.headers.delete("Authorization");
  config._authSessionId = session?.clientSessionId;
  config._authAccessToken = session?.accessToken;
  return config;
});

apiClient.interceptors.response.use((response) => {
  const envelope = response.data;
  if (envelope && typeof envelope.success === "boolean" && "data" in envelope) {
    if (!envelope.success) return Promise.reject(Object.assign(new Error(envelope.message), { response }));
    response.data = envelope.data;
    response.apiMessage = envelope.message;
  }
  return response;
}, async (error) => {
  error.message = errorMessage(error);
  const config = error.config;
  if (error.response?.status !== 401 || !config || isAuthRequest(config)) throw error;
  const current = readSession();
  if (!current || !config._authSessionId || config._authSessionId !== current.clientSessionId) throw error;
  if (config._authRetried) {
    if (current.accessToken === config._authAccessToken) expireSession(current);
    throw error;
  }
  config._authRetried = true;
  // A delayed 401 can arrive after another request already rotated the tokens.
  const next = current.accessToken !== config._authAccessToken ? current : await refreshSession(current);
  if (!isSameSession(readSession(), next)) throw sessionChangedError();
  return apiClient(config);
});
export default apiClient;

export function revokeSession(refreshToken) {
  if (pendingRefresh?.refreshToken === refreshToken) pendingRefresh.revokeOnComplete = true;
  return refreshClient.post("/auth/logout", { refreshToken }, { timeout: 5000 });
}
