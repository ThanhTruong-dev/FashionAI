import { useState } from "react";
import AdminCard from "../AdminCard";
import { formatDateTime } from "../../../utils/formatPrice";

export default function MerchantVerificationPanel({ account, onApprove, onRequestMore, onReject }) {
  const [brandChecked, setBrandChecked] = useState(true);
  const [policyChecked, setPolicyChecked] = useState(true);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  if (!account) return null;

  const approve = async () => {
    if (!brandChecked || !policyChecked) {
      setError("Hãy xác nhận đã kiểm tra thông tin cửa hàng và điều kiện hoạt động trước khi duyệt.");
      setMessage("");
      return;
    }
    if (!await onApprove(account)) return;
    setError("");
    setMessage(`Đã phê duyệt nhà bán hàng ${account.businessName || account.name}. Cửa hàng đã được mở quyền thêm sản phẩm và chạy chiến dịch.`);
  };

  const requestMore = async () => {
    if (!note.trim()) {
      setError("Vui lòng ghi rõ thông tin cần nhà bán hàng bổ sung.");
      setMessage("");
      return;
    }
    if (!await onRequestMore(account, note.trim())) return;
    setError("");
    setMessage("Đã gửi yêu cầu bổ sung hồ sơ nhà bán hàng.");
  };

  const reject = async () => {
    if (!note.trim()) {
      setError("Vui lòng ghi lý do từ chối hồ sơ.");
      setMessage("");
      return;
    }
    if (!await onReject(account, note.trim())) return;
    setError("");
    setMessage("Đã từ chối hồ sơ nhà bán hàng.");
  };

  if (!account.merchantId || account.status !== "Chờ xác minh") {
    return (
      <AdminCard title="Thông tin tài khoản đang xem">
        <dl className="grid gap-3 text-[10px] sm:grid-cols-[130px_1fr]">
          <dt className="text-muted">Tài khoản</dt><dd className="font-semibold">{account.name}</dd>
          <dt className="text-muted">Vai trò</dt><dd>{account.role}</dd>
          <dt className="text-muted">Email</dt><dd>{account.email}</dd>
          {account.businessName && account.businessName !== "—" && (
            <>
              <dt className="text-muted">Cửa hàng</dt><dd className="font-semibold">{account.businessName}</dd>
              <dt className="text-muted">Xác minh</dt><dd>{account.verification}</dd>
            </>
          )}
          <dt className="text-muted">Trạng thái</dt><dd>{account.status}</dd>
        </dl>
      </AdminCard>
    );
  }

  return (
    <AdminCard title="Hồ sơ xét duyệt nhà bán hàng" action={<span className="rounded-[5px] bg-warning-soft px-2 py-1 text-[9px] font-semibold text-warning">CHỜ PHÊ DUYỆT</span>}>
      <h3 className="mb-1 text-sm font-semibold">{account.businessName && account.businessName !== "—" ? account.businessName : account.name}</h3>
      <p className="mb-4 text-[9px] text-muted">
        Chủ tài khoản: {account.name} ({account.email}) · Trạng thái: {account.verification}
      </p>
      <dl className="mb-4 grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2.5 border-y border-divider py-3 text-[10px]">
        <dt className="text-muted">Tên cửa hàng đăng ký</dt><dd className="text-right font-semibold">{account.businessName}</dd>
        <dt className="text-muted">Email tài khoản</dt><dd className="text-right">{account.email}</dd>
        <dt className="text-muted">Ngày tạo tài khoản</dt><dd className="text-right">{formatDateTime(account.submittedAt)}</dd>
      </dl>
      <div className="mb-3 grid gap-2 text-[10px]">
        <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5 accent-[#68182c]" checked={brandChecked} onChange={(event) => setBrandChecked(event.target.checked)} /><span>Đã kiểm tra thông tin cửa hàng và chủ sở hữu tài khoản</span></label>
        <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5 accent-[#68182c]" checked={policyChecked} onChange={(event) => setPolicyChecked(event.target.checked)} /><span>Xác nhận cấp quyền thêm sản phẩm, chiến dịch và gắn thẻ sản phẩm</span></label>
      </div>
      <label htmlFor="verification-note" className="mb-1.5 block text-[10px] font-semibold">Ghi chú xét duyệt</label>
      <textarea id="verification-note" value={note} onChange={(event) => setNote(event.target.value)} rows={3} placeholder="Ghi chú lý do nếu cần yêu cầu nhà bán hàng bổ sung thông tin." className="mb-3 w-full resize-y rounded-md border border-line bg-white px-2.5 py-2 text-[10px] leading-4 outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" />
      {error && <p className="mb-2 text-[10px] text-danger" role="alert">{error}</p>}
      {message && <p className="mb-2 text-[10px] text-success" role="status">{message}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={reject} className="rounded border border-danger px-3 py-2 text-[10px] font-semibold text-danger">Từ chối hồ sơ</button>
        <button type="button" onClick={requestMore} className="rounded-[5px] border border-line bg-white px-3 py-2 text-[10px] font-semibold hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary">Yêu cầu bổ sung</button>
        <button type="button" onClick={approve} className="rounded-[5px] border border-primary bg-primary px-3 py-2 text-[10px] font-semibold text-white hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Duyệt nhà bán hàng</button>
      </div>
      <p className="mt-3 text-[9px] leading-4 text-muted">Nhà bán hàng chỉ được thêm sản phẩm, chạy chiến dịch và gắn thẻ sản phẩm trên Cộng đồng sau khi Admin bấm duyệt.</p>
    </AdminCard>
  );
}
