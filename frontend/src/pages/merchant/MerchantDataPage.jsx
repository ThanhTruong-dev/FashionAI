import { useEffect, useState } from 'react';
import { useAuth } from '../../hooks/useAuth';
import { listCategories, apiError } from '../../services/products';
import { getStoreSettings, saveStoreSettings, saveCategory, deleteCategory, suggestProducts } from '../../services/catalog';

import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import Select from '../../components/common/Select';
import Card from '../../components/common/Card';

function SettingsForm({ settings, canManage, onSaved, onError }) {
  const [draft, setDraft] = useState(settings), [busy, setBusy] = useState(false);
  return <form onSubmit={async event => { event.preventDefault(); setBusy(true); try { onSaved(await saveStoreSettings(draft)); } catch (error) { onError(apiError(error)); } finally { setBusy(false); } }}><fieldset disabled={!canManage || busy} className="grid gap-4 sm:grid-cols-3"><Input label="Tên cửa hàng" required maxLength={150} value={draft.storeName} onChange={e => setDraft({ ...draft, storeName: e.target.value })} /><Input label="Cảnh báo tồn kho ≤" type="number" min="0" max="1000000" required value={draft.lowStockThreshold} onChange={e => setDraft({ ...draft, lowStockThreshold: Number(e.target.value) })} /><Input label="Số sản phẩm gợi ý" type="number" min="1" max="20" required value={draft.recommendationLimit} onChange={e => setDraft({ ...draft, recommendationLimit: Number(e.target.value) })} /><Button type="submit" loading={busy}>Lưu cấu hình</Button></fieldset></form>;
}
function CategoryForm({ existing, categories, canManage, onSaved, onCancel, onError }) {
  const [draft, setDraft] = useState(existing ?? { name: '', slug: '', description: '', parentCategoryId: '', isActive: true });
  const [busy, setBusy] = useState(false);
  return <form className="mt-4 rounded border border-line p-4" onSubmit={async event => {
    event.preventDefault(); setBusy(true);
    try { const saved = await saveCategory({ name: draft.name, slug: draft.slug || undefined, description: draft.description, parentCategoryId: draft.parentCategoryId ? Number(draft.parentCategoryId) : null, isActive: draft.isActive }, existing?.id); onSaved(saved); }
    catch (error) { onError(apiError(error)); } finally { setBusy(false); }
  }}><fieldset disabled={!canManage || busy} className="grid gap-3 sm:grid-cols-2"><Input label="Tên danh mục" required maxLength={150} value={draft.name} onChange={e => { const name = e.target.value; setDraft({ ...draft, name, ...(!existing && !draft.slug ? { slug: '' } : {}) }); }} /><Input label="Đường dẫn (để trống để tạo tự động)" placeholder="phu-kien" maxLength={150} value={draft.slug} onChange={e => setDraft({ ...draft, slug: e.target.value })} pattern="[a-z0-9]+(-[a-z0-9]+)*" /><Select label="Danh mục cha" value={draft.parentCategoryId ?? ''} onChange={e => setDraft({ ...draft, parentCategoryId: e.target.value })} options={[{ value: '', label: 'Không có' }, ...categories.filter(c => c.id !== existing?.id).map(c => ({ value: c.id, label: c.name }))]} /><Input label="Mô tả" value={draft.description ?? ''} onChange={e => setDraft({ ...draft, description: e.target.value })} /><label className="text-sm"><input className="mr-2" type="checkbox" checked={draft.isActive ?? false} onChange={e => setDraft({ ...draft, isActive: e.target.checked })} />Đang hoạt động</label><div className="flex gap-2"><Button type="submit" size="sm" loading={busy}>Lưu danh mục</Button><Button variant="outline" size="sm" onClick={onCancel}>Hủy</Button></div></fieldset></form>;
}
export default function MerchantDataPage() {
  const { session } = useAuth(), canManage = session?.role === 'merchant' || session?.role === 'admin';
  const [settings, setSettings] = useState(null), [categories, setCategories] = useState([]), [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState(null), [editor, setEditor] = useState(null), [query, setQuery] = useState(''), [suggestions, setSuggestions] = useState(null), [busy, setBusy] = useState(false), [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    Promise.allSettled([getStoreSettings(controller.signal), listCategories(controller.signal)]).then(([config, items]) => {
      if (controller.signal.aborted) return;
      if (config.status === 'fulfilled') setSettings(config.value);
      if (items.status === 'fulfilled') setCategories(items.value);
      const failures = [];
      if (config.status === 'rejected') failures.push(`Không tải được cấu hình cửa hàng: ${apiError(config.reason)}`);
      if (items.status === 'rejected') failures.push(`Không tải được danh mục: ${apiError(items.reason)}`);
      if (failures.length) setNotice({ error: true, text: failures.join(' ') });
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);
  const fail = text => setNotice({ error: true, text });
  return <div><h1 className="mb-4 font-serif text-2xl font-bold">Cấu hình dữ liệu & gợi ý sản phẩm</h1>{notice && <p role={notice.error ? 'alert' : 'status'} className={`my-4 rounded p-3 text-sm ${notice.error ? 'bg-danger/10 text-danger' : 'bg-success-soft text-success'}`}>{notice.text}{notice.error && <button className="ml-3 underline" onClick={() => { setLoading(true); setNotice(null); setReload(n => n + 1); }}>Tải lại</button>}</p>}
    {loading ? <p role="status">Đang tải cấu hình…</p> : <div className="space-y-5">{settings && <Card><h2 className="mb-4 font-semibold">Cửa hàng và quy tắc gợi ý</h2><SettingsForm key={settings.revision} settings={settings} canManage={canManage} onError={fail} onSaved={saved => { setSettings(saved); setNotice({ text: 'Đã lưu cấu hình.' }); }} /></Card>}
    <Card><div className="flex items-center justify-between"><h2 className="font-semibold">Danh mục thời trang</h2><Button size="sm" disabled={!canManage} onClick={() => setEditor({})}>Thêm danh mục</Button></div>{editor && <CategoryForm key={editor.id || 'new'} existing={editor.id ? editor : undefined} categories={categories} canManage={canManage} onError={fail} onCancel={() => setEditor(null)} onSaved={saved => { setCategories(current => [saved, ...current.filter(c => c.id !== saved.id)]); setEditor(null); setNotice({ text: 'Đã lưu danh mục.' }); }} />}<div className="mt-4 divide-y divide-line">{categories.map(category => <div key={category.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"><span>{category.name} <span className="text-xs text-muted">· {category.isActive ? 'Hoạt động' : 'Đã ẩn'} · {category.productCount} sản phẩm</span></span><div className="flex gap-3"><button className="text-primary underline disabled:opacity-40" disabled={!canManage || busy} onClick={() => setEditor(category)}>Sửa</button><button className="text-danger underline disabled:opacity-40" disabled={!canManage || busy} onClick={async () => { if (!window.confirm(`Xóa danh mục “${category.name}”?`)) return; setBusy(true); try { await deleteCategory(category.id); setCategories(current => current.filter(c => c.id !== category.id)); setNotice({ text: 'Đã xóa danh mục.' }); } catch (error) { fail(apiError(error)); } finally { setBusy(false); } }}>Xóa</button></div></div>)}</div></Card>
    <Card><h2 className="font-semibold">Kiểm tra gợi ý tag và liên kết sản phẩm</h2><p className="my-3 text-xs text-muted">Dựa trên tên, mô tả, danh mục và tag đã cấu hình. Chưa hỗ trợ nhận diện vật thể từ ảnh.</p><form className="flex flex-wrap items-end gap-3" onSubmit={async event => { event.preventDefault(); setBusy(true); try { setSuggestions(await suggestProducts({ query })); } catch (error) { fail(apiError(error)); } finally { setBusy(false); } }}><Input label="Từ khóa phong cách/sản phẩm" maxLength={200} value={query} onChange={e => setQuery(e.target.value)} /><Button type="submit" loading={busy}>Gợi ý</Button></form>{suggestions && <div className="mt-4"><p className="text-xs text-muted">Tag: {suggestions.tags.join(', ') || 'Chưa có'}</p><ul className="mt-3 space-y-2">{suggestions.products.map(item => <li key={item.product.id} className="rounded border border-line p-3 text-sm">{item.product.name}<span className="ml-2 text-xs text-muted">{item.reason}</span></li>)}</ul></div>}</Card></div>}
  </div>;
}
