import { useCallback, useEffect, useState } from "react";
import api from "../../services/api";
import Button from "../common/Button";
import Input from "../common/Input";
import AdminCard from "./AdminCard";

function ModerationFlags({ flags }) {
  const visibleFlags = (flags ?? []).filter((flag) => flag !== "demo_review");
  if (visibleFlags.length === 0) return null;

  return (
    <ul className="mb-2 list-inside list-disc text-xs text-danger">
      {visibleFlags.map((flag) => <li key={flag}>{flag}</li>)}
    </ul>
  );
}

export default function LivePostModeration() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("pending_review");
  const [total, setTotal] = useState(0);
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const statusOptions = ["pending_review", "rejected", "active", "hidden", "deleted"];
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const { data } = await api.get("/admin/moderation/posts", { params: { page, pageSize: 20, status: status || undefined } });
      setItems(data?.items || (Array.isArray(data) ? data : []));
      setTotal(data?.totalCount || 0);
    }
    catch (failure) { setError(failure.message); }
    finally { setLoading(false); }
  }, [page, status]);
  useEffect(() => {
    const timer = window.setTimeout(() => { load(); }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);
  async function moderate(post, action) {
    if (["delete", "reject", "hide"].includes(action) && !reason.trim()) { setError("Nhập lý do xử lý trước khi tiếp tục."); return; }
    if (action === "delete" && !window.confirm("Xác nhận gỡ bài đăng này?")) return;
    setLoading(true); setMessage(""); setError("");
    try {
      const path = `/admin/moderation/posts/${post.postId}`;
      if (action === "delete") await api.delete(path, { data: { reason: reason.trim() } });
      else if (action === "approve") await api.post(`${path}/approve`, { reason: reason.trim() || "Đã kiểm tra và phê duyệt bài viết." });
      else if (action === "reject") await api.post(`${path}/reject`, { reason: reason.trim() });
      else await api.patch(`${path}/${action}`, action === "restore" ? {} : { reason: reason.trim() });
      setMessage("Đã cập nhật trạng thái bài đăng trên máy chủ.");
      await load();
    } catch (failure) { setError(failure.message); }
    finally { setLoading(false); }
  }
  return <AdminCard title="Kiểm duyệt bài đăng">
    <p className="mb-4 text-xs text-muted">Bài chờ duyệt được sắp xếp theo tổng điểm rủi ro AI; quyết định được ghi vào nhật ký kiểm duyệt.</p>
    <div className="mb-3 flex flex-wrap gap-2">
      {[ ["pending_review", "Chờ duyệt thủ công"], ["rejected", "Đã từ chối"], ["", "Tất cả"] ].map(([value, label]) => <Button key={value || "all"} size="sm" variant={status === value ? "primary" : "outline"} onClick={() => { setStatus(value); setPage(1); }}>{label}</Button>)}
      <select aria-label="Trạng thái bài đăng" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }} className="rounded border p-2 text-xs"><option value="">Tất cả trạng thái</option>{statusOptions.map((value) => <option key={value}>{value}</option>)}</select>
    </div>
    <Input label="Lý do từ chối / ghi chú" value={reason} onChange={(event) => setReason(event.target.value)} />
    {error && <p role="alert" className="my-3 text-danger">{error}</p>}{message && <p role="status" className="my-3">{message}</p>}{loading && <p role="status">Đang tải…</p>}
    <div className="divide-y">{items.map((post) => <article key={post.postId} className="py-4"><p className="font-semibold">#{post.postId} · {post.authorName} · {post.status}</p><div className="my-2 flex flex-wrap gap-3">{(post.images || []).map((image) => <img key={image.imageId} src={image.imageUrl} alt="Ảnh bài viết cần kiểm duyệt" className="size-20 rounded object-cover" />)}</div><p className="my-2 whitespace-pre-wrap text-sm">{post.caption}</p><div className="mb-2 flex gap-2 text-xs"><span className="rounded bg-amber-50 px-2 py-1">NSFW: {(post.nsfwScore * 100).toFixed(1)}%</span><span className="rounded bg-rose-50 px-2 py-1">Toxic: {(post.toxicScore * 100).toFixed(1)}%</span></div><ModerationFlags flags={post.aiModerationFlags} />{post.moderationReason && <p className="mb-2 text-xs">Ghi chú Admin: {post.moderationReason}</p>}<div className="flex flex-wrap gap-2"><Button size="sm" disabled={loading || post.status !== "pending_review"} onClick={() => moderate(post, "approve")}>✅ Phê duyệt</Button><Button size="sm" disabled={loading || post.status !== "pending_review"} onClick={() => moderate(post, "reject")}>❌ Từ chối</Button><Button size="sm" disabled={loading || post.status !== "active"} onClick={() => moderate(post, "hide")}>Ẩn bài</Button><Button size="sm" disabled={loading || post.status !== "hidden"} onClick={() => moderate(post, "restore")}>Khôi phục</Button><Button size="sm" disabled={loading || !["active", "hidden"].includes(post.status)} onClick={() => moderate(post, "delete")}>Gỡ bài</Button></div></article>)}</div>
    {!loading && !items.length && <p className="py-4">Không có bài đăng.</p>}
    <div className="mt-3 flex gap-3"><Button disabled={loading || page <= 1} onClick={() => setPage(page - 1)}>Trước</Button><span>Trang {page} · {total} bài</span><Button disabled={loading || page * 20 >= total} onClick={() => setPage(page + 1)}>Sau</Button></div>
  </AdminCard>;
}
