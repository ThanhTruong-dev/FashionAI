import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import CatalogProductCard from "../../components/catalog/CatalogProductCard";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import useActiveMasterData from "../../hooks/useActiveMasterData";
import { getRecommendationProducts } from "../../services/catalogService";

const sources = [
  { value: "all", label: "Tất cả nguồn" },
  { value: "sql_server", label: "FashionAI" },
  { value: "external", label: "Marketplace" },
];
const pageSize = 12;
const allOptions = (items, label) => [{ value: "", label }, ...(items ?? []).map(({ id, displayName }) => ({ value: id, label: displayName }))];

export default function ProductCatalogPage() {
  const [params, setParams] = useSearchParams();
  const searchKey = params.toString();
  const page = Math.max(1, Number(params.get("page")) || 1);
  const [result, setResult] = useState(null);
  const [inputError, setInputError] = useState("");
  const category = useActiveMasterData("ProductCategory");
  const style = useActiveMasterData("StyleTag");

  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams(searchKey);
    getRecommendationProducts({
      page, pageSize, source: query.get("source") || "all", search: query.get("search"),
      categoryId: query.get("category"), styleId: query.get("style"),
      minPrice: query.get("minPrice"), maxPrice: query.get("maxPrice"),
    }, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setResult({ searchKey, data });
      })
      .catch((reason) => {
        if (!controller.signal.aborted) setResult({ searchKey, error: reason.message });
      });
    return () => controller.abort();
  }, [page, searchKey]);

  function applyFilters(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next = new URLSearchParams();
    for (const [key, value] of form.entries()) {
      if (value.trim() && !(key === "source" && value === "all")) next.set(key, value.trim());
    }
    if (next.has("minPrice") && next.has("maxPrice") && Number(next.get("minPrice")) > Number(next.get("maxPrice"))) {
      setInputError("Giá tối thiểu phải nhỏ hơn hoặc bằng giá tối đa.");
      return;
    }
    setInputError("");
    setParams(next);
  }

  const current = result?.searchKey === searchKey ? result : null;
  const products = current?.data?.products ?? [];
  const pageTo = (nextPage) => {
    const next = new URLSearchParams(params);
    next.set("page", nextPage);
    setParams(next);
  };

  return (
    <main className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <h1 className="font-serif text-3xl font-bold sm:text-4xl">Danh mục sản phẩm</h1>
      <form key={searchKey} className="grid gap-4 rounded-xl border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-3"
        onSubmit={applyFilters}>
        <Input label="Từ khóa" name="search" type="search" defaultValue={params.get("search") ?? ""} maxLength={150} />
        <Select key={category.options ? "category-loaded" : "category-loading"} label="Danh mục" name="category"
          options={allOptions(category.options, "Tất cả danh mục")} defaultValue={params.get("category") ?? ""} disabled={!category.options} />
        <Select key={style.options ? "style-loaded" : "style-loading"} label="Phong cách" name="style"
          options={allOptions(style.options, "Tất cả phong cách")} defaultValue={params.get("style") ?? ""} disabled={!style.options} />
        <Input label="Giá tối thiểu (VNĐ)" name="minPrice" type="number" min={0} step={1} max={999999999999999} defaultValue={params.get("minPrice") ?? ""} />
        <Input label="Giá tối đa (VNĐ)" name="maxPrice" type="number" min={0} step={1} max={999999999999999} defaultValue={params.get("maxPrice") ?? ""} />
        <Select label="Nguồn sản phẩm" name="source" options={sources} defaultValue={params.get("source") || "all"} />
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2 lg:col-span-3">
          <Button type="submit">Tìm sản phẩm</Button>
          <Button type="reset" variant="outline" onClick={() => { setInputError(""); setParams({}); }}>Xóa bộ lọc</Button>
          {(inputError || category.error || style.error) && <p role="alert" className="text-sm text-danger">{inputError || category.error || style.error}</p>}
        </div>
      </form>
      {!current && <p role="status" className="text-sm text-muted">Đang tải sản phẩm…</p>}
      {current?.error && <p role="alert" className="text-sm text-danger">{current.error}</p>}
      {current?.data && (
        <>
          <p role="status" className="text-sm text-muted">{current.data.total_count} sản phẩm</p>
          {!products.length && <p className="rounded-xl border border-line bg-white p-8 text-center text-muted">Không có sản phẩm phù hợp.</p>}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {products.map((product) => (
              <CatalogProductCard key={`${product.source}-${product.product_id}`}
                name={product.name} imageUrl={product.image_url} category={product.category}
                description={product.attributes?.detail_desc} price={product.price}
                currency={product.currency} productUrl={product.product_url} />
            ))}
          </div>
          {(page > 1 || current.data.has_more) && (
            <nav aria-label="Trang kết quả" className="flex items-center justify-center gap-3">
              <Button variant="outline" disabled={page <= 1} onClick={() => pageTo(page - 1)}>Trang trước</Button>
              <span className="text-sm">Trang {page}</span>
              <Button variant="outline" disabled={!current.data.has_more} onClick={() => pageTo(page + 1)}>Trang sau</Button>
            </nav>
          )}
        </>
      )}
    </main>
  );
}
