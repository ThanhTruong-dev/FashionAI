import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
} from "react";

const AiQuotaContext = createContext(null);

export default function AiQuotaProvider({ children }) {
  const [quota, setQuota] = useState(12);
  const remaining = useRef(12);
  const addQuota = useCallback((amount) => {
    const value = Number(amount);
    if (!Number.isFinite(value) || value <= 0) return remaining.current;
    remaining.current += value;
    setQuota(remaining.current);
    return remaining.current;
  }, []);
  const useQuota = useCallback(() => {
    if (remaining.current <= 0) return null;
    remaining.current -= 1;
    setQuota(remaining.current);
    return remaining.current;
  }, []);
  return (
    <AiQuotaContext.Provider value={{ quota, useQuota, addQuota }}>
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
