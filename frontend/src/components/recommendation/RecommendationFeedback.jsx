import { useEffect, useState } from "react";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { submitAiFeedback, getAiFeedbacks } from "../../services/feedbackService";
import Button from "../common/Button";

export default function RecommendationFeedback({ runId, itemId, productName }) {
  const [isLiked, setIsLiked] = useState(null);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    if (!runId || !itemId) return;
    getAiFeedbacks({ runId }).then((data) => {
      const item = data.items?.find((value) => Number(value.run_id) === Number(runId) && Number(value.item_id) === Number(itemId));
      if (active && item) { setIsLiked(typeof item.isLiked === "boolean" ? item.isLiked : item.rating >= 4); setComment(item.comment || ""); }
    }).catch(() => {}).finally(() => {});
    return () => { active = false; };
  }, [runId, itemId]);

  async function submit(event) {
    event.preventDefault();
    if (typeof isLiked !== "boolean") return;
    setBusy(true); setError(""); setMessage("");
    try {
      await submitAiFeedback({ runId, itemId, isLiked, comment });
      setMessage(isLiked ? "Đã ghi nhận đánh giá: Hợp gu." : "Đã ghi nhận đánh giá: Chưa ưng.");
    } catch (failure) { setError(failure.message || "Không thể gửi góp ý."); }
    finally { setBusy(false); }
  }

  if (!runId || !itemId) return <p className="mt-5 text-xs text-muted">Chưa có liên kết lịch sử để đánh giá sản phẩm này.</p>;
  return <form onSubmit={submit} className="mt-5 space-y-3 border-t border-line pt-4" aria-label={`Góp ý cho ${productName}`}>
    <p className="text-sm font-semibold">Set đồ này có hợp gu bạn không?</p>
    <div className="flex flex-wrap gap-2">
      <button type="button" aria-pressed={isLiked === true} onClick={() => { setIsLiked(true); setMessage(""); setError(""); }} className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-2 text-xs font-semibold ${isLiked === true ? "border-emerald-600 bg-emerald-50 text-emerald-800" : "border-line hover:bg-cream"}`}><ThumbsUp size={14} /> Hợp gu</button>
      <button type="button" aria-pressed={isLiked === false} onClick={() => { setIsLiked(false); setMessage(""); setError(""); }} className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-2 text-xs font-semibold ${isLiked === false ? "border-rose-600 bg-rose-50 text-rose-800" : "border-line hover:bg-cream"}`}><ThumbsDown size={14} /> Chưa ưng</button>
    </div>
    <label className="block text-xs">Góp ý thêm (không bắt buộc)<textarea maxLength={500} placeholder="Góp ý nhanh về set đồ này..." className="mt-1.5 min-h-16 w-full rounded-lg border border-line p-2 text-sm" value={comment} onChange={(event) => setComment(event.target.value)} disabled={busy} /></label>
    <Button type="submit" size="sm" loading={busy} disabled={busy || typeof isLiked !== "boolean"}>Gửi góp ý</Button>
    {error && <p role="alert" className="text-xs text-danger">{error}</p>}{message && <p role="status" className="text-xs text-success">{message}</p>}
  </form>;
}
