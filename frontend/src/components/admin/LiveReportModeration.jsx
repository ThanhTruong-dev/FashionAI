import { useCallback, useEffect, useState } from "react";
import api from "../../services/api";
import Button from "../common/Button";
import AdminCard from "./AdminCard";

export default function LiveReportModeration() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("pending");
  const [data, setData] = useState({ items: [], totalPages: 0 });
  const [notes, setNotes] = useState({});
  const [actions, setActions] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setBusy(true); setError("");
    try { setData((await api.get("/admin/reports", { params: { page, page_size: 20, status: status || undefined } })).data); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }, [page, status]);
  useEffect(() => { load(); }, [load]);
  async function resolve(report, nextStatus) {
    if (!notes[report.id]?.trim()) { setError("Nhập ghi chú xử lý báo cáo."); return; }
    setBusy(true); setError("");
    try {
      await api.patch(`/admin/reports/${report.id}/resolve`, { status: nextStatus, action: nextStatus === "dismissed" ? "none" : actions[report.id] || "none", note: notes[report.id] });
      await load();
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  return <AdminCard title="Báo cáo từ cộng đồng">
    <div className="mb-4 flex flex-wrap gap-3"><select aria-label="Trạng thái báo cáo" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="rounded border border-line p-2 text-xs"><option value="">Tất cả</option><option value="pending">Chờ xử lý</option><option value="resolved">Đã xử lý</option><option value="dismissed">Đã bác bỏ</option></select><Button size="sm" disabled={busy} onClick={load}>Làm mới báo cáo</Button></div>
    {error && <p role="alert" className="my-3 text-xs text-danger">{error}</p>}
    {busy && <p role="status" className="text-xs">Đang tải…</p>}
    <div className="divide-y divide-line">{data.items.map((report) => <article key={report.id} className="space-y-3 py-4">
      <p className="text-sm font-semibold">#{report.id} · {report.subject} · {report.status}</p>
      <p className="text-xs text-muted">Người báo cáo: {report.reporterName}</p><p className="text-sm">{report.reason}</p>
      {report.targetContent && <blockquote className="border-l-2 border-line pl-3 text-xs">{report.targetContent}</blockquote>}
      {report.status === "pending" && <><label className="block text-xs">Ghi chú xử lý<textarea maxLength={2000} className="mt-2 w-full rounded border border-line p-2" value={notes[report.id] || ""} onChange={(e) => setNotes({ ...notes, [report.id]: e.target.value })} /></label>
      <select aria-label={`Hành động báo cáo ${report.id}`} className="max-w-full rounded border border-line p-2 text-xs" value={actions[report.id] || "none"} onChange={(e) => setActions({ ...actions, [report.id]: e.target.value })}><option value="none">Chỉ cập nhật trạng thái</option>{report.targetType === "post" ? <><option value="hide_post">Ẩn bài đăng</option><option value="delete_post">Gỡ bài đăng</option></> : <option value="delete_comment">Gỡ bình luận</option>}</select>
      <div className="flex flex-wrap gap-2"><Button size="sm" disabled={busy} onClick={() => resolve(report, "resolved")}>Đã xử lý</Button><Button variant="outline" size="sm" disabled={busy} onClick={() => resolve(report, "dismissed")}>Bác bỏ báo cáo</Button></div></>}
    </article>)}</div>
    {!busy && !data.items.length && <p className="py-4 text-xs text-muted">Không có báo cáo.</p>}
    <div className="my-4 flex items-center gap-3"><Button size="sm" disabled={busy || page <= 1} onClick={() => setPage(page - 1)}>Trước</Button><span className="text-xs">Trang {page} / {Math.max(1, data.totalPages)}</span><Button size="sm" disabled={busy || page >= data.totalPages} onClick={() => setPage(page + 1)}>Sau</Button></div>
  </AdminCard>;
}
