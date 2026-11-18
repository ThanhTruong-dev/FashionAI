import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Copy, LoaderCircle } from "lucide-react";
import { useAiQuota } from "../../contexts/AiQuotaContext";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import { createVipPayment, getVipPayment } from "../../services/vipService";
import { readSession } from "../../services/sessionStore";
import { errorMessage } from "../../services/apiErrors";
import { createCheckoutPayment } from "../../services/checkoutPayment";

const money = (value) => `${new Intl.NumberFormat("vi-VN").format(value)} ₫`;

export default function VipCheckoutPage() {
  const location = useLocation();
  const selected = location.state?.package;
  const packageCode = selected?.code || (typeof selected?.id === "string" ? selected.id : null) || location.state?.packageId || "inspiration";
  const session = readSession();
  const owner = session?.accountId || session?.id || "current-user";
  const storageKey = `vip-sepay:v2:${owner}:${packageCode}:${location.key}`;
  return <PaymentCheckout key={storageKey} storageKey={storageKey} packageCode={packageCode} />;
}

function PaymentCheckout({ storageKey, packageCode }) {
  const navigate = useNavigate();
  const { quota, refreshQuota } = useAiQuota();
  const [order, setOrder] = useState(null);
  const [paymentError, setPaymentError] = useState("");
  const [copied, setCopied] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const paid = order?.status === "Paid";
  const expired = order?.status === "Expired";

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    let completed = false;
    let requestId;
    async function accept(next) {
      if (controller.signal.aborted) return false;
      setOrder(next);
      setPaymentError("");
      if (next.status === "Paid") {
        if (!completed) { completed = true; await refreshQuota(); }
        return false;
      }
      return next.status === "Pending";
    }
    async function poll() {
      try {
        const next = await getVipPayment(requestId, controller.signal);
        if (!(await accept(next))) return;
      } catch (error) {
        if (controller.signal.aborted) return;
        setPaymentError(errorMessage(error));
        if ([401, 403, 404].includes(error.response?.status)) return;
      }
      if (!controller.signal.aborted) timer = setTimeout(poll, 3000);
    }
    createCheckoutPayment({ storageKey, packageCode, signal: controller.signal, createPayment: createVipPayment })
      .then(async ({ order: next, requestId: createdId }) => {
        requestId = createdId;
        if (await accept(next)) timer = setTimeout(poll, 3000);
      })
      .catch((error) => {
        if (!controller.signal.aborted) setPaymentError(errorMessage(error));
      });
    return () => { controller.abort(); clearTimeout(timer); };
  }, [storageKey, packageCode, refreshQuota, attempt]);

  async function copyReference() {
    try { await navigator.clipboard.writeText(order.code); setCopied(true); }
    catch { setPaymentError("Không thể sao chép. Bạn có thể chọn và sao chép mã đơn bên dưới."); }
  }

  function newOrder() {
    sessionStorage.removeItem(storageKey);
    setOrder(null);
    setPaymentError("");
    setImageFailed(false);
    setCopied(false);
    setAttempt((value) => value + 1);
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 lg:py-10">
      <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-primary">Mua lượt AI / Thanh toán</p>
      <h1 className="font-serif text-2xl font-bold text-ink sm:text-3xl">{order ? `Gói ${order.planName}` : "Thanh toán lượt AI"}</h1>
      <p className="mt-2 text-sm text-muted">Quét QR bằng ứng dụng ngân hàng. Lượt AI được cộng tự động sau khi xác nhận chuyển khoản.</p>
      {paymentError && <div role="alert" className="mt-4 rounded-lg bg-danger/10 p-4 text-sm text-danger">{paymentError}<Button className="ml-3" size="sm" variant="outline" onClick={() => setAttempt((value) => value + 1)}>Thử lại</Button></div>}
      {!order && !paymentError && <div role="status" className="mt-6 flex items-center gap-2 text-muted"><LoaderCircle className="animate-spin" size={18} />Đang tạo đơn thanh toán…</div>}
      {order && <>
        {order.mode === "test" && <div role="status" className="mt-4 rounded-lg border border-line bg-neutral-soft p-4 text-sm">Chế độ thử nghiệm: dùng mô phỏng giao dịch trên SePay để kiểm tra. Chưa chuyển tiền thật vào mã QR này.</div>}
        <div className="mt-6 grid items-start gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(280px,1fr)]">
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-base font-bold text-ink">Chuyển khoản ngân hàng</h2><Badge variant={paid ? "success" : "primary"}>{paid ? "Đã thanh toán" : expired ? "Đã hết hạn" : "Chờ thanh toán"}</Badge></div>
            {paid ? <div role="status" className="py-10 text-center"><CheckCircle2 className="mx-auto text-success" size={42} /><h3 className="mt-4 text-lg font-bold text-ink">Thanh toán thành công</h3><p className="mt-2 text-sm text-muted">Đã cộng {order.credits} lượt AI. Số dư hiện tại: {quota} lượt.</p><Button className="mt-5" onClick={() => navigate("/ai-stylist")}>Đến AI Stylist</Button><Button variant="outline" className="mt-5 ml-2" onClick={newOrder}>Mua thêm gói này</Button></div>
              : expired ? <div role="status" className="py-8 text-center"><h3 className="font-bold text-ink">Đơn đã hết hạn</h3><p className="mt-2 text-sm text-muted">Nếu bạn đã chuyển tiền, hãy liên hệ hỗ trợ kèm mã đơn {order.code}. Không chuyển thêm cho đơn này.</p><Button className="mt-4" onClick={newOrder}>Tạo đơn mới</Button></div>
              : <>
                <div className="mt-5 rounded-lg border border-line bg-white p-4 text-center">
                  {imageFailed ? <p role="alert" className="py-8 text-sm text-muted">Chưa tải được QR. Bạn có thể chuyển khoản theo thông tin bên dưới hoặc tải lại trang.</p> : <img className="mx-auto w-full max-w-72" src={order.qrUrl} alt={`QR thanh toán ${money(order.amount)} cho đơn ${order.code}`} onError={() => setImageFailed(true)} referrerPolicy="no-referrer" />}
                  <p className="mt-3 text-2xl font-bold text-primary">{money(order.amount)}</p>
                </div>
                <dl className="mt-5 space-y-3 text-sm">
                  <div className="flex justify-between gap-3"><dt className="text-muted">Ngân hàng</dt><dd className="font-medium text-ink">{order.bankCode}</dd></div>
                  <div className="flex justify-between gap-3"><dt className="text-muted">Số tài khoản</dt><dd className="select-all font-medium text-ink">{order.accountNumber}</dd></div>
                  <div className="flex justify-between gap-3"><dt className="text-muted">Người nhận</dt><dd className="text-right font-medium text-ink">{order.accountName}</dd></div>
                  <div><dt className="text-muted">Nội dung chuyển khoản</dt><dd className="mt-1 select-all break-all font-mono font-semibold text-primary">{order.code}</dd></div>
                  <div className="flex justify-between gap-3"><dt className="text-muted">Hạn thanh toán</dt><dd className="text-ink">{new Date(order.expiresAt).toLocaleString("vi-VN")}</dd></div>
                </dl>
                <Button variant="outline" size="sm" className="mt-4" icon={<Copy size={14} />} onClick={copyReference}>{copied ? "Đã sao chép" : "Sao chép nội dung"}</Button>
                <p role="status" className="mt-5 flex items-center gap-2 text-sm text-muted"><LoaderCircle size={16} className="animate-spin" />Đang chờ xác nhận chuyển khoản…</p>
                <p className="mt-3 text-xs leading-relaxed text-muted">Chuyển đúng số tiền và giữ nguyên nội dung. Bạn không cần bấm xác nhận; hệ thống sẽ tự cập nhật khi nhận thông báo thanh toán.</p>
              </>}
          </Card>
          <Card><h2 className="text-base font-bold text-ink">Chi tiết đơn mua</h2><dl className="mt-4 space-y-4 text-sm"><div className="flex justify-between gap-3"><dt className="text-muted">Gói</dt><dd className="font-medium text-ink">{order.planName}</dd></div><div className="flex justify-between gap-3"><dt className="text-muted">Lượt AI nhận được</dt><dd className="font-semibold text-primary">+{order.credits} lượt</dd></div><div className="flex justify-between gap-3 border-t border-line pt-4"><dt className="font-bold text-ink">Tổng thanh toán</dt><dd className="font-bold text-ink">{money(order.amount)}</dd></div></dl><p className="mt-4 text-xs text-muted">Số tiền được xác định theo gói mua. Chỉ giao dịch khớp đơn mới được tự động cộng lượt.</p></Card>
        </div>
      </>}
      <Link to="/vip" className="mt-6 inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"><ArrowLeft size={14} />Quay lại chọn gói</Link>
    </div>
  );
}
