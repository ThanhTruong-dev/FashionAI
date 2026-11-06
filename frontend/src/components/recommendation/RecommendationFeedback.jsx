import { useEffect, useState } from "react";
import { submitAiFeedback, getAiFeedbacks, updateAiFeedback, deleteAiFeedback } from "../../services/feedbackService";
import Card from "../common/Card";
import Button from "../common/Button";
export default function RecommendationFeedback({ runId }) {
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [id, setId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    if (runId) getAiFeedbacks({ runId }).then((data) => { const item = data.items.find((value) => value.run_id === runId && !value.item_id); if (active && item) { setId(item.id); setRating(item.rating); setComment(item.comment || ""); } }).catch((failure) => { if (active) setError(failure.message); });
    return () => { active = false; };
  }, [runId]);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try { const result = id ? await updateAiFeedback(id, { rating, comment }) : await submitAiFeedback({ runId, rating, comment }); setId(result.id); setMessage("Đã lưu đánh giá."); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  async function remove() {
    setBusy(true); setError("");
    try { await deleteAiFeedback(id); setId(null); setComment(""); setMessage("Đã xóa đánh giá."); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  if (!runId) return null;
  return <Card className="my-5 p-4"><h2 className="font-semibold">Đánh giá gợi ý</h2><form onSubmit={submit} className="mt-3 space-y-3"><label className="block text-xs">Mức độ hài lòng <select aria-label="Số sao đánh giá" value={rating} onChange={(event) => setRating(Number(event.target.value))} className="ml-2 rounded border p-2">{[1,2,3,4,5].map((value) => <option key={value} value={value}>{value} sao</option>)}</select></label><textarea aria-label="Nội dung đánh giá" maxLength={2000} className="w-full rounded border p-2" value={comment} onChange={(event) => setComment(event.target.value)} /><div className="flex gap-2"><Button type="submit" loading={busy}>{id ? "Cập nhật đánh giá" : "Gửi đánh giá"}</Button>{id && <Button type="button" disabled={busy} onClick={remove}>Xóa đánh giá</Button>}</div>{error && <p role="alert" className="text-danger">{error}</p>}{message && <p role="status">{message}</p>}</form></Card>;
}
