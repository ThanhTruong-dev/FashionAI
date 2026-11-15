const fs = require('fs');
const root = process.cwd();
function replace(source, before, after) {
  if (!source.includes(before)) throw new Error('Missing expected source: ' + before.slice(0, 90));
  return source.replace(before, after);
}
let page = fs.readFileSync('.codex/merge-backups/MerchantProductsPage.jsx.txt', 'utf8');
page = replace(page, 'useMemo, useState', 'useEffect, useMemo, useState');
page = replace(page, 'import { merchantProducts } from "../../mocks/merchantCampaigns";', `import { apiError, listProducts, listCategories, saveProduct as persistProduct, deleteProduct as removeProduct } from '../../services/products';
import { useAuth } from '../../hooks/useAuth';
import CatalogSignIn from '../../components/merchant/CatalogSignIn';
import ProductImage from '../../components/merchant/ProductImage';`);
page = replace(page, 'useState(() => merchantProducts.map((product) => ({ ...product })))', 'useState([])');
page = replace(page, 'useState(merchantProducts[0]?.id)', 'useState(null)');
page = replace(page, '  const styles = useMemo', `  const { session } = useAuth();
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
        setProducts(items); setCategories(categoryItems); setSelectedId(items[0]?.id);
      })
      .catch(error => { if (!controller.signal.aborted) setNotice({ type: 'error', text: apiError(error) }); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);

  const styles = useMemo`);
page = replace(page, '  const saveProduct = (product) => {\r\n    const isNew = isAdding;', `  const saveProduct = async (draft) => {
    if (busy || !canManage) return;
    setBusy(true); setNotice(null);
    const isNew = isAdding;
    try {
    const product = await persistProduct(draft);`);
page = replace(page, 'text: isNew ? "Đã thêm sản phẩm vào danh mục." : "Đã lưu thay đổi sản phẩm." });\r\n  };', `text: isNew ? "Đã thêm sản phẩm vào database." : "Đã lưu thay đổi sản phẩm." });
    } catch (error) { setNotice({ type: 'error', text: apiError(error) }); }
    finally { setBusy(false); }
  };`);
page = replace(page, '  const deleteProduct = (product) => {', '  const deleteProduct = async (product) => {\n    if (busy || !canManage) return;');
page = replace(page, '    const remaining = products.filter', `    setBusy(true); setNotice(null);
    try {
    await removeProduct(product.id);
    const remaining = products.filter`);
page = replace(page, 'text: `Đã xóa sản phẩm “${product.name}”.` });\r\n  };', `text: \`Đã xóa sản phẩm “\${product.name}”.\` });
    } catch (error) { setNotice({ type: 'error', text: apiError(error) }); }
    finally { setBusy(false); }
  };`);
page = replace(page, 'onClick={startAdd}>', 'disabled={loading || busy || !categories.some(c => c.isActive)} onClick={startAdd}>');
page = replace(page, '{notice && <div role="status"', `{!canManage && <CatalogSignIn />}
      {loading && <p role="status" className="mb-3 text-xs text-muted">Đang tải sản phẩm…</p>}
      {notice && <div role={notice.type === 'error' ? 'alert' : 'status'}`);
page = replace(page, ': "bg-neutral-soft text-neutral"', ': notice.type === "error" ? "bg-danger/10 text-danger" : "bg-neutral-soft text-neutral"');
page = replace(page, '{notice.text}</div>', `{notice.text}{notice.type === 'error' && <button disabled={busy} className="ml-3 underline" onClick={() => { setLoading(true); setNotice(null); setReload(n => n + 1); }}>Tải lại</button>}</div>`);
page = replace(page, '<img src={product.imageUrl} alt="" className="size-9 rounded border border-line object-cover" />', '<ProductImage src={product.imageUrl} alt="" className="size-9 rounded border border-line object-cover" />');
page = replace(page, '<button type="button" onClick={() => { setSelectedId', '<button type="button" disabled={busy} onClick={() => { setSelectedId');
page = replace(page, 'onClick={() => deleteProduct(product)}', 'disabled={busy || !canManage} onClick={() => deleteProduct(product)}');
page = replace(page, ' · Dữ liệu minh họa', '');
page = page.replaceAll('products={products} onSave=', 'products={products} categories={categories} busy={busy} canManage={canManage} onSave=');
fs.writeFileSync('frontend/src/pages/merchant/MerchantProductsPage.jsx', page);

let editor = fs.readFileSync('.codex/merge-backups/MerchantProductEditor.jsx.txt', 'utf8');
editor = replace(editor, 'const categories = ["Áo sơ mi", "Áo thun", "Áo khoác", "Quần dài", "Đầm", "Giày dép", "Phụ kiện"];', 'import ProductImage from "./ProductImage";');
editor = replace(editor, 'category: product?.category || "",', 'categoryId: product?.categoryId ?? "",');
editor = replace(editor, 'products, onSave, onCancel, onDelete', 'products, categories, busy, canManage, onSave, onCancel, onDelete');
editor = replace(editor, 'if (!file.type.startsWith("image/"))', 'if (!["image/png", "image/jpeg", "image/gif", "image/webp"].includes(file.type))');
editor = replace(editor, 'const submit = (event) => {', 'const submit = async (event) => {');
editor = replace(editor, '    event.preventDefault();', '    event.preventDefault();\n    if (busy || !canManage) return;');
editor = replace(editor, '"name", "sku", "category",', '"name", "sku", "categoryId",');
editor = replace(editor, '    onSave({', '    await onSave({');
editor = replace(editor, 'id: product?.id || `product-${crypto.randomUUID()}`,', 'id: product?.id,\n      categoryId: Number(draft.categoryId),');
editor = replace(editor, '<form onSubmit={submit} noValidate>', '<form onSubmit={submit} noValidate><fieldset disabled={busy} className="min-w-0">');
editor = replace(editor, '</form>', '</fieldset></form>');
editor = replace(editor, '<img src={draft.imageUrl}', '<ProductImage src={draft.imageUrl}');
editor = replace(editor, 'accept="image/*"', 'accept="image/png,image/jpeg,image/gif,image/webp"');
editor = replace(editor, 'value={draft.category} onChange={(event) => updateField("category", event.target.value)} options={makeOptions(categories, "Chọn danh mục")} error={errors.category}', 'value={draft.categoryId} onChange={(event) => updateField("categoryId", event.target.value)} options={[{ value: "", label: "Chọn danh mục" }, ...categories.filter(c => c.isActive || c.id === product?.categoryId).map(c => ({ value: c.id, label: c.name }))]} error={errors.categoryId}');
editor = replace(editor, 'loading={readingImage}>Lưu thay đổi', 'loading={readingImage || busy} disabled={!canManage}>Lưu thay đổi');
editor = replace(editor, 'onClick={() => onDelete?.(product)}', 'disabled={!canManage || busy} onClick={() => onDelete?.(product)}');
fs.writeFileSync('frontend/src/components/merchant/MerchantProductEditor.jsx', editor);
