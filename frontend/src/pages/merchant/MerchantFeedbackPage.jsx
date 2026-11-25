import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BellRing, CheckCircle2, Clock, MailWarning, MessageSquare, Plus, RefreshCw } from 'lucide-react';
import Button from '../../components/common/Button';
import Card from '../../components/common/Card';
import Input from '../../components/common/Input';
import { createSupport, getSupport, listSupport, readSupport, replySupport, setSupportStatus, supportChanged } from '../../services/merchantSupportService';
import { errorMessage } from '../../services/apiErrors';
import { formatDateTime } from '../../utils/formatPrice';

const categories = {
  products: 'Sản phẩm',
  campaigns: 'Chiến dịch quảng cáo',
  payments: 'Thanh toán / ngân sách',
  account: 'Tài khoản / Studio',
  other: 'Vấn đề khác',
};

const STATUS_OPTIONS = [
  { id: 'open', label: 'Chưa đọc', icon: MailWarning, badge: 'border-amber-300 bg-amber-50 text-amber-800', dot: 'bg-amber-500', activeBtn: 'border-amber-500 bg-amber-500 text-white' },
  { id: 'in_progress', label: 'Đang xử lý', icon: Clock, badge: 'border-sky-300 bg-sky-50 text-sky-800', dot: 'bg-sky-500', activeBtn: 'border-sky-600 bg-sky-600 text-white' },
  { id: 'resolved', label: 'Đã xử lý', icon: CheckCircle2, badge: 'border-emerald-300 bg-emerald-50 text-emerald-800', dot: 'bg-emerald-500', activeBtn: 'border-emerald-600 bg-emerald-600 text-white' },
];

function normalizeStatusKey(status) {
  const key = String(status || '').trim().toLowerCase();
  if (key === 'in_progress') return 'in_progress';
  if (key === 'resolved' || key === 'answered' || key === 'closed') return 'resolved';
  return 'open';
}

