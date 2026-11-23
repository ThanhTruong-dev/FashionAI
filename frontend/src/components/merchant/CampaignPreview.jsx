import { normalizeImageUrl } from "../../services/communityService";
import { isRealApi } from "../../config/features";
import { useAuth } from "../../hooks/useAuth";
import { Sparkles } from "lucide-react";
import { merchantProducts } from "../../mocks/merchantCampaigns";

import formatPrice from "../../utils/formatPrice";

function ReviewWorkflowCard({ reviewStatus }) {
  return (
    <section className="rounded-lg border border-line bg-white p-4"><h2 className="mb-3 text-xs font-semibold">Quy trình kích hoạt</h2>
      <ol className="grid gap-2.5 text-[10px]"><li className="flex gap-2"><span className="font-semibold text-primary">01.</span><span><strong>Tạo chiến dịch</strong> — chọn sản phẩm, số ngày chạy và mức ưu tiên (10k / 20k / 30k mỗi ngày)</span></li><li className="flex gap-2"><span className="font-semibold text-primary">02.</span><span><strong>Thanh toán VietQR</strong> — quét mã SePay tự động khớp đơn</span></li><li className="flex gap-2"><span className="font-semibold text-primary">03.</span><span><strong>Tự động kích hoạt</strong> — ưu tiên hiển thị ngay trên Cộng đồng, Trang chủ &amp; AI Stylist</span></li></ol>
      <p className="mt-3 border-t border-divider pt-3 text-[9px] leading-4 text-muted">Không cần chờ quản trị viên duyệt. Trạng thái hiện tại: <strong className="text-ink">{reviewStatus}</strong>.</p>
    </section>
  );
}

export default function CampaignPreview({ form, reviewStatus }) {
  const { session } = useAuth();
  const selectedProducts = (isRealApi("CAMPAIGN_API") ? [] : merchantProducts).filter((product) => form.productIds.includes(product.id));
  return (
    <div className="grid content-start gap-4">
      <section className="rounded-lg border border-line bg-white p-3.5">
        <div className="mb-3"><span className="rounded bg-primary-soft px-2 py-1 text-[8px] font-bold tracking-wide text-primary">XEM TRƯỚC · ĐẦU TAB {form.placement.toUpperCase()}</span></div>
        <div className="mb-2 flex items-center gap-2"><span className="grid size-7 place-items-center rounded-full bg-[#e7ded5] text-[10px] font-semibold">L</span><span className="flex-1"><strong className="block text-[10px]">{isRealApi("CAMPAIGN_API") ? session?.name : "Linen Studio"}</strong><small className="text-[8px] text-muted">Nhà bán hàng đã xác minh</small></span><span className="rounded bg-[#f2e7fa] px-1.5 py-1 text-[8px] text-[#684486]">Tài trợ</span></div>
        <div className="mb-2 flex min-h-[220px] items-center justify-center overflow-hidden rounded bg-[#f6f3ee]">{form.imageUrl ? <img src={form.imageUrl.startsWith("blob:") ? form.imageUrl : normalizeImageUrl(form.imageUrl)} alt="Xem trước ảnh chiến dịch" className="block max-h-[480px] w-full object-contain" /> : <div className="grid size-full place-items-center py-14 text-center text-[10px] text-muted"><div><Sparkles className="mx-auto mb-2 text-primary" />Xem trước ảnh outfit</div></div>}</div>
        <p className="text-[11px] font-semibold leading-4">{form.caption.split(/[.!?]/)[0] || form.name}</p><p className="mt-1 text-[10px] leading-4 text-muted">{form.caption}</p>
        <div className="mt-2 flex flex-wrap gap-1">{form.tags.map((tag) => <span key={tag} className="text-[9px] text-primary">#{tag.replaceAll(" ", "")}</span>)}</div>
        {selectedProducts.length > 0 && <div className="mt-2 grid gap-1 border-t border-divider pt-2">{selectedProducts.map((product) => <div key={product.id} className="flex justify-between text-[9px]"><span>{product.name}</span><span className="text-muted">{formatPrice(product.price || 0)}</span></div>)}</div>}
        <button type="button" className="mt-3 rounded border border-line px-2.5 py-1.5 text-[9px] font-medium text-primary">Mở cửa hàng ↗</button><p className="mt-2 text-[8px] text-muted">Nội dung quảng cáo · Liên kết affiliate minh họa</p>
      </section>
      <ReviewWorkflowCard reviewStatus={reviewStatus} />
    </div>
  );
}
