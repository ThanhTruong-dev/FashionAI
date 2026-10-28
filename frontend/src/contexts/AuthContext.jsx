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

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => getDemoSession());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const login = useCallback(async ({ email, password, remember }) => {
    setLoading(true);
    setError(null);
    await new Promise((resolve) => setTimeout(resolve, 650));
    const user = MOCK_USERS.find(
      (item) => item.email.toLowerCase() === email.trim().toLowerCase() && item._demoPassword === password,
    );
    if (!user) {
      const message = "Email hoặc mật khẩu không đúng. Thử: demo@fashionai.example / Demo@1234";
      setError(message);
      setLoading(false);
      return { ok: false, error: message };
    }
    const safe = setDemoSession(user);
    if (remember) {
      try { localStorage.setItem("fashionai_remember_email", user.email); } catch { /* Storage may be unavailable. */ }
    }
    setSession(safe);
    setLoading(false);
    return { ok: true, user: safe };
  }, []);

  const register = useCallback(async (form) => {
    setLoading(true);
    setError(null);
    await new Promise((resolve) => setTimeout(resolve, 550));
    const result = registerDemoUser(form);
    if (!result.ok) {
      if (!result.field) setError(result.error);
      setLoading(false);
      return result;
    }
    const safe = setDemoSession(result.user);
    setSession(safe);
    setLoading(false);
    return { ok: true, user: safe };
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
