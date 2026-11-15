import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { MessageSquare, Plus, RefreshCw } from 'lucide-react';
import Button from '../../components/common/Button';
import Card from '../../components/common/Card';
import Input from '../../components/common/Input';
import { createSupport, getSupport, listSupport, readSupport, replySupport, setSupportStatus, supportChanged } from '../../services/merchantSupportService';
import { errorMessage } from '../../services/apiErrors';

const categories = { products: 'Sản phẩm', campaigns: 'Chiến dịch quảng cáo', payments: 'Thanh toán / ngân sách', account: 'Tài khoản / Studio', other: 'Vấn đề khác' };
const statuses = { open: 'Chờ Admin trả lời', answered: 'Admin đã trả lời', closed: 'Đã đóng' };
const dateText = value => new Date(value).toLocaleString('vi-VN');

export default function MerchantFeedbackPage({ admin = false }) {
  const [params, setParams] = useSearchParams();
  const selected = Number(params.get('ticket')) || null;
  const [page, setPage] = useState(1);
  const [listing, setListing] = useState({ items: [], totalCount: 0, totalPages: 1 });
  const [detail, setDetail] = useState(null);
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState('');
  const [detailError, setDetailError] = useState('');
  const [actionError, setActionError] = useState('');
  const [notice, setNotice] = useState('');
  const [composing, setComposing] = useState(false);
  const [draft, setDraft] = useState({ subject: '', category: 'products', content: '' });
  const [reply, setReply] = useState('');
  const current = detail?.id === selected ? detail : null;

  useEffect(() => {
    const controller = new AbortController();
    listSupport(page, controller.signal).then(result => { if (!controller.signal.aborted) { setListing(result); setListError(''); } })
      .catch(error => { if (!controller.signal.aborted) setListError(errorMessage(error)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [page, refresh]);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    getSupport(selected, undefined, controller.signal).then(async result => {
      if (controller.signal.aborted) return;
      setDetail(result); setDetailError('');
      const last = result.messages.at(-1)?.id;
      if (last && document.visibilityState !== 'hidden') {
        try { await readSupport(selected, last, controller.signal); if (!controller.signal.aborted) { supportChanged(); setListing(value => ({ ...value, items: value.items.map(item => item.id === selected ? { ...item, unreadCount: 0 } : item) })); } }
        catch (error) { if (!controller.signal.aborted) setActionError(`Chưa đánh dấu đã đọc: ${errorMessage(error)}`); }
      }
    }).catch(error => { if (!controller.signal.aborted) setDetailError(errorMessage(error)); });
    return () => controller.abort();
  }, [selected, refresh]);

  useEffect(() => {
    const reload = () => { if (document.visibilityState !== 'hidden') setRefresh(value => value + 1); };
    const timer = window.setInterval(reload, 30000);
    window.addEventListener('focus', reload);
    return () => { window.clearInterval(timer); window.removeEventListener('focus', reload); };
  }, []);

  const openTicket = id => { setParams({ ticket: id }); setReply(''); setDetailError(''); setActionError(''); setComposing(false); };
  async function send(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setActionError(''); setNotice('');
    try { const result = await createSupport({ ...draft, subject: draft.subject.trim(), content: draft.content.trim() }); setDraft({ subject: '', category: 'products', content: '' }); openTicket(result.id); setPage(1); setRefresh(value => value + 1); setNotice('Đã gửi phản hồi đến Admin.'); supportChanged(); }
    catch (error) { setActionError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  async function answer(event) {
    event.preventDefault();
    if (busy || !reply.trim() || !selected) return;
    setBusy(true); setActionError('');
    try { await replySupport(selected, reply.trim()); setReply(''); setRefresh(value => value + 1); supportChanged(); setNotice('Đã gửi trả lời.'); }
    catch (error) { setActionError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  async function changeStatus() {
    if (busy || !current) return;
    setBusy(true); setActionError('');
    try { await setSupportStatus(selected, current.status === 'closed' ? 'open' : 'closed'); setRefresh(value => value + 1); supportChanged(); }
    catch (error) { setActionError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  async function olderMessages() {
    if (!current || busy) return;
    setBusy(true);
    try { const result = await getSupport(selected, current.messages[0]?.id); setDetail(value => value?.id === result.id ? { ...value, messages: [...result.messages, ...value.messages], hasOlderMessages: result.hasOlderMessages } : value); }
    catch (error) { setActionError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <div className="space-y-5">
    <header className="flex flex-wrap items-center justify-between gap-3"><div><h1 className="font-serif text-2xl font-bold">{admin ? 'Phản hồi từ nhà bán hàng' : 'Phản hồi & hỗ trợ bán hàng'}</h1><p className="mt-2 text-xs text-muted">{admin ? 'Nhận vấn đề và trả lời trực tiếp cho nhà bán hàng.' : 'Gửi vấn đề về sản phẩm, chiến dịch, thanh toán hoặc tài khoản đến Admin.'}</p></div><div className="flex gap-2"><Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={() => { setRefresh(value => value + 1); supportChanged(); }}>Tải lại</Button>{!admin && <Button size="sm" icon={<Plus size={14} />} onClick={() => { setComposing(true); setActionError(''); }}>Gửi phản hồi</Button>}</div></header>
    {notice && <p role="status" className="rounded bg-success-soft p-3 text-xs text-success">{notice}</p>}
    {actionError && <p role="alert" className="rounded bg-danger/10 p-3 text-xs text-danger">{actionError}</p>}
    {!admin && composing && <Card><h2 className="mb-4 font-semibold">Phản hồi mới</h2><form onSubmit={send}><fieldset disabled={busy} className="space-y-4"><Input label="Tiêu đề" value={draft.subject} onChange={event => setDraft({ ...draft, subject: event.target.value })} minLength={3} maxLength={200} required /><label className="block text-xs font-semibold">Vấn đề liên quan<select value={draft.category} onChange={event => setDraft({ ...draft, category: event.target.value })} className="mt-2 block w-full rounded border border-line bg-white p-2 text-sm font-normal">{Object.entries(categories).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><label className="block text-xs font-semibold">Nội dung<textarea value={draft.content} onChange={event => setDraft({ ...draft, content: event.target.value })} required minLength={3} maxLength={10000} rows={5} className="mt-2 w-full rounded border border-line p-3 text-sm font-normal" placeholder="Mô tả vấn đề, sản phẩm hoặc chiến dịch liên quan…" /></label><div className="flex gap-2"><Button type="submit" loading={busy}>Gửi đến Admin</Button><Button variant="outline" onClick={() => setComposing(false)}>Hủy</Button></div></fieldset></form></Card>}
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(240px,0.8fr)_minmax(0,1.7fr)]">
      <Card><h2 className="mb-3 flex items-center gap-2 font-semibold"><MessageSquare size={16} />Hộp thư ({listing.totalCount})</h2>{listError ? <p role="alert" className="text-xs text-danger">{listError}</p> : loading ? <p role="status">Đang tải phản hồi…</p> : listing.items.length ? <ul className="divide-y divide-line">{listing.items.map(item => <li key={item.id}><button type="button" onClick={() => openTicket(item.id)} className={`w-full rounded p-3 text-left hover:bg-primary-soft ${selected === item.id ? 'bg-primary-soft' : ''}`}><span className="block text-sm font-semibold">{item.subject}{item.unreadCount > 0 && <span className="ml-2 rounded-full bg-primary px-2 text-[10px] text-white">{item.unreadCount} mới</span>}</span>{admin && <span className="mt-1 block text-xs text-muted">{item.shopName}</span>}<span className="mt-1 block text-xs text-muted">{statuses[item.status]} · {categories[item.category]}</span><time className="mt-1 block text-[10px] text-muted">{dateText(item.updatedAt)}</time></button></li>)}</ul> : <p className="py-5 text-xs text-muted">Chưa có phản hồi nào.</p>}<div className="mt-4 flex items-center justify-between gap-2 text-xs"><Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Trước</Button><span>{listing.page || page}/{listing.totalPages}</span><Button size="sm" variant="ghost" disabled={page >= listing.totalPages} onClick={() => setPage(page + 1)}>Sau</Button></div></Card>
      <Card>{detailError ? <p role="alert" className="text-danger">{detailError}</p> : !selected ? <p className="py-10 text-center text-sm text-muted">Chọn phản hồi để xem nội dung trao đổi.</p> : !current ? <p role="status">Đang tải trao đổi…</p> : <><div className="mb-4 border-b border-line pb-4"><h2 className="text-lg font-semibold">{current.subject}</h2><p className="mt-2 text-xs text-muted">{current.shopName} · {categories[current.category]} · {statuses[current.status]}</p>{admin && <Button size="sm" variant="outline" className="mt-3" loading={busy} onClick={changeStatus}>{current.status === 'closed' ? 'Mở lại trao đổi' : 'Đóng trao đổi'}</Button>}</div>{current.hasOlderMessages && <Button variant="ghost" size="sm" loading={busy} onClick={olderMessages}>Xem tin nhắn cũ hơn</Button>}<ol className="max-h-[500px] space-y-4 overflow-y-auto pr-1" aria-label="Nội dung trao đổi">{current.messages.map(message => <li key={message.id} className={`rounded-lg border border-line p-4 ${message.isMine ? 'ml-6 bg-primary-soft/40' : 'mr-6 bg-cream'}`}><p className="text-xs font-semibold">{message.senderName} · {message.senderRole === 'Admin' ? 'Admin' : 'Nhà bán hàng'}</p><p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6">{message.content}</p><time className="mt-2 block text-[10px] text-muted">{dateText(message.createdAt)}</time></li>)}</ol>{current.status === 'closed' ? <p className="mt-5 text-xs text-muted">Trao đổi đã đóng.{!admin && ' Bạn có thể gửi phản hồi mới nếu cần hỗ trợ thêm.'}</p> : <form onSubmit={answer} className="mt-5 space-y-3"><label className="block text-xs font-semibold">Trả lời<textarea value={reply} onChange={event => setReply(event.target.value)} required maxLength={10000} rows={3} disabled={busy} className="mt-2 w-full rounded border border-line p-3 text-sm font-normal" /></label><Button type="submit" loading={busy} disabled={!reply.trim()}>Gửi trả lời</Button></form>}</>}</Card>
    </div>
  </div>;
}
