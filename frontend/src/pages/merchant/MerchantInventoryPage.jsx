import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { listProducts, apiError } from '../../services/products';
import { getStoreSettings, updateStock } from '../../services/catalog';
import { useAuth } from '../../hooks/useAuth';
import CatalogSignIn from '../../components/merchant/CatalogSignIn';
import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import Card from '../../components/common/Card';

function StockRow({ product, canManage, threshold, onSaved, onError }) {
  const [quantity, setQuantity] = useState(product.stock), [busy, setBusy] = useState(false);
  const save = async event => {
    event.preventDefault(); setBusy(true);
    try { onSaved(await updateStock(product.id, Number(quantity), product.stock)); }
    catch (error) { onError(apiError(error)); } finally { setBusy(false); }
  };
  return <tr className="border-t border-line"><th scope="row" className="p-3 text-left font-medium">{product.name}<span className="block text-xs text-muted">{product.sku}</span></th><td className="p-3">{product.category}</td><td className="p-3">{product.stock}</td><td className="p-3">{product.stock === 0 ? 'Hết hàng' : product.stock <= threshold ? 'Sắp hết hàng' : 'Đủ hàng'}</td><td className="p-3"><form className="flex items-end gap-2" onSubmit={save}><Input aria-label={`Tồn kho mới của ${product.name}`} type="number" required min="0" max="2147483647" step="1" value={quantity} onChange={e => setQuantity(e.target.value)} disabled={!canManage || busy} /><Button type="submit" size="sm" loading={busy} disabled={!canManage || Number(quantity) === product.stock}>Lưu</Button></form></td></tr>;
}
export default function MerchantInventoryPage() {
  const { session } = useAuth(), canManage = Boolean(session && sessionStorage.getItem('catalogAccessToken'));
  const [products, setProducts] = useState([]), [threshold, setThreshold] = useState(5), [loading, setLoading] = useState(true);
  const [query, setQuery] = useState(''), [lowOnly, setLowOnly] = useState(false), [notice, setNotice] = useState(null), [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([listProducts(controller.signal), getStoreSettings(controller.signal)]).then(([items, settings]) => { setProducts(items); setThreshold(settings.lowStockThreshold); }).catch(error => { if (!controller.signal.aborted) setNotice({ error: true, text: apiError(error) }); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);
  const shown = useMemo(() => products.filter(p => `${p.name} ${p.sku}`.toLocaleLowerCase('vi').includes(query.toLocaleLowerCase('vi')) && (!lowOnly || p.stock <= threshold)), [products, query, lowOnly, threshold]);
  return <div><h1 className="font-serif text-2xl font-bold">Quản lý kho hàng</h1><p className="my-3 text-xs text-muted">Cập nhật số lượng hiện có. Ngưỡng cảnh báo được thiết lập tại <Link className="text-primary underline" to="/merchant/data">Cấu hình dữ liệu</Link>.</p>{!canManage && <CatalogSignIn />}
    {notice && <p role={notice.error ? 'alert' : 'status'} className={`my-4 rounded p-3 text-sm ${notice.error ? 'bg-danger/10 text-danger' : 'bg-success-soft text-success'}`}>{notice.text}{notice.error && <button className="ml-3 underline" onClick={() => { setLoading(true); setNotice(null); setReload(n => n + 1); }}>Tải lại</button>}</p>}
    <div className="my-5 grid gap-3 sm:grid-cols-3">{[['Sản phẩm', products.length], ['Tổng số lượng', products.reduce((sum, p) => sum + p.stock, 0)], ['Sắp hết / hết hàng', products.filter(p => p.stock <= threshold).length]].map(([label, value]) => <Card key={label}><p className="text-xs text-muted">{label}</p><p className="mt-2 text-2xl font-bold">{value}</p></Card>)}</div>
    <Card><div className="mb-4 flex flex-wrap items-end gap-4"><Input label="Tìm tên hoặc SKU" value={query} onChange={e => setQuery(e.target.value)} /><label className="pb-3 text-xs"><input type="checkbox" checked={lowOnly} onChange={e => setLowOnly(e.target.checked)} className="mr-2" />Chỉ hiện tồn kho ≤ {threshold}</label></div>{loading ? <p role="status">Đang tải kho hàng…</p> : <div className="overflow-auto"><table className="w-full min-w-[700px] text-sm"><thead><tr>{['Sản phẩm', 'Danh mục', 'Tồn hiện tại', 'Cảnh báo', 'Cập nhật số lượng'].map(label => <th key={label} className="p-3 text-left text-xs">{label}</th>)}</tr></thead><tbody>{shown.map(product => <StockRow key={`${product.id}-${product.stock}`} product={product} threshold={threshold} canManage={canManage} onError={text => setNotice({ error: true, text })} onSaved={saved => { setProducts(current => current.map(p => p.id === saved.id ? saved : p)); setNotice({ text: 'Đã lưu tồn kho vào database.' }); }} />)}{!shown.length && <tr><td colSpan={5} className="p-8 text-center text-muted">Không có sản phẩm phù hợp.</td></tr>}</tbody></table></div>}</Card>
  </div>;
}
