import StoreSettingsForm from "../../components/merchant/StoreSettingsForm";
import formatPrice from "../../utils/formatPrice";
import MerchantFooter from "../../components/merchant/MerchantFooter";
import { useCallback, useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { ChevronLeft, ChevronRight, Plus, Search, Trash2 } from "lucide-react";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import MerchantProductEditor from "../../components/merchant/MerchantProductEditor";
import { errorMessage } from "../../services/apiErrors";
import { normalizeAppAssetUrl } from "../../services/communityService";
import { analyzeProductTrend, listMerchantProductTrends } from "../../services/productTrendService";
import { listProducts, listCategories, saveProduct as persistProduct, deleteProduct as removeProduct } from "../../services/products";

const PAGE_SIZE = 5;
const safeHostname = (url) => {
  if (!url) return "—";
  try {
    return new URL(url).hostname || url;
  } catch {
    return url;
  }
};
const statusOptions = [
  { value: "", label: "Tất cả trạng thái" },
  { value: "Đang bán", label: "Đang bán" },
  { value: "Tạm ẩn", label: "Tạm ẩn" },
];

export default function MerchantProductsPage() {
  const { isMerchantApproved = true, merchantStatusLoaded = false } = useOutletContext() || {};
  const isLocked = merchantStatusLoaded && !isMerchantApproved;
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState(null);
  const [isAdding, setIsAdding] = useState(false);
  const [notice, setNotice] = useState(null);
  const [pageInfo, setPageInfo] = useState({ totalCount: 0, totalPages: 1 });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [trendByProductId, setTrendByProductId] = useState({});
  const [analyzingId, setAnalyzingId] = useState(null);

  const loadProducts = useCallback(async () => {
    setLoading(true); setLoadError("");
    try {
      const [items, categoryItems] = await Promise.all([listProducts(), listCategories()]);
      try {
        const trends = await listMerchantProductTrends();
        setTrendByProductId(Object.fromEntries((trends || []).map((trend) => [trend.product_id, trend])));
      } catch { /* Trend analysis appears after its first successful run. */ }
      setCategories(categoryItems);
      const query = search.trim().toLocaleLowerCase("vi-VN");
      const filtered = items.filter(item => (!query || `${item.name} ${item.sku}`.toLocaleLowerCase("vi-VN").includes(query)) && (!statusFilter || item.status === statusFilter));
      const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
      const currentPage = Math.min(page, totalPages);
      if (currentPage !== page) setPage(currentPage);
      const data = { items: filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE), totalCount: filtered.length, totalPages };
      setProducts(data.items || []);
      setPageInfo({ totalCount: data.totalCount || 0, totalPages: Math.max(1, data.totalPages || 1) });
      setSelectedId((current) => current ?? data.items?.[0]?.id ?? null);
    } catch (error) { setProducts([]); setLoadError(errorMessage(error)); }
    finally { setLoading(false); }
  }, [page, search, statusFilter]);

  useEffect(() => { const timer = window.setTimeout(loadProducts, 200); return () => window.clearTimeout(timer); }, [loadProducts]);

  const pageCount = pageInfo.totalPages;
  const visibleProducts = products;
  const selectedProduct = products.find((product) => product.id === selectedId) || products[0] || null;

  const saveProduct = async (product) => {
    if (isLocked) {
      setNotice({ type: "error", text: "Hồ sơ nhà bán hàng đang chờ Admin xét duyệt. Bạn chưa thể thêm hoặc chỉnh sửa sản phẩm." });
      return;
    }
    const isNew = isAdding;
    try {
      const saved = await persistProduct(product);
      setSelectedId(saved.id); setIsAdding(false); setPage(1);
      await loadProducts();
      setNotice({ type: "success", text: isNew ? "Đã thêm sản phẩm vào danh mục." : "Đã lưu thay đổi sản phẩm." });
    } catch (error) { setNotice({ type: "error", text: errorMessage(error) }); }
  };

  const startAdd = () => {
    if (isLocked) {
      setNotice({ type: "error", text: "Hồ sơ nhà bán hàng đang chờ Admin xét duyệt. Bạn chưa thể thêm sản phẩm." });
      return;
    }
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
    if (isLocked) {
      setNotice({ type: "error", text: "Hồ sơ nhà bán hàng đang chờ Admin xét duyệt. Bạn chưa thể xóa sản phẩm." });
      return;
    }
    if (!window.confirm(`Bạn có chắc muốn xóa sản phẩm “${product.name}” không?`)) return;
    try {
      await removeProduct(product.id);
      if (selectedId === product.id) { setSelectedId(null); setIsAdding(false); }
      await loadProducts();
      setNotice({ type: "success", text: `Đã xóa hoặc ngừng bán sản phẩm “${product.name}”.` });
    } catch (error) { setNotice({ type: "error", text: errorMessage(error) }); }
  };

  async function refreshTrend(product) {
    setAnalyzingId(product.id); setNotice(null);
    try {
      const result = await analyzeProductTrend(product.id);
      setTrendByProductId((current) => ({ ...current, [product.id]: result }));
      setNotice({ type: "success", text: `Đã phân tích xu hướng cho “${product.name}”.` });
    } catch (error) { setNotice({ type: "error", text: errorMessage(error) }); }
    finally { setAnalyzingId(null); }
  }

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
        <Button
          size="sm"
          icon={<Plus size={15} />}
          onClick={startAdd}
          disabled={isLocked}
          title={isLocked ? "Cần Admin phê duyệt hồ sơ nhà bán hàng trước khi thêm sản phẩm." : undefined}
        >
          Thêm sản phẩm
        </Button>
      </header>

      {merchantStatusLoaded && isMerchantApproved && <StoreSettingsForm />}
      {notice && <div role={notice.type === "error" ? "alert" : "status"} className={`mb-3 rounded-md px-3 py-2 text-xs ${notice.type === "success" ? "bg-success-soft text-success" : notice.type === "error" ? "bg-danger/10 text-danger" : "bg-neutral-soft text-neutral"}`}>{notice.text}</div>}
      {loadError && <div role="alert" className="mb-3 rounded-md bg-danger/10 px-3 py-2 text-xs text-danger">{loadError}</div>}

      <Card className="mb-4 p-3 sm:p-4">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">Danh sách sản phẩm</h2>
          <span className="text-[10px] text-muted">{pageInfo.totalCount} sản phẩm</span>
        </div>
        <div className="mb-3 grid gap-3 sm:grid-cols-2">
          <div className="relative sm:col-span-1">
            <Search size={14} className="pointer-events-none absolute top-[34px] left-3 text-muted" aria-hidden="true" />
            <Input label="Tìm kiếm" value={search} onChange={(event) => changeFilter(setSearch, event.target.value)} placeholder="Tên sản phẩm hoặc SKU" className="[&_label]:mb-1.5 [&_label]:text-[10px] [&_input]:py-2 [&_input]:pl-8 [&_input]:text-xs" />
          </div>
          <Select label="Trạng thái" value={statusFilter} onChange={(event) => changeFilter(setStatusFilter, event.target.value)} options={statusOptions} className="[&_label]:mb-1.5 [&_label]:text-[10px] [&_select]:py-2 [&_select]:text-xs" />
        </div>

        <div className="overflow-x-auto rounded-md border border-line">
          <table className="w-full min-w-[790px] border-collapse text-left text-[10px]">
            <thead className="bg-table text-table-muted">
              <tr>{["Ảnh", "Tên sản phẩm", "Giá", "URL cửa hàng", "Trạng thái", "Thao tác"].map((label) => <th key={label} scope="col" className="px-3 py-2.5 font-semibold">{label}</th>)}</tr>
            </thead>
            <tbody>
              {!loading && visibleProducts.map((product) => (
                <tr key={product.id} className={`border-t border-divider transition hover:bg-cream ${selectedId === product.id && !isAdding ? "bg-primary-soft/30" : "bg-white"}`}>
                  <td className="px-3 py-2"><img src={normalizeAppAssetUrl(product.imageUrl) || product.imageUrl} alt="" className="size-9 rounded border border-line object-cover" /></td>
                  <th scope="row" className="max-w-[230px] px-3 py-2 font-medium text-ink"><span className="block truncate">{product.name}</span><span className="mt-0.5 block text-[9px] font-normal text-muted">SKU: {product.sku}</span>{trendByProductId[product.id] && <span className={`mt-1 inline-block rounded px-1.5 py-1 text-[9px] font-semibold ${trendByProductId[product.id].sentiment_status === "Negative" ? "bg-red-50 text-red-700" : trendByProductId[product.id].is_hot_product || trendByProductId[product.id].sentiment_status === "Positive" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"}`}>{trendByProductId[product.id].action_recommendation}</span>}</th>
                  <td className="whitespace-nowrap px-3 py-2">{formatPrice(product.price)}</td>
                  <td className="max-w-[170px] px-3 py-2"><a href={product.storeUrl} target="_blank" rel="noreferrer" className="block truncate text-primary hover:underline" title={product.storeUrl}>{product.marketplace} · {safeHostname(product.storeUrl)}</a></td>
                  <td className="px-3 py-2"><Badge variant={product.status === "Đang bán" ? "success" : "neutral"} className="whitespace-nowrap text-[9px]">{product.status}</Badge></td>
                  <td className="px-3 py-2"><div className="flex flex-col items-start gap-2"><button type="button" onClick={() => refreshTrend(product)} disabled={analyzingId === product.id} className="whitespace-nowrap font-semibold text-primary hover:underline disabled:opacity-50">{analyzingId === product.id ? "Đang phân tích…" : "Phân tích AI"}</button><div className="flex items-center gap-3"><button type="button" disabled={isLocked} onClick={() => { setSelectedId(product.id); setIsAdding(false); setNotice(null); }} className="font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-40">Sửa</button><button type="button" disabled={isLocked} onClick={() => deleteProduct(product)} className="inline-flex items-center gap-1 font-semibold text-danger hover:underline focus-visible:outline-2 focus-visible:outline-danger disabled:cursor-not-allowed disabled:opacity-40" aria-label={`Xóa ${product.name}`}><Trash2 size={12} aria-hidden="true" />Xóa</button></div></div></td>
                </tr>
              ))}
              {loading && <tr><td colSpan="6" className="px-4 py-10 text-center text-xs text-muted">Đang tải sản phẩm…</td></tr>}
              {!loading && !visibleProducts.length && <tr><td colSpan="6" className="px-4 py-10 text-center text-xs text-muted">Không tìm thấy sản phẩm phù hợp.</td></tr>}
            </tbody>
          </table>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-[10px] text-muted">
          <span>{pageInfo.totalCount ? `${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, pageInfo.totalCount)} / ${pageInfo.totalCount} sản phẩm` : "0 sản phẩm"}</span>
          <nav aria-label="Phân trang sản phẩm" className="flex items-center gap-1">
            <button type="button" onClick={() => setPage((current) => Math.max(1, current - 1))} disabled={page <= 1} aria-label="Trang trước" className="rounded p-1.5 hover:bg-neutral-soft disabled:cursor-not-allowed disabled:opacity-40"><ChevronLeft size={14} /></button>
            <span aria-current="page" className="rounded bg-primary-soft px-2 py-1 font-semibold text-primary">{page} / {pageCount}</span>
            <button type="button" onClick={() => setPage((current) => Math.min(pageCount, current + 1))} disabled={page >= pageCount} aria-label="Trang sau" className="rounded p-1.5 hover:bg-neutral-soft disabled:cursor-not-allowed disabled:opacity-40"><ChevronRight size={14} /></button>
          </nav>
        </div>
      </Card>

      {isLocked ? (
        <Card className="border-amber-200 bg-amber-50/60 text-center text-xs text-amber-900">
          Chức năng thêm, chỉnh sửa và xóa sản phẩm tạm khóa cho đến khi Admin xét duyệt hồ sơ nhà bán hàng của bạn.
        </Card>
      ) : isAdding ? (
        <MerchantProductEditor key="new-product" isAdding products={products} categories={categories} onSave={saveProduct} onCancel={cancelEdit} />
      ) : selectedProduct ? (
        <MerchantProductEditor key={selectedProduct.id} product={selectedProduct} isAdding={false} products={products} categories={categories} onSave={saveProduct} onCancel={cancelEdit} onDelete={deleteProduct} />
      ) : (
        <Card className="text-center text-xs text-muted">Danh mục chưa có sản phẩm. Chọn “Thêm sản phẩm” để bắt đầu.</Card>
      )}

      <MerchantFooter spacing="mt-6" />
    </div>
  );
}
