import { useState } from 'react';
import readProductImage from '../../utils/readProductImage';
import { imageColor, saveLook, suggestProducts } from '../../services/catalog';
import { apiError } from '../../services/products';
import TaggedLookImage from './TaggedLookImage';
import Input from '../common/Input';
import Select from '../common/Select';
import Button from '../common/Button';

export default function CatalogLookEditor({ existing, products, onSaved, onCancel }) {
  const [title, setTitle] = useState(existing?.title ?? ''), [caption, setCaption] = useState(existing?.caption ?? '');
  const [imageUrl, setImageUrl] = useState(existing?.imageUrl ?? ''), [pins, setPins] = useState(existing?.pins ?? []);
  const [selected, setSelected] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [suggestions, setSuggestions] = useState([]);
  const place = (productId, x, y) => setPins(current => {
    const pin = { productId, x, y, product: products.find(p => p.id === productId) };
    return current.some(p => p.productId === productId) ? current.map(p => p.productId === productId ? pin : p) : [...current, pin].slice(0, 20);
  });
  const photo = async event => {
    const file = event.target.files?.[0]; event.target.value = ''; if (!file) return;
    setBusy(true); setError('');
    try { const image = await readProductImage(file); setImageUrl(image); setPins([]); setSuggestions([]); }
    catch (error) { setError(error.message); } finally { setBusy(false); }
  };
  const suggest = async () => {
    setBusy(true); setError('');
    try {
      const color = imageUrl ? await imageColor(imageUrl) : undefined;
      const result = await suggestProducts({ query: caption.slice(0, 200) || undefined, color });
      setSuggestions(result.products);
    } catch (error) { setError(error.response ? apiError(error) : error.message); } finally { setBusy(false); }
  };
  const submit = async event => {
    event.preventDefault(); if (!pins.length || !imageUrl) { setError('Chọn ảnh và ghim ít nhất một sản phẩm.'); return; }
    setBusy(true); setError('');
    try { onSaved(await saveLook({ title, caption, imageUrl, pins: pins.map(({ productId, x, y }) => ({ productId, x, y })) }, existing?.id)); }
    catch (error) { setError(apiError(error)); } finally { setBusy(false); }
  };
  return <form onSubmit={submit} className="mb-8 rounded-xl border border-line bg-white p-5"><fieldset disabled={busy}>
    <h2 className="font-serif text-xl font-bold">{existing ? 'Chỉnh sửa ảnh phối đồ' : 'Đăng ảnh phối đồ và ghim sản phẩm'}</h2>
    {error && <p role="alert" className="my-3 text-danger">{error}</p>}
    <div className="my-4 grid gap-4 md:grid-cols-2"><Input label="Tiêu đề" required maxLength={150} value={title} onChange={e => setTitle(e.target.value)} /><label className="text-sm">Ảnh phối đồ (tối đa 2 MB)<input type="file" accept="image/*" onChange={photo} className="mt-2 block w-full text-sm" /></label></div>
    <label className="block text-xs font-semibold">Mô tả<textarea maxLength={2000} className="mt-2 w-full rounded border border-line p-3 text-sm font-normal" rows={3} value={caption} onChange={e => setCaption(e.target.value)} /></label>
    <div className="my-4 flex flex-wrap items-end gap-3"><Select label="Chọn sản phẩm rồi bấm vị trí trên ảnh" value={selected} onChange={e => setSelected(e.target.value)} options={[{ value: '', label: 'Chọn sản phẩm' }, ...products.map(p => ({ value: p.id, label: p.name }))]} /><Button variant="outline" onClick={suggest} disabled={!imageUrl && !caption}>Gợi ý sản phẩm theo tag/màu</Button></div>
    {!!suggestions.length && <div className="mb-4"><p className="mb-2 text-xs text-muted">Gợi ý dựa trên tag trong mô tả và màu ảnh; chọn sản phẩm rồi đặt ghim.</p><div className="flex flex-wrap gap-2">{suggestions.map(item => <button type="button" key={item.product.id} className="rounded border border-line px-3 py-2 text-xs text-primary" onClick={() => setSelected(String(item.product.id))}>{item.product.name}</button>)}</div></div>}
    <div className="grid gap-5 md:grid-cols-2">{imageUrl && <TaggedLookImage title={title} imageUrl={imageUrl} pins={pins} editable selectedProductId={selected} onPin={place} />}<div><p className="mb-3 text-xs text-muted">Tối đa 20 ghim. Tọa độ được tính theo phần trăm ảnh và giữ nguyên khi đổi kích thước màn hình.</p>{pins.map((pin, index) => <div className="mb-3 rounded border border-line p-3" key={pin.productId}><p className="text-sm font-semibold">{index + 1}. {pin.product?.name}</p><div className="mt-2 flex items-end gap-2"><Input label="Ngang (%)" type="number" min="0" max="100" step="0.1" value={+(pin.x * 100).toFixed(1)} onChange={e => place(pin.productId, Math.max(0, Math.min(100, Number(e.target.value))) / 100, pin.y)} /><Input label="Dọc (%)" type="number" min="0" max="100" step="0.1" value={+(pin.y * 100).toFixed(1)} onChange={e => place(pin.productId, pin.x, Math.max(0, Math.min(100, Number(e.target.value))) / 100)} /><Button variant="ghost" onClick={() => setPins(current => current.filter(p => p.productId !== pin.productId))}>Bỏ ghim</Button></div></div>)}</div></div>
    <div className="mt-5 flex gap-3"><Button type="submit" loading={busy}>Lưu ảnh và ghim</Button><Button variant="outline" onClick={onCancel}>Hủy</Button></div>
  </fieldset></form>;
}
