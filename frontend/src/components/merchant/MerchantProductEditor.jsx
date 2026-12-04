import formatPrice from "../../utils/formatPrice";
import { formatStyleLabel } from "../../utils/fashionLabels";
import { useState } from "react";
import { ImagePlus, Trash2, UploadCloud } from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import Card from "../common/Card";
import Input from "../common/Input";
import Select from "../common/Select";
import { normalizeAppAssetUrl } from "../../services/communityService";
import useActiveMasterData from "../../hooks/useActiveMasterData";

const marketplaces = ["Shopee", "Lazada", "TikTok Shop", "Khác"];

function toDraft(product) {
  return {
    name: product?.name || "",
    sku: product?.sku || "",
    price: product?.price ?? "",
    categoryId: product?.categoryId || "",
    stock: product?.stock ?? 0,
    color: product?.color?.startsWith("#") ? product.color : "#e9e4de",
    tags: product?.tags || [],
    style: product?.style || "",
    status: product?.status || "Đang bán",
    marketplace: product?.marketplace || "Shopee",
    storeUrl: product?.storeUrl || "",
    description: product?.description || "",
    imageUrl: normalizeAppAssetUrl(product?.imageUrl) || product?.imageUrl || "",
    imageUsageConfirmed: Boolean(product?.imageUsageConfirmed || product?.imageUrl),
  };
}

function makeOptions(values, placeholder) {
  return [{ value: "", label: placeholder }, ...values.map((value) => typeof value === "object" ? value : ({ value, label: value }))];
}