function SupportStatusBadge({ status }) {
  const normalized = normalizeStatusKey(status);
  const meta = STATUS_OPTIONS.find((item) => item.id === normalized) || STATUS_OPTIONS[0];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[10px] font-bold ${meta.badge}`}>
      <span className={`size-1.5 rounded-full ${meta.dot}`} aria-hidden="true" />
      {meta.label}
    </span>
  );
}

const dateText = (value) => formatDateTime(value);

export default function MerchantFeedbackPage({ admin = false }) {
  const [params, setParams] = useSearchParams();
  const selected = Number(params.get('ticket')) || null;
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('all');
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
    listSupport(page, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setListing(result);
          setListError('');
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) setListError(errorMessage(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [page, refresh]);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    getSupport(selected, undefined, controller.signal)
      .then(async (result) => {
        if (controller.signal.aborted) return;
        setDetail(result);
        setDetailError('');
        const last = result.messages.at(-1)?.id;
        if (last && document.visibilityState !== 'hidden') {
          try {
            await readSupport(selected, last, controller.signal);
            if (!controller.signal.aborted) {
              supportChanged();
              setListing((value) => ({
                ...value,
                items: value.items.map((item) => (item.id === selected ? { ...item, unreadCount: 0 } : item)),
              }));
            }
          } catch (error) {
            if (!controller.signal.aborted) setActionError(`Chưa đánh dấu đã đọc: ${errorMessage(error)}`);
          }
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) setDetailError(errorMessage(error));
      });
    return () => controller.abort();
  }, [selected, refresh]);

  useEffect(() => {
    const reload = () => {
      if (document.visibilityState !== 'hidden') setRefresh((value) => value + 1);
    };
    const timer = window.setInterval(reload, 15000);
    window.addEventListener('focus', reload);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', reload);
    };
  }, []);

  const statusCounts = useMemo(() => {
    const counts = { all: listing.items.length, open: 0, in_progress: 0, resolved: 0 };
    for (const item of listing.items) {
      counts[normalizeStatusKey(item.status)] += 1;
    }
    return counts;
  }, [listing.items]);

  const visibleItems = useMemo(() => {
    if (statusFilter === 'all') return listing.items;
    return listing.items.filter((item) => normalizeStatusKey(item.status) === statusFilter);
  }, [listing.items, statusFilter]);

  const openTicket = (id) => {
    setParams({ ticket: id });
    setReply('');
    setDetailError('');
    setActionError('');
    setComposing(false);
  };

  async function send(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setActionError('');
    setNotice('');
    try {
      const result = await createSupport({
        ...draft,
        subject: draft.subject.trim(),
        content: draft.content.trim(),
      });
      setDraft({ subject: '', category: 'products', content: '' });
      openTicket(result.id);
      setPage(1);
      setRefresh((value) => value + 1);
      setNotice('Đã gửi phản hồi đến Admin.');
      supportChanged();
    } catch (error) {
      setActionError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function answer(event) {
    event.preventDefault();
    if (busy || !reply.trim() || !selected) return;
    setBusy(true);
    setActionError('');
    try {
      await replySupport(selected, reply.trim());
      setReply('');
      setRefresh((value) => value + 1);
      supportChanged();
      setNotice('Đã gửi trả lời.');
    } catch (error) {
      setActionError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function updateTicketStatus(nextStatus) {
    if (busy || !current || normalizeStatusKey(current.status) === nextStatus) return;
    setBusy(true);
    setActionError('');
    setNotice('');
    try {
      await setSupportStatus(selected, nextStatus);
      setRefresh((value) => value + 1);
      supportChanged();
      const label = STATUS_OPTIONS.find((item) => item.id === nextStatus)?.label || nextStatus;
      setNotice(
        nextStatus === 'in_progress' || nextStatus === 'resolved'
          ? `Đã chuyển trạng thái sang "${label}" và gửi thông báo tới Nhà bán hàng.`
          : `Đã chuyển trạng thái sang "${label}".`,
      );
    } catch (error) {
      setActionError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function olderMessages() {
    if (!current || busy) return;
    setBusy(true);
    try {
      const result = await getSupport(selected, current.messages[0]?.id);
      setDetail((value) =>
        value?.id === result.id
          ? { ...value, messages: [...result.messages, ...value.messages], hasOlderMessages: result.hasOlderMessages }
          : value,
      );
    } catch (error) {
      setActionError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  const currentNormalizedStatus = current ? normalizeStatusKey(current.status) : null;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-serif text-2xl font-bold">
            {admin ? 'Phản hồi từ nhà bán hàng' : 'Phản hồi & hỗ trợ bán hàng'}
          </h1>
          <p className="mt-2 text-xs text-muted">
            {admin
              ? 'Tiếp nhận, phân loại trạng thái (Chưa đọc · Đang xử lý · Đã xử lý) và gửi thông báo tự động cho nhà bán hàng.'
              : 'Gửi vấn đề về sản phẩm, chiến dịch, thanh toán hoặc tài khoản đến Admin và nhận thông báo khi trạng thái được cập nhật.'}
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            icon={<RefreshCw size={14} />}
            onClick={() => {
              setRefresh((value) => value + 1);
              supportChanged();
            }}
          >
            Tải lại
          </Button>
          {!admin && (
            <Button
              size="sm"
              icon={<Plus size={14} />}
              onClick={() => {
                setComposing(true);
                setActionError('');
              }}
            >
              Gửi phản hồi
            </Button>
          )}
        </div>
      </header>

      {notice && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">{notice}</p>}
      {actionError && <p role="alert" className="rounded-lg bg-danger/10 p-3 text-xs text-danger">{actionError}</p>}

      {!admin && composing && (
        <Card>
          <h2 className="mb-4 font-semibold">Phản hồi mới</h2>
          <form onSubmit={send}>
            <fieldset disabled={busy} className="space-y-4">
              <Input
                label="Tiêu đề"
                value={draft.subject}
                onChange={(event) => setDraft({ ...draft, subject: event.target.value })}
                minLength={3}
                maxLength={200}
                required
              />
              <label className="block text-xs font-semibold">
                Vấn đề liên quan
                <select
                  value={draft.category}
                  onChange={(event) => setDraft({ ...draft, category: event.target.value })}
                  className="mt-2 block w-full rounded border border-line bg-white p-2 text-sm font-normal"
                >
                  {Object.entries(categories).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="block text-xs font-semibold">
                Nội dung
                <textarea
                  value={draft.content}
                  onChange={(event) => setDraft({ ...draft, content: event.target.value })}
                  required
                  minLength={3}
                  maxLength={10000}
                  rows={5}
                  className="mt-2 w-full rounded border border-line p-3 text-sm font-normal"
                  placeholder="Mô tả vấn đề, sản phẩm hoặc chiến dịch liên quan…"
                />
              </label>
              <div className="flex gap-2">
                <Button type="submit" loading={busy}>Gửi đến Admin</Button>
                <Button variant="outline" onClick={() => setComposing(false)}>Hủy</Button>
              </div>
            </fieldset>
          </form>
        </Card>
      )}

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(280px,0.88fr)_minmax(0,1.65fr)]">
        <Card>
          <h2 className="mb-3 flex items-center gap-2 font-semibold">
            <MessageSquare size={16} />
            Hộp thư ({listing.totalCount})
          </h2>

          <div className="mb-3 flex flex-wrap gap-1.5" role="tablist" aria-label="Lọc theo trạng thái phản hồi">
            {[
              { id: 'all', label: `Tất cả (${statusCounts.all})` },
              { id: 'open', label: `Chưa đọc (${statusCounts.open})` },
              { id: 'in_progress', label: `Đang xử lý (${statusCounts.in_progress})` },
              { id: 'resolved', label: `Đã xử lý (${statusCounts.resolved})` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={statusFilter === tab.id}
                onClick={() => setStatusFilter(tab.id)}
                className={`rounded-full border px-2.5 py-1 text-[10px] font-semibold transition ${
                  statusFilter === tab.id
                    ? 'border-primary bg-primary text-white'
                    : 'border-line bg-white text-muted hover:border-primary/40 hover:text-ink'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {listError ? (
            <p role="alert" className="text-xs text-danger">{listError}</p>
          ) : loading ? (
            <p role="status" className="text-xs text-muted">Đang tải phản hồi…</p>
          ) : visibleItems.length ? (
            <ul className="divide-y divide-line">
              {visibleItems.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => openTicket(item.id)}
                    className={`w-full rounded-lg p-3 text-left transition hover:bg-primary-soft/50 ${selected === item.id ? 'bg-primary-soft' : ''}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-sm font-semibold text-ink">
                        {item.subject}
                        {item.unreadCount > 0 && (
                          <span className="ml-2 inline-flex rounded-full bg-primary px-2 py-0.5 text-[10px] font-bold text-white">
                            {item.unreadCount} mới
                          </span>
                        )}
                      </span>
                    </div>
                    {admin && <span className="mt-1 block text-xs font-medium text-ink/80">{item.shopName}</span>}
                    <div className="mt-1.5 flex flex-wrap items-center gap-2">
                      <SupportStatusBadge status={item.status} />
                      <span className="text-[11px] text-muted">{categories[item.category] || item.category}</span>
                    </div>
                    <time className="mt-1.5 block text-[10px] text-muted">{dateText(item.updatedAt)}</time>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="py-6 text-center text-xs text-muted">Không có phản hồi nào ở trạng thái này.</p>
          )}

          <div className="mt-4 flex items-center justify-between gap-2 text-xs">
            <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Trước</Button>
            <span>{listing.page || page}/{listing.totalPages}</span>
            <Button size="sm" variant="ghost" disabled={page >= listing.totalPages} onClick={() => setPage(page + 1)}>Sau</Button>
          </div>
        </Card>

        <Card>
          {detailError ? (
            <p role="alert" className="text-danger">{detailError}</p>
          ) : !selected ? (
            <p className="py-10 text-center text-sm text-muted">Chọn phản hồi để xem nội dung trao đổi.</p>
          ) : !current ? (
            <p role="status" className="text-xs text-muted">Đang tải trao đổi…</p>
          ) : (
            <>
              <div className="mb-4 border-b border-line pb-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-ink">{current.subject}</h2>
                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted">
                      <span className="font-medium text-ink">{current.shopName}</span>
                      <span>·</span>
                      <span>{categories[current.category] || current.category}</span>
                      <span>·</span>
                      <SupportStatusBadge status={current.status} />
                    </div>
                  </div>
                </div>

                {admin && (
                  <div className="mt-4 rounded-lg border border-line bg-cream/50 p-3">
                    <p className="mb-2 text-[11px] font-semibold text-ink">
                      Cập nhật trạng thái xử lý (tự động gửi thông báo tới Nhà bán hàng khi chuyển sang Đang xử lý / Đã xử lý):
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {STATUS_OPTIONS.map((option) => {
                        const Icon = option.icon;
                        const active = currentNormalizedStatus === option.id;
                        return (
                          <button
                            key={option.id}
                            type="button"
                            disabled={busy || active}
                            onClick={() => updateTicketStatus(option.id)}
                            aria-pressed={active}
                            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition disabled:cursor-default ${
                              active
                                ? option.activeBtn
                                : 'border-line bg-white text-ink hover:border-primary hover:text-primary'
                            }`}
                          >
                            <Icon size={13} aria-hidden="true" />
                            {option.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              {current.hasOlderMessages && (
                <Button variant="ghost" size="sm" loading={busy} onClick={olderMessages} className="mb-3">
                  Xem tin nhắn cũ hơn
                </Button>
              )}

              <ol className="max-h-[500px] space-y-3 overflow-y-auto pr-1" aria-label="Nội dung trao đổi">
                {current.messages.map((message) => {
                  const isStatusEvent = message.content?.startsWith('[Cập nhật trạng thái]');
                  if (isStatusEvent) {
                    return (
                      <li key={message.id} className="flex justify-center">
                        <div className="inline-flex max-w-[92%] items-center gap-2 rounded-full border border-primary/20 bg-primary-soft/60 px-3.5 py-1.5 text-xs text-primary">
                          <BellRing size={13} className="shrink-0" aria-hidden="true" />
                          <span>{message.content.replace('[Cập nhật trạng thái]', '').trim()}</span>
                          <time className="text-[10px] text-muted">· {dateText(message.createdAt)}</time>
                        </div>
                      </li>
                    );
                  }
                  return (
                    <li
                      key={message.id}
                      className={`rounded-lg border border-line p-4 ${message.isMine ? 'ml-6 bg-primary-soft/40' : 'mr-6 bg-cream'}`}
                    >
                      <p className="text-xs font-semibold">
                        {message.senderName} · {message.senderRole === 'Admin' ? 'Admin' : 'Nhà bán hàng'}
                      </p>
                      <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6">{message.content}</p>
                      <time className="mt-2 block text-[10px] text-muted">{dateText(message.createdAt)}</time>
                    </li>
                  );
                })}
              </ol>

              {current.status === 'closed' ? (
                <p className="mt-5 text-xs text-muted">
                  Trao đổi đã đóng.{!admin && ' Bạn có thể gửi phản hồi mới nếu cần hỗ trợ thêm.'}
                </p>
              ) : (
                <form onSubmit={answer} className="mt-5 space-y-3">
                  <label className="block text-xs font-semibold">
                    Trả lời
                    <textarea
                      value={reply}
                      onChange={(event) => setReply(event.target.value)}
                      required
                      maxLength={10000}
                      rows={3}
                      disabled={busy}
                      className="mt-2 w-full rounded border border-line p-3 text-sm font-normal"
                    />
                  </label>
                  <Button type="submit" loading={busy} disabled={!reply.trim()}>
                    Gửi trả lời
                  </Button>
                </form>
              )}
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
