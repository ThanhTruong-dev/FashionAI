import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';
import { deleteLook, discoverProducts, getLooks } from '../../services/catalog';
import { apiError } from '../../services/products';
import CatalogSignIn from '../../components/merchant/CatalogSignIn';
import TaggedLookImage from '../../components/community/TaggedLookImage';
import CatalogLookEditor from '../../components/community/CatalogLookEditor';
import CatalogProductDialog from '../../components/community/CatalogProductDialog';
import Button from '../../components/common/Button';

export default function CommunityLooksPage() {
  const { session } = useAuth(); const canManage = Boolean(session && sessionStorage.getItem('catalogAccessToken'));
  const [looks, setLooks] = useState([]), [products, setProducts] = useState([]), [loading, setLoading] = useState(true);
  const [error, setError] = useState(''), [editor, setEditor] = useState(null), [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false), [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getLooks(controller.signal), discoverProducts({}, controller.signal)]).then(([items, catalog]) => { setLooks(items); setProducts(catalog); }).catch(error => { if (!controller.signal.aborted) setError(apiError(error)); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);
  const remove = async look => {
    if (!window.confirm('Xóa ảnh phối đồ này?')) return;
    setBusy(true); setError('');
    try { await deleteLook(look.id); setLooks(current => current.filter(l => l.id !== look.id)); }
    catch (error) { setError(apiError(error)); } finally { setBusy(false); }
  };
  return <div className="mx-auto max-w-6xl px-5 py-10">
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4"><div><h1 className="font-serif text-3xl font-bold">Phối đồ và khám phá qua ghim</h1><p className="mt-3 text-sm text-muted">Bấm ghim trên ảnh để xem sản phẩm và liên kết mua hàng.</p><Link className="mt-2 inline-block text-sm text-primary underline" to="/community/catalog">Khám phá toàn bộ sản phẩm →</Link></div>{canManage && <Button onClick={() => setEditor({})} disabled={busy || loading}>Đăng ảnh phối đồ</Button>}</header>
    {!canManage && <CatalogSignIn />}
    {error && <p role="alert" className="mb-5 rounded bg-danger/10 p-3 text-danger">{error}<button className="ml-3 underline" onClick={() => { setLoading(true); setError(''); setReload(n => n + 1); }}>Tải lại</button></p>}
    {editor && canManage && <CatalogLookEditor key={editor.id || 'new'} existing={editor.id ? editor : undefined} products={products} onCancel={() => setEditor(null)} onSaved={look => { setLooks(current => [look, ...current.filter(l => l.id !== look.id)]); setEditor(null); }} />}
    {loading ? <p role="status">Đang tải ảnh phối đồ…</p> : <div className="grid items-start gap-6 md:grid-cols-2">{looks.map(look => <article key={look.id} className="overflow-hidden rounded-xl border border-line bg-white p-4"><TaggedLookImage title={look.title} imageUrl={look.imageUrl} pins={look.pins} onProduct={setSelected} /><h2 className="mt-4 font-serif text-xl font-bold">{look.title}</h2><p className="mt-1 text-xs text-muted">{look.storeName} · {new Date(look.createdAt + (look.createdAt.endsWith('Z') ? '' : 'Z')).toLocaleDateString('vi-VN')}</p><p className="mt-3 whitespace-pre-wrap text-sm text-muted">{look.caption}</p><div className="mt-3 flex flex-wrap gap-2">{look.pins.map((pin, i) => <button key={pin.productId} className="rounded border border-line px-3 py-2 text-xs text-primary" onClick={() => setSelected(pin.product)}>{i + 1}. {pin.product.name}</button>)}</div>{canManage && <div className="mt-4 flex gap-4 border-t border-line pt-3 text-xs"><button disabled={busy} className="text-primary underline" onClick={() => setEditor(look)}>Sửa ghim</button><button disabled={busy} className="text-danger underline" onClick={() => remove(look)}>Xóa ảnh</button></div>}</article>)}</div>}
    {!loading && !looks.length && <div className="rounded border border-line bg-white p-10 text-center text-muted">Chưa có ảnh phối đồ. Người bán có thể đăng ảnh và ghim sản phẩm từ danh mục.</div>}
    {selected && <CatalogProductDialog key={selected.id} product={selected} onClose={() => setSelected(null)} onSelect={setSelected} />}
  </div>;
}
