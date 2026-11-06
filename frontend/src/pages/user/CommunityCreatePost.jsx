import CommunityPostPreview from "../../components/community/CommunityPostPreview";
import getPostTitle from "../../utils/getPostTitle";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Eye,
  ImagePlus,
  LoaderCircle,
  Save,
  Sparkles,
  X,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import Select from '../../components/common/Select';
import { discoverProducts, getStoreSettings } from '../../services/catalog';
import { apiError } from '../../services/products';
import { toCommunityProducts, matchesCommunityProduct } from '../../utils/communityProductCatalog';
import { ProductTile } from "../../components/community/CommunityPostCard";
import { useCommunity } from "../../contexts/CommunityContext";
import { useAuth } from "../../hooks/useAuth";
import {
  communityCreators,
  communityStyles,
  mockCommunityPosts,
} from "../../mocks/communityData";

const MAX_IMAGES = 6;
const MAX_FILE_SIZE = 10 * 1024 * 1024;
const MAX_STORED_IMAGE_SIZE = 260 * 1024;
const MAX_CAPTION_LENGTH = 2000;

const hashtagSuggestions = [
  ...new Set(mockCommunityPosts.flatMap((post) => post.hashtags)),
];
const defaultCurrentCreator = communityCreators.find((creator) => creator.id === "current-user");

async function compressImage(file) {
  const bitmap = await createImageBitmap(file);
  try {
    if (bitmap.width * bitmap.height > 50_000_000) {
      throw new Error("Ảnh có độ phân giải quá lớn. Hãy chọn ảnh nhỏ hơn.");
    }

    let scale = Math.min(1, 1440 / Math.max(bitmap.width, bitmap.height));
    for (let resizeAttempt = 0; resizeAttempt < 4; resizeAttempt += 1) {
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Trình duyệt không thể xử lý ảnh này.");
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);

      for (const quality of [0.84, 0.74, 0.64, 0.54]) {
        const blob = await new Promise((resolve, reject) => {
          canvas.toBlob(
            (result) =>
              result
                ? resolve(result)
                : reject(new Error("Không thể xử lý ảnh đã chọn.")),
            "image/jpeg",
            quality,
          );
        });
        if (blob.size <= MAX_STORED_IMAGE_SIZE) {
          const dataUrl = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = () =>
              reject(new Error("Không thể đọc ảnh đã chọn."));
            reader.readAsDataURL(blob);
          });
          return dataUrl;
        }
      }
      scale *= 0.76;
    }
    throw new Error(
      "Ảnh vẫn quá lớn sau khi tối ưu. Hãy chọn ảnh có độ phân giải thấp hơn.",
    );
  } finally {
    bitmap.close();
  }
}

