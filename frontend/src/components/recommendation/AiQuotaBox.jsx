import { useAiQuota } from "../../contexts/AiQuotaContext";

export default function AiQuotaBox({ topN }) {
  const { quota } = useAiQuota();
  return (
    <div className="my-5 border-t border-divider pt-4">
      <div className="flex items-center justify-between gap-3">
        <span className="text-xs text-muted">Số lượt AI hiện có</span>
        <strong className="text-lg text-primary">{quota} lượt</strong>
      </div>
      <p className="mt-3 text-xs leading-relaxed text-muted">
        1 lần tạo = 1 lượt AI, bao gồm {topN} outfit. Sau lần tạo này:{" "}
        {Math.max(0, quota - 1)} lượt. Không trừ lượt nếu xử lý thất bại.
      </p>
    </div>
  );
}
