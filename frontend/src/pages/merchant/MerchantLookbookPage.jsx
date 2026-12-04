import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import LookCard from "../../components/catalog/LookCard";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import { deleteLook, getOwnCatalogShop, saveLook } from "../../services/catalog";
import { normalizeAppAssetUrl } from "../../services/communityService";

function LookEditor({ look, products, onCancel, onSaved }) {
  const [imageUrl, setImageUrl] = useState(look?.imageUrl ?? "");
  const [pins, setPins] = useState(() => (look?.pins ?? []).map(({ productId, x, y }) => ({ productId, x, y })));
  const [productId, setProductId] = useState("");
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const labels = new Map(products.map((product) => [product.id, product.name]));
  const choices = products.filter((product) => !pins.some((pin) => pin.productId === product.id));

  async function chooseImage(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp", "image/gif"].includes(file.type) || file.size > 2 * 1024 * 1024 || file.size === 0) {
      setError("Chọn ảnh PNG, JPEG, GIF hoặc WebP có dung lượng tối đa 2 MB.");
      return;
    }
    setError("");
    setUploading(true);
    const reader = new FileReader();
    reader.onload = () => { setImageUrl(String(reader.result)); setUploading(false); };
    reader.onerror = () => { setError("Không đọc được ảnh."); setUploading(false); };
    reader.readAsDataURL(file);
  }

  function placePin(x, y) {
    if (!productId || pins.length >= 20) return;
    setPins((current) => [...current, { productId: Number(productId), x, y }]);
    setProductId("");
    setError("");
  }

  async function submit(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const title = fields.get("title").trim();
    if (!title || !imageUrl || !pins.length) {
      setError("Nhập tiêu đề, chọn ảnh và ghim ít nhất một sản phẩm.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      await saveLook({ title, caption: fields.get("caption").trim(), imageUrl, pins }, look?.id);
      onSaved();
    } catch (reason) {
      setError(reason.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <h2 className="mb-4 text-lg font-bold">{look ? "Chỉnh sửa Lookbook" : "Tạo Lookbook"}</h2>
      <form onSubmit={submit} className="space-y-4">
        <Input label="Tiêu đề" name="title" defaultValue={look?.title} required maxLength={150} />
        <label className="block text-xs font-semibold">
          Mô tả
          <textarea name="caption" maxLength={2000} defaultValue={look?.caption}
            className="mt-2 block min-h-20 w-full rounded-md border border-line px-3 py-2 text-sm font-normal" />
        </label>
        <Input label="Ảnh phối đồ" type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={chooseImage} disabled={uploading || saving} />
        {imageUrl && (
          <>
            <div className="flex flex-wrap items-end gap-3">
              <Select label="Sản phẩm cần ghim" value={productId} onChange={(event) => setProductId(event.target.value)}
                options={[{ value: "", label: "Chọn sản phẩm đang bán" }, ...choices.map(({ id, name }) => ({ value: id, label: name }))]}
                disabled={!choices.length || pins.length >= 20 || saving} />
              <Button type="button" size="sm" variant="outline" disabled={!productId || saving} onClick={() => placePin(0.5, 0.5)}>Ghim vào giữa ảnh</Button>
            </div>
            <p className="text-xs text-muted">
              {products.length ? "Chọn sản phẩm rồi bấm vào ảnh để ghim hoặc nhập vị trí bên dưới." : "Cần có sản phẩm đang bán để ghim vào ảnh."}
            </p>
            <div className="relative w-full max-w-lg">
              <img src={normalizeAppAssetUrl(imageUrl)} alt="Xem trước ảnh phối đồ" className={`block w-full rounded-md ${productId ? "cursor-crosshair" : ""}`}
                onClick={(event) => {
                  if (saving) return;
                  const rect = event.currentTarget.getBoundingClientRect();
                  placePin((event.clientX - rect.left) / rect.width, (event.clientY - rect.top) / rect.height);
                }} />
              {pins.map((pin, index) => (
                <span key={pin.productId} aria-hidden="true"
                  className="pointer-events-none absolute grid size-6 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-primary text-xs text-white ring-2 ring-white"
                  style={{ left: `${pin.x * 100}%`, top: `${pin.y * 100}%` }}>{index + 1}</span>
              ))}
            </div>
          </>
        )}
        {pins.map((pin, index) => (
          <fieldset key={pin.productId} className="flex flex-wrap items-end gap-3 rounded-md border border-line p-3" disabled={saving}>
            <legend className="px-1 text-xs font-medium">{index + 1}. {labels.get(pin.productId)}</legend>
            {["x", "y"].map((axis) => (
              <Input key={axis} label={axis === "x" ? "Vị trí ngang (%)" : "Vị trí dọc (%)"}
                type="number" min={0} max={100} step={1} value={Math.round(pin[axis] * 100)}
                onChange={(event) => {
                  const value = Math.max(0, Math.min(100, Number(event.target.value))) / 100;
                  setPins((current) => current.map((item) => item.productId === pin.productId ? { ...item, [axis]: value } : item));
                }} />
            ))}
            <Button type="button" size="sm" variant="outline" onClick={() => setPins((current) => current.filter((item) => item.productId !== pin.productId))}>Bỏ ghim</Button>
          </fieldset>
        ))}
        {error && <p role="alert" className="text-sm text-danger">{error}</p>}
        <div className="flex gap-3">
          <Button type="submit" disabled={saving || uploading}>{saving ? "Đang lưu…" : "Lưu Lookbook"}</Button>
          <Button type="button" variant="outline" onClick={onCancel} disabled={saving}>Hủy</Button>
        </div>
      </form>
    </Card>
  );
}

export default function MerchantLookbookPage() {
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState(null);
  const [editor, setEditor] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getOwnCatalogShop(page, controller.signal)
      .then((shop) => {
        if (!controller.signal.aborted) setResult({ page, revision, shop });
      })
      .catch((reason) => {
        if (!controller.signal.aborted) setResult({ page, revision, error: reason.message });
      });
    return () => controller.abort();
  }, [page, revision]);

  function refresh(message) {
    setEditor(null);
    setDeleting(null);
    setNotice(message);
    setPage(1);
    setRevision((current) => current + 1);
  }

  async function removeLook(id) {
    const confirm = window.confirm("Xóa Lookbook này khỏi trang cửa hàng?");
    if (!confirm) return;
    setDeleting(id);
    setError("");
    try {
      await deleteLook(id);
      refresh("Đã xóa Lookbook.");
    } catch (reason) {
      setError(reason.message);
      setDeleting(null);
    }
  }

  const current = result?.page === page && result.revision === revision ? result : null;
  const shop = current?.shop;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-serif text-3xl font-bold">Lookbook</h1>
        {shop && <div className="flex flex-wrap items-center gap-3">
          <Link className="text-sm font-semibold text-primary underline" to={`/shops/${shop.ownerUserId}`}>Xem trang cửa hàng</Link>
          <Button onClick={() => { setEditor({}); setNotice(""); setError(""); }} disabled={Boolean(editor || deleting)}>Tạo Lookbook</Button>
        </div>}
      </div>
      {notice && <p role="status" className="text-sm text-muted">{notice}</p>}
      {(error || current?.error) && <p role="alert" className="text-sm text-danger">{error || current.error}</p>}
      {!current && <p role="status">Đang tải Lookbook…</p>}
      {shop && editor && <LookEditor key={editor.id ?? "new"} look={editor.id ? editor : null} products={shop.products}
        onCancel={() => setEditor(null)} onSaved={() => refresh("Đã lưu Lookbook.")} />}
      {shop && !editor && (
        <>
          {!shop.looks.length && <p className="text-sm text-muted">Chưa có Lookbook ở trang này.</p>}
          <div className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {shop.looks.map((look) => (
              <LookCard key={look.id} look={look}>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" disabled={Boolean(deleting)} onClick={() => { setEditor(look); setNotice(""); setError(""); }}>Chỉnh sửa</Button>
                  <Button size="sm" variant="outline" disabled={Boolean(deleting)} onClick={() => removeLook(look.id)}>Xóa</Button>
                </div>
              </LookCard>
            ))}
          </div>
          {(page > 1 || shop.hasMoreLooks) && <nav aria-label="Trang Lookbook" className="flex items-center gap-2">
            <Button size="sm" variant="outline" disabled={page === 1 || Boolean(deleting)} onClick={() => setPage(page - 1)}>Trang trước</Button>
            <span className="text-sm">Trang {page}</span>
            <Button size="sm" variant="outline" disabled={!shop.hasMoreLooks || Boolean(deleting)} onClick={() => setPage(page + 1)}>Trang sau</Button>
          </nav>}
        </>
      )}
    </div>
  );
}
