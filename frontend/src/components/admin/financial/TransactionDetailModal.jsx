import { useEffect } from "react";
import { X } from "lucide-react";
import StatusBadge from "../StatusBadge";

const currency = new Intl.NumberFormat("vi-VN");
const dateTime = new Intl.DateTimeFormat("vi-VN", { dateStyle: "medium", timeStyle: "short" });

export default function TransactionDetailModal({ transaction, onClose }) {
  useEffect(() => {
    const closeOnEscape = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [onClose]);

  if (!transaction) return null;

  const details = [
    ["Mã giao dịch", transaction.id],
    ["Loại doanh thu", transaction.revenueType],
    ["Nguồn thu", transaction.source],
    ["Người thanh toán", `${transaction.payerName} · ${transaction.payerRole}`],
    ["Số tiền", `${currency.format(transaction.amount)} ₫`],
    ["Phương thức", transaction.method],
    ["Trạng thái", <StatusBadge key="status" tone={transaction.status === "Thành công" ? "primary" : "warning"}>{transaction.status}</StatusBadge>],
    ["Thời gian", dateTime.format(new Date(transaction.createdAt))],
    ...(transaction.campaignId ? [["Campaign ID", transaction.campaignId], ["Chiến dịch", transaction.campaignName], ["Lượt click ghi nhận", transaction.clicks ?? 0]] : [["User ID", transaction.userId], ["Gói đăng ký", transaction.planName]]),
  ];

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-[#24151a70] p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="transaction-detail-title" className="max-h-[90svh] w-full max-w-xl overflow-y-auto rounded-xl border border-line bg-white p-5 shadow-xl sm:p-6">
        <div className="mb-4 flex items-start justify-between gap-3 border-b border-divider pb-3">
          <div><p className="text-[9px] font-bold uppercase tracking-wide text-primary">CHI TIẾT GIAO DỊCH</p><h2 id="transaction-detail-title" className="mt-1 font-serif text-lg font-bold">Hóa đơn {transaction.id}</h2></div>
          <button type="button" onClick={onClose} aria-label="Đóng chi tiết giao dịch" className="rounded p-1.5 text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"><X size={17} /></button>
        </div>
        <dl className="grid grid-cols-[minmax(120px,0.75fr)_minmax(0,1.25fr)] gap-x-4 gap-y-3 text-xs">
          {details.map(([label, value]) => <div key={label} className="contents"><dt className="text-muted">{label}</dt><dd className="min-w-0 break-words font-medium text-ink">{value}</dd></div>)}
        </dl>
        <p className="mt-5 rounded-md bg-neutral-soft px-3 py-2 text-[10px] leading-4 text-muted">Thông tin chi tiết thuộc bộ dữ liệu minh họa; đối soát thanh toán chưa kết nối hệ thống thực tế.</p>
        <div className="mt-4 flex justify-end"><button type="button" onClick={onClose} className="rounded-md border border-line px-3 py-2 text-xs font-semibold hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary">Đóng</button></div>
      </section>
    </div>
  );
}
