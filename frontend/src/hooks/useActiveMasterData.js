import { useEffect, useState } from "react";
import api from "../services/api";

export default function useActiveMasterData(group, enabled = true) {
  const [options, setOptions] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    api.get(`/master-data/${group}`, { signal: controller.signal })
      .then((response) => {
        if (!controller.signal.aborted) setOptions(response.data);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Không tải được danh sách lựa chọn. Vui lòng tải lại trang.");
      });
    return () => controller.abort();
  }, [enabled, group]);

  return { options, error };
}
