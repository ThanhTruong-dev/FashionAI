import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAiQuota } from "../../contexts/AiQuotaContext";
import { getRecommendations } from "../../services/recommendService";

export default function useGenerateRecommendations() {
  const { quota, useQuota: consumeQuota } = useAiQuota();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const active = useRef(true);
  const inFlight = useRef(false);
  const navigate = useNavigate();
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);
  async function generate(criteria) {
    if (inFlight.current || quota <= 0) return;
    inFlight.current = true;
    setLoading(true);
    setError("");
    try {
      const result = await getRecommendations(criteria);
      if (!active.current) return;
      if (!result.outfits?.length)
        throw new Error("Chưa tìm thấy outfit phù hợp. Vui lòng thử lại.");
      const quotaAfter = consumeQuota();
      if (quotaAfter === null) throw new Error("Bạn đã hết lượt AI.");
      navigate("/ai-stylist/result", { state: { result, quotaAfter } });
    } catch (failure) {
      if (active.current)
        setError(failure.message || "Không thể tạo đề xuất. Vui lòng thử lại.");
    } finally {
      inFlight.current = false;
      if (active.current) setLoading(false);
    }
  }
  return { generate, loading, error };
}
