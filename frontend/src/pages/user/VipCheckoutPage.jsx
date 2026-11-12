import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Copy, QrCode } from "lucide-react";
import { useAiQuota } from "../../contexts/AiQuotaContext";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import { confirmVipDemoPayment } from "../../services/vipService";
import { errorMessage } from "../../services/apiErrors";

const PACKAGES = {
  starter: { id: "starter", name: "Khởi đầu", credits: 10, price: 29000 },
  inspiration: { id: "inspiration", name: "Cảm hứng", credits: 30, price: 59000 },
  creator: { id: "creator", name: "Tủ đồ sáng tạo", credits: 80, price: 129000 },
};
const money = (value) => `${new Intl.NumberFormat("vi-VN").format(value)} ₫`;

export default function VipCheckoutPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { quota, refreshQuota } = useAiQuota();
  const selectedPackage = location.state?.package || PACKAGES[location.state?.packageId] || PACKAGES.inspiration;
  const [method, setMethod] = useState("qr");
  const [paid, setPaid] = useState(false);
  const [copied, setCopied] = useState(false);
  const [paymentError, setPaymentError] = useState("");

  async function confirmDemoPayment() {
    if (paid) return;
    try {
      await confirmVipDemoPayment({ packageId: selectedPackage.code || selectedPackage.id, paymentMethod: method });
      await refreshQuota(); setPaid(true); setPaymentError("");
    } catch (error) { setPaymentError(errorMessage(error)); }
  }

  async function copyReference() {
    try {
      await navigator.clipboard.writeText("FASHIONAI-VIP-" + selectedPackage.id.toUpperCase());
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 lg:py-10">
      <div className="mb-5"><p className="mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-primary">Nâng cấp VIP / Thanh toán</p><h1 className="font-serif text-2xl font-bold text-ink sm:text-3xl">Hoàn tất gói {selectedPackage.name}</h1><p className="mt-2 text-xs text-muted">{selectedPackage.credits} lượt AI · {money(selectedPackage.price)} · Mở rộng phong cách, không giới hạn cảm hứng.</p></div>

      {paid && <div role="status" className="mb-4 flex items-center gap-2 rounded-lg border border-success/30 bg-success-soft p-4 text-xs text-success"><CheckCircle2 size={16} aria-hidden="true" />Thanh toán demo thành công. {selectedPackage.credits} lượt AI đã được cộng vào số dư.</div>}
      {paymentError && <div role="alert" className="mb-4 rounded-lg bg-danger/10 p-4 text-xs text-danger">{paymentError}</div>}

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.7fr)_minmax(280px,0.92fr)]">
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-sm font-bold text-ink">Phương thức thanh toán</h2><Badge variant="primary">{paid ? "ĐÃ XÁC NHẬN" : "TRẠNG THÁI: CHỜ THANH TOÁN"}</Badge></div>
          <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Phương thức thanh toán">
            {[["qr", "▣ Mã QR"], ["momo", "◉ Ví MoMo"], ["zalopay", "◉ Ví ZaloPay"]].map(([value, title]) => <button key={value} type="button" aria-pressed={method === value} onClick={() => setMethod(value)} disabled={paid} className={`rounded border px-2.5 py-1.5 text-[10px] font-medium ${method === value ? "border-primary bg-primary-soft text-primary" : "border-line text-ink hover:border-primary"}`}>{title}</button>)}
          </div>
          <div className="my-4 border-t border-line" />
          {paid ? <div className="rounded-md bg-success-soft p-5 text-center"><CheckCircle2 size={30} className="mx-auto text-success" aria-hidden="true" /><h3 className="mt-2 text-sm font-bold text-ink">Đã cộng {selectedPackage.credits} lượt AI</h3><p className="mt-1 text-xs text-muted">Số dư hiện tại: {quota} lượt AI.</p><Button type="button" size="sm" className="mt-4" onClick={() => navigate("/ai-stylist")}>Bắt đầu tạo outfit</Button></div> : <div className="grid gap-4 sm:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)]">
            <div className="grid min-h-52 place-items-center rounded-md border border-line bg-neutral-soft p-4 text-center">
              <div><div className="mx-auto grid size-24 place-items-center rounded-lg border border-line bg-white text-primary"><QrCode size={46} strokeWidth={1.3} aria-hidden="true" /></div><p className="mt-3 text-[10px] font-bold text-primary">MẪU · KHÔNG THỂ QUÉT</p><p className="mt-1 text-[9px] text-muted">Không thực hiện giao dịch thật</p></div>
            </div>
            <div><h3 className="text-xs font-bold text-ink">Hướng dẫn trong sản phẩm</h3><ol className="mt-3 space-y-2 text-[10px] leading-relaxed text-muted"><li><span className="font-semibold text-ink">1.</span> Chọn QR hoặc ví điện tử bên trên.</li><li><span className="font-semibold text-ink">2.</span> Trong ứng dụng thanh toán, kiểm tra số tiền, tên người nhận và nội dung chuyển khoản.</li><li><span className="font-semibold text-ink">3.</span> Khi giao dịch được xác nhận, lượt AI sẽ được cộng vào tài khoản.</li></ol><p className="mt-3 text-[9px] leading-relaxed text-muted">✦ Chọn <span className="font-semibold text-primary">Xác nhận demo</span> để mô phỏng giao dịch thành công.</p></div>
          </div>}
          <div className="mt-4 flex flex-wrap gap-2 border-t border-line pt-3"><Button type="button" variant="outline" size="sm" onClick={copyReference} disabled={paid} icon={<Copy size={13} aria-hidden="true" />}>{copied ? "Đã sao chép" : "Sao chép mã đơn"}</Button><Button type="button" variant="outline" size="sm" onClick={() => navigate("/vip")}>Đổi gói khác</Button></div>
          {!paid && <div className="mt-3"><Button type="button" size="sm" onClick={confirmDemoPayment}>Xác nhận thanh toán demo</Button></div>}
        </Card>

        <div className="grid gap-4">
          <Card><h2 className="text-sm font-bold text-ink">Chi tiết gói đã chọn</h2><div className="mt-3 flex justify-between text-[10px] text-muted"><span>Gói {selectedPackage.name}</span><Badge variant="primary">+{selectedPackage.credits} lượt AI</Badge></div><div className="mt-2 flex justify-between text-[10px] text-muted"><span>Số dư trước mua</span><span>{paid ? quota - selectedPackage.credits : quota} lượt</span></div><div className="mt-2 flex justify-between text-[10px] text-muted"><span>Số dư sau xác nhận</span><span>{paid ? quota : quota + selectedPackage.credits} lượt</span></div><div className="my-3 flex justify-between border-t border-line pt-3 text-xs font-bold text-ink"><span>Tổng (đã gồm thuế)</span><span>{money(selectedPackage.price)}</span></div></Card>
          <Card><Badge variant="success">TRẠNG THÁI THAY THẾ · SAU XÁC NHẬN</Badge><div className="mt-3 flex items-center gap-2"><CheckCircle2 size={16} className="text-success" aria-hidden="true" /><h2 className="text-sm font-bold text-ink">Đã cộng {selectedPackage.credits} lượt AI</h2></div><p className="mt-2 text-[10px] leading-relaxed text-muted">Lượt được cộng sau khi giao dịch thành công. Số dư mới là {paid ? quota : quota + selectedPackage.credits} lượt AI.</p>{paid && <Button type="button" size="sm" className="mt-3" onClick={() => navigate("/ai-stylist")}>Đi đến AI Stylist</Button>}</Card>
        </div>
      </div>
      <div className="mt-4 flex items-start gap-2 rounded-lg border border-line bg-white px-4 py-3 text-[9px] leading-relaxed text-muted"><span className="text-ink" aria-hidden="true">ⓘ</span><span>Đây là luồng thanh toán minh họa. Không có khoản phí thật nào được xử lý. Nếu lượt chưa cập nhật, vui lòng đợi trong giây lát rồi tải lại trang.</span></div>
      <Link to="/vip" className="mt-3 inline-flex items-center gap-1 text-[10px] font-medium text-primary hover:underline"><ArrowLeft size={12} aria-hidden="true" /> Quay lại chọn gói</Link>
    </div>
  );
}
