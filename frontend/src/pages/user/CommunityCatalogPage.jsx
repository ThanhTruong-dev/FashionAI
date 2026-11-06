import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { discoverProducts, suggestProducts, imageColor } from '../../services/catalog';
import { apiError } from '../../services/products';
import readProductImage from '../../utils/readProductImage';
import matchesCatalogQuery from '../../utils/catalogSearch';
import CatalogProductCard from '../../components/community/CatalogProductCard';
import CatalogProductDialog from '../../components/community/CatalogProductDialog';
import Input from '../../components/common/Input';
import Button from '../../components/common/Button';

export default function CommunityCatalogPage() {
  const [params, setParams] = useSearchParams();
  const [products, setProducts] = useState([]), [loading, setLoading] = useState(true), [error, setError] = useState('');
  const [query, setQuery] = useState(''), [tag, setTag] = useState(''), [recommendations, setRecommendations] = useState(null);
  const [imageBusy, setImageBusy] = useState(false), [color, setColor] = useState('');
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    discoverProducts({}, controller.signal).then(setProducts).catch(error => { if (!controller.signal.aborted) setError(apiError(error)); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);
  const tags = useMemo(() => [...new Set(products.flatMap(p => [...p.tags, p.style, p.category]))], [products]);
  const shown = (recommendations ?? products).filter(p => (!tag || [...p.tags, p.style, p.category].includes(tag)) && matchesCatalogQuery(p, query));
  const selected = products.find(p => String(p.id) === params.get('product'));
  const select = product => setParams({ product: String(product.id) });
  const imageSearch = async event => {
    const file = event.target.files?.[0]; event.target.value = ''; if (!file) return;
    setImageBusy(true); setError('');
    try {
      const image = await readProductImage(file), detectedColor = await imageColor(image);
      const result = await suggestProducts({ color: detectedColor });
      setRecommendations(result.products.map(item => item.product)); setColor(detectedColor); setQuery(''); setTag('');
    } catch (error) { setError(error.message || apiError(error)); }
    finally { setImageBusy(false); }
  };
  return <div className="mx-auto max-w-7xl px-5 py-10">
    <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-bold text-primary">CỘNG ĐỒNG / SẢN PHẨM</p><h1 className="mt-2 font-serif text-3xl font-bold">Tìm sản phẩm cho phong cách của bạn</h1><p className="mt-3 text-sm text-muted">Khám phá từ danh mục của cửa hàng, xem chi tiết và mua tại nền tảng yêu thích.</p></div><Link className="text-sm text-primary underline" to="/community/looks">Ảnh phối đồ có ghim sản phẩm →</Link></div>
    <div className="mt-7 flex flex-wrap items-end gap-3"><Input label="Tìm theo tên, tag hoặc phong cách" value={query} onChange={e => setQuery(e.target.value)} className="min-w-64 flex-1" /><label className="cursor-pointer rounded border border-line bg-white px-4 py-3 text-sm text-primary">{imageBusy ? 'Đang tìm theo màu…' : 'Chọn ảnh để gợi ý theo màu'}<input type="file" accept="image/*" className="sr-only" disabled={imageBusy} onChange={imageSearch} /></label>{recommendations && <Button variant="outline" onClick={() => { setRecommendations(null); setColor(''); }}>Xem tất cả</Button>}</div>
    {color && <p className="mt-3 flex items-center gap-2 text-xs text-muted"><span className="inline-block size-4 rounded border border-line" style={{ backgroundColor: color }} />Gợi ý theo màu chủ đạo của ảnh; không phải nhận diện vật thể.</p>}
    <div className="my-5 flex flex-wrap gap-2"><button className={`rounded-full border px-3 py-1 text-xs ${!tag ? 'bg-primary text-white' : 'border-line'}`} onClick={() => setTag('')}>Tất cả</button>{tags.map(value => <button key={value} onClick={() => setTag(value === tag ? '' : value)} className={`max-w-full break-all rounded-full border px-3 py-1 text-xs ${tag === value ? 'bg-primary text-white' : 'border-line bg-white'}`}>#{value}</button>)}</div>
    {error && <p role="alert" className="mb-4 rounded bg-danger/10 p-3 text-danger">{error}<button className="ml-3 underline" onClick={() => { setLoading(true); setError(''); setReload(n => n + 1); }}>Thử lại</button></p>}
    {loading ? <p role="status">Đang tải sản phẩm…</p> : <><p className="mb-4 text-xs text-muted">{shown.length} sản phẩm</p><div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{shown.map(product => <CatalogProductCard key={product.id} product={product} onSelect={select} />)}</div>{!shown.length && <p className="rounded border border-line p-10 text-center text-muted">Chưa có sản phẩm phù hợp. Hãy thử tag hoặc từ khóa khác.</p>}</>}
    {selected && <CatalogProductDialog key={selected.id} product={selected} onClose={() => setParams({})} onSelect={select} />}
  </div>;
}
