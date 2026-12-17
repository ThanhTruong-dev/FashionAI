import { createCampaign, getMerchantCampaigns, uploadCampaignImage } from "../../services/campaignService";
import { errorMessage } from "../../services/apiErrors";
import { useCallback, useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Plus } from "lucide-react";
import CampaignForm from "../../components/merchant/CampaignForm";
import CampaignPaymentModal from "../../components/merchant/CampaignPaymentModal";
import CampaignPreview from "../../components/merchant/CampaignPreview";
import CampaignTable from "../../components/merchant/CampaignTable";
import useLiveCampaignStatuses from "../../hooks/useLiveCampaignStatuses";
import { calculateCampaignPrice } from "../../utils/campaignPricing";

const reviewStatusLabels = {
  active: "Đang chạy",
  scheduled: "Đã lên lịch",
  expired: "Đã hết hạn",
  pending_payment: "Chờ thanh toán",
};

const initialForm = {
  name: "",
  imageUrl: "",
  caption: "",
  tags: [],
  productIds: [],
  startDate: "",
  endDate: "",
  boostTier: "Standard",
  placement: "Thịnh hành · Ưu tiên tài trợ",
  confirmedRights: false,
};

export default function MerchantCampaignsPage() {
  const { isMerchantApproved = true, merchantStatusLoaded = false } = useOutletContext() || {};
  const isLocked = merchantStatusLoaded && !isMerchantApproved;
  const [campaigns, setCampaigns] = useState([]);
  const [campaignId, setCampaignId] = useState(null);
  const [form, setForm] = useState(() => ({ ...initialForm }));
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [payingCampaign, setPayingCampaign] = useState(null);
  const formRef = useRef(null);
  const currentCampaigns = useLiveCampaignStatuses(campaigns);
  const savedCampaign = currentCampaigns.find((campaign) => campaign.id === campaignId);
  const reviewStatus = reviewStatusLabels[savedCampaign?.displayStatus] || "Bản nháp";

  const mapCampaign = (campaign) => ({ id: campaign.campaignId, name: campaign.campaignName, startDate: campaign.startAt, endDate: campaign.endAt, placement: campaign.placementLocation, budget: campaign.maxBudget, spentBudget: campaign.spentBudget ?? 0, boostTier: campaign.boostTier || "Standard", status: campaign.status, displayStatus: campaign.displayStatus, impressions: campaign.impressionsCount, clicks: campaign.clicksCount, ctr: `${campaign.ctr?.toFixed?.(2) ?? campaign.ctr ?? 0}%` });
  const loadCampaigns = useCallback(async () => {
    setLoading(true);
    try { setCampaigns((await getMerchantCampaigns()).map(mapCampaign)); }
    catch (error) { setMessage(errorMessage(error)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => { loadCampaigns(); }, 0);
    return () => window.clearTimeout(timer);
  }, [loadCampaigns]);

  const startCampaign = () => {
    if (isLocked) {
      setMessage("Hồ sơ nhà bán hàng đang chờ Admin xét duyệt. Bạn chưa thể tạo chiến dịch quảng cáo.");
      return;
    }
    setCampaignId(`campaign-${crypto.randomUUID()}`);
    setForm({ ...initialForm });
    setMessage("");
    window.setTimeout(() => {
      formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      document.getElementById("campaign-name")?.focus({ preventScroll: true });
    }, 0);
  };

  const saveCampaign = async (isDraft, setImageError = () => {}) => {
    if (isLocked) {
      setMessage("Hồ sơ nhà bán hàng đang chờ Admin xét duyệt. Bạn chưa thể tạo hoặc thanh toán chiến dịch quảng cáo.");
      return;
    }
    setImageError("");
    if (!form.name.trim()) {
      setMessage("Vui lòng nhập tên chiến dịch.");
      document.getElementById("campaign-name")?.focus();
      return;
    }
    if (!form.startDate || !form.endDate || form.endDate < form.startDate) {
      setMessage("Vui lòng kiểm tra ngày bắt đầu và ngày kết thúc.");
      return;
    }
    if (!isDraft && !form.imageFile && !form.imageUrl) {
      setImageError("Cần tải ảnh chiến dịch trước khi thanh toán.");
      setMessage("Vui lòng bổ sung ảnh chiến dịch.");
      return;
    }
    if (!isDraft && !form.caption.trim()) {
      setMessage("Vui lòng nhập chú thích bài tài trợ trước khi thanh toán.");
      document.getElementById("campaign-caption")?.focus();
      return;
    }
    if (!isDraft && !form.confirmedRights) {
      setMessage("Vui lòng xác nhận quyền sử dụng ảnh và thông tin sản phẩm.");
      return;
    }

    const quote = calculateCampaignPrice(form.startDate, form.endDate, form.boostTier);
    setSubmitting(true);
    try {
      if (!form.productIds.length) throw new Error("Chọn ít nhất một sản phẩm từ catalog nội bộ.");
      const imageUrl = form.imageFile
        ? (await uploadCampaignImage(form.imageFile)).imageUrl
        : (form.imageUrl && !form.imageUrl.startsWith("blob:") ? form.imageUrl : "");
      if (!form.tags.every((id) => Number.isInteger(Number(id)) && Number(id) > 0)) throw new Error("Thẻ phong cách phải là ID số hợp lệ; có thể để trống.");
      const result = await createCampaign({ ...form, budget: quote.totalAmount, imageUrl }, isDraft);
      const mapped = mapCampaign(result);
      setCampaigns((current) => [mapped, ...current]);
      setCampaignId(result.campaignId);
      setForm((current) => ({ ...current, imageFile: null, imageUrl }));
      if (isDraft) {
        setMessage("Đã lưu bản nháp chiến dịch. Bạn có thể bấm Thanh toán bất cứ lúc nào để kích hoạt.");
      } else {
        setMessage("Đã tạo chiến dịch. Vui lòng quét mã QR để thanh toán và kích hoạt ngay.");
        setPayingCampaign(mapped);
      }
    } catch (failure) { setMessage(errorMessage(failure)); }
    finally { setSubmitting(false); }
  };

  return (
    <>
      <div className="mb-4 flex items-end justify-between gap-4 max-[550px]:items-start">
        <div><p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">LINEN STUDIO / NỘI DUNG TÀI TRỢ</p><h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Chiến dịch tài trợ</h1><p className="mt-1 text-[11px] text-muted">Ưu tiên hiển thị ở Cộng đồng, Trang chủ và gợi ý AI Stylist. Tính phí tự động theo ngày (10k / 20k / 30k).</p></div>
        <button
          onClick={startCampaign}
          disabled={submitting || isLocked}
          title={isLocked ? "Cần Admin phê duyệt hồ sơ nhà bán hàng trước khi tạo chiến dịch." : undefined}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-primary px-3 py-2 text-[10px] font-semibold text-white hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50 max-[550px]:mt-4"
        >
          <Plus size={14} /> Tạo chiến dịch
        </button>
      </div>
      {loading ? <p className="mb-4 rounded-md border border-dashed border-line px-3 py-6 text-center text-[10px] text-muted">Đang tải chiến dịch…</p> : <CampaignTable campaigns={currentCampaigns} onPayCampaign={(campaign) => !isLocked && setPayingCampaign(campaign)} />}
      {isLocked ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50/60 px-4 py-6 text-center text-xs text-amber-900">
          Chức năng tạo và thanh toán chiến dịch quảng cáo tạm khóa cho đến khi Admin xét duyệt hồ sơ nhà bán hàng của bạn.
        </div>
      ) : (
        <div className="merchant-campaign-grid">
          <CampaignForm key={campaignId} form={form} setForm={setForm} onSave={() => saveCampaign(true)} onSubmit={(setImageError) => saveCampaign(false, setImageError)} submitting={submitting} formRef={formRef} message={message} />
          <CampaignPreview form={form} reviewStatus={reviewStatus} />
        </div>
      )}
      <p className="mt-4 text-[9px] text-muted">Chiến dịch được thanh toán qua SePay VietQR và tự động kích hoạt ngay sau khi nhận tiền.</p>
      {payingCampaign && (
        <CampaignPaymentModal
          campaign={payingCampaign}
          onClose={() => setPayingCampaign(null)}
          onPaid={() => {
            setMessage(`Chiến dịch "${payingCampaign.name}" đã thanh toán thành công và đang chạy!`);
            loadCampaigns();
          }}
        />
      )}
    </>
  );
}
