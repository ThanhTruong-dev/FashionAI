import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Plus, X } from "lucide-react";
import Button from "../../components/common/Button";
import Select from "../../components/common/Select";
import OutfitImageUploader from "../../components/community/OutfitImageUploader";
import OutfitLivePreview from "../../components/community/OutfitLivePreview";
import ProductPickerModal from "../../components/community/ProductPickerModal";
import { communityOccasions, communityProducts, communityStyles } from "../../mocks/community";
import {
  clearCommunityDraft,
  loadCommunityDraft,
  saveCommunityDraft,
} from "../../services/communityDraftService";
import formatPrice from "../../utils/formatPrice";

const DRAFT_DEFAULTS = {
  title: "",
  description: "",
  styles: [],
  occasion: "Hằng ngày",
  privacy: "public",
  productIds: [],
};

function readDraft() {
  try {
    return { draft: loadCommunityDraft(), error: "" };
  } catch (error) {
    return { draft: null, error: error.message };
  }
}

export default function CreateOutfitPost() {
  const [draftState, setDraftState] = useState(readDraft);
  const [form, setForm] = useState(DRAFT_DEFAULTS);
  const [images, setImages] = useState([]);
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [showProductPicker, setShowProductPicker] = useState(false);
  const [attemptedSubmit, setAttemptedSubmit] = useState(false);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("status");

  const selectedProducts = useMemo(
    () =>
      communityProducts.filter((product) =>
        form.productIds.includes(product.id),
      ),
    [form.productIds],
  );
  const errors = {
    title: form.title.trim() ? "" : "Vui lòng nhập tiêu đề outfit.",
    description: form.description.trim()
      ? ""
      : "Vui lòng viết mô tả outfit.",
    images: images.length ? "" : "Vui lòng thêm ít nhất một ảnh outfit.",
    styles: form.styles.length ? "" : "Vui lòng chọn ít nhất một phong cách.",
    terms: termsAccepted ? "" : "Vui lòng xác nhận quyền sử dụng ảnh.",
  };
  const valid = Object.values(errors).every((error) => !error);

  function updateForm(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function toggleStyle(style) {
    updateForm(
      "styles",
      form.styles.includes(style)
        ? form.styles.filter((item) => item !== style)
        : [...form.styles, style],
    );
  }

  function toggleProduct(productId) {
    updateForm(
      "productIds",
      form.productIds.includes(productId)
        ? form.productIds.filter((id) => id !== productId)
        : [...form.productIds, productId],
    );
  }

  function saveDraft() {
    try {
      saveCommunityDraft(form);
      setDraftState({ draft: loadCommunityDraft(), error: "" });
      setMessage("Đã lưu bản nháp trên trình duyệt này. Ảnh chỉ được giữ trong phiên hiện tại.");
      setMessageType("status");
    } catch (error) {
      setMessage(`Không thể lưu bản nháp: ${error.message}`);
      setMessageType("alert");
    }
  }

  function restoreDraft() {
    const draft = draftState.draft;
    if (!draft) return;
    const validStyles = draft.styles.filter((style) =>
      communityStyles.includes(style),
    );
    const validOccasion = communityOccasions.includes(draft.occasion)
      ? draft.occasion
      : DRAFT_DEFAULTS.occasion;
    const validPrivacy = ["public", "private"].includes(draft.privacy)
      ? draft.privacy
      : DRAFT_DEFAULTS.privacy;
    setForm({
      title: draft.title.slice(0, 100),
      description: draft.description.slice(0, 1000),
      styles: validStyles,
      occasion: validOccasion,
      privacy: validPrivacy,
      productIds: draft.productIds.filter((id) =>
        communityProducts.some((product) => product.id === id),
      ),
    });
    setDraftState({ draft: null, error: "" });
    setMessage("Đã khôi phục thông tin bản nháp. Ảnh cần được chọn lại.");
    setMessageType("status");
  }

  function discardDraft() {
    try {
      clearCommunityDraft();
      setDraftState({ draft: null, error: "" });
      setMessage("Đã xóa bản nháp cục bộ.");
      setMessageType("status");
    } catch (error) {
      setMessage(`Không thể xóa bản nháp: ${error.message}`);
      setMessageType("alert");
    }
  }

  function submitPost(event) {
    event.preventDefault();
    setAttemptedSubmit(true);
    if (!valid) {
      setMessage("Vui lòng kiểm tra các thông tin bắt buộc trong biểu mẫu.");
      setMessageType("alert");
      return;
    }
    setMessage(
      "Bài viết chưa được đăng: hệ thống hiện chưa có API tạo bài. Thông tin của bạn vẫn còn trên biểu mẫu.",
    );
    setMessageType("alert");
  }

  const occasionOptions = communityOccasions.map((occasion) => ({
    value: occasion,
    label: occasion,
  }));

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-7 sm:px-6 lg:px-8">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-4 border-b border-line pb-5">
        <div>
          <nav aria-label="Breadcrumb" className="mb-4 text-xs text-muted">
            <Link to="/" className="hover:text-primary">FashionAI</Link>
            <span className="mx-2">/</span>
            <Link to="/community" className="hover:text-primary">Cộng đồng</Link>
            <span className="mx-2">/</span>
            <span aria-current="page" className="text-ink">Tạo bài đăng</span>
          </nav>
          <h1 className="font-serif text-3xl font-bold sm:text-4xl">
            Một outfit, một câu chuyện
          </h1>
          <p className="mt-2 text-sm leading-6 text-muted">
            Chia sẻ phong cách của bạn và truyền cảm hứng cho cộng đồng FashionAI.
          </p>
        </div>
        <div className="w-full sm:w-auto">
          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={saveDraft}
              className="flex-1 sm:flex-none"
            >
              Lưu bản nháp
            </Button>
            <Button
              type="submit"
              form="create-outfit-form"
              disabled={!valid}
              className="flex-1 sm:flex-none"
            >
              Đăng bài
            </Button>
          </div>
          {!valid && (
            <p className="mt-2 max-w-sm text-right text-[11px] leading-5 text-muted">
              Để đăng bài:{" "}
              {[
                errors.images,
                errors.title,
                errors.description,
                errors.styles,
                errors.terms,
              ]
                .filter(Boolean)
                .join(" ")}
            </p>
          )}
        </div>
      </div>

      {draftState.error && (
        <div
          className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-danger/30 bg-white px-4 py-3 text-sm text-danger"
          role="alert"
        >
          <span>{draftState.error}</span>
          <button
            type="button"
            onClick={discardDraft}
            className="underline underline-offset-2"
          >
            Xóa bản nháp lỗi
          </button>
        </div>
      )}
      {draftState.draft && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-white px-4 py-3">
          <p className="text-sm">
            Có bản nháp đã lưu trên trình duyệt. Bạn có muốn khôi phục không?
          </p>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={discardDraft}>
              Bỏ bản nháp
            </Button>
            <Button size="sm" onClick={restoreDraft}>
              Khôi phục
            </Button>
          </div>
        </div>
      )}
      {message && (
        <div
          role={messageType}
          className={`mb-4 rounded-md border px-4 py-3 text-sm ${messageType === "alert" ? "border-danger/30 bg-white text-danger" : "border-line bg-white text-ink"}`}
        >
          {message}
        </div>
      )}

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.95fr)]">
        <form
          id="create-outfit-form"
          onSubmit={submitPost}
          noValidate
          className="space-y-5 rounded-lg border border-line bg-white p-4 sm:p-6"
        >
          <OutfitImageUploader
            images={images}
            onChange={setImages}
            error={attemptedSubmit ? errors.images : ""}
          />

          <section aria-labelledby="outfit-description-title">
            <div className="mb-2 flex items-baseline justify-between gap-3">
              <h2 id="outfit-description-title" className="text-sm font-semibold">
                Mô tả outfit <span className="text-danger">*</span>
              </h2>
              <span className="text-xs text-muted">
                {form.description.length}/1000
              </span>
            </div>
            <textarea
              value={form.description}
              onChange={(event) => updateForm("description", event.target.value)}
              maxLength={1000}
              rows={4}
              placeholder="Chia sẻ cảm hứng phối đồ, cách lựa chọn trang phục hoặc câu chuyện phía sau outfit của bạn..."
              aria-invalid={attemptedSubmit && Boolean(errors.description)}
              className="w-full resize-y rounded-md border border-line px-3 py-2.5 text-sm leading-6 outline-none placeholder:text-muted focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
            {attemptedSubmit && errors.description && (
              <p className="mt-1 text-xs text-danger" role="alert">{errors.description}</p>
            )}
          </section>

          <section aria-labelledby="outfit-title-label">
            <label
              htmlFor="outfit-title"
              id="outfit-title-label"
              className="mb-2 block text-sm font-semibold"
            >
              Tiêu đề outfit <span className="text-danger">*</span>
            </label>
            <input
              id="outfit-title"
              value={form.title}
              onChange={(event) => updateForm("title", event.target.value)}
              maxLength={100}
              placeholder="Ví dụ: Casual Friday của mình"
              aria-invalid={attemptedSubmit && Boolean(errors.title)}
              className="w-full rounded-md border border-line px-3 py-2.5 text-sm outline-none placeholder:text-muted focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
            {attemptedSubmit && errors.title && (
              <p className="mt-1 text-xs text-danger" role="alert">{errors.title}</p>
            )}
          </section>

          <section aria-labelledby="outfit-style-title">
            <h2 id="outfit-style-title" className="text-sm font-semibold">
              Phong cách <span className="text-danger">*</span>
            </h2>
            <div className="mt-3 flex flex-wrap gap-2">
              {communityStyles.map((style) => {
                const isSelected = form.styles.includes(style);
                return (
                  <button
                    type="button"
                    key={style}
                    onClick={() => toggleStyle(style)}
                    aria-pressed={isSelected}
                    className={`rounded-full border px-3 py-2 text-xs transition focus-visible:outline-2 focus-visible:outline-primary ${isSelected ? "border-primary bg-primary text-white" : "border-line bg-white text-neutral hover:border-primary"}`}
                  >
                    {style}
                  </button>
                );
              })}
            </div>
            {attemptedSubmit && errors.styles && (
              <p className="mt-2 text-xs text-danger" role="alert">{errors.styles}</p>
            )}
          </section>

          <section>
            <Select
              label="Dịp mặc"
              options={occasionOptions}
              value={form.occasion}
              onChange={(event) => updateForm("occasion", event.target.value)}
            />
          </section>

          <section aria-labelledby="product-section-title">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 id="product-section-title" className="text-sm font-semibold">
                  Gắn sản phẩm
                </h2>
                <p className="mt-1 text-xs text-muted">
                  Danh sách minh họa, chưa kết nối cửa hàng.
                </p>
              </div>
              <Button
                variant="outline"
                size="sm"
                icon={<Plus size={15} aria-hidden="true" />}
                onClick={() => setShowProductPicker(true)}
              >
                Thêm sản phẩm
              </Button>
            </div>
            {selectedProducts.length ? (
              <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                {selectedProducts.map((product) => (
                  <li
                    key={product.id}
                    className="flex min-w-0 items-center gap-2 rounded-md border border-line p-2"
                  >
                    <span className="grid size-10 shrink-0 place-items-center rounded bg-neutral-soft text-[10px] font-medium text-neutral">
                      {product.category}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-xs font-medium">
                        {product.name}
                      </span>
                      <span className="mt-1 block text-[10px] text-muted">
                        {product.brand} · {formatPrice(product.price)}
                      </span>
                    </span>
                    <button
                      type="button"
                      onClick={() => toggleProduct(product.id)}
                      className="grid size-8 shrink-0 place-items-center rounded text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
                      aria-label={`Xóa ${product.name} khỏi bài đăng`}
                    >
                      <X size={15} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 rounded-md border border-dashed border-line px-3 py-4 text-center text-xs text-muted">
                Chưa gắn sản phẩm nào.
              </p>
            )}
          </section>

          <fieldset>
            <legend className="text-sm font-semibold">Quyền riêng tư</legend>
            <div className="mt-3 flex flex-wrap gap-3">
              {[
                { value: "public", label: "Công khai" },
                { value: "private", label: "Chỉ mình tôi" },
              ].map((option) => (
                <label
                  key={option.value}
                  className="inline-flex min-h-10 cursor-pointer items-center gap-2 text-sm"
                >
                  <input
                    type="radio"
                    name="privacy"
                    value={option.value}
                    checked={form.privacy === option.value}
                    onChange={(event) => updateForm("privacy", event.target.value)}
                    className="accent-primary"
                  />
                  {option.label}
                </label>
              ))}
            </div>
            <p className="mt-1 text-xs text-muted">
              Đây là lựa chọn hiển thị trong bản xem trước; quyền riêng tư cần được xác thực tại máy chủ khi có API.
            </p>
          </fieldset>

          <div className="border-t border-divider pt-4">
            <label className="flex cursor-pointer items-start gap-2.5 text-xs leading-5 text-neutral">
              <input
                type="checkbox"
                checked={termsAccepted}
                onChange={(event) => setTermsAccepted(event.target.checked)}
                className="mt-1 accent-primary"
              />
              <span>
                Tôi xác nhận có quyền sử dụng hình ảnh đã tải lên và đồng ý với
                quy tắc cộng đồng.
              </span>
            </label>
            {attemptedSubmit && errors.terms && (
              <p className="mt-2 text-xs text-danger" role="alert">{errors.terms}</p>
            )}
          </div>

          <div className="flex flex-col gap-3 border-t border-divider pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[11px] leading-5 text-muted">
              Bài đăng hiện chỉ xem trước được, chưa gửi lên máy chủ.
            </p>
            <Button type="submit" disabled={!valid} className="w-full sm:w-auto">
              Đăng bài
            </Button>
          </div>
        </form>

        <aside className="lg:sticky lg:top-5">
          <OutfitLivePreview
            title={form.title}
            description={form.description}
            styles={form.styles}
            occasion={form.occasion}
            privacy={form.privacy}
            images={images}
            products={selectedProducts}
          />
          <Link
            to="/community"
            className="mt-4 inline-flex items-center gap-2 text-xs font-medium text-primary focus-visible:outline-2 focus-visible:outline-primary"
          >
            <ArrowLeft size={14} aria-hidden="true" />
            Quay lại cộng đồng
          </Link>
        </aside>
      </div>
      <ProductPickerModal
        open={showProductPicker}
        products={communityProducts}
        selectedIds={form.productIds}
        onToggle={toggleProduct}
        onClose={() => setShowProductPicker(false)}
      />
    </div>
  );
}
