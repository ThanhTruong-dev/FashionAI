import { useEffect, useRef, useState } from "react";
import { CheckCircle2, Copy, LoaderCircle, X } from "lucide-react";
import { createCampaignPayment } from "../../services/campaignService";
import { getVipPayment } from "../../services/vipService";
import { errorMessage } from "../../services/apiErrors";
import formatPrice from "../../utils/formatPrice";

export default function CampaignPaymentModal({ campaign, onClose, onPaid }) {
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const onPaidRef = useRef(onPaid);
  useEffect(() => {
    onPaidRef.current = onPaid;
  }, [onPaid]);

  const paid = order?.status === "Paid";
  const expired = order?.status === "Expired";

  useEffect(() => {
    if (!campaign?.id) return undefined;
    const controller = new AbortController();
    let timer;
    let notified = false;
    const requestId = crypto.randomUUID();

    async function accept(next) {
      if (controller.signal.aborted) return false;
      setOrder(next);
      setError("");
      if (next.status === "Paid") {
        if (!notified) {
          notified = true;
          onPaidRef.current?.(campaign.id);
        }
        return false;
      }
      return next.status === "Pending";
    }

    async function poll(orderId) {
      try {
        const next = await getVipPayment(orderId, controller.signal);
        if (!(await accept(next))) return;
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(errorMessage(err));
        if ([401, 403, 404].includes(err.response?.status)) return;
      }
      if (!controller.signal.aborted) {
        timer = setTimeout(() => poll(orderId), 3000);
      }
    }

    createCampaignPayment(campaign.id, requestId)
      .then(async (next) => {
        if (await accept(next)) {
          timer = setTimeout(() => poll(next.id), 3000);
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorMessage(err));
      });

    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [campaign?.id, attempt]);

  async function copyCode() {
    if (!order?.code) return;
    try {
      await navigator.clipboard.writeText(order.code);
      setCopied(true);
    } catch {
      setError("Không thể sao chép. Vui lòng chọn và sao chép mã đơn thủ công.");
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="campaign-payment-title"
    >
      <div className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-xl border border-line bg-white p-5 shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-divider pb-3">
          <div>
            <p className="text-[10px] font-bold tracking-wide text-primary">THANH TOÁN VIETQR · TỰ ĐỘNG KÍCH HOẠT</p>
            <h2 id="campaign-payment-title" className="mt-0.5 font-serif text-lg font-bold text-ink">
              {campaign?.name || "Thanh toán chiến dịch"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng cửa sổ thanh toán"
            className="rounded-md p-1.5 text-muted hover:bg-neutral-soft hover:text-ink"
          >
            <X size={18} />
          </button>
        </div>

        {error && (
          <div role="alert" className="mt-4 rounded-lg bg-danger/10 p-3 text-xs text-danger">
            {error}
            <button
              type="button"
              onClick={() => {
                setOrder(null);
                setError("");
                setImageFailed(false);
                setAttempt((v) => v + 1);
              }}
              className="ml-2 rounded border border-danger/30 bg-white px-2 py-0.5 text-[11px] font-semibold text-danger hover:bg-danger/5"
            >
              Thử lại
            </button>
          </div>
        )}

        {!order && !error && (
          <div role="status" className="flex items-center justify-center gap-2 py-12 text-xs text-muted">
            <LoaderCircle className="animate-spin" size={18} />
            Đang tạo mã QR thanh toán…
          </div>
        )}

        {order && (
          <div className="mt-4 space-y-4">
            {order.mode === "test" && (
              <div className="rounded-lg border border-line bg-neutral-soft px-3 py-2 text-[11px] text-muted">
                Chế độ thử nghiệm SePay: dùng mô phỏng chuyển khoản / webhook để kiểm tra tự động kích hoạt.
              </div>
            )}

            {paid ? (
              <div role="status" className="py-8 text-center">
                <CheckCircle2 className="mx-auto text-success" size={44} />
                <h3 className="mt-3 text-base font-bold text-ink">Thanh toán thành công!</h3>
                <p className="mt-1.5 text-xs text-muted">
                  Chiến dịch <strong>{campaign?.name}</strong> đã được kích hoạt tự động và bắt đầu ưu tiên hiển thị trên Cộng đồng &amp; AI Stylist.
                </p>
                <button
                  type="button"
                  onClick={onClose}
                  className="mt-5 rounded-md bg-primary px-4 py-2 text-xs font-semibold text-white hover:bg-[#501020]"
                >
                  Hoàn tất
                </button>
              </div>
            ) : expired ? (
              <div role="status" className="py-6 text-center">
                <h3 className="text-sm font-bold text-ink">Đơn thanh toán đã hết hạn</h3>
                <p className="mt-1 text-xs text-muted">Vui lòng tạo mã QR mới để thanh toán cho chiến dịch này.</p>
                <button
                  type="button"
                  onClick={() => {
                    setOrder(null);
                    setError("");
                    setImageFailed(false);
                    setCopied(false);
                    setAttempt((v) => v + 1);
                  }}
                  className="mt-4 rounded-md bg-primary px-4 py-2 text-xs font-semibold text-white hover:bg-[#501020]"
                >
                  Tạo mã QR mới
                </button>
              </div>
            ) : (
              <>
                <div className="rounded-lg border border-line bg-[#faf8f5] p-4 text-center">
                  {imageFailed ? (
                    <p className="py-6 text-xs text-muted">Chưa tải được ảnh QR. Bạn có thể chuyển khoản theo thông tin bên dưới.</p>
                  ) : (
                    <img
                      src={order.qrUrl}
                      alt={`QR thanh toán ${formatPrice(order.amount)} cho đơn ${order.code}`}
                      className="mx-auto w-full max-w-60 rounded"
                      onError={() => setImageFailed(true)}
                      referrerPolicy="no-referrer"
                    />
                  )}
                  <p className="mt-2.5 text-xl font-bold text-primary">{formatPrice(order.amount)}</p>
                  <p className="mt-0.5 text-[11px] text-muted">{order.planName}</p>
                </div>

                <dl className="space-y-2 text-xs">
                  <div className="flex justify-between gap-2">
                    <dt className="text-muted">Ngân hàng</dt>
                    <dd className="font-semibold text-ink">{order.bankCode}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-muted">Số tài khoản</dt>
                    <dd className="select-all font-semibold text-ink">{order.accountNumber}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-muted">Người nhận</dt>
                    <dd className="text-right font-semibold text-ink">{order.accountName}</dd>
                  </div>
                  <div>
                    <dt className="text-muted">Nội dung chuyển khoản</dt>
                    <dd className="mt-1 flex items-center justify-between gap-2 rounded bg-neutral-soft px-2.5 py-1.5">
                      <span className="select-all break-all font-mono text-[11px] font-bold text-primary">{order.code}</span>
                      <button
                        type="button"
                        onClick={copyCode}
                        className="inline-flex shrink-0 items-center gap-1 rounded border border-line bg-white px-2 py-1 text-[10px] font-semibold text-ink hover:bg-cream"
                      >
                        <Copy size={12} /> {copied ? "Đã chép" : "Sao chép"}
                      </button>
                    </dd>
                  </div>
                </dl>

                <div role="status" className="flex items-center gap-2 rounded-lg bg-primary-soft/60 px-3 py-2.5 text-xs text-primary">
                  <LoaderCircle size={15} className="shrink-0 animate-spin" />
                  <span>Đang chờ xác nhận chuyển khoản… Chiến dịch sẽ tự động chạy ngay khi thanh toán thành công.</span>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
