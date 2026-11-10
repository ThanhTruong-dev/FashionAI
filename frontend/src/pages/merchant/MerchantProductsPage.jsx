import formatPrice from "../../utils/formatPrice";
import MerchantFooter from "../../components/merchant/MerchantFooter";
import { useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Plus, Search, Trash2 } from "lucide-react";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import MerchantProductEditor from "../../components/merchant/MerchantProductEditor";
import { apiError, listProducts, listCategories, saveProduct as persistProduct, deleteProduct as removeProduct } from '../../services/products';
import { useAuth } from '../../hooks/useAuth';
import CatalogSignIn from '../../components/merchant/CatalogSignIn';
import ProductImage from '../../components/merchant/ProductImage';

const PAGE_SIZE = 5;
const statusOptions = [
  { value: "", label: "Tất cả trạng thái" },
  { value: "Đang bán", label: "Đang bán" },
  { value: "Tạm ẩn", label: "Tạm ẩn" },
];

export default function MerchantProductsPage() {
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [styleFilter, setStyleFilter] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState(null);
  const [isAdding, setIsAdding] = useState(false);
  const [notice, setNotice] = useState(null);

  const { session } = useAuth();
  const canManage = Boolean(session && sessionStorage.getItem('catalogAccessToken'));
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([listProducts(controller.signal), listCategories(controller.signal)])
      .then(([items, categoryItems]) => {
        if (controller.signal.aborted) return;
        setNotice(null);
        setProducts(items); setCategories(categoryItems); setSelectedId(items[0]?.id);
      })
      .catch(error => { if (!controller.signal.aborted) setNotice({ type: 'error', text: apiError(error) }); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload, canManage]);

  const styles = useMemo(() => [...new Set(products.map((product) => product.style).filter(Boolean))], [products]);
  const filteredProducts = useMemo(() => {
    const query = search.trim().toLocaleLowerCase("vi-VN");
    return products.filter((product) => {
      const matchesQuery = !query || `${product.name} ${product.sku}`.toLocaleLowerCase("vi-VN").includes(query);
      const matchesStatus = !statusFilter || product.status === statusFilter;
      const matchesStyle = !styleFilter || product.style === styleFilter;
      return matchesQuery && matchesStatus && matchesStyle;
    });
  }, [products, search, statusFilter, styleFilter]);

  const pageCount = Math.max(1, Math.ceil(filteredProducts.length / PAGE_SIZE));
  const visibleProducts = filteredProducts.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const selectedProduct = products.find((product) => product.id === selectedId) || products[0];

  const saveProduct = async (draft) => {
    if (busy || !canManage) return;
    setBusy(true); setNotice(null);
    const isNew = isAdding;
    try {
    const product = await persistProduct(draft);
    setProducts((current) => isNew
      ? [product, ...current]
      : current.map((item) => item.id === product.id ? product : item));
    setSelectedId(product.id);
    setIsAdding(false);
    setPage(1);
    setNotice({ type: "success", text: isNew ? "Đã thêm sản phẩm vào database." : "Đã lưu thay đổi sản phẩm." });
    } catch (error) { setNotice({ type: 'error', text: apiError(error) }); }
    finally { setBusy(false); }
  };

  const startAdd = () => {
    setNotice(null);
    setIsAdding(true);
  };

  const cancelEdit = () => {
    if (isAdding) {
      setIsAdding(false);
      setNotice({ type: "neutral", text: "Đã hủy thêm sản phẩm. Danh sách chưa thay đổi." });
    } else {
      setNotice({ type: "neutral", text: "Các chỉnh sửa chưa lưu đã được hoàn tác." });
    }
  };

  const deleteProduct = async (product) => {
    if (busy || !canManage) return;
    if (!window.confirm(`Bạn có chắc muốn xóa sản phẩm “${product.name}” không?`)) return;
    setBusy(true); setNotice(null);
    try {
    await removeProduct(product.id);
    const remaining = products.filter((item) => item.id !== product.id);
    setProducts(remaining);
    if (selectedId === product.id) {
      setSelectedId(remaining[0]?.id);
      setIsAdding(false);
    }
    const query = search.trim().toLocaleLowerCase("vi-VN");
    const remainingFiltered = remaining.filter((item) => {
      const matchesQuery = !query || `${item.name} ${item.sku}`.toLocaleLowerCase("vi-VN").includes(query);
      return matchesQuery && (!statusFilter || item.status === statusFilter) && (!styleFilter || item.style === styleFilter);
    });
    setPage((current) => Math.max(1, Math.min(current, Math.ceil(remainingFiltered.length / PAGE_SIZE) || 1)));
    setNotice({ type: "success", text: `Đã xóa sản phẩm “${product.name}”.` });
    } catch (error) { setNotice({ type: 'error', text: apiError(error) }); }
    finally { setBusy(false); }
  };

  const changeFilter = (setter, value) => {
    setter(value);
    setPage(1);
  };

  return (
    <div className="merchant-products-page">
      <header className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">LINEN STUDIO / SẢN PHẨM</p>
          <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Danh mục sản phẩm</h1>
          <p className="mt-1.5 text-[10px] leading-4 text-muted">Quản lý sản phẩm và thông tin cửa hàng của bạn.</p>
        </div>
        <Button size="sm" icon={<Plus size={15} />} disabled={loading || busy || !categories.some(c => c.isActive)} onClick={startAdd}>Thêm sản phẩm</Button>
      </header>

      {!canManage && <CatalogSignIn />}
      {loading && <p role="status" className="mb-3 text-xs text-muted">Đang tải sản phẩm…</p>}
      {notice && <div role={notice.type === 'error' ? 'alert' : 'status'} className={`mb-3 rounded-md px-3 py-2 text-xs ${notice.type === "success" ? "bg-success-soft text-success" : notice.type === "error" ? "bg-danger/10 text-danger" : "bg-neutral-soft text-neutral"}`}>{notice.text}{notice.type === 'error' && <button disabled={busy} className="ml-3 underline" onClick={() => { setLoading(true); setNotice(null); setReload(n => n + 1); }}>Tải lại</button>}</div>}

      <Card className="mb-4 p-3 sm:p-4">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">Danh sách sản phẩm</h2>
          <span className="text-[10px] text-muted">{products.length} sản phẩm</span>
        </div>
        <div className="mb-3 grid gap-3 sm:grid-cols-3">
          <div className="relative sm:col-span-1">
            <Search size={14} className="pointer-events-none absolute top-[34px] left-3 text-muted" aria-hidden="true" />
            <Input label="Tìm kiếm" value={search} onChange={(event) => changeFilter(setSearch, event.target.value)} placeholder="Tên sản phẩm hoặc SKU" className="[&_label]:mb-1.5 [&_label]:text-[10px] [&_input]:py-2 [&_input]:pl-8 [&_input]:text-xs" />
          </div>
          <Select label="Trạng thái" value={statusFilter} onChange={(event) => changeFilter(setStatusFilter, event.target.value)} options={statusOptions} className="[&_label]:mb-1.5 [&_label]:text-[10px] [&_select]:py-2 [&_select]:text-xs" />
          <Select label="Phong cách" value={styleFilter} onChange={(event) => changeFilter(setStyleFilter, event.target.value)} options={[{ value: "", label: "Tất cả phong cách" }, ...styles.map((style) => ({ value: style, label: style }))]} className="[&_label]:mb-1.5 [&_label]:text-[10px] [&_select]:py-2 [&_select]:text-xs" />
        </div>

        <div className="overflow-x-auto rounded-md border border-line">
          <table className="w-full min-w-[790px] border-collapse text-left text-[10px]">
            <thead className="bg-table text-table-muted">
              <tr>{["Ảnh", "Tên sản phẩm", "Giá", "Phong cách", "URL cửa hàng", "Trạng thái", "Thao tác"].map((label) => <th key={label} scope="col" className="px-3 py-2.5 font-semibold">{label}</th>)}</tr>
            </thead>
            <tbody>
              {visibleProducts.map((product) => (
                <tr key={product.id} className={`border-t border-divider transition hover:bg-cream ${selectedId === product.id && !isAdding ? "bg-primary-soft/30" : "bg-white"}`}>
                  <td className="px-3 py-2"><ProductImage src={product.imageUrl} alt="" className="size-9 rounded border border-line object-cover" /></td>
                  <th scope="row" className="max-w-[190px] px-3 py-2 font-medium text-ink"><span className="block truncate">{product.name}</span><span className="mt-0.5 block text-[9px] font-normal text-muted">SKU: {product.sku}</span></th>
                  <td className="whitespace-nowrap px-3 py-2">{formatPrice(product.price)}</td>
                  <td className="whitespace-nowrap px-3 py-2">{product.style}</td>
                  <td className="max-w-[170px] px-3 py-2"><a href={product.storeUrl} target="_blank" rel="noreferrer" className="block truncate text-primary hover:underline" title={product.storeUrl}>{product.marketplace} · {new URL(product.storeUrl).hostname}</a></td>
                  <td className="px-3 py-2"><Badge variant={product.status === "Đang bán" ? "success" : "neutral"} className="whitespace-nowrap text-[9px]">{product.status}</Badge></td>
                  <td className="px-3 py-2"><div className="flex items-center gap-3"><button type="button" disabled={busy} onClick={() => { setSelectedId(product.id); setIsAdding(false); setNotice(null); }} className="font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Sửa</button><button type="button" disabled={busy || !canManage} onClick={() => deleteProduct(product)} className="inline-flex items-center gap-1 font-semibold text-danger hover:underline focus-visible:outline-2 focus-visible:outline-danger" aria-label={`Xóa ${product.name}`}><Trash2 size={12} aria-hidden="true" />Xóa</button></div></td>
                </tr>
              ))}
              {!visibleProducts.length && <tr><td colSpan="7" className="px-4 py-10 text-center text-xs text-muted">Không tìm thấy sản phẩm phù hợp.</td></tr>}
            </tbody>
          </table>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-[10px] text-muted">
          <span>{filteredProducts.length ? `${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, filteredProducts.length)} / ${filteredProducts.length} sản phẩm` : "0 sản phẩm"}</span>
          <nav aria-label="Phân trang sản phẩm" className="flex items-center gap-1">
            <button type="button" onClick={() => setPage((current) => Math.max(1, current - 1))} disabled={page <= 1} aria-label="Trang trước" className="rounded p-1.5 hover:bg-neutral-soft disabled:cursor-not-allowed disabled:opacity-40"><ChevronLeft size={14} /></button>
            <span aria-current="page" className="rounded bg-primary-soft px-2 py-1 font-semibold text-primary">{page} / {pageCount}</span>
            <button type="button" onClick={() => setPage((current) => Math.min(pageCount, current + 1))} disabled={page >= pageCount} aria-label="Trang sau" className="rounded p-1.5 hover:bg-neutral-soft disabled:cursor-not-allowed disabled:opacity-40"><ChevronRight size={14} /></button>
          </nav>
        </div>
      </Card>

      {isAdding ? (
        <MerchantProductEditor key="new-product" isAdding products={products} categories={categories} busy={busy} canManage={canManage} onSave={saveProduct} onCancel={cancelEdit} />
      ) : selectedProduct ? (
        <MerchantProductEditor key={selectedProduct.id} product={selectedProduct} isAdding={false} products={products} categories={categories} busy={busy} canManage={canManage} onSave={saveProduct} onCancel={cancelEdit} onDelete={deleteProduct} />
      ) : (
        <Card className="text-center text-xs text-muted">Danh mục chưa có sản phẩm. Chọn “Thêm sản phẩm” để bắt đầu.</Card>
      )}

      <MerchantFooter spacing="mt-6" />
    </div>
  );
}
