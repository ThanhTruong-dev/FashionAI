import { useEffect, useState } from "react";
import { submitAiFeedback, getAiFeedbacks, deleteAiFeedback } from "../../services/feedbackService";
import Button from "../common/Button";

const levels = [
  [1, "😞", "Rất không phù hợp", "Trang phục hoàn toàn không hợp với tôi."],
  [2, "🙁", "Không phù hợp", "Chưa đúng phong cách hoặc nhu cầu của tôi."],
  [3, "😐", "Bình thường", "Có thể mặc nhưng chưa thực sự ưng ý."],
  [4, "🙂", "Phù hợp", "Khá đúng sở thích và nhu cầu của tôi."],
  [5, "😍", "Rất phù hợp", "Rất thích và muốn được gợi ý tương tự."],
];

export default function RecommendationFeedback({ runId, itemId, productName }) {
  const [rating, setRating] = useState(null);
  const [comment, setComment] = useState("");
  const [id, setId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    if (!runId || !itemId) { setLoading(false); return; }
    getAiFeedbacks({ runId }).then((data) => {
      const item = data.items.find((value) => Number(value.run_id) === Number(runId) && Number(value.item_id) === Number(itemId));
      if (active && item) { setId(item.id); setRating(item.rating); setComment(item.comment || ""); }
    }).catch((failure) => { if (active) setError(failure.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [runId, itemId]);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      const result = await submitAiFeedback({ runId, itemId, rating, comment });
      setId(result.id); setMessage("Đã lưu đánh giá riêng cho sản phẩm này.");
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  async function remove() {
    setBusy(true); setError(""); setMessage("");
    try { await deleteAiFeedback(id); setId(null); setRating(null); setComment(""); setMessage("Đã xóa đánh giá."); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  if (!runId || !itemId) return <p className="mt-5 text-xs text-muted">Chưa có liên kết lịch sử để đánh giá sản phẩm này.</p>;
  return <section className="mt-5 border-t border-line pt-5" aria-label={`Đánh giá ${productName}`}>
    <h3 className="text-sm font-semibold">Sản phẩm này có phù hợp với bạn?</h3>
    <p className="mt-1 text-xs leading-5 text-muted">Chọn mức phù hợp riêng cho sản phẩm này.</p>
    {loading ? <p role="status" className="mt-3 text-xs">Đang tải đánh giá…</p> : <form onSubmit={submit} className="mt-3 space-y-3">
      <fieldset disabled={busy} className="grid min-w-0 gap-2">
        <legend className="sr-only">Mức độ phù hợp</legend>
        {levels.map(([value, emoji, title, description]) => <label key={value} className={`flex cursor-pointer items-start gap-2.5 rounded-lg border p-3 transition focus-within:ring-2 focus-within:ring-primary ${rating === value ? "border-primary bg-primary-soft" : "border-line hover:bg-cream"}`}>
          <input type="radio" name={`rating-${runId}-${itemId}`} value={value} checked={rating === value} onChange={() => { setRating(value); setMessage(""); }} className="mt-1 accent-primary" />
          <span aria-hidden="true" className="text-xl">{emoji}</span><span className="min-w-0"><strong className="block text-xs">{title}</strong><span className="mt-0.5 block text-[11px] leading-4 text-muted">{description}</span></span>
        </label>)}
      </fieldset>
      <label className="block text-xs">Nhận xét thêm (không bắt buộc)<textarea maxLength={2000} className="mt-2 min-h-16 w-full rounded-lg border border-line p-2 text-sm" value={comment} onChange={(event) => setComment(event.target.value)} disabled={busy} /></label>
      <div className="flex flex-wrap gap-2"><Button type="submit" disabled={busy || !rating} loading={busy} size="sm">{id ? "Cập nhật đánh giá" : "Lưu đánh giá"}</Button>{id && <Button type="button" disabled={busy} size="sm" variant="outline" onClick={remove}>Xóa</Button>}</div>
    </form>}
    {error && <p role="alert" className="mt-2 text-xs text-danger">{error}</p>}{message && <p role="status" className="mt-2 text-xs text-success">{message}</p>}
  </section>;
}
