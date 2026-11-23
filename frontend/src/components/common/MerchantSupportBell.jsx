import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { supportNotifications } from '../../services/merchantSupportService';

const STATUS_META = {
  open: { label: 'Chưa đọc', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  in_progress: { label: 'Đang xử lý', cls: 'bg-sky-50 text-sky-800 border-sky-200' },
  resolved: { label: 'Đã xử lý', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  answered: { label: 'Đã xử lý', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  closed: { label: 'Đã xử lý', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
};

export default function MerchantSupportBell({ dark = false }) {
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
      try {
        const result = await supportNotifications(controller.signal);
        if (!controller.signal.aborted) {
          setData(result);
          setFailed(false);
        }
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      } finally {
        inFlight = false;
      }
    }
    load();
    const timer = window.setInterval(load, 15000);
    window.addEventListener('focus', load);
    window.addEventListener('merchant-support-changed', load);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener('focus', load);
      window.removeEventListener('merchant-support-changed', load);
    };
  }, [allowed, session?.accessToken]);

  if (!allowed) return null;

  return (
    <details className="relative">
      <summary
        className={`relative cursor-pointer list-none rounded-full p-2 transition focus-visible:outline-2 ${dark ? 'text-[#faf7f2]/90 hover:bg-white/10 hover:text-white focus-visible:outline-[#e7d2b8]' : 'focus-visible:outline-primary'}`}
        aria-label={`Thông báo phản hồi: ${data.unreadCount} thông báo chưa đọc`}
      >
        <Bell size={18} />
        {data.unreadCount > 0 && (
          <span className={`absolute -right-0.5 -top-0.5 rounded-full px-1.5 text-[10px] font-bold ${dark ? 'bg-[#e7d2b8] text-[#64172b]' : 'bg-primary text-white'}`}>
            {data.unreadCount > 99 ? '99+' : data.unreadCount}
          </span>
        )}
      </summary>
      <div className="absolute right-0 top-full z-30 mt-2 w-80 max-w-[88vw] rounded-xl border border-line bg-white p-4 text-xs text-ink shadow-xl">
        <p className="mb-3 font-semibold" aria-live="polite">
          Phản hồi nhà bán hàng · {data.unreadCount} thông báo mới
        </p>
        {failed ? (
          <p className="text-danger">Chưa tải được thông báo.</p>
        ) : data.items.length ? (
          <ul className="space-y-2.5">
            {data.items.map((item) => {
              const meta = STATUS_META[item.status] || STATUS_META.open;
              return (
                <li key={item.id} className="rounded-lg border border-line/70 bg-cream/40 p-2.5 transition hover:border-primary/40 hover:bg-primary-soft/30">
                  <Link className="block" to={`${base}?ticket=${item.id}`}>
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-primary hover:underline">{item.subject}</span>
                      <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-bold ${meta.cls}`}>
                        {meta.label}
                      </span>
                    </div>
                    <span className="mt-1 block text-[10px] text-muted">
                      {role === 'admin' ? `${item.shopName} · ` : ''}
                      {item.unreadCount} cập nhật / tin nhắn mới
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="text-muted">Không có thông báo phản hồi mới.</p>
        )}
        <Link to={base} className="mt-4 block border-t border-line pt-3 font-semibold text-primary hover:underline">
          Xem tất cả phản hồi
        </Link>
      </div>
    </details>
  );
}
