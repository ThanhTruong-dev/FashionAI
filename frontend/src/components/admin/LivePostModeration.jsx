import { useEffect, useState } from "react";
import api from "../../services/api";
import Button from "../common/Button";
import Input from "../common/Input";
import AdminCard from "./AdminCard";

export default function LivePostModeration() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [total, setTotal] = useState(0);
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  async function load() {
    setLoading(true); setError("");
    try {
      const { data } = await api.get("/admin/posts", { params: { page, pageSize: 20, status: status || undefined } });
      setItems(data?.items || (Array.isArray(data) ? data : []));
      setTotal(data?.totalCount || 0);
    }
    catch (failure) { setError(failure.message); }
    finally { setLoading(false); }
  }
  useEffect(() => { load(); }, [page, status]);
  async function moderate(post, action) {
    if (action !== "restore" && !reason.trim()) { setError("Nhập lý do xử lý trước khi tiếp tục."); return; }
    if (action === "delete" && !window.confirm("Xác nhận gỡ bài đăng này?")) return;
    setLoading(true); setMessage(""); setError("");
    try {
      const path = `/admin/posts/${post.postId}`;
      if (action === "delete") await api.delete(path, { data: { reason: reason.trim() } });
      else await api.patch(`${path}/${action}`, action === "restore" ? {} : { reason: reason.trim() });
      setMessage("Đã cập nhật trạng thái bài đăng trên máy chủ.");
      await load();
    } catch (failure) { setError(failure.message); }
    finally { setLoading(false); }
  }
  return <AdminCard title="Quản trị bài đăng">
    <p className="mb-4 text-xs text-muted">Danh sách bài đăng từ máy chủ. Chưa có API hàng đợi báo cáo hoặc kiểm duyệt bình luận.</p>
    <select aria-label="Trạng thái bài đăng" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }} className="mb-3 rounded border p-2"><option value="">Tất cả trạng thái</option>{["active", "hidden", "deleted"].map((value) => <option key={value}>{value}</option>)}</select>
    <Input label="Lý do xử lý" value={reason} onChange={(event) => setReason(event.target.value)} />
    {error && <p role="alert" className="my-3 text-danger">{error}</p>}{message && <p role="status" className="my-3">{message}</p>}{loading && <p role="status">Đang tải…</p>}
    <div className="divide-y">{items.map((post) => <article key={post.postId} className="py-4"><p className="font-semibold">#{post.postId} · {post.authorName} · {post.status}</p><p className="my-2 whitespace-pre-wrap text-sm">{post.caption}</p>{post.moderationReason && <p className="mb-2 text-xs">Lý do: {post.moderationReason}</p>}<div className="flex gap-2"><Button size="sm" disabled={loading || post.status !== "active"} onClick={() => moderate(post, "hide")}>Ẩn bài</Button><Button size="sm" disabled={loading || post.status !== "hidden"} onClick={() => moderate(post, "restore")}>Khôi phục</Button><Button size="sm" disabled={loading || post.status === "deleted"} onClick={() => moderate(post, "delete")}>Gỡ bài</Button></div></article>)}</div>
    {!loading && !items.length && <p className="py-4">Không có bài đăng.</p>}
    <div className="mt-3 flex gap-3"><Button disabled={loading || page <= 1} onClick={() => setPage(page - 1)}>Trước</Button><span>Trang {page} · {total} bài</span><Button disabled={loading || page * 20 >= total} onClick={() => setPage(page + 1)}>Sau</Button></div>
  </AdminCard>;
}
