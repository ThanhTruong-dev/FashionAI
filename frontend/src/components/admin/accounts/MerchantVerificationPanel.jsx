import { useState } from "react";
import AdminCard from "../AdminCard";

export default function MerchantVerificationPanel({ account, onApprove, onRequestMore }) {
  const [brandChecked, setBrandChecked] = useState(true);
  const [urlChecked, setUrlChecked] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  if (!account) return null;

  const approve = async () => {
    if (!brandChecked || !urlChecked) {
      setError("Hãy xác nhận đã đối chiếu hồ sơ thương hiệu và đường dẫn cửa hàng.");
      setMessage("");
      return;
    }
    if (!await onApprove(account)) return;
    setError("");
    setMessage(`Đã duyệt ${account.name} trong dữ liệu minh họa cục bộ.`);
  };

  const requestMore = async () => {
    if (!note.trim()) {
      setError("Vui lòng ghi rõ bằng chứng cần bổ sung.");
      setMessage("");
      return;
    }
    if (!await onRequestMore(account, note.trim())) return;
    setError("");
    setMessage("Đã ghi nhận yêu cầu bổ sung trong dữ liệu minh họa cục bộ.");
  };

  if (account.role !== "Merchant" || account.status !== "Chờ xác minh") {
    return (
      <AdminCard title="Thông tin tài khoản đang xem">
        <p className="mb-4 text-[10px] leading-4 text-muted">Thông tin dưới đây thuộc bộ dữ liệu minh họa, không phải hồ sơ được tải từ máy chủ.</p>
        <dl className="grid gap-3 text-[10px] sm:grid-cols-[130px_1fr]">
          <dt className="text-muted">Tài khoản</dt><dd className="font-semibold">{account.name}</dd>
          <dt className="text-muted">Vai trò</dt><dd>{account.role}</dd>
          <dt className="text-muted">Email mẫu</dt><dd>{account.email}</dd>
          <dt className="text-muted">Trạng thái</dt><dd>{account.status}</dd>
        </dl>
      </AdminCard>
    );
  }

  return (
    <AdminCard title="Hồ sơ xác minh merchant" action={<span className="rounded-[5px] bg-warning-soft px-2 py-1 text-[9px] font-semibold text-warning">HỒ SƠ XÁC MINH ĐANG XEM</span>}>
      <h3 className="mb-1 text-sm font-semibold">{account.name}</h3>
      <p className="mb-4 text-[9px] text-muted">Gửi {account.submittedAt} · Trạng thái: {account.verification}</p>
      <dl className="mb-4 grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-3 border-y border-divider py-3 text-[10px]">
        <dt>Tên đơn vị đăng ký</dt><dd className="text-right font-semibold">{account.businessName}</dd>
        <dt>Mã đăng ký (đã che)</dt><dd className="text-right">{account.registrationId}</dd>
      </dl>
      <div className="mb-3">
        <label htmlFor="merchant-store-url" className="mb-1.5 block text-[10px] font-semibold">URL cửa hàng mẫu</label>
        <input id="merchant-store-url" readOnly value={account.storeUrl} className="w-full min-w-0 rounded-md border border-line bg-white px-2.5 py-2 text-[10px] text-muted" />
      </div>
      <div className="mb-3 grid gap-2 text-[10px]">
        <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5 accent-[#68182c]" checked={brandChecked} onChange={(event) => setBrandChecked(event.target.checked)} /><span>Hồ sơ thương hiệu và chủ sở hữu đã đối chiếu</span></label>
        <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5 accent-[#68182c]" checked={urlChecked} onChange={(event) => setUrlChecked(event.target.checked)} /><span>Đường dẫn cửa hàng khớp tên thương hiệu</span></label>
      </div>
      <label htmlFor="verification-note" className="mb-1.5 block text-[10px] font-semibold">Ghi chú xét duyệt</label>
      <textarea id="verification-note" value={note} onChange={(event) => setNote(event.target.value)} rows={3} placeholder="Cần bổ sung bằng chứng quyền quản lý cửa hàng trước khi phê duyệt." className="mb-3 w-full resize-y rounded-md border border-line bg-white px-2.5 py-2 text-[10px] leading-4 outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" />
      {error && <p className="mb-2 text-[10px] text-danger" role="alert">{error}</p>}
      {message && <p className="mb-2 text-[10px] text-success" role="status">{message}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={requestMore} className="rounded-[5px] border border-line bg-white px-3 py-2 text-[10px] font-semibold hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary">Yêu cầu bổ sung</button>
        <button type="button" onClick={approve} className="rounded-[5px] border border-primary bg-primary px-3 py-2 text-[10px] font-semibold text-white hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Duyệt nhà bán hàng</button>
      </div>
      <p className="mt-3 text-[9px] leading-4 text-muted">Không duyệt khi chưa hoàn thành kiểm tra. Quyết định được lưu vào nhật ký quản trị minh họa.</p>
    </AdminCard>
  );
}