export default function CommunityCreatePost() {
  const navigate = useNavigate();
  const { session } = useAuth();
  const { status, error, draft, addPost, saveDraft, clearDraft } =
    useCommunity();
  const fileInputRef = useRef(null);
  const currentCreator = useMemo(() => ({
    ...defaultCurrentCreator,
    name: session?.name || defaultCurrentCreator.name,
    handle: session?.username ? `@${session.username}` : defaultCurrentCreator.handle,
    avatar: session?.avatar || defaultCurrentCreator.avatar,
  }), [session]);
  const [photos, setPhotos] = useState([]);
  const [coverPhotoId, setCoverPhotoId] = useState("");
  const [caption, setCaption] = useState("");
  const [selectedStyle, setSelectedStyle] = useState(communityStyles[0]);
  const [hashtagInput, setHashtagInput] = useState("");
  const [hashtags, setHashtags] = useState([]);
  const [productQuery, setProductQuery] = useState("");
  const [selectedProductIds, setSelectedProductIds] = useState([]);
  const [productCatalog, setProductCatalog] = useState([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState('');
  const [catalogReload, setCatalogReload] = useState(0);
  const [categoryFilter, setCategoryFilter] = useState('');
  const [platformFilter, setPlatformFilter] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([discoverProducts({}, controller.signal), getStoreSettings(controller.signal)])
      .then(([products, settings]) => { if (!controller.signal.aborted) setProductCatalog(toCommunityProducts(products, settings.storeName)); })
      .catch(error => { if (!controller.signal.aborted) setCatalogError(apiError(error)); })
      .finally(() => { if (!controller.signal.aborted) setCatalogLoading(false); });
    return () => controller.abort();
  }, [catalogReload]);
  const [rightsConfirmed, setRightsConfirmed] = useState(false);
  const [sponsored, setSponsored] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [formError, setFormError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [savingDraft, setSavingDraft] = useState(false);
  const [showFullPreview, setShowFullPreview] = useState(false);
  const [draftLoaded, setDraftLoaded] = useState(false);
  const [replacePhotoId, setReplacePhotoId] = useState("");

  // Hydrate the editor once after the asynchronously loaded draft becomes available.
  // oxlint-disable react/set-state-in-effect
  useEffect(() => {
    if (status !== "ready" || draftLoaded) return;
    if (draft) {
      setPhotos(Array.isArray(draft.photos) ? draft.photos : []);
      setCoverPhotoId(draft.coverPhotoId || "");
      setCaption(draft.caption || "");
      setSelectedStyle(draft.style || communityStyles[0]);
      setHashtags(Array.isArray(draft.hashtags) ? draft.hashtags : []);
      setSelectedProductIds(
        Array.isArray(draft.productIds) ? draft.productIds : [],
      );
      setRightsConfirmed(Boolean(draft.rightsConfirmed));
      setSponsored(Boolean(draft.sponsored));
      setSuccessMessage("Đã mở bản nháp đã lưu.");
    }
    setDraftLoaded(true);
  }, [draft, draftLoaded, status]);
  // oxlint-enable react/set-state-in-effect

  const selectedProducts = useMemo(
    () =>
      productCatalog.filter((product) =>
        selectedProductIds.includes(product.id),
      ),
    [selectedProductIds, productCatalog],
  );

  const filteredProducts = useMemo(() => {
    return productCatalog.filter(product => matchesCommunityProduct(product, productQuery, categoryFilter, platformFilter));
  }, [productQuery, categoryFilter, platformFilter, productCatalog]);
  const availableCategories = [...new Map(productCatalog.map(product => [product.categoryId, product.category])).entries()];
  const unavailableSelectionCount = selectedProductIds.filter(id => !productCatalog.some(product => product.id === id)).length;

  const currentDraft = () => ({
    photos,
    coverPhotoId,
    caption,
    style: selectedStyle,
    hashtags,
    productIds: selectedProductIds,
    rightsConfirmed,
    sponsored,
  });

  async function handlePhotoSelection(event) {
    let selectedFiles = Array.from(event.target.files || []);
    event.target.value = "";
    const photoToReplace = replacePhotoId;
    setReplacePhotoId("");
    if (photoToReplace) selectedFiles = selectedFiles.slice(0, 1);
    setUploadError("");
    setSuccessMessage("");
    if (!selectedFiles.length) return;

    const invalidFile = selectedFiles.find(
      (file) =>
        !["image/jpeg", "image/png"].includes(file.type) ||
        file.size > MAX_FILE_SIZE,
    );
    if (invalidFile) {
      setUploadError(
        !["image/jpeg", "image/png"].includes(invalidFile.type)
          ? `${invalidFile.name}: chỉ hỗ trợ ảnh JPG hoặc PNG.`
          : `${invalidFile.name}: dung lượng tối đa mỗi ảnh là 10 MB.`,
      );
      return;
    }

    if (!photoToReplace && photos.length + selectedFiles.length > MAX_IMAGES) {
      setUploadError(`Bạn chỉ có thể đăng tối đa ${MAX_IMAGES} ảnh.`);
      return;
    }

    setSavingDraft(true);
    try {
      const compressedPhotos = await Promise.all(
        selectedFiles.map(async (file) => ({
          id: photoToReplace || `photo-${crypto.randomUUID()}`,
          name: file.name,
          dataUrl: await compressImage(file),
        })),
      );
      if (photoToReplace) {
        setPhotos((current) =>
          current.map((photo) =>
            photo.id === photoToReplace ? compressedPhotos[0] : photo,
          ),
        );
      } else {
        setPhotos((current) => [...current, ...compressedPhotos]);
        setCoverPhotoId((current) => current || compressedPhotos[0]?.id || "");
      }
    } catch (imageError) {
      setUploadError(
        imageError instanceof Error
          ? imageError.message
          : "Không thể xử lý ảnh đã chọn.",
      );
    } finally {
      setSavingDraft(false);
    }
  }

  function removePhoto(photoId) {
    const nextPhotos = photos.filter((photo) => photo.id !== photoId);
    setPhotos(nextPhotos);
    if (coverPhotoId === photoId) setCoverPhotoId(nextPhotos[0]?.id || "");
  }

  function addHashtag(value) {
    const tag = value.trim().replace(/^#/, "").replace(/\s+/g, "");
    if (!tag) return;
    setHashtags((current) =>
      current.some(
        (item) => item.toLocaleLowerCase("vi") === tag.toLocaleLowerCase("vi"),
      )
        ? current
        : [...current, tag],
    );
    setHashtagInput("");
  }

  function handleHashtagKeyDown(event) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addHashtag(hashtagInput);
    }
  }

  function toggleProduct(productId) {
    setSelectedProductIds((current) =>
      current.includes(productId)
        ? current.filter((id) => id !== productId)
        : [...current, productId],
    );
  }

  function handleSaveDraft() {
    setSavingDraft(true);
    setFormError("");
    setSuccessMessage("");
    try {
      saveDraft(currentDraft());
      setSuccessMessage("Bản nháp đã được lưu trên thiết bị này.");
    } catch (saveError) {
      setFormError(
        saveError?.name === "QuotaExceededError"
          ? "Không đủ dung lượng để lưu bản nháp. Nội dung vẫn ở đây; hãy giải phóng dung lượng hoặc giảm số ảnh rồi thử lại."
          : saveError?.name === "SecurityError"
            ? "Trình duyệt đang chặn lưu trữ. Nội dung vẫn ở đây; hãy cho phép lưu trữ rồi thử lại."
            : "Không thể lưu bản nháp. Nội dung vẫn ở đây; hãy thử lại.",
      );
    } finally {
      setSavingDraft(false);
    }
  }

  function publishPost(event) {
    event.preventDefault();
    setFormError("");
    setSuccessMessage("");
    if (selectedProductIds.length && (catalogLoading || catalogError || unavailableSelectionCount)) {
      setFormError('Danh sách gắn thẻ chưa hợp lệ. Hãy tải lại danh mục hoặc bỏ các lựa chọn cũ trước khi đăng.');
      return;
    }
    if (!caption.trim()) {
      setFormError("Hãy thêm chú thích cho outfit trước khi đăng.");
      return;
    }
    if (photos.length === 0 || !coverPhotoId) {
      setFormError("Hãy tải lên ít nhất một ảnh và chọn ảnh bìa.");
      return;
    }
    if (!rightsConfirmed) {
      setFormError("Vui lòng xác nhận bạn có quyền sử dụng hình ảnh.");
      return;
    }

    const title = getPostTitle(caption);
    const postId = addPost({
      title,
      caption: caption.trim(),
      image: photos.find((photo) => photo.id === coverPhotoId).dataUrl,
      images: photos,
      coverPhotoId,
      styles: [selectedStyle],
      hashtags,
      products: selectedProducts,
      rightsConfirmed,
      sponsored,
    });
    clearDraft();
    navigate(`/community/${postId}`, { state: { created: true } });
  }

  if (status === "loading") {
    return (
      <div className="mx-auto flex max-w-3xl items-center justify-center gap-2 px-5 py-20 text-sm text-muted">
        <LoaderCircle size={17} className="animate-spin" aria-hidden="true" />
        Đang chuẩn bị biểu mẫu…
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="mx-auto max-w-3xl px-5 py-12">
        <Card
          role="alert"
          className="flex items-start gap-3 text-sm text-danger"
        >
          <AlertCircle size={18} className="mt-0.5 shrink-0" />
          <div>
            <h1 className="font-semibold">Chưa thể mở biểu mẫu</h1>
            <p className="mt-1">{error}</p>
          </div>
        </Card>
      </div>
    );
  }

  const previewProps = {
    currentCreator,
    photos,
    coverPhotoId,
    caption,
    hashtags,
    products: selectedProducts,
    style: selectedStyle,
    sponsored,
  };

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-7 sm:px-7 lg:px-10 lg:py-9">
      <form id="community-post-form" onSubmit={publishPost}>
        <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-primary">
              Chia sẻ phong cách
            </p>
            <h1 className="font-serif text-2xl font-bold text-ink sm:text-3xl">
              Một outfit, một câu chuyện
            </h1>
            <p className="mt-1.5 max-w-2xl text-xs leading-5 text-muted">
              Thêm ảnh, chú thích và sản phẩm để chia sẻ cảm hứng phối đồ đến
              cộng đồng.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              icon={<Save size={15} aria-hidden="true" />}
              onClick={handleSaveDraft}
              loading={savingDraft}
            >
              Lưu bản nháp
            </Button>
            <Button
              type="submit"
              size="sm"
              disabled={savingDraft}
              icon={<Sparkles size={15} aria-hidden="true" />}
            >
              Đăng bài
            </Button>
          </div>
        </header>

        {(formError || uploadError || successMessage) && (
          <div
            className={`mb-4 flex items-start gap-2 rounded-md p-3 text-xs ${formError || uploadError ? "bg-danger/5 text-danger" : "bg-success-soft text-success"}`}
            role={formError || uploadError ? "alert" : "status"}
          >
            {formError || uploadError ? (
              <AlertCircle size={16} className="mt-0.5 shrink-0" />
            ) : (
              <CheckCircle2 size={16} className="mt-0.5 shrink-0" />
            )}
            {formError || uploadError || successMessage}
          </div>
        )}

        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(290px,0.85fr)]">
          <div className="space-y-4">
            <Card className="p-4 sm:p-5">
              <div className="mb-3 flex items-end justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-ink">
                    Ảnh trang phục
                  </h2>
                  <p className="mt-1 text-[11px] text-muted">
                    JPG, PNG · tối đa 6 ảnh · 10 MB mỗi ảnh
                  </p>
                </div>
                <span className="text-[11px] text-muted">
                  {photos.length}/{MAX_IMAGES} ảnh
                </span>
              </div>

              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png"
                multiple
                className="sr-only"
                aria-label="Chọn ảnh trang phục từ thiết bị"
                onChange={handlePhotoSelection}
                disabled={savingDraft || photos.length >= MAX_IMAGES}
              />
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                {photos.map((photo) => (
                  <div
                    key={photo.id}
                    className={`relative overflow-hidden rounded-md border ${coverPhotoId === photo.id ? "border-primary ring-1 ring-primary" : "border-line"}`}
                  >
                    <img
                      src={photo.dataUrl}
                      alt={photo.name}
                      className="aspect-[4/5] w-full object-cover"
                    />
                    {coverPhotoId === photo.id && (
                      <span className="absolute top-2 left-2 rounded bg-white/95 px-2 py-1 text-[10px] font-semibold text-primary">
                        Ảnh bìa
                      </span>
                    )}
                    <div className="absolute right-1.5 bottom-1.5 left-1.5 flex items-center justify-between gap-1">
                      <button
                        type="button"
                        onClick={() => {
                          setReplacePhotoId(photo.id);
                          fileInputRef.current?.click();
                        }}
                        className="rounded bg-white/95 px-2 py-1 text-[10px] font-medium text-ink hover:text-primary"
                        aria-label={`Thay ảnh ${photo.name}`}
                      >
                        Thay ảnh
                      </button>
                      <button
                        type="button"
                        onClick={() => setCoverPhotoId(photo.id)}
                        className="rounded bg-white/95 px-2 py-1 text-[10px] font-medium text-ink hover:text-primary"
                        aria-label={`Chọn ${photo.name} làm ảnh bìa`}
                      >
                        Chọn ảnh bìa
                      </button>
                      <button
                        type="button"
                        onClick={() => removePhoto(photo.id)}
                        className="grid size-7 place-items-center rounded-full bg-white/95 text-ink hover:text-danger"
                        aria-label={`Xóa ${photo.name}`}
                      >
                        <X size={14} />
                      </button>
                    </div>
                  </div>
                ))}
                {photos.length < MAX_IMAGES && (
                  <button
                    type="button"
                    onClick={() => {
                      setReplacePhotoId("");
                      fileInputRef.current?.click();
                    }}
                    disabled={savingDraft}
                    className="flex aspect-[4/5] flex-col items-center justify-center rounded-md border border-dashed border-context bg-primary-soft/50 px-3 text-center transition hover:border-primary hover:bg-primary-soft disabled:opacity-60"
                  >
                    {savingDraft ? (
                      <LoaderCircle
                        size={22}
                        className="animate-spin text-primary"
                      />
                    ) : (
                      <ImagePlus size={22} className="text-primary" />
                    )}
                    <span className="mt-2 text-xs font-semibold text-ink">
                      {photos.length ? "Thêm ảnh" : "Thêm ảnh từ thiết bị"}
                    </span>
                    <span className="mt-1 text-[10px] text-muted">
                      JPG hoặc PNG
                    </span>
                  </button>
                )}
              </div>
            </Card>

            <Card className="space-y-4 p-4 sm:p-5">
              <div>
                <div className="mb-2 flex items-center justify-between gap-2">
                  <label
                    htmlFor="community-caption"
                    className="text-sm font-semibold text-ink"
                  >
                    Chú thích
                  </label>
                  <span
                    className={`text-[11px] ${caption.length >= MAX_CAPTION_LENGTH ? "text-danger" : "text-muted"}`}
                  >
                    {caption.length.toLocaleString("vi-VN")} / 2.000 ký tự
                  </span>
                </div>
                <textarea
                  id="community-caption"
                  className="min-h-24 w-full resize-y rounded-md border border-line bg-white px-3 py-2.5 text-xs leading-5 text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
                  placeholder="Một ngày đi làm thật nhẹ nhàng..."
                  value={caption}
                  onChange={(event) => {
                    setCaption(event.target.value);
                    setFormError("");
                  }}
                  maxLength={MAX_CAPTION_LENGTH}
                />
              </div>

              <div className="space-y-2">
                <label
                  htmlFor="community-hashtag"
                  className="block text-sm font-semibold text-ink"
                >
                  Thẻ phong cách
                </label>
                <Input
                  id="community-hashtag"
                  label="Tìm hoặc nhập hashtag"
                  placeholder="Nhập hashtag rồi nhấn Enter"
                  value={hashtagInput}
                  onChange={(event) => setHashtagInput(event.target.value)}
                  onKeyDown={handleHashtagKeyDown}
                  autoComplete="off"
                />
                <div className="flex flex-wrap gap-1.5">
                  {hashtags.map((tag) => (
                    <Badge key={tag} variant="primary">
                      #{tag}
                      <button
                        type="button"
                        onClick={() =>
                          setHashtags((current) =>
                            current.filter((item) => item !== tag),
                          )
                        }
                        aria-label={`Xóa hashtag ${tag}`}
                        className="ml-0.5 rounded-full hover:text-danger"
                      >
                        <X size={12} />
                      </button>
                    </Badge>
                  ))}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {communityStyles.map((style) => (
                    <button
                      type="button"
                      key={style}
                      onClick={() => {
                        setSelectedStyle(style);
                        addHashtag(style.replace(/\s+/g, ""));
                      }}
                      className={`rounded-full border px-2.5 py-1 text-[10px] ${selectedStyle === style ? "border-primary bg-primary-soft text-primary" : "border-line text-muted hover:border-primary"}`}
                    >
                      {style}
                    </button>
                  ))}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {hashtagSuggestions.slice(0, 6).map((tag) => (
                    <button
                      type="button"
                      key={tag}
                      onClick={() => addHashtag(tag)}
                      className="text-[10px] text-muted hover:text-primary"
                    >
                      + #{tag}
                    </button>
                  ))}
                </div>
              </div>
            </Card>

            <Card className="space-y-3 p-4 sm:p-5">
              <div>
                <h2 className="text-sm font-semibold text-ink">
                  Gắn thẻ sản phẩm
                </h2>
                <p className="mt-1 text-[11px] text-muted">
                  Chọn sản phẩm đang hiển thị trong catalog cửa hàng. Danh sách không lấy từ dữ liệu mẫu hoặc tìm kiếm toàn bộ Shopee.
                </p>
                <Link to="/merchant/products" className="mt-1 inline-block text-[11px] text-primary underline">Mở danh mục cửa hàng để thêm sản phẩm/loại mới</Link>
              </div>
              <Input
                label="Tìm sản phẩm"
                placeholder="Tên, SKU, danh mục, tag hoặc cửa hàng (có thể nhập không dấu)"
                value={productQuery}
                onChange={(event) => setProductQuery(event.target.value)}
              />
              <div className="grid gap-3 sm:grid-cols-2"><Select label="Loại sản phẩm" value={categoryFilter} onChange={event => setCategoryFilter(event.target.value)} options={[{ value: '', label: 'Tất cả danh mục' }, ...availableCategories.map(([id, name]) => ({ value: String(id), label: name }))]} /><Select label="Nguồn liên kết" value={platformFilter} onChange={event => setPlatformFilter(event.target.value)} options={[{ value: '', label: 'Tất cả sản phẩm cửa hàng' }, { value: 'shopee', label: 'Có liên kết Shopee' }]} /></div>
              {catalogLoading && <p role="status" className="text-xs text-muted">Đang tải danh mục cửa hàng…</p>}
              {catalogError && <p role="alert" className="text-xs text-danger">{catalogError} <button type="button" className="underline" onClick={() => { setCatalogLoading(true); setCatalogError(''); setCatalogReload(value => value + 1); }}>Tải lại danh mục</button></p>}
              {!catalogLoading && !catalogError && <p className="text-xs text-muted">Tìm thấy {filteredProducts.length} / {productCatalog.length} sản phẩm trong catalog.</p>}
              {!catalogLoading && unavailableSelectionCount > 0 && <p role="status" className="text-xs text-muted">Có {unavailableSelectionCount} lựa chọn cũ không còn thuộc catalog hiện tại. <button type="button" className="text-primary underline" onClick={() => setSelectedProductIds(selectedProducts.map(product => product.id))}>Bỏ lựa chọn cũ</button></p>}
              <div className="max-h-96 space-y-2 overflow-y-auto">
                {filteredProducts.map((product) => {
                  const checked = selectedProductIds.includes(product.id);
                  return (
                    <div
                      key={product.id}
                      className="flex items-center gap-2 rounded-md border border-line p-2"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleProduct(product.id)}
                        aria-label={`${checked ? "Bỏ gắn" : "Gắn"} ${product.name}`}
                        disabled={catalogLoading || Boolean(catalogError)} className="size-4 shrink-0 accent-primary"
                      />
                      <div className="min-w-0 flex-1">
                        <ProductTile product={product} />
                      </div>
                    </div>
                  );
                })}
                {!catalogLoading && !catalogError && !filteredProducts.length && (
                  <p className="py-4 text-center text-xs text-muted">
                    Không có sản phẩm phù hợp trong catalog. Hãy bỏ bớt bộ lọc hoặc thêm sản phẩm thật cùng liên kết mua hàng tại mục Danh mục sản phẩm.
                  </p>
                )}
              </div>
              {selectedProducts.length > 0 && (
                <div className="border-t border-line pt-3">
                  <p className="mb-2 text-xs font-semibold text-ink">
                    Đã gắn {selectedProducts.length} sản phẩm
                  </p>
                  <div className="space-y-2">
                    {selectedProducts.map((product) => (
                      <div key={product.id} className="flex items-center gap-2">
                        <div className="min-w-0 flex-1">
                          <ProductTile product={product} />
                        </div>
                        <button
                          type="button"
                          onClick={() => toggleProduct(product.id)}
                          aria-label={`Bỏ gắn ${product.name}`}
                          className="grid size-8 shrink-0 place-items-center rounded border border-line text-muted hover:text-danger"
                        >
                          <X size={14} />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>

            <Card className="space-y-3 p-4 sm:p-5">
              <label className="flex items-start gap-2.5 text-xs leading-5 text-ink">
                <input
                  type="checkbox"
                  checked={rightsConfirmed}
                  onChange={(event) => {
                    setRightsConfirmed(event.target.checked);
                    setFormError("");
                  }}
                  className="mt-0.5 size-4 shrink-0 accent-primary"
                />
                Tôi xác nhận có quyền sử dụng và chia sẻ các hình ảnh đã chọn.
              </label>
              <label className="flex items-start gap-2.5 text-xs leading-5 text-ink">
                <input
                  type="checkbox"
                  checked={sponsored}
                  onChange={(event) => setSponsored(event.target.checked)}
                  className="mt-0.5 size-4 shrink-0 accent-primary"
                />
                Bài viết có nội dung tài trợ hoặc hợp tác thương hiệu.
              </label>
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3">
                <div className="text-[11px] text-muted">
                  {draft ? (
                    <span className="inline-flex items-center gap-1.5">
                      <Save size={13} aria-hidden="true" />
                      Bản nháp đã lưu
                    </span>
                  ) : (
                    "Bản nháp · Chỉ bạn nhìn thấy"
                  )}
                </div>
                <Button
                  type="submit"
                  disabled={savingDraft}
                  icon={<Check size={15} aria-hidden="true" />}
                >
                  Xuất bản bài đăng
                </Button>
              </div>
            </Card>
          </div>

          <aside className="space-y-4 lg:sticky lg:top-5">
            <Card className="p-4 sm:p-5">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-primary">
                    Xem trước bài đăng
                  </p>
                  <h2 className="mt-1 text-sm font-semibold text-ink">
                    Bài viết của bạn
                  </h2>
                </div>
                <Eye size={16} className="text-muted" aria-hidden="true" />
              </div>
              <CommunityPostPreview {...previewProps} />
              <Button
                type="button"
                variant="outline"
                size="sm"
                fullWidth
                className="mt-4"
                onClick={() => setShowFullPreview(true)}
              >
                Xem trước toàn bộ
              </Button>
            </Card>

            <Card className="border-primary/15 bg-primary-soft/60 p-4">
              <h2 className="text-xs font-semibold text-ink">
                Minh bạch với cộng đồng
              </h2>
              <p className="mt-1.5 text-[11px] leading-5 text-muted">
                Nếu nhận tài trợ, hãy đánh dấu nội dung hợp tác. Những nội dung
                này có thể hiển thị nhãn minh bạch với cộng đồng.
              </p>
              {sponsored && (
                <Badge variant="primary" className="mt-2">
                  Nội dung tài trợ
                </Badge>
              )}
            </Card>
          </aside>
        </div>
      </form>

      {showFullPreview && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-ink/50 p-4"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setShowFullPreview(false);
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="community-preview-heading"
            className="my-auto w-full max-w-lg rounded-lg bg-white p-5 shadow-xl"
          >
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wide text-primary">
                  Bản xem trước
                </p>
                <h2
                  id="community-preview-heading"
                  className="mt-1 font-serif text-lg font-bold"
                >
                  Một outfit, một câu chuyện
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setShowFullPreview(false)}
                className="grid size-9 place-items-center rounded-full border border-line text-muted hover:text-ink"
                aria-label="Đóng xem trước"
              >
                <X size={17} />
              </button>
            </div>
            <div className="max-h-[75vh] overflow-y-auto">
              <CommunityPostPreview {...previewProps} />
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