export default function MerchantProductEditor({ product, isAdding, products, categories = [], onSave, onCancel, onDelete }) {
  const [draft, setDraft] = useState(() => toDraft(product));
  const styleData = useActiveMasterData("StyleTag");
  const styles = (styleData.options ?? []).map(({ displayName }) => ({ value: displayName, label: displayName }));
  if (draft.style && !styles.some(({ value }) => value === draft.style)) {
    styles.push({ value: draft.style, label: formatStyleLabel(draft.style) });
  }
  const [errors, setErrors] = useState({});
  const [imageError, setImageError] = useState("");
  const [readingImage, setReadingImage] = useState(false);

  const updateField = (field, value) => {
    setDraft((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: "" }));
  };

  const chooseImage = (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    setImageError("");
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setImageError("Vui lòng chọn ảnh PNG, JPEG hoặc WebP.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setImageError("Ảnh cần có dung lượng tối đa 2 MB.");
      return;
    }

    const reader = new FileReader();
    setReadingImage(true);
    reader.onload = () => {
      updateField("imageUrl", String(reader.result));
      setReadingImage(false);
    };
    reader.onerror = () => {
      setImageError("Không thể đọc ảnh. Vui lòng thử lại.");
      setReadingImage(false);
    };
    reader.readAsDataURL(file);
  };

  const submit = (event) => {
    event.preventDefault();
    const nextErrors = {};
    const required = ["name", "sku", "categoryId", "marketplace", "storeUrl", "description"];
    required.forEach((field) => {
      if (!String(draft[field]).trim()) nextErrors[field] = "Trường này là bắt buộc.";
    });

    const price = Number(draft.price);
    if (!draft.price || !Number.isFinite(price) || price <= 0) nextErrors.price = "Nhập giá bán lớn hơn 0.";

    try {
      const url = new URL(draft.storeUrl);
      if (!["http:", "https:"].includes(url.protocol)) throw new Error("Invalid protocol");
    } catch {
      nextErrors.storeUrl = "Nhập URL hợp lệ, bắt đầu bằng http:// hoặc https://.";
    }

    const duplicateSku = products.some((item) => item.sku.toLocaleLowerCase("vi-VN") === draft.sku.trim().toLocaleLowerCase("vi-VN") && item.id !== product?.id);
    if (duplicateSku) nextErrors.sku = "Mã SKU này đã được sử dụng.";
    if (!draft.imageUrl) nextErrors.imageUrl = "Vui lòng tải ảnh sản phẩm lên.";
    if (!draft.imageUsageConfirmed) nextErrors.imageUsageConfirmed = "Bạn cần xác nhận quyền sử dụng hình ảnh.";

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length || readingImage) return;

    onSave({
      ...draft,
      id: product?.id,
      categoryId: Number(draft.categoryId),
      price,
      sku: draft.sku.trim(),
      name: draft.name.trim(),
      description: draft.description.trim(),
      storeUrl: draft.storeUrl.trim(),
      status: draft.status || "Đang bán",
      color: draft.color || "#e9e4de",
      style: draft.style || "",
    });
  };

  const cancel = () => {
    setDraft(toDraft(product));
    setErrors({});
    setImageError("");
    onCancel();
  };

  const isUploadedImage = draft.imageUrl.startsWith("data:") || draft.imageUrl.startsWith("/uploads/");
  const previewImageUrl = draft.imageUrl.startsWith("data:")
    ? draft.imageUrl
    : (normalizeAppAssetUrl(draft.imageUrl) || draft.imageUrl);

  return (
    <Card className="p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-divider pb-3">
        <div>
          <Badge variant="primary" className="mb-2 text-[9px] uppercase tracking-wide">{isAdding ? "THÊM SẢN PHẨM" : "CHỈNH SỬA SẢN PHẨM ĐANG CHỌN"}</Badge>
          <h2 className="text-sm font-semibold text-ink">{isAdding ? "Thông tin sản phẩm mới" : product.name}</h2>
        </div>
        {!isAdding && <span className="text-[9px] text-muted">Mã sản phẩm: {product.sku}</span>}
      </div>

      <form onSubmit={submit} noValidate>
        <div className="grid gap-5 lg:grid-cols-[minmax(210px,0.72fr)_minmax(0,1.6fr)]">
          <div className="min-w-0">
            <label className="mb-2 block text-xs font-semibold text-ink">Hình ảnh sản phẩm <span className="text-danger">*</span></label>
            <div className="grid aspect-[4/4.2] max-h-[310px] place-items-center overflow-hidden rounded-md border border-line bg-cream">
              {previewImageUrl ? <img src={previewImageUrl} alt={`Ảnh ${draft.name || "sản phẩm"}`} className="h-full w-full object-cover" /> : <div className="text-center text-muted"><ImagePlus className="mx-auto mb-2" size={28} /><span className="text-xs">Chưa có ảnh sản phẩm</span></div>}
            </div>
            <label className="mt-2 flex cursor-pointer items-center justify-center gap-2 rounded-md border border-line bg-white px-3 py-2.5 text-xs font-medium text-ink transition hover:border-primary hover:bg-primary-soft focus-within:outline-2 focus-within:outline-primary">
              <UploadCloud size={15} aria-hidden="true" />
              {readingImage ? "Đang đọc ảnh…" : "Chọn ảnh từ máy"}
              <input className="sr-only" type="file" accept="image/png,image/jpeg,image/webp" onChange={chooseImage} disabled={readingImage} />
            </label>
            {draft.imageUrl.startsWith("/uploads/") && (
              <p className="mt-1.5 text-[11px] font-medium text-success">
                ✓ Đang dùng ảnh đã tải lên · Chọn ảnh mới hoặc nhập URL bên dưới để thay thế
              </p>
            )}
            <Input
              className="mt-2"
              label="Hoặc nhập URL ảnh (http/https)"
              type="url"
              value={isUploadedImage ? "" : draft.imageUrl}
              onChange={(event) => {
                setImageError("");
                updateField("imageUrl", event.target.value);
              }}
              placeholder="https://..."
            />
            <p className="mt-1.5 text-[10px] leading-4 text-muted">Định dạng ảnh phổ biến · Tối đa 2 MB hoặc URL ảnh trực tiếp</p>
            {(imageError || errors.imageUrl) && <p className="mt-1 text-xs text-danger" role="alert">{imageError || errors.imageUrl}</p>}
          </div>

          <div className="grid content-start gap-3 sm:grid-cols-2">
            <Input label="Tên sản phẩm *" value={draft.name} onChange={(event) => updateField("name", event.target.value)} error={errors.name} placeholder="Ví dụ: Sơ mi Cotton Essential" />
            <Input label="Mã sản phẩm (SKU) *" value={draft.sku} onChange={(event) => updateField("sku", event.target.value)} error={errors.sku} placeholder="LIN-SM-001" />
            <Input label="Giá bán (VND) *" type="number" min="1" step="1000" value={draft.price} onChange={(event) => updateField("price", event.target.value)} error={errors.price} placeholder="329000" />
            <Select label="Danh mục *" value={draft.categoryId} onChange={(event) => updateField("categoryId", event.target.value)} options={makeOptions(categories.map(c => ({ value: c.id, label: c.name })), "Chọn danh mục")} error={errors.categoryId} />
            <Select label="Thẻ phong cách" value={draft.style} onChange={(event) => updateField("style", event.target.value)} options={makeOptions(styles, "Chọn phong cách")} error={errors.style || styleData.error} />
            <Select label="Nền tảng cửa hàng *" value={draft.marketplace} onChange={(event) => updateField("marketplace", event.target.value)} options={marketplaces} error={errors.marketplace} />
            <Select label="Trạng thái hiển thị *" value={draft.status} onChange={(event) => updateField("status", event.target.value)} options={["Đang bán", "Tạm ẩn"]} />
            <Input className="sm:col-span-2" label="URL sản phẩm *" type="url" value={draft.storeUrl} onChange={(event) => updateField("storeUrl", event.target.value)} error={errors.storeUrl} placeholder="https://shopee.vn/ten-san-pham" />
            <div className="sm:col-span-2">
              <label htmlFor="merchant-product-description" className="mb-2 block text-xs font-semibold text-ink">Mô tả ngắn *</label>
              <textarea id="merchant-product-description" rows={3} value={draft.description} onChange={(event) => updateField("description", event.target.value)} className={`w-full resize-y rounded-md border bg-white px-3 py-2.5 text-sm text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft ${errors.description ? "border-danger" : "border-line"}`} placeholder="Mô tả ngắn về chất liệu, kiểu dáng và điểm nổi bật…" aria-invalid={Boolean(errors.description)} />
              {errors.description && <p className="mt-1 text-xs text-danger" role="alert">{errors.description}</p>}
            </div>
          </div>
        </div>

        <div className="mt-4 border-t border-divider pt-3">
          <label className="flex items-start gap-2 text-xs leading-5 text-ink">
            <input type="checkbox" checked={draft.imageUsageConfirmed} onChange={(event) => updateField("imageUsageConfirmed", event.target.checked)} className="mt-1 accent-[#68182c]" />
            <span>Tôi xác nhận có quyền sử dụng hình ảnh sản phẩm này.</span>
          </label>
          {errors.imageUsageConfirmed && <p className="mt-1 text-xs text-danger" role="alert">{errors.imageUsageConfirmed}</p>}
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <Button type="submit" size="sm" loading={readingImage}>Lưu thay đổi</Button>
          {!isAdding && <Button type="button" variant="ghost" size="sm" onClick={() => onDelete?.(product)} icon={<Trash2 size={14} aria-hidden="true" />} className="text-danger hover:bg-danger/5">Xóa</Button>}
          <Button type="button" variant="outline" size="sm" onClick={cancel}>Hủy</Button>
          <span className="self-center text-[10px] text-muted">Giá hiện tại: {draft.price ? formatPrice(Number(draft.price) || 0) : "—"}</span>
        </div>
      </form>
    </Card>
  );
}
