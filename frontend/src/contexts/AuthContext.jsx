import { createContext, useCallback, useMemo, useState } from "react";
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
  const [session, setSession] = useState(() => getDemoSession());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const login = useCallback(async ({ email, password, remember }) => {
    setLoading(true);
    setError(null);
    try {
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
    } catch {
      setError(SESSION_ERROR);
      return { ok: false, error: SESSION_ERROR };
    } finally {
      setLoading(false);
    }
  }, []);

  const register = useCallback(async (form) => {
    setLoading(true);
    setError(null);
    let createdUser = null;
    try {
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
    } catch {
      // Roll back only this failed attempt, so retrying won't hit a duplicate account.
      const index = MOCK_USERS.indexOf(createdUser);
      if (index !== -1) MOCK_USERS.splice(index, 1);
      setError(SESSION_ERROR);
      return { ok: false, error: SESSION_ERROR };
    } finally {
      setLoading(false);
    }
  }, []);

  const updateProfile = useCallback((updates) => {
    if (!session) return;
    const next = { ...session, ...updates };
    updateMockUserProfile(session.id, updates);
    const safe = setDemoSession(next);
    setSession({ ...safe, avatar: next.avatar ?? safe.avatar });
  }, [session]);

  const logout = useCallback(() => {
    clearDemoSession();
    setSession(null);
  }, []);

  const value = useMemo(
    () => ({ session, loading, error, login, register, updateProfile, logout, setError }),
    [session, loading, error, login, register, updateProfile, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
