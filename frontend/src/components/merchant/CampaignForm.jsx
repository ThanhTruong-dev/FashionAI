import { isRealApi } from "../../config/features";
import { getMerchantProducts } from "../../services/merchantProductsService";
import api from "../../services/api";
import { normalizeImageUrl } from "../../services/communityService";
import CampaignStatusBadge from "./CampaignStatusBadge";
import { useEffect, useMemo, useRef, useState } from "react";
import { Check, CloudUpload, Search, Sparkles, X } from "lucide-react";
import { merchantProducts } from "../../mocks/merchantCampaigns";

import formatPrice from "../../utils/formatPrice";
import { CAMPAIGN_BOOST_TIERS, calculateCampaignPrice } from "../../utils/campaignPricing";
const controlClass = "w-full rounded-md border border-line bg-white px-3 py-[9px] text-xs text-ink outline-none transition focus:border-primary focus:ring-2 focus:ring-primary-soft";
const labelClass = "mb-1.5 block text-[11px] font-semibold text-ink";

function ImageUploadField({ imageUrl, onImage, error }) {
  const inputRef = useRef(null);
  const selectFile = (file) => {
    if (!file) return;
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) { onImage(null, "Vui lòng chọn ảnh JPG, PNG hoặc WebP."); return; }
    if (file.size > 10 * 1024 * 1024) { onImage(null, "Ảnh không được vượt quá 10 MB."); return; }
    onImage(file, "");
  };
  return (
    <div><label className={labelClass}>Ảnh outfit / bài tài trợ</label><div className="grid grid-cols-[105px_minmax(0,1fr)] gap-3 max-[480px]:grid-cols-[86px_minmax(0,1fr)]">
      <div className="flex min-h-[120px] items-center justify-center overflow-hidden rounded-md border border-line/60 bg-[#f6f3ee] p-1">{imageUrl ? <img src={normalizeImageUrl(imageUrl)} alt="Ảnh outfit chiến dịch" className="block max-h-40 w-full object-contain" /> : <div className="grid size-full place-items-center p-2 text-center text-[9px] leading-4 text-[#75695f]"><span><Sparkles size={18} className="mx-auto mb-2 text-primary" />Ảnh outfit<br />chưa tải lên</span></div>}</div>
      <div onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); selectFile(event.dataTransfer.files?.[0]); }} className="flex min-w-0 flex-col items-center justify-center rounded-md border border-dashed border-context bg-primary-soft/50 px-3 py-3 text-center"><CloudUpload size={21} className="mb-1.5 text-primary" /><strong className="text-[11px]">Ảnh outfit / bài tài trợ</strong><span className="mt-1 text-[9px] text-muted">JPG, PNG · 10 MB · Tỷ lệ 4:5 khuyến nghị</span><input ref={inputRef} className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => selectFile(event.target.files?.[0])} /><button type="button" onClick={() => inputRef.current?.click()} className="mt-2 rounded border border-line bg-white px-2.5 py-1.5 text-[9px] font-semibold text-primary hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary">+ Chọn ảnh từ máy tính</button></div>
    </div>{error && <p role="alert" className="mt-1.5 text-[10px] text-danger">{error}</p>}</div>
  );
}

function LinkedProductSelector({ selected, onChange }) {
  const [query, setQuery] = useState("");
  const [liveProducts, setLiveProducts] = useState([]);
  const [loadError, setLoadError] = useState("");
  useEffect(() => {
    if (isRealApi("CAMPAIGN_API")) {
      getMerchantProducts({ pageSize: 100 })
        .then((data) => {
          const list = data?.items || [];
          setLiveProducts(list.map((product) => ({ id: product.product_id || product.id, name: product.name, price: product.price, marketplace: "FashionAI" })));
        })
        .catch((failure) => setLoadError(failure.message));
    }
  }, []);
  const products = isRealApi("CAMPAIGN_API") ? liveProducts : merchantProducts;
  const matchingProducts = useMemo(() => products.filter((product) => `${product.name} ${product.marketplace}`.toLowerCase().includes(query.toLowerCase())), [query, products]);
  const toggleProduct = (id) => onChange(selected.includes(id) ? selected.filter((item) => item !== id) : [...selected, id]);
  return (
    <div>{loadError && <p role="alert" className="text-xs text-danger">{loadError}</p>}<label className={labelClass}>Sản phẩm liên kết</label><div className="relative mb-2"><Search className="absolute top-2.5 left-2.5 text-muted" size={14} /><input className={`${controlClass} pl-8`} placeholder="Tìm sản phẩm trong danh mục" value={query} onChange={(event) => setQuery(event.target.value)} /></div><div className="grid grid-cols-2 gap-2 max-[480px]:grid-cols-1">{matchingProducts.map((product) => <button key={product.id} type="button" onClick={() => toggleProduct(product.id)} aria-pressed={selected.includes(product.id)} className={`flex min-w-0 items-center gap-2 rounded-md border p-2 text-left transition focus-visible:outline-2 focus-visible:outline-primary ${selected.includes(product.id) ? "border-primary bg-primary-soft/40" : "border-line hover:bg-cream"}`}><span className="grid size-10 shrink-0 place-items-center rounded bg-[#f3eee8]" aria-hidden="true"><span className="h-7 w-5 rounded-sm" style={{ backgroundColor: product.color }} /></span><span className="min-w-0 flex-1"><strong className="block truncate text-[9px]">{product.name}</strong><span className="block text-[9px] text-muted">{formatPrice(product.price || 0)} · {product.marketplace}</span></span>{selected.includes(product.id) && <Check size={14} className="text-primary" />}</button>)}</div>{matchingProducts.length === 0 && <p className="text-[10px] text-muted">Không tìm thấy sản phẩm.</p>}</div>
  );
}

