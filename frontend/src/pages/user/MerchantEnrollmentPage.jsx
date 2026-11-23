import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Clock3, Download, FileText, ShieldCheck, AlertTriangle } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { enrollMerchant, getMerchantContract, getMerchantEnrollment } from '../../services/onboardingService';
import { errorMessage } from '../../services/apiErrors';
import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import Card from '../../components/common/Card';

const CONTRACT_HIGHLIGHTS = [
  {
    title: 'Mở Studio miễn phí',
    detail: 'Không phát sinh phí duy trì; chỉ thanh toán khi bạn chủ động tạo chiến dịch quảng cáo.',
  },
  {
    title: 'Nền tảng kết nối & gợi ý AI',
    detail: 'Khách hàng mua qua liên kết cửa hàng của bạn; FashionAI không thu hộ tiền hàng.',
  },
  {
    title: 'Chứng từ điện tử minh bạch',
    detail: 'Hệ thống lưu phiên bản hợp đồng, mã kiểm chứng SHA-256 và thời điểm giao kết.',
  },
];

export default function MerchantEnrollmentPage() {
  const { session, acceptLogin } = useAuth();
  const [contract, setContract] = useState(null);
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [reload, setReload] = useState(0);
  const [form, setForm] = useState({ shopName: '', legalName: session?.name || '', contactPhone: '', acceptContract: false });
  const hasMerchantRole = String(session?.role || '').trim().toLowerCase() === 'merchant';

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getMerchantContract(controller.signal), getMerchantEnrollment(controller.signal)])
      .then(([terms, registration]) => { if (!controller.signal.aborted) { setContract(terms); setStatus(registration); } })
      .catch(failure => { if (!controller.signal.aborted) setError(errorMessage(failure)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);

  const update = event => setForm(current => ({ ...current, [event.target.name]: event.target.type === 'checkbox' ? event.target.checked : event.target.value }));

  async function submit(event) {
    event.preventDefault();
    if (busy || !contract || !form.acceptContract) return;
    setBusy(true); setError('');
    try {
      const data = await enrollMerchant({ ...form, contractVersion: contract.version });
      let remember = false;
      try { remember = localStorage.getItem('fashionai_live_session') !== null; } catch { /* Browser storage can be unavailable. */ }
      acceptLogin(data, remember);
      setStatus({ isMerchant: true, shopName: form.shopName, contractVersion: contract.version, merchantStatus: 'pending' });
      setSuccess(true);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  function downloadContract() {
    if (!contract) return;
    const url = URL.createObjectURL(new Blob([contract.content], { type: 'text/plain;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `hop-dong-nha-ban-hang-${contract.version}.txt`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <div className="mx-auto max-w-4xl space-y-5 px-5 py-10">
      <Link to="/profile" className="text-sm text-primary hover:underline">← Trang cá nhân</Link>
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">FashionAI Studio</p>
        <h1 className="mt-1 font-serif text-3xl font-bold text-ink">Đăng ký nhà bán hàng</h1>
        <p className="mt-2.5 text-sm leading-relaxed text-muted">
          Dùng tài khoản <span className="font-medium text-ink">{session?.email}</span> để mở Studio. Bạn vẫn tiếp tục sử dụng đầy đủ Cộng đồng, AI Stylist và các chức năng người dùng.
        </p>
      </header>

      {loading && <p role="status" className="text-sm text-muted">Đang tải thông tin hợp đồng và đăng ký…</p>}
      {error && (
        <div role="alert" className="rounded-lg border border-danger/25 bg-danger/10 p-4 text-sm text-danger">
          {error}
          <button
            type="button"
            disabled={loading || busy}
            onClick={() => { setLoading(true); setError(''); setReload(value => value + 1); }}
            className="ml-3 font-medium underline"
          >
            Tải lại
          </button>
        </div>
      )}

      {success && (
        <Card>
          <div className="flex items-start gap-3">
            <Clock3 className="mt-0.5 size-5 shrink-0 text-amber-600" aria-hidden="true" />
            <div>
              <h2 role="status" className="font-semibold text-amber-900">Đã gửi hồ sơ đăng ký Studio — Đang chờ Admin xét duyệt</h2>
              <p className="mt-1.5 text-sm text-ink">
                Hợp đồng điện tử của bạn đã được lưu. Trong thời gian Admin xét duyệt hồ sơ cửa hàng, bạn chưa thể thêm sản phẩm, tạo chiến dịch quảng cáo hay gắn thẻ sản phẩm của cửa hàng trên Cộng đồng.
              </p>
              <div className="mt-4 flex flex-wrap gap-3">
                <Button to="/merchant/feedback">Gửi bổ sung / Phản hồi Admin</Button>
                <Button to="/" variant="outline">Tiếp tục khám phá</Button>
              </div>
            </div>
          </div>
        </Card>
      )}

      {!loading && !success && status?.isMerchant && status.contractVersion && (() => {
        const merchantStatus = String(status.merchantStatus || 'pending').trim().toLowerCase();
        const isApproved = merchantStatus === 'verified' || merchantStatus === 'active';
        const isNeedsInfo = merchantStatus === 'needs_more_info';
        const isRejected = merchantStatus === 'rejected';
        return (
          <Card>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="font-semibold text-ink">Hồ sơ FashionAI Studio</h2>
                <p className="mt-2 text-sm text-ink">Cửa hàng: <span className="font-medium">{status.shopName}</span></p>
                <p className="mt-1 text-xs text-muted">
                  Phiên bản hợp đồng đã ký: <span className="font-mono text-ink">{status.contractVersion}</span>
                  {status.acceptedAt ? ` · ${new Date(status.acceptedAt).toLocaleString('vi-VN')}` : ''}
                </p>
              </div>
              {isApproved ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
                  <ShieldCheck className="size-3.5" aria-hidden="true" />
                  Đã xác minh & Hoạt động
                </span>
              ) : isNeedsInfo ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-orange-200 bg-orange-50 px-3 py-1 text-xs font-medium text-orange-800">
                  <AlertTriangle className="size-3.5" aria-hidden="true" />
                  Cần bổ sung hồ sơ
                </span>
              ) : isRejected ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-medium text-red-700">
                  <AlertTriangle className="size-3.5" aria-hidden="true" />
                  Hồ sơ bị hạn chế
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">
                  <Clock3 className="size-3.5" aria-hidden="true" />
                  Đang chờ Admin xét duyệt
                </span>
              )}
            </div>
            {!isApproved && (
              <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-xs leading-relaxed text-amber-950">
                {isNeedsInfo
                  ? 'Admin đã yêu cầu bổ sung thêm thông tin xác minh. Vui lòng gửi bổ sung qua mục Phản hồi nhà bán hàng. Chức năng thêm sản phẩm, chiến dịch và gắn thẻ sản phẩm của cửa hàng sẽ được mở ngay sau khi phê duyệt.'
                  : isRejected
                    ? 'Hồ sơ nhà bán hàng hiện không đủ điều kiện hoạt động. Vui lòng liên hệ quản trị viên qua mục Phản hồi nhà bán hàng để được giải đáp.'
                    : 'Hồ sơ của bạn đang chờ quản trị viên xét duyệt. Trong thời gian chờ duyệt, bạn chưa thể thêm/chỉnh sửa sản phẩm, tạo chiến dịch quảng cáo hay gắn thẻ sản phẩm của cửa hàng trên Cộng đồng.'}
              </p>
            )}
            <div className="mt-4 flex flex-wrap gap-3">
              {hasMerchantRole ? (
                isApproved ? (
                  <Button to="/merchant">Mở Studio</Button>
                ) : (
                  <>
                    <Button to="/merchant/feedback">Gửi phản hồi cho Admin</Button>
                    <Button to="/merchant" variant="outline">Xem Studio (chế độ chờ duyệt)</Button>
                  </>
                )
              ) : (
                <Link className="inline-flex rounded-md bg-primary px-4 py-2 text-sm font-semibold text-white" to="/login" state={{ from: '/merchant' }}>
                  Đăng nhập lại để làm mới quyền
                </Link>
              )}
            </div>
          </Card>
        );
      })()}

      {!loading && contract && (
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
            <div className="flex items-start gap-2.5">
              <FileText className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
              <div>
                <h2 className="font-semibold text-ink">{contract.title}</h2>
                <p className="mt-0.5 text-xs text-muted">Vui lòng đọc kỹ toàn bộ 9 điều khoản trước khi xác nhận đăng ký Studio.</p>
              </div>
            </div>
            <span className="rounded-full border border-line bg-cream px-2.5 py-1 font-mono text-[11px] text-ink">
              {contract.version}
            </span>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            {CONTRACT_HIGHLIGHTS.map(item => (
              <div key={item.title} className="rounded-lg border border-line/80 bg-cream/60 p-3">
                <p className="text-xs font-semibold text-ink">{item.title}</p>
                <p className="mt-1 text-[11px] leading-relaxed text-muted">{item.detail}</p>
              </div>
            ))}
          </div>

          <pre
            className="mt-4 max-h-[28rem] overflow-y-auto whitespace-pre-wrap rounded-lg border border-line bg-cream p-5 font-sans text-[13.5px] leading-7 text-ink"
            tabIndex={0}
            aria-label="Nội dung hợp đồng nhà bán hàng"
          >
            {contract.content}
          </pre>

          <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
            <button
              type="button"
              onClick={downloadContract}
              className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline"
            >
              <Download className="size-3.5" aria-hidden="true" />
              Tải bản hợp đồng (.txt)
            </button>
            <div className="flex items-center gap-3 text-muted">
              <Link to="/terms" target="_blank" rel="noreferrer" className="hover:text-primary hover:underline">
                Điều khoản sử dụng
              </Link>
              <span aria-hidden="true">·</span>
              <Link to="/privacy" target="_blank" rel="noreferrer" className="hover:text-primary hover:underline">
                Chính sách quyền riêng tư
              </Link>
            </div>
          </div>
        </Card>
      )}

      {!loading && contract && status && !success && !status.contractVersion && (
        <Card>
          <h2 className="mb-1 font-semibold text-ink">Thông tin đăng ký & Xác nhận giao kết</h2>
          <p className="mb-4 text-xs text-muted">Thông tin người đại diện và số điện thoại được dùng để xác nhận chủ thể ký kết và hỗ trợ vận hành Studio.</p>
          <form onSubmit={submit}>
            <fieldset disabled={busy} className="space-y-4">
              <Input label="Tên cửa hàng" name="shopName" value={form.shopName} onChange={update} required minLength={2} maxLength={200} placeholder="Ví dụ: Maison Atelier Studio" />
              <Input label="Họ tên người đại diện" name="legalName" value={form.legalName} onChange={update} required minLength={2} maxLength={150} autoComplete="name" placeholder="Nhập họ tên đầy đủ theo giấy tờ tùy thân" />
              <Input label="Số điện thoại liên hệ" name="contactPhone" type="tel" value={form.contactPhone} onChange={update} required maxLength={30} autoComplete="tel" placeholder="Ví dụ: 0901 234 567" />
              <label className="flex items-start gap-3 rounded-lg border border-line bg-cream/50 p-3 text-sm leading-6">
                <input type="checkbox" name="acceptContract" checked={form.acceptContract} onChange={update} required className="mt-1 accent-primary" />
                <span>
                  Tôi đã đọc, hiểu rõ và đồng ý với <strong>{contract.title}</strong> (phiên bản <span className="font-mono text-xs">{contract.version}</span>),{' '}
                  <Link to="/terms" target="_blank" rel="noreferrer" className="font-medium text-primary hover:underline">Điều khoản sử dụng</Link> và{' '}
                  <Link to="/privacy" target="_blank" rel="noreferrer" className="font-medium text-primary hover:underline">Chính sách quyền riêng tư</Link>;
                  tôi xác nhận có quyền đại diện hợp pháp cho cửa hàng và chịu trách nhiệm về tính chính xác của thông tin đăng ký.
                </span>
              </label>
              <Button type="submit" loading={busy} disabled={!form.acceptContract}>Đồng ý và đăng ký Studio</Button>
            </fieldset>
          </form>
        </Card>
      )}
    </div>
  );
}
