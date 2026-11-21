import { createCampaign, getMerchantCampaigns, uploadCampaignImage } from "../../services/campaignService";
import { errorMessage } from "../../services/apiErrors";
import { useEffect, useRef, useState } from "react";
import { Plus } from "lucide-react";
import CampaignForm from "../../components/merchant/CampaignForm";
import CampaignPreview from "../../components/merchant/CampaignPreview";
import CampaignTable from "../../components/merchant/CampaignTable";

const initialForm = {
  name: "Soft tailoring",
  imageUrl: "",
  caption: "Soft tailoring — công sở, theo cách riêng. Blazer Sand và quần Tailored tạo một tổng thể gọn gàng cho nhịp sống công sở.",
  tags: ["Minimalist", "Smart casual"],
  productIds: ["blazer-sand", "trousers-tailored"],
  startDate: "2026-10-10",
  endDate: "2026-10-31",
  budget: 1500000,
  boostTier: "Standard",
  placement: "Thịnh hành · Ưu tiên tài trợ",
  confirmedRights: false,
};

export default function MerchantCampaignsPage() {
  const [campaigns, setCampaigns] = useState([]);
  const [campaignId, setCampaignId] = useState(null);
  const [form, setForm] = useState(() => ({ ...initialForm, name: "", caption: "", tags: [], productIds: [], startDate: "", endDate: "" }));
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);
  const formRef = useRef(null);
  const savedCampaign = campaigns.find((campaign) => campaign.id === campaignId);
  const reviewStatus = savedCampaign?.status || "Bản nháp";

  const mapCampaign = (campaign) => ({ id: campaign.campaignId, name: campaign.campaignName, startDate: campaign.startAt?.slice(0, 10), endDate: campaign.endAt?.slice(0, 10), placement: campaign.placementLocation, budget: campaign.maxBudget, spentBudget: campaign.spentBudget ?? 0, boostTier: campaign.boostTier || "Standard", status: campaign.status, impressions: campaign.impressionsCount, clicks: campaign.clicksCount, ctr: `${campaign.ctr?.toFixed?.(2) ?? campaign.ctr ?? 0}%` });
  const loadCampaigns = async () => {
    setLoading(true);
    try { setCampaigns((await getMerchantCampaigns()).map(mapCampaign)); }
    catch (error) { setMessage(errorMessage(error)); }
    finally { setLoading(false); }
  };
  useEffect(() => { loadCampaigns(); }, []);

  const startCampaign = () => {
    setCampaignId(`campaign-${crypto.randomUUID()}`);
    setForm({ ...initialForm, name: "", caption: "", tags: [], productIds: [], startDate: "", endDate: "" });
    setMessage("");
    window.setTimeout(() => {
      formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      document.getElementById("campaign-name")?.focus({ preventScroll: true });
    }, 0);
  };

  const saveCampaign = async (status, setImageError = () => {}) => {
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
    if (!Number.isFinite(Number(form.budget)) || form.budget <= 0) {
      setMessage("Ngân sách phải lớn hơn 0.");
      return;
    }
    if (status === "Chờ duyệt" && !form.imageFile && !form.imageUrl) {
      setImageError("Cần tải ảnh chiến dịch trước khi gửi xét duyệt.");
      setMessage("Vui lòng bổ sung ảnh chiến dịch.");
      return;
    }
    if (status === "Chờ duyệt" && !form.confirmedRights) {
      setMessage("Vui lòng xác nhận quyền sử dụng ảnh và thông tin sản phẩm.");
      return;
    }

    setSubmitting(true);
    try {
        if (!form.productIds.length) throw new Error("Chọn ít nhất một sản phẩm từ catalog nội bộ.");
        const imageUrl = form.imageFile ? (await uploadCampaignImage(form.imageFile)).imageUrl : form.imageUrl;
        if (!form.tags.every((id) => Number.isInteger(Number(id)) && Number(id) > 0)) throw new Error("Thẻ phong cách phải là ID số hợp lệ; có thể để trống.");
        const result = await createCampaign({ ...form, imageUrl }, status === "Bản nháp");
        setCampaigns((current) => [mapCampaign(result), ...current]);
        setCampaignId(result.campaignId);
        setForm((current) => ({ ...current, imageFile: null, imageUrl }));
        setMessage("Đã tạo chiến dịch trên máy chủ.");
    } catch (failure) { setMessage(errorMessage(failure)); }
    finally { setSubmitting(false); }
  };

  return (
    <>
      <div className="mb-4 flex items-end justify-between gap-4 max-[550px]:items-start">
        <div><p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">LINEN STUDIO / NỘI DUNG TÀI TRỢ</p><h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Chiến dịch tài trợ</h1><p className="mt-1 text-[11px] text-muted">Ưu tiên khám phá trong Thịnh hành, luồng cá nhân hóa.</p></div>
        <button onClick={startCampaign} disabled={submitting} className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-primary px-3 py-2 text-[10px] font-semibold text-white hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-50 max-[550px]:mt-4"><Plus size={14} /> Tạo chiến dịch</button>
      </div>
      {loading ? <p className="mb-4 rounded-md border border-dashed border-line px-3 py-6 text-center text-[10px] text-muted">Đang tải chiến dịch…</p> : <CampaignTable campaigns={campaigns} />}
      <div className="merchant-campaign-grid">
        <CampaignForm key={campaignId} form={form} setForm={setForm} onSave={() => saveCampaign("Bản nháp")} onSubmit={(setImageError) => saveCampaign("Chờ duyệt", setImageError)} submitting={submitting} formRef={formRef} message={message} />
        <CampaignPreview form={form} reviewStatus={reviewStatus} />
      </div>
      <p className="mt-4 text-[9px] text-muted">Chiến dịch được tải và tạo trực tiếp qua dịch vụ Backend.</p>
    </>
  );
}
