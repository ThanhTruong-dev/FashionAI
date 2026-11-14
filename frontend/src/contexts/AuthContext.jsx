import { isRealApi } from "../config/features";
<<<<<<< Updated upstream
import { loginAccount, registerAccount } from "../services/authService";
import { signInGoogle } from "../services/onboardingService";
=======
import { loginAccount, loginWithFacebook as loginWithFacebookAccount, loginWithGoogle as loginWithGoogleAccount, registerAccount } from "../services/authService";
>>>>>>> Stashed changes
import { readSession, writeSession, clearSession, patchSession } from "../services/sessionStore";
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

  const acceptLogin = useCallback((data, remember = false) => {
    const next = { id: data.userId, accountId: data.accountId, name: data.fullName, email: data.email,
      avatar: data.avatarUrl, role: data.role.toLowerCase(), accessToken: data.accessToken,
      expiresAt: Date.now() + data.expiresIn * 1000 };
    writeSession(next, remember);
    setSession(next);
    return next;
  }, []);

  const loginWithGoogle = useCallback(async (credential, acceptTerms = false) => {
    setLoading(true); setError(null);
    try { return { ok: true, user: acceptLogin(await signInGoogle(credential, acceptTerms)) }; }
    catch (failure) { const message = errorMessage(failure); setError(message); return { ok: false, error: message }; }
    finally { setLoading(false); }
  }, [acceptLogin]);

  const login = useCallback(async ({ email, password, remember }) => {
    setLoading(true);
    setError(null);
    try {
      if (isRealApi("AUTH_API")) {
        const data = await loginAccount({ email, password, remember });
        const next = { id: data.userId, accountId: data.accountId, name: data.fullName, email: data.email, avatar: data.avatarUrl, role: data.role.toLowerCase(), accessToken: data.accessToken, expiresAt: Date.now() + data.expiresIn * 1000 };
        writeSession(next, remember);
        setSession(next);
        if (remember) localStorage.setItem("fashionai_remember_email", email.trim());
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
      const next = { id: data.userId, accountId: data.accountId, name: data.fullName, email: data.email, avatar: data.avatarUrl, role: data.role.toLowerCase(), accessToken: data.accessToken, expiresAt: Date.now() + data.expiresIn * 1000 };
      writeSession(next, false);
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
      const next = { id: data.userId, accountId: data.accountId, name: data.fullName, email: data.email, avatar: data.avatarUrl, role: data.role.toLowerCase(), accessToken: data.accessToken, expiresAt: Date.now() + data.expiresIn * 1000 };
      writeSession(next, false);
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
    clearSession();
    clearDemoSession();
    setSession(null);
  }, []);

  useEffect(() => {
    const expire = () => { setSession(null); setError("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."); };
    window.addEventListener("fashionai-session-expired", expire);
    return () => window.removeEventListener("fashionai-session-expired", expire);
  }, []);
  useEffect(() => {
    if (!isRealApi("ACCOUNT_API") || !session?.accessToken) return;
    let active = true;
    getAccount().then((data) => { if (active) setSession(patchSession(accountView(data))); }).catch((failure) => { if (active) setError(errorMessage(failure)); });
    return () => { active = false; };
  }, [session?.accessToken]);
  const acceptAccount = useCallback((data) => { const next = patchSession(data); setSession(next); return next; }, []);
  const value = useMemo(
<<<<<<< Updated upstream
    () => ({ session, loading, error, login, loginWithGoogle, acceptLogin, register, updateProfile, acceptAccount, logout, setError }),
    [session, loading, error, login, loginWithGoogle, acceptLogin, register, updateProfile, acceptAccount, logout],
=======
    () => ({ session, loading, error, login, loginWithGoogle, loginWithFacebook, register, updateProfile, acceptAccount, logout, setError }),
    [session, loading, error, login, loginWithGoogle, loginWithFacebook, register, updateProfile, acceptAccount, logout],
>>>>>>> Stashed changes
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
