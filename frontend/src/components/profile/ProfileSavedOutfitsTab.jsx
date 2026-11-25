import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import {
  Bookmark,
  Box,
  Check,
  Edit2,
  ExternalLink,
  Eye,
  LoaderCircle,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import Card from "../common/Card";
import { getSavedOutfitDetail, updateSavedOutfit } from "../../services/savedOutfitService";
import formatPrice, { formatDate } from "../../utils/formatPrice";

const TryOn2DModal = lazy(() => import("../recommendation/TryOn2DModal"));
const TryOn3DModal = lazy(() => import("../recommendation/TryOn3DModal"));

function sourceLabel(item) {
  if (!item) return "";
  if (item.source === "sql_server") return "FashionAI Cửa hàng";
  if (item.source === "csv") return "Catalog H&M";
  return (item.marketplace || item.source || "Cửa hàng").toUpperCase();
}

export default function ProfileSavedOutfitsTab({
  savedOutfits,
  loadingSavedOutfits,
  savedOutfitsError,
  renamingOutfitId,
  renameText,
  savingRename,
  setRenamingOutfitId,
  setRenameText,
  onReload,
  onRenameSubmit,
  onDeleteSavedOutfit,
  bodyShape = "hourglass",
  onOutfitUpdated,
}) {
  const [searchQuery, setSearchQuery] = useState("");
  const [failedImages, setFailedImages] = useState({});
  const [detailModal, setDetailModal] = useState(null);
  const [editingDetail, setEditingDetail] = useState(false);
  const [editName, setEditName] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);
  const [editError, setEditError] = useState("");
  const [tryOn2DOutfit, setTryOn2DOutfit] = useState(null);
  const [tryOn3DOutfit, setTryOn3DOutfit] = useState(null);

  useEffect(() => {
    if (!detailModal || tryOn2DOutfit || tryOn3DOutfit) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !savingEdit) {
        setDetailModal(null);
        setEditingDetail(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [detailModal, savingEdit, tryOn2DOutfit, tryOn3DOutfit]);

  const filteredOutfits = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return savedOutfits;
    return savedOutfits.filter(
      (outfit) =>
        (outfit.name || "").toLowerCase().includes(q) ||
        (outfit.notes || "").toLowerCase().includes(q),
    );
  }, [savedOutfits, searchQuery]);

  function markImageFailed(url) {
    if (!url) return;
    setFailedImages((prev) => (prev[url] ? prev : { ...prev, [url]: true }));
  }

  function resolveCoverImage(outfit) {
    const raw =
      outfit?.preview_images?.[0] ||
      outfit?.items?.[0]?.image_url ||
      outfit?.items?.[0]?.imageUrl ||
      null;
    return raw && !failedImages[raw] ? raw : null;
  }

  function toTryOnOutfit(source) {
    if (!source) return null;
    const items = Array.isArray(source.items) ? source.items : [];
    const firstItem = items[0] || null;
    const cover = resolveCoverImage(source);
    return {
      id: `saved-${source.id}`,
      title: source.name,
      category: firstItem?.category || null,
      image: cover,
      image_url: cover,
      items:
        items.length > 0
          ? items.map((item, idx) => {
              const rawImg = item.image_url || item.imageUrl || null;
              const safeImg = rawImg && !failedImages[rawImg] ? rawImg : null;
              return {
                id: item.product_id || item.external_product_code || idx + 1,
                name: item.name,
                price: item.price ?? null,
                imageUrl: safeImg,
                image_url: safeImg,
                category: item.category || null,
                shopUrl: item.product_url || null,
              };
            })
          : [
              {
                id: `saved-cover-${source.id}`,
                name: source.name,
                price: null,
                imageUrl: cover,
                image_url: cover,
                category: null,
              },
            ],
    };
  }

  async function handleOpenDetail(outfit) {
    setEditingDetail(false);
    setEditError("");
    setDetailModal({ outfitId: outfit.id, loading: true, error: "", data: outfit });
    try {
      const detail = await getSavedOutfitDetail(outfit.id);
      setDetailModal({ outfitId: outfit.id, loading: false, error: "", data: detail });
    } catch (err) {
      setDetailModal({
        outfitId: outfit.id,
        loading: false,
        error:
          err?.response?.data?.message ||
          err?.response?.data?.detail ||
          err?.message ||
          "Không thể tải chi tiết outfit.",
        data: outfit,
      });
    }
  }

  function startEditingDetail(data) {
    setEditName(data?.name || "");
    setEditNotes(data?.notes || "");
    setEditError("");
    setEditingDetail(true);
  }

  async function handleSaveDetailEdit(event) {
    event.preventDefault();
    if (!detailModal?.outfitId || savingEdit) return;
    if (!editName.trim()) {
      setEditError("Vui lòng nhập tên outfit.");
      return;
    }
    setSavingEdit(true);
    setEditError("");
    try {
      const updated = await updateSavedOutfit(detailModal.outfitId, {
        name: editName.trim(),
        notes: editNotes.trim(),
      });
      setDetailModal((prev) => (prev ? { ...prev, data: updated } : prev));
      onOutfitUpdated?.(updated);
      setEditingDetail(false);
    } catch (err) {
      setEditError(
        err?.response?.data?.message ||
          err?.response?.data?.detail ||
          err?.message ||
          "Cập nhật outfit thất bại.",
      );
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleDeleteFromModal(outfitId) {
    const deleted = await onDeleteSavedOutfit?.(outfitId);
    if (deleted !== false) {
      setDetailModal(null);
      setEditingDetail(false);
    }
  }

  const modalData = detailModal?.data || null;
  const modalItems = Array.isArray(modalData?.items) ? modalData.items : [];
  const modalTotalPrice = modalItems.reduce((sum, item) => sum + (Number(item.price) || 0), 0);
  const modalCoverImage = modalData ? resolveCoverImage(modalData) : null;

  return (
    <div className="mt-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-ink">Danh sách outfit bạn yêu thích</h2>
        <div className="flex flex-wrap items-center gap-2">
          {savedOutfits.length > 1 && (
            <div className="relative">
              <Search
                size={13}
                aria-hidden="true"
                className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tìm outfit hoặc ghi chú..."
                aria-label="Tìm outfit đã lưu"
                className="h-8 w-52 rounded-md border border-line bg-white pl-8 pr-2.5 text-xs text-ink focus:border-primary focus:outline-none"
              />
            </div>
          )}
          <Button
            variant="outline"
            size="sm"
            icon={<RefreshCw size={13} />}
            onClick={onReload}
            loading={loadingSavedOutfits}
          >
            Làm mới
          </Button>
        </div>
      </div>

      {savedOutfitsError && (
        <div className="flex items-center justify-between rounded-md border border-danger/20 bg-danger/5 p-4 text-xs text-danger">
          <span>{savedOutfitsError}</span>
          <button type="button" onClick={onReload} className="font-semibold underline">
            Thử lại
          </button>
        </div>
      )}

      {loadingSavedOutfits ? (
        <Card className="p-8 text-center text-xs text-muted">
          Đang tải danh sách outfits đã lưu từ SQL Server...
        </Card>
      ) : savedOutfits.length === 0 ? (
        <Card className="p-8 text-center">
          <Bookmark size={32} className="mx-auto mb-2 text-muted" />
          <h3 className="text-sm font-semibold text-ink">Chưa có outfit nào được lưu</h3>
          <p className="mx-auto mt-1 max-w-sm text-xs text-muted">
            Khi trải nghiệm AI Stylist, bạn có thể nhấn &quot;Lưu outfit&quot; để lưu lại những bộ phối ưng ý nhất tại đây.
          </p>
          <Button to="/ai-stylist" size="sm" className="mt-4">
            Đến AI Stylist để phối đồ
          </Button>
        </Card>
      ) : filteredOutfits.length === 0 ? (
        <Card className="p-8 text-center text-xs text-muted">
          Không tìm thấy outfit nào khớp với &quot;{searchQuery.trim()}&quot;.
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredOutfits.map((outfit) => {
            const items = Array.isArray(outfit.items) ? outfit.items : [];
            const itemCount = outfit.item_count || items.length || 0;
            const totalPrice = items.reduce((sum, i) => sum + (Number(i.price) || 0), 0);
            const coverImage = resolveCoverImage(outfit);
            const isRenaming = renamingOutfitId === outfit.id;

            return (
              <Card key={outfit.id} className="flex flex-col justify-between overflow-hidden p-4">
                <div>
                  <button
                    type="button"
                    onClick={() => handleOpenDetail(outfit)}
                    className="group relative mb-3 block w-full overflow-hidden rounded-md bg-primary-soft text-left focus-visible:outline-2 focus-visible:outline-primary"
                    aria-label={`Xem chi tiết ${outfit.name}`}
                  >
                    {coverImage ? (
                      <img
                        src={coverImage}
                        onError={() => markImageFailed(coverImage)}
                        alt={outfit.name}
                        loading="lazy"
                        className="aspect-[4/5] w-full object-cover transition duration-300 group-hover:scale-[1.03]"
                      />
                    ) : (
                      <div className="grid aspect-[4/5] w-full place-items-center p-4 text-center text-xs text-muted">
                        <div className="space-y-1.5">
                          <Bookmark size={22} className="mx-auto text-primary/50" />
                          <p>Chưa có ảnh sản phẩm</p>
                        </div>
                      </div>
                    )}
                    {itemCount > 0 && (
                      <span className="absolute left-2.5 top-2.5 rounded-full bg-white/90 px-2.5 py-0.5 text-[11px] font-medium text-ink shadow-sm backdrop-blur-xs">
                        {itemCount} món
                      </span>
                    )}
                  </button>

                  <div className="flex items-start justify-between gap-2 border-b border-divider pb-2.5">
                    {isRenaming ? (
                      <div className="flex w-full items-center gap-1.5">
                        <input
                          type="text"
                          value={renameText}
                          onChange={(e) => setRenameText(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") {
                              e.preventDefault();
                              onRenameSubmit(outfit.id);
                            } else if (e.key === "Escape") {
                              setRenamingOutfitId(null);
                            }
                          }}
                          className="w-full rounded border border-primary p-1 text-xs font-semibold"
                          autoFocus
                        />
                        <button
                          type="button"
                          onClick={() => onRenameSubmit(outfit.id)}
                          disabled={savingRename}
                          className="rounded p-1 text-success hover:bg-slate-100"
                          aria-label="Lưu tên mới"
                        >
                          <Check size={14} />
                        </button>
                        <button
                          type="button"
                          onClick={() => setRenamingOutfitId(null)}
                          className="rounded p-1 text-muted hover:bg-slate-100"
                          aria-label="Hủy đổi tên"
                        >
                          <X size={14} />
                        </button>
                      </div>
                    ) : (
                      <>
                        <div className="min-w-0">
                          <h3 className="truncate text-sm font-semibold text-ink">{outfit.name}</h3>
                          {outfit.created_at && (
                            <span className="text-[11px] text-muted">
                              Lưu ngày {formatDate(outfit.created_at)}
                            </span>
                          )}
                        </div>
                        <button
                          type="button"
                          onClick={() => {
                            setRenamingOutfitId(outfit.id);
                            setRenameText(outfit.name);
                          }}
                          className="shrink-0 p-0.5 text-muted transition hover:text-primary"
                          title="Đổi tên outfit"
                          aria-label={`Đổi tên ${outfit.name}`}
                        >
                          <Edit2 size={13} />
                        </button>
                      </>
                    )}
                  </div>

                  {outfit.notes && (
                    <p className="mt-2 line-clamp-2 text-xs italic text-muted">
                      &quot;{outfit.notes}&quot;
                    </p>
                  )}

                  {items.length > 0 && (
                    <div className="mt-2.5 space-y-1">
                      {items.slice(0, 3).map((item, idx) => (
                        <div key={item.id || idx} className="flex justify-between gap-2 text-xs">
                          <span className="truncate text-ink">{item.name}</span>
                          <span className="shrink-0 font-medium text-muted">
                            {Number(item.price) > 0 ? formatPrice(item.price) : "Chưa có giá"}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="mt-4 space-y-2.5 border-t border-divider pt-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="block text-[10px] text-muted">Tổng giá trị</span>
                      <strong className="text-sm text-primary">
                        {totalPrice > 0 ? formatPrice(totalPrice) : "Chưa có giá"}
                      </strong>
                    </div>
                    <button
                      type="button"
                      onClick={() => onDeleteSavedOutfit(outfit.id)}
                      className="flex items-center gap-1 text-xs text-muted transition hover:text-danger"
                    >
                      <Trash2 size={13} /> Xóa
                    </button>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    <Button
                      variant="outline"
                      size="sm"
                      icon={<Eye size={13} />}
                      onClick={() => handleOpenDetail(outfit)}
                    >
                      Xem chi tiết
                    </Button>
                    {coverImage && (
                      <Button
                        variant="outline"
                        size="sm"
                        className="border-primary/40 text-primary hover:bg-primary-soft/50"
                        icon={<Sparkles size={13} />}
                        onClick={() => setTryOn2DOutfit(toTryOnOutfit(outfit))}
                      >
                        Thử 2D
                      </Button>
                    )}
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-primary/40 text-primary hover:bg-primary-soft/50"
                      icon={<Box size={13} />}
                      onClick={() => setTryOn3DOutfit(toTryOnOutfit(outfit))}
                    >
                      Thử 3D
                    </Button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {detailModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-labelledby="saved-outfit-detail-title"
          onClick={(e) => {
            if (e.target === e.currentTarget && !savingEdit) {
              setDetailModal(null);
              setEditingDetail(false);
            }
          }}
        >
          <Card className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden p-0 shadow-xl">
            <div className="flex items-center justify-between gap-3 border-b border-divider px-5 py-4">
              <div className="min-w-0">
                <h3 id="saved-outfit-detail-title" className="truncate font-serif text-lg font-bold text-ink">
                  {modalData?.name || "Chi tiết outfit đã lưu"}
                </h3>
                {modalData?.created_at && (
                  <p className="text-xs text-muted">
                    Lưu ngày {formatDate(modalData.created_at)}
                    {modalData?.run_id ? ` · Từ phiên AI #${modalData.run_id}` : ""}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-1.5">
                {!detailModal.loading && !editingDetail && modalData && (
                  <Button
                    variant="outline"
                    size="sm"
                    icon={<Edit2 size={13} />}
                    onClick={() => startEditingDetail(modalData)}
                  >
                    Sửa tên &amp; ghi chú
                  </Button>
                )}
                <button
                  type="button"
                  onClick={() => {
                    if (!savingEdit) {
                      setDetailModal(null);
                      setEditingDetail(false);
                    }
                  }}
                  className="rounded-md p-1.5 text-muted hover:bg-neutral-soft hover:text-ink"
                  aria-label="Đóng chi tiết outfit"
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              {detailModal.error && (
                <div className="rounded-md border border-danger/20 bg-danger/5 p-3 text-xs text-danger">
                  {detailModal.error}
                </div>
              )}

              {editingDetail && (
                <form
                  onSubmit={handleSaveDetailEdit}
                  className="space-y-3 rounded-lg border border-primary/20 bg-primary-soft/20 p-4"
                >
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Tên outfit</label>
                    <input
                      type="text"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      className="w-full rounded-md border border-line bg-white px-3 py-1.5 text-sm text-ink focus:border-primary focus:outline-none"
                      autoFocus
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Ghi chú</label>
                    <textarea
                      rows={3}
                      value={editNotes}
                      onChange={(e) => setEditNotes(e.target.value)}
                      placeholder="Thêm ghi chú dịp mặc, phối phụ kiện..."
                      className="w-full rounded-md border border-line bg-white px-3 py-1.5 text-xs text-ink focus:border-primary focus:outline-none"
                    />
                  </div>
                  {editError && <p className="text-xs text-danger">{editError}</p>}
                  <div className="flex justify-end gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={savingEdit}
                      onClick={() => setEditingDetail(false)}
                    >
                      Hủy
                    </Button>
                    <Button type="submit" size="sm" loading={savingEdit} icon={<Check size={13} />}>
                      Lưu thay đổi
                    </Button>
                  </div>
                </form>
              )}

              {!editingDetail && modalData?.notes && (
                <div className="rounded-md bg-neutral-soft/60 p-3 text-xs italic text-ink/90">
                  &quot;{modalData.notes}&quot;
                </div>
              )}

              {detailModal.loading ? (
                <div className="flex items-center justify-center gap-2 py-10 text-xs text-muted">
                  <LoaderCircle size={16} className="animate-spin text-primary" />
                  Đang tải chi tiết sản phẩm trong outfit...
                </div>
              ) : modalItems.length === 0 ? (
                <div className="py-6 text-center text-xs text-muted">
                  Không có sản phẩm chi tiết trong snapshot của outfit này.
                </div>
              ) : (
                <div className="space-y-3">
                  {modalItems.map((item, idx) => {
                    const rawImg = item.image_url || item.imageUrl || null;
                    const itemImg = rawImg && !failedImages[rawImg] ? rawImg : null;
                    return (
                      <div
                        key={item.product_id || item.external_product_code || idx}
                        className="flex flex-col gap-3 rounded-lg border border-line bg-white p-3 sm:flex-row sm:items-start"
                      >
                        <div className="shrink-0 overflow-hidden rounded-md bg-primary-soft sm:w-28">
                          {itemImg ? (
                            <img
                              src={itemImg}
                              onError={() => markImageFailed(itemImg)}
                              alt={item.name}
                              className="aspect-[3/4] w-full object-cover"
                            />
                          ) : (
                            <div className="grid aspect-[3/4] w-full place-items-center p-2 text-center text-[11px] text-muted">
                              Chưa có ảnh
                            </div>
                          )}
                        </div>

                        <div className="min-w-0 flex-1 space-y-1.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <h4 className="text-sm font-semibold text-ink">{item.name}</h4>
                            <span className="text-sm font-semibold text-primary">
                              {Number(item.price) > 0 ? formatPrice(item.price) : "Chưa có giá"}
                            </span>
                          </div>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge variant="default">{sourceLabel(item)}</Badge>
                            {item.category && <Badge variant="primary">{item.category}</Badge>}
                          </div>
                          {item.reason && (
                            <p className="text-xs leading-relaxed text-muted">{item.reason}</p>
                          )}
                          {item.product_url && (
                            <div className="pt-1">
                              <a
                                href={item.product_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                              >
                                Mở link mua <ExternalLink size={12} />
                              </a>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-divider bg-neutral-soft/30 px-5 py-3.5">
              <div className="text-xs">
                <span className="text-muted">Tổng cộng: </span>
                <strong className="text-sm text-primary">
                  {modalTotalPrice > 0 ? formatPrice(modalTotalPrice) : "Chưa có giá"}
                </strong>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {modalCoverImage && (
                  <Button
                    variant="outline"
                    size="sm"
                    className="border-primary/40 text-primary"
                    icon={<Sparkles size={13} />}
                    onClick={() => setTryOn2DOutfit(toTryOnOutfit(modalData))}
                  >
                    Mặc thử 2D
                  </Button>
                )}
                <Button
                  variant="outline"
                  size="sm"
                  className="border-primary/40 text-primary"
                  icon={<Box size={13} />}
                  onClick={() => setTryOn3DOutfit(toTryOnOutfit(modalData))}
                >
                  Xem thử 3D
                </Button>
                <Button to="/ai-stylist" variant="outline" size="sm">
                  Phối thêm với AI
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="border-danger/30 text-danger hover:bg-danger/5"
                  icon={<Trash2 size={13} />}
                  onClick={() => handleDeleteFromModal(detailModal.outfitId)}
                >
                  Xóa outfit
                </Button>
              </div>
            </div>
          </Card>
        </div>
      )}

      {(tryOn2DOutfit || tryOn3DOutfit) && (
        <Suspense fallback={null}>
          <TryOn2DModal
            isOpen={Boolean(tryOn2DOutfit)}
            onClose={() => setTryOn2DOutfit(null)}
            outfit={tryOn2DOutfit}
          />
          <TryOn3DModal
            isOpen={Boolean(tryOn3DOutfit)}
            onClose={() => setTryOn3DOutfit(null)}
            outfit={tryOn3DOutfit}
            initialBodyShape={bodyShape}
          />
        </Suspense>
      )}
    </div>
  );
}
