import { useState } from "react";
import AdminCard from "../AdminCard";

export function LockAccountPanel({ account, onConfirm }) {
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  if (!account) return null;
  const cancel = () => { setReason(""); setConfirmed(false); setError(""); setMessage(""); };
  const submit = async () => {
    if (!reason.trim() || !confirmed) {
      setError("Nhập lý do khóa và xác nhận đã xem bằng chứng.");
      setMessage("");
      return;
    }
    if (!await onConfirm(account, reason.trim())) return;
    setError("");
    setMessage(`Đã cập nhật ${account.name} thành Đang khóa trong dữ liệu minh họa cục bộ.`);
    setReason("");
    setConfirmed(false);
  };

  return (
    <AdminCard title={`Khóa tài khoản ${account.name}?`} action={<span className="rounded-[5px] bg-danger/10 px-2 py-1 text-[9px] font-semibold text-danger">XÁC NHẬN KHÓA · CHƯA THỰC HIỆN</span>}>
      <p className="mb-3 text-[10px] leading-4 text-muted">Tài khoản sẽ không thể đăng bài hoặc đăng nhập. Nội dung cũ được giữ để phục vụ kiểm tra.</p>
      <label htmlFor="lock-reason" className="mb-1.5 block text-[10px] font-semibold">Lý do khóa (bắt buộc)</label>
      <textarea id="lock-reason" rows={3} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Nghi ngờ đăng liên kết spam lặp lại; tạm khóa để xác minh báo cáo." className="mb-3 w-full resize-y rounded-md border border-line px-2.5 py-2 text-[10px] leading-4 outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" />
      <label className="mb-3 flex items-start gap-2 text-[10px] leading-4"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} className="mt-0.5 accent-[#68182c]" /><span>Tôi đã xem bằng chứng và xác nhận khóa tài khoản này.</span></label>
      {error && <p className="mb-2 text-[10px] text-danger" role="alert">{error}</p>}{message && <p className="mb-2 text-[10px] text-success" role="status">{message}</p>}
      <div className="flex flex-wrap gap-2"><button type="button" disabled={account.status === "Đang khóa"} onClick={submit} className="rounded-[5px] border border-primary bg-primary px-3 py-2 text-[10px] font-semibold text-white hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50">Xác nhận khóa</button><button type="button" onClick={cancel} className="rounded-[5px] border border-line bg-white px-3 py-2 text-[10px] font-semibold hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary">Hủy</button></div>
    </AdminCard>
  );
}

export function UnlockAccountPanel({ account, onConfirm }) {
  const [reason, setReason] = useState("Đã xác minh lại thông tin chủ cửa hàng.");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  if (!account) return null;
  const cancel = () => { setReason(""); setError(""); setMessage(""); };
  const submit = async () => {
    if (!reason.trim()) { setError("Vui lòng nhập lý do mở khóa."); setMessage(""); return; }
    if (!await onConfirm(account, reason.trim())) return;
    setError("");
    setMessage(`Đã cập nhật ${account.name} thành Hoạt động trong dữ liệu minh họa cục bộ.`);
    setReason("");
  };

  return (
    <AdminCard title={`Mở khóa ${account.name}?`} action={<span className="rounded-[5px] bg-danger/10 px-2 py-1 text-[9px] font-semibold text-danger">TRẠNG THÁI THAY THẾ · TÀI KHOẢN ĐANG KHÓA</span>}>
      <p className="mb-3 text-[10px] leading-4 text-muted">Lý do khóa trước: thông tin cửa hàng không khớp. Hồ sơ đã được đối chiếu.</p>
      <label htmlFor="unlock-reason" className="mb-1.5 block text-[10px] font-semibold">Lý do mở khóa</label>
      <input id="unlock-reason" value={reason} onChange={(event) => setReason(event.target.value)} className="mb-3 w-full rounded-md border border-line px-2.5 py-2 text-[10px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" />
      {error && <p className="mb-2 text-[10px] text-danger" role="alert">{error}</p>}{message && <p className="mb-2 text-[10px] text-success" role="status">{message}</p>}
      <div className="flex flex-wrap gap-2"><button type="button" disabled={account.status !== "Đang khóa"} onClick={submit} className="rounded-[5px] border border-line bg-white px-3 py-2 text-[10px] font-semibold hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50">Xác nhận mở khóa</button><button type="button" onClick={cancel} className="rounded-[5px] border border-line bg-white px-3 py-2 text-[10px] font-semibold hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary">Hủy</button></div>
    </AdminCard>
  );
}