export default function CampaignForm({ form, setForm, onSave, onSubmit, submitting, formRef, message }) {
  const [styles, setStyles] = useState([]);
  const [styleError, setStyleError] = useState("");
  useEffect(() => {
    if (isRealApi("CAMPAIGN_API")) api.get("/master-data/StyleTag").then((r) => setStyles(r.data)).catch((e) => setStyleError(e.message));
  }, []);
  const [tagInput, setTagInput] = useState("");
  const [imageError, setImageError] = useState("");
  useEffect(() => {
    if (!form.imageFile) return undefined;
    const imageUrl = URL.createObjectURL(form.imageFile);
    setForm((current) => ({ ...current, imageUrl }));
    return () => URL.revokeObjectURL(imageUrl);
  }, [form.imageFile, setForm]);
  const updateField = (key, value) => setForm((current) => ({ ...current, [key]: value }));
  const dateError = form.startDate && form.endDate && form.endDate < form.startDate;
  const quote = useMemo(
    () => calculateCampaignPrice(form.startDate, form.endDate, form.boostTier),
    [form.startDate, form.endDate, form.boostTier],
  );
  const addTag = (event) => {
    event.preventDefault();
    const tag = tagInput.trim();
    if (tag && !form.tags.some((item) => item.toLowerCase() === tag.toLowerCase())) updateField("tags", [...form.tags, tag]);
    setTagInput("");
  };
  return (
    <section ref={formRef} className="rounded-lg border border-line bg-white p-4"><div className="mb-4 flex items-center justify-between gap-2"><h2 className="text-sm font-semibold">Tạo chiến dịch · {form.name || "Chiến dịch mới"}</h2><CampaignStatusBadge>Bản nháp</CampaignStatusBadge></div>
      <form onSubmit={(event) => { event.preventDefault(); onSubmit(setImageError); }} className="grid gap-3.5">
        <div><label className={labelClass} htmlFor="campaign-name">Tên chiến dịch</label><input id="campaign-name" className={controlClass} value={form.name} onChange={(event) => updateField("name", event.target.value)} /></div>
        <ImageUploadField imageUrl={form.imageUrl} error={imageError} onImage={(file, error) => { setImageError(error); if (file) updateField("imageFile", file); }} />
        <div><label className={labelClass} htmlFor="campaign-caption">Chú thích bài tài trợ</label><textarea id="campaign-caption" className={`${controlClass} min-h-[82px] resize-y leading-5`} value={form.caption} onChange={(event) => updateField("caption", event.target.value)} /></div>
        <div><label className={labelClass}>Thẻ phong cách</label>{styleError && <p role="alert" className="text-xs text-danger">{styleError}</p>}{isRealApi("CAMPAIGN_API") ? <div className="flex flex-wrap gap-2">{styles.map((style) => <label key={style.id} className="flex items-center gap-2 rounded border border-line p-2 text-xs"><input type="checkbox" checked={form.tags.includes(String(style.id))} onChange={(e) => updateField("tags", e.target.checked ? [...form.tags, String(style.id)] : form.tags.filter((id) => id !== String(style.id)))} />{style.name || style.displayName}</label>)}</div> : <div className="flex min-h-10 flex-wrap items-center gap-1.5 rounded-md border border-line px-2 py-1.5">{form.tags.map((tag) => <span key={tag} className="inline-flex items-center gap-1 rounded bg-neutral-soft px-2 py-1 text-[9px]">{tag}<button aria-label={`Xóa thẻ ${tag}`} type="button" onClick={() => updateField("tags", form.tags.filter((item) => item !== tag))}><X size={11} /></button></span>)}<input className="w-24 px-1 py-1 text-[10px] outline-none" aria-label="Thêm thẻ phong cách" placeholder="Thêm thẻ…" value={tagInput} onChange={(event) => setTagInput(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") addTag(event); }} /></div>}</div>
        <LinkedProductSelector selected={form.productIds} onChange={(value) => updateField("productIds", value)} />
        <div className="grid grid-cols-2 gap-3 max-[480px]:grid-cols-1">{[["startDate", "Ngày bắt đầu"], ["endDate", "Ngày kết thúc"]].map(([key, title]) => <div key={key}><label htmlFor={key} className={labelClass}>{title}</label><input id={key} type="date" className={controlClass} value={form[key]} onChange={(event) => updateField(key, event.target.value)} /></div>)}</div>{dateError && <p role="alert" className="-mt-2 text-[10px] text-danger">Ngày kết thúc không được trước ngày bắt đầu.</p>}
        <div className="grid grid-cols-2 gap-3 max-[480px]:grid-cols-1">
          <div>
            <label htmlFor="campaign-boost-tier" className={labelClass}>Mức ưu tiên quảng cáo (theo ngày)</label>
            <select id="campaign-boost-tier" className={controlClass} value={form.boostTier || "Standard"} onChange={(event) => updateField("boostTier", event.target.value)}>
              {Object.values(CAMPAIGN_BOOST_TIERS).map((tier) => (
                <option key={tier.id} value={tier.id}>{tier.label}</option>
              ))}
            </select>
            <p className="mt-1 text-[9px] text-muted">Ưu tiên hiển thị ở Cộng đồng, Trang chủ &amp; gợi ý AI Stylist.</p>
          </div>
          <div>
            <label htmlFor="campaign-placement" className={labelClass}>Vị trí hiển thị chính</label>
            <select id="campaign-placement" className={controlClass} value={form.placement} onChange={(event) => updateField("placement", event.target.value)}>
              <option>Thịnh hành · Ưu tiên tài trợ</option>
              <option>Thịnh hành</option>
              <option>Luồng cá nhân hóa</option>
              <option>Khám phá phong cách</option>
            </select>
          </div>
        </div>
        <div className="rounded-lg border border-primary/25 bg-primary-soft/50 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-[10px] font-bold tracking-wide text-primary">TỔNG CHI PHÍ CHIẾN DỊCH (TỰ ĐỘNG TÍNH)</p>
              <p className="mt-0.5 text-[11px] text-ink">
                {quote.days > 0
                  ? `${quote.days} ngày × ${formatPrice(quote.dailyRate)}/ngày (${quote.tier})`
                  : `Chọn ngày bắt đầu & kết thúc · Đơn giá ${formatPrice(quote.dailyRate)}/ngày (${quote.tier})`}
              </p>
            </div>
            <p className="font-serif text-lg font-bold text-primary">
              {quote.days > 0 ? formatPrice(quote.totalAmount) : "—"}
            </p>
          </div>
          <p className="mt-1.5 text-[9px] text-muted">
            Thanh toán qua mã SePay VietQR. Chiến dịch tự động kích hoạt ngay sau khi chuyển khoản thành công, không cần chờ Admin duyệt.
          </p>
        </div>
        <div><label className="flex items-start gap-2 text-[10px] leading-4"><input type="checkbox" className="mt-0.5 accent-[#64172b]" checked={form.confirmedRights} onChange={(event) => updateField("confirmedRights", event.target.checked)} /><span>Tôi xác nhận quyền sử dụng ảnh và tính chính xác của sản phẩm.</span></label></div>
        {message && <p role="status" className="rounded-md bg-primary-soft px-3 py-2 text-[10px] text-primary">{message}</p>}
        <div className="flex gap-2 border-t border-divider pt-3"><button type="submit" disabled={submitting} className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3.5 py-2 text-[10px] font-semibold text-white hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:opacity-50"><Check size={13} /> Thanh toán &amp; Kích hoạt</button><button type="button" disabled={submitting} onClick={onSave} className="rounded-md border border-line bg-white px-3.5 py-2 text-[10px] font-semibold hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary disabled:opacity-50">Lưu bản nháp</button></div>
      </form>
    </section>
  );
}
