import { useEffect, useState } from "react";
import { Check, Sparkles } from "lucide-react";
import { useAiQuota } from "../../contexts/AiQuotaContext";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import { getVipPlans } from "../../services/vipService";
import { errorMessage } from "../../services/apiErrors";

const formatMoney = (amount) => `${new Intl.NumberFormat("vi-VN").format(amount)} ₫`;

export default function VipPlansPage() {
  const { quota } = useAiQuota();
  const [packages, setPackages] = useState([]);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [accepted, setAccepted] = useState(false);
  useEffect(() => {
    getVipPlans()
      .then((data) => {
        const list = Array.isArray(data) ? data : (data?.plans || []);
        setPackages(list);
        setSelected((current) => current || list.find((item) => item.isPopular)?.code || list[0]?.code || "");
      })
      .catch((failure) => setError(errorMessage(failure)));
  }, []);
  const chosen = packages.find((item) => item.code === selected);

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 lg:py-10">
      <div className="mb-6">
        <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-primary">Thêm cảm hứng, theo cách của bạn</p>
        <h1 className="font-serif text-2xl font-bold text-ink sm:text-3xl">Nâng cấp VIP · Thêm lượt AI</h1>
        <p className="mt-2 text-xs text-muted">Mua một lần, chủ động sử dụng. Dùng gói và quyền lợi để làm mới tủ đồ của bạn.</p>
      </div>

      <Card className="mb-4 flex flex-wrap items-center justify-between gap-3 py-4">
        <div><h2 className="text-xs font-bold text-ink">Số dư của bạn</h2><p className="mt-1 text-[10px] text-muted">1 lần tạo outfit tiêu tốn 1 lượt AI · Không phụ thuộc số outfit Top-N (1–5).</p></div>
        <p className="text-xl font-bold text-primary">{quota ?? "—"} lượt AI</p>
      </Card>

      <div className="grid items-stretch gap-4 md:grid-cols-3">
        {packages.map((item) => {
          const active = selected === item.code;
          return <Card key={item.id} className={`relative flex flex-col p-4 transition ${active ? "border-primary ring-1 ring-primary/20" : "hover:border-primary/40"}`}>
            {item.isPopular && <Badge variant="primary" className="absolute top-4 right-4">Đề xuất</Badge>}
            <h2 className="text-xs font-bold text-ink">{item.name}</h2>
            <p className="mt-3 text-2xl font-bold text-ink">{item.credits} lượt AI</p>
            <p className="mt-3 text-base font-semibold text-ink">{formatMoney(item.price)}</p>
            <p className="mt-2 text-[10px] text-muted">{item.perCreditNote}</p>
            <ul className="my-4 space-y-2 border-t border-line pt-3 text-[10px] text-muted">
              {[item.detail, "Gợi ý Top-1 đến Top-5 mỗi lần tạo", "Giải thích và lựa chọn thay thế", "Không tự động gia hạn"].map((text) => <li key={text} className="flex gap-1.5"><Check size={12} className="shrink-0 text-success" aria-hidden="true" />{text}</li>)}
            </ul>
            <Button type="button" variant={active ? "primary" : "outline"} size="sm" className="mt-auto self-start" onClick={() => setSelected(item.code)} aria-pressed={active}>
              {active ? "Đang chọn gói" : "Chọn gói"}
            </Button>
          </Card>;
        })}
      </div>

      <div className="mt-4 grid items-start gap-4 lg:grid-cols-[minmax(0,1.7fr)_minmax(250px,0.92fr)]">
        <Card>
          <h2 className="text-xs font-bold text-ink">Chọn phương thức thanh toán</h2>
          <div className="mt-3 flex flex-wrap gap-2 text-[10px]"><Badge variant="primary">▣ QR chuyển khoản ngân hàng</Badge></div>
          <p className="mt-3 text-[10px] leading-relaxed text-muted">Trang thanh toán sẽ tạo mã QR theo gói bạn chọn, điền sẵn số tiền và nội dung chuyển khoản. Lượt AI được cộng tự động sau khi giao dịch được xác nhận.</p>
          <label className="mt-4 flex items-start gap-2 border-t border-line pt-3 text-[10px] leading-relaxed text-ink"><input type="checkbox" checked={accepted} onChange={(event) => setAccepted(event.target.checked)} className="mt-0.5 accent-primary" /><span>Tôi đã kiểm tra gói mua và đồng ý tiếp tục thanh toán.</span></label>
        </Card>
        <Card>
          <h2 className="text-xs font-bold text-ink">Tóm tắt mua hàng</h2>
          {error && <p role="alert" className="text-[10px] text-danger">{error}</p>}
          {chosen && <><div className="mt-3 flex justify-between text-[10px] text-muted"><span>Gói {chosen.name}</span><span>{chosen.credits} lượt</span></div>
          <div className="mt-2 flex justify-between text-[10px] text-muted"><span>Hiện có / Sau khi xác nhận</span><span>{quota ?? "—"} / {quota == null ? "—" : quota + chosen.credits} lượt</span></div>
          <div className="my-3 flex justify-between border-t border-line pt-3 text-xs font-bold text-ink"><span>Tổng thanh toán</span><span>{formatMoney(chosen.price)}</span></div>
          <Button to="/vip/checkout" disabled={!accepted} state={{ packageId: chosen.code, package: chosen }} fullWidth size="sm" icon={<Sparkles size={14} aria-hidden="true" />}>Tiếp tục thanh toán QR</Button></>}
          <p className="mt-2 text-[9px] leading-relaxed text-muted">Không phát sinh phí ẩn. Lượt AI sẽ được cộng sau khi xác nhận thanh toán.</p>
        </Card>
      </div>

      <Card className="mt-4 flex items-start gap-2 py-3"><Sparkles size={14} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" /><div><h2 className="text-[10px] font-bold text-ink">Lượt AI hoạt động như thế nào?</h2><p className="mt-1 text-[9px] leading-relaxed text-muted">Mỗi lần tạo thành công tiêu tốn một lượt. Lượt được giữ lại khi bạn thay đổi tiêu chí hoặc làm mới trang kết quả; số dư đồng bộ trong phiên sử dụng.</p></div></Card>
    </div>
  );
}
