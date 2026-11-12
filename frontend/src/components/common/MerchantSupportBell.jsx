import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { supportNotifications } from '../../services/merchantSupportService';

export default function MerchantSupportBell() {
  const { session } = useAuth();
  const role = String(session?.role || '').toLowerCase();
  const allowed = role === 'merchant' || role === 'admin';
  const base = role === 'admin' ? '/admin/merchant-feedback' : '/merchant/feedback';
  const [data, setData] = useState({ unreadCount: 0, items: [] });
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!allowed) return;
    const controller = new AbortController();
    let inFlight = false;
    async function load() {
      if (inFlight || controller.signal.aborted || document.visibilityState === 'hidden') return;
      inFlight = true;
      try { const result = await supportNotifications(controller.signal); if (!controller.signal.aborted) { setData(result); setFailed(false); } }
      catch { if (!controller.signal.aborted) setFailed(true); }
      finally { inFlight = false; }
    }
    load();
    const timer = window.setInterval(load, 30000);
    window.addEventListener('focus', load);
    window.addEventListener('merchant-support-changed', load);
    return () => { controller.abort(); window.clearInterval(timer); window.removeEventListener('focus', load); window.removeEventListener('merchant-support-changed', load); };
  }, [allowed, session?.accessToken]);
  if (!allowed) return null;
  return <details className="relative">
    <summary className="relative cursor-pointer list-none rounded p-2 focus-visible:outline-2 focus-visible:outline-primary" aria-label={`Thông báo phản hồi: ${data.unreadCount} tin chưa đọc`}><Bell size={18} />{data.unreadCount > 0 && <span className="absolute -right-1 -top-1 rounded-full bg-primary px-1.5 text-[10px] text-white">{data.unreadCount > 99 ? '99+' : data.unreadCount}</span>}</summary>
    <div className="absolute right-0 top-full z-30 mt-2 w-72 max-w-[85vw] rounded-lg border border-line bg-white p-4 text-xs text-ink shadow-lg">
      <p className="mb-3 font-semibold" aria-live="polite">Phản hồi nhà bán hàng · {data.unreadCount} tin chưa đọc</p>
      {failed ? <p className="text-danger">Chưa tải được thông báo.</p> : data.items.length ? <ul className="space-y-3">{data.items.map(item => <li key={item.id}><Link className="block text-primary hover:underline" to={`${base}?ticket=${item.id}`}>{item.subject}<span className="mt-1 block text-[10px] text-muted">{item.shopName} · {item.unreadCount} tin mới</span></Link></li>)}</ul> : <p className="text-muted">Không có phản hồi mới.</p>}
      <Link to={base} className="mt-4 block border-t border-line pt-3 font-semibold text-primary hover:underline">Xem tất cả phản hồi</Link>
    </div>
  </details>;
}
