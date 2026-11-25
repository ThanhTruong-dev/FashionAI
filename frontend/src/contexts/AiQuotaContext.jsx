import { isRealApi } from "../config/features";
import { getMyAiQuota } from "../services/vipService";
import { useAuth } from "../hooks/useAuth";
import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
  useEffect,
} from "react";

const AiQuotaContext = createContext(null);

export default function AiQuotaProvider({ children }) {
  const [quota, setQuota] = useState(2);
  const remaining = useRef(2);
  const { session } = useAuth();

  const refreshQuota = useCallback(async () => {
    if (!isRealApi("RECOMMENDATION_API")) return remaining.current;
    try {
      const data = await getMyAiQuota();
      const value = typeof data?.quotaBalance === "number" ? data.quotaBalance : 2;
      remaining.current = value;
      setQuota(value);
      return value;
    } catch {
      return remaining.current;
    }
  }, []);

  useEffect(() => {
    if (!session || !isRealApi("RECOMMENDATION_API")) return undefined;
    let active = true;
    getMyAiQuota()
      .then((data) => {
        if (!active) return;
        const value = typeof data?.quotaBalance === "number" ? data.quotaBalance : 2;
        remaining.current = value;
        setQuota(value);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [session]);

  const addQuota = useCallback((amount) => {
    const value = Number(amount);
    if (!Number.isFinite(value) || value <= 0) return remaining.current;
    remaining.current = (remaining.current ?? 0) + value;
    setQuota(remaining.current);
    return remaining.current;
  }, []);

  const useQuota = useCallback(() => {
    const current = remaining.current ?? quota ?? 0;
    if (current <= 0) return null;
    const next = Math.max(0, current - 1);
    remaining.current = next;
    setQuota(next);
    if (isRealApi("RECOMMENDATION_API")) {
      refreshQuota().catch(() => {});
    }
    return next;
  }, [quota, refreshQuota]);

  return (
    <AiQuotaContext.Provider value={{ quota, useQuota, addQuota, refreshQuota }}>
      {children}
    </AiQuotaContext.Provider>
  );
}

// The public API intentionally keeps the provider and its context hook together.
// oxlint-disable-next-line react/only-export-components
export function useAiQuota() {
  const context = useContext(AiQuotaContext);
  if (!context) throw new Error("useAiQuota requires AiQuotaProvider");
  return context;
}
