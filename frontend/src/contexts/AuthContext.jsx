import { isRealApi } from "../config/features";
import { loginAccount, loginWithFacebook as loginWithFacebookAccount, loginWithGoogle as loginWithGoogleAccount, registerAccount } from "../services/authService";
import { readSession, writeSession, clearSession, patchSession, sessionFromAuthResponse } from "../services/sessionStore";
import { revokeSession } from "../services/api";
import { getAccount, accountView, saveAccount, saveFashion } from "../services/accountService";
import { errorMessage, fieldErrors } from "../services/apiErrors";
import { createContext, useCallback, useMemo, useState, useEffect } from "react";
import {
  MOCK_USERS,
  clearDemoSession,
  getDemoSession,
  registerDemoUser,
  setDemoSession,
  updateMockUserProfile,
} from "../mocks/auth";

// oxlint-disable-next-line react/only-export-components
export const AuthContext = createContext(null);

const SESSION_ERROR = "Không thể lưu phiên demo. Vui lòng cho phép lưu trữ của trình duyệt hoặc giải phóng dung lượng rồi thử lại.";

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => isRealApi("AUTH_API") ? readSession() : getDemoSession());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const login = useCallback(async ({ email, password, remember }) => {
    setLoading(true);
    setError(null);
    try {
      if (isRealApi("AUTH_API")) {
        const data = await loginAccount({ email, password, remember });
        const next = writeSession(sessionFromAuthResponse(data), remember);
        setSession(next);
        if (remember) {
          try { localStorage.setItem("fashionai_remember_email", email.trim()); } catch { /* Email hint is optional. */ }
        }
        return { ok: true, user: next };
      }
      await new Promise((resolve) => setTimeout(resolve, 650));
      const user = MOCK_USERS.find(
        (item) => item.email.toLowerCase() === email.trim().toLowerCase() && item._demoPassword === password,
      );
      if (!user) {
        const message = "Email hoặc mật khẩu không đúng. Tài khoản demo: demo@fashionai.example / Demo@1234 · Admin demo: admin@fashionai.example / Admin@1234";
        setError(message);
        return { ok: false, error: message };
      }
      const safe = setDemoSession(user);
      if (remember) {
        try { localStorage.setItem("fashionai_remember_email", user.email); } catch { /* Storage may be unavailable. */ }
      }
      setSession(safe);
      return { ok: true, user: safe };
    } catch (failure) {
      const message = isRealApi("AUTH_API") ? errorMessage(failure) : SESSION_ERROR;
      setError(message);
      return { ok: false, error: message };
    } finally {
      setLoading(false);
    }
  }, []);

  const loginWithGoogle = useCallback(async (idToken) => {
    setLoading(true);
    setError(null);
    try {
      if (!isRealApi("AUTH_API")) {
        throw new Error("Đăng nhập Google cần bật kết nối API thật.");
      }
      const data = await loginWithGoogleAccount(idToken);
      const next = writeSession(sessionFromAuthResponse(data), false);
      setSession(next);
      return { ok: true, user: next };
    } catch (failure) {
      const message = errorMessage(failure);
      setError(message);
      return { ok: false, error: message };
    } finally {
      setLoading(false);
    }
  }, []);

  const loginWithFacebook = useCallback(async (accessToken) => {
    setLoading(true);
    setError(null);
    try {
      if (!isRealApi("AUTH_API")) {
        throw new Error("Đăng nhập Facebook cần bật kết nối API thật.");
      }
      const data = await loginWithFacebookAccount(accessToken);
      const next = writeSession(sessionFromAuthResponse(data), false);
      setSession(next);
      return { ok: true, user: next };
    } catch (failure) {
      const message = failure.response?.status === 404
        ? "Backend chưa nạp API đăng nhập Facebook. Hãy cập nhật và khởi động lại backend sau khi áp dụng migration Facebook."
        : errorMessage(failure);
      setError(message);
      return { ok: false, error: message };
    } finally {
      setLoading(false);
    }
  }, []);

  const register = useCallback(async (form) => {
    setLoading(true);
    setError(null);
    let createdUser = null;
    try {
      if (isRealApi("AUTH_API")) {
        await registerAccount(form);
        return { ok: true, requiresLogin: true };
      }
      await new Promise((resolve) => setTimeout(resolve, 550));
      const result = registerDemoUser(form);
      if (!result.ok) {
        if (!result.field) setError(result.error);
        return result;
      }
      createdUser = result.user;
      const safe = setDemoSession(createdUser);
      setSession(safe);
      return { ok: true, user: safe };
    } catch (failure) {
      if (isRealApi("AUTH_API")) {
        const message = errorMessage(failure);
        setError(message);
        const errors = fieldErrors(failure);
        const first = Object.keys(errors)[0];
        const key = { displayName: "name", acceptTerms: "terms" }[first] || first;
        return { ok: false, error: errors[first] || message, field: key };
      }
      // Roll back only this failed attempt, so retrying won't hit a duplicate account.
      const index = MOCK_USERS.indexOf(createdUser);
      if (index !== -1) MOCK_USERS.splice(index, 1);
      setError(SESSION_ERROR);
      return { ok: false, error: SESSION_ERROR };
    } finally {
      setLoading(false);
    }
  }, []);

  const updateProfile = useCallback(async (updates) => {
    if (!session) return;
    if (isRealApi("ACCOUNT_API")) {
      const changes = updates.fashionProfile ? { fashionProfile: await saveFashion(updates.fashionProfile) } : await saveAccount({ ...session, ...updates });
      if (readSession()?.clientSessionId !== session.clientSessionId) return;
      const next = patchSession(changes);
      setSession(next);
      return next;
    }
    const next = { ...session, ...updates };
    updateMockUserProfile(session.id, updates);
    const safe = setDemoSession(next);
    setSession({ ...safe, avatar: next.avatar ?? safe.avatar });
  }, [session]);

  const logout = useCallback(() => {
    const current = isRealApi("AUTH_API") ? readSession() : null;
    clearSession();
    clearDemoSession();
    setSession(null);
    if (current?.refreshToken) void revokeSession(current.refreshToken).catch(() => {});
  }, []);

  useEffect(() => {
    const expire = () => { setSession(null); setError("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."); };
    const sync = () => { if (isRealApi("AUTH_API")) setSession(readSession()); };
    window.addEventListener("fashionai-session-expired", expire);
    window.addEventListener("fashionai-session-changed", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("fashionai-session-expired", expire);
      window.removeEventListener("fashionai-session-changed", sync);
      window.removeEventListener("storage", sync);
    };
  }, []);
  useEffect(() => {
    if (!isRealApi("ACCOUNT_API") || !session?.accessToken) return;
    let active = true;
    getAccount().then((data) => { if (active && readSession()?.clientSessionId === session.clientSessionId) setSession(patchSession(accountView(data))); }).catch((failure) => { if (active && readSession()?.clientSessionId === session.clientSessionId) setError(errorMessage(failure)); });
    return () => { active = false; };
  }, [session?.accessToken, session?.clientSessionId]);
  const acceptLogin = useCallback((data, remember) => {
    if (!isRealApi("AUTH_API")) {
      const safe = setDemoSession(data);
      setSession(safe);
      return safe;
    }
    const previous = readSession();
    const shouldRemember = typeof remember === "boolean"
      ? remember
      : sessionStorage.getItem("fashionai_live_session") === null && localStorage.getItem("fashionai_live_session") !== null;
    const next = writeSession(sessionFromAuthResponse(data), shouldRemember);
    setSession(next);
    if (previous?.refreshToken && previous.refreshToken !== next.refreshToken) {
      void revokeSession(previous.refreshToken).catch(() => {});
    }
    return next;
  }, []);
  const acceptAccount = useCallback((data) => { const next = patchSession(data); setSession(next); return next; }, []);
  const value = useMemo(
    () => ({ session, loading, error, login, loginWithGoogle, loginWithFacebook, register, updateProfile, acceptLogin, acceptAccount, logout, setError }),
    [session, loading, error, login, loginWithGoogle, loginWithFacebook, register, updateProfile, acceptLogin, acceptAccount, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
