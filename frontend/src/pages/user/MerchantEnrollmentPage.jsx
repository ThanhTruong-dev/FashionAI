import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Clock3, Download, ExternalLink, FileText, ShieldCheck, AlertTriangle } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { enrollMerchant, getMerchantContract, getMerchantContractPdfUrl, getMerchantEnrollment } from '../../services/onboardingService';
import { isSessionPersistent } from '../../services/sessionStore';
import { formatDateTime } from '../../utils/formatPrice';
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
    detail: 'Hệ thống lưu phiên bản thỏa thuận, mã kiểm chứng SHA-256 và thời điểm xác nhận.',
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
  const [form, setForm] = useState({ legalName: session?.name || '', contactPhone: '', acceptContract: false });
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
      const accountShopName = (session?.name || session?.username || '').trim();
      const data = await enrollMerchant({ ...form, shopName: accountShopName, contractVersion: contract.version });
      acceptLogin(data, isSessionPersistent());
      setStatus({ isMerchant: true, shopName: accountShopName, contractVersion: contract.version, merchantStatus: 'pending' });
      setSuccess(true);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  const isMobileOrWebView = useMemo(
    () => typeof navigator !== 'undefined' && /iPad|iPhone|iPod|Android|Zalo|FBAN|FBAV|Line/i.test(navigator.userAgent),
    [],
  );

  const parsedContractBlocks = useMemo(() => {
    if (!contract?.content) return [];
    return contract.content
      .replace(/\r\n/g, '\n')
      .split('\n')
      .map(line => line.trim())
      .filter(line =>
        line.length > 0 &&
        !line.toUpperCase().startsWith('THỎA THUẬN HỢP TÁC') &&
        !line.toUpperCase().startsWith('HỢP ĐỒNG HỢP TÁC') &&
        !line.startsWith('Phiên bản:'),
      );
  }, [contract]);

  const effectiveShopName = (status?.shopName || session?.name || session?.username || '').trim();
  const effectiveLegalName = (form.legalName || '').trim();
  const effectivePhone = (form.contactPhone || '').trim();

  const pdfDownloadUrl = useMemo(
    () =>
      getMerchantContractPdfUrl({
        shopName: effectiveShopName,
        legalName: effectiveLegalName,
        contactPhone: effectivePhone,
        download: !isMobileOrWebView,
      }),
    [effectiveShopName, effectiveLegalName, effectivePhone, isMobileOrWebView],
  );

  const pdfPreviewUrl = useMemo(
    () =>
      getMerchantContractPdfUrl({
        shopName: effectiveShopName,
        legalName: effectiveLegalName,
        contactPhone: effectivePhone,
        download: false,
      }),
    [effectiveShopName, effectiveLegalName, effectivePhone],
  );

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

      {loading && <p role="status" className="text-sm text-muted">Đang tải thông tin thỏa thuận và đăng ký…</p>}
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
                Thỏa thuận hợp tác điện tử của bạn đã được lưu. Trong thời gian Admin xét duyệt hồ sơ cửa hàng, bạn chưa thể thêm sản phẩm, tạo chiến dịch quảng cáo hay gắn thẻ sản phẩm của cửa hàng trên Cộng đồng.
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
              <div className="min-w-0 flex-1">
                <h2 className="font-semibold text-ink">Hồ sơ FashionAI Studio</h2>
                <p className="mt-2 text-sm text-ink">Cửa hàng: <span className="font-medium">{status.shopName}</span></p>
                <p className="mt-1 text-xs text-muted">
                  Phiên bản thỏa thuận đã xác nhận: <span className="font-mono text-ink">{status.contractVersion}</span>
                  {status.acceptedAt ? ` · ${formatDateTime(status.acceptedAt)}` : ''}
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

          <div
            className="mt-5 max-h-[34rem] overflow-y-auto rounded-xl border border-line/90 bg-[#EFEAE6] p-3 sm:p-6"
            tabIndex={0}
            aria-label="Nội dung thỏa thuận hợp tác nhà bán hàng dạng văn bản giấy"
          >
            <article className="mx-auto max-w-[680px] rounded-[2px] border border-[#D4D4D4] bg-white px-5 py-7 font-serif text-[#111111] shadow-[0_10px_30px_rgba(0,0,0,0.08)] sm:px-10 sm:py-10">
              <div className="border-b border-[#DCDCDC] pb-4 text-center">
                <p className="text-[11px] font-bold tracking-[0.04em] uppercase sm:text-xs">
                  CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
                </p>
                <p className="mt-0.5 text-[11px] font-bold sm:text-xs">
                  Độc lập - Tự do - Hạnh phúc
                </p>
                <div className="mx-auto mt-1.5 h-[1px] w-28 bg-[#111111]" aria-hidden="true" />
                <p className="mt-3 text-right text-[11px] italic text-[#333333]">
                  Phiên bản: {contract.version} · Hiệu lực từ ngày 22/11/2026
                </p>
                <h3 className="mt-4 text-base font-bold tracking-wide text-[#111111] uppercase sm:text-lg">
                  THỎA THUẬN HỢP TÁC
                </h3>
                <p className="mt-0.5 text-xs font-bold text-[#111111] uppercase sm:text-[13px]">
                  NHÀ BÁN HÀNG FASHIONAI
                </p>
              </div>

              {(effectiveShopName || effectiveLegalName) && (
                <div className="mt-4 rounded-sm border border-[#D4D4D4] bg-[#FAFAFA] px-3.5 py-2.5 font-sans text-xs leading-5 text-[#111111]">
                  <p className="font-semibold text-[#111111]">Thông tin Bên B (Nhà bán hàng)</p>
                  {effectiveShopName && <p className="mt-0.5">Cửa hàng: <span className="font-medium">{effectiveShopName}</span></p>}
                  {effectiveLegalName && <p>Người đại diện: <span className="font-medium">{effectiveLegalName}</span></p>}
                  {effectivePhone && <p>Số điện thoại: <span className="font-medium">{effectivePhone}</span></p>}
                </div>
              )}

              <div className="mt-4 space-y-2 text-[13px] leading-6 sm:text-[13.5px] sm:leading-[1.7]">
                {parsedContractBlocks.map((line, idx) => {
                  if (line.toUpperCase().startsWith('ĐIỀU ')) {
                    return (
                      <h4 key={idx} className="pt-3 text-[13px] font-bold text-[#111111] sm:text-sm">
                        {line}
                      </h4>
                    );
                  }
                  if (line.startsWith('- ')) {
                    return (
                      <p key={idx} className="pl-3 text-justify text-[#111111]">
                        {line}
                      </p>
                    );
                  }
                  return (
                    <p key={idx} className="text-justify text-[#111111]">
                      {line}
                    </p>
                  );
                })}
              </div>

              <div className="mt-8 grid grid-cols-2 gap-4 border-t border-dashed border-[#CCCCCC] pt-6 text-center text-xs text-[#111111]">
                <div>
                  <p className="font-bold uppercase">ĐẠI DIỆN BÊN A</p>
                  <p className="mt-0.5 text-[11px] italic text-[#333333]">(Nền tảng FashionAI)</p>
                  <div className="mx-auto mt-4 inline-block rounded-sm border border-[#111111] px-2.5 py-1 font-sans text-[10px] font-bold tracking-wider text-[#111111] uppercase">
                    FashionAI · Đã xác thực
                  </div>
                </div>
                <div>
                  <p className="font-bold uppercase">ĐẠI DIỆN BÊN B</p>
                  <p className="mt-0.5 text-[11px] italic text-[#333333]">(Nhà bán hàng)</p>
                  <p className="mt-5 font-bold text-[#111111]">
                    {effectiveLegalName || 'Ký xác nhận điện tử'}
                  </p>
                  <p className="text-[11px] italic text-[#333333]">
                    {effectiveShopName || '(Qua tài khoản FashionAI)'}
                  </p>
                </div>
              </div>

              <p className="mt-6 border-t border-[#E0E0E0] pt-3 text-center font-sans text-[10.5px] italic text-[#444444]">
                Văn bản điện tử hợp lệ theo Luật Giao dịch điện tử · Lưu trữ mã toàn vẹn SHA-256 trên hệ thống FashionAI
              </p>
            </article>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <a
                href={pdfDownloadUrl}
                download={isMobileOrWebView ? undefined : `thoa-thuan-hop-tac-nha-ban-hang-${contract.version}.pdf`}
                target={isMobileOrWebView ? '_blank' : undefined}
                rel={isMobileOrWebView ? 'noopener noreferrer' : undefined}
                className="inline-flex items-center gap-1.5 rounded-md border border-primary/30 bg-primary-soft/60 px-3 py-1.5 font-semibold text-primary transition hover:bg-primary-soft"
              >
                <Download className="size-3.5" aria-hidden="true" />
                Tải bản thỏa thuận (.pdf)
              </a>
              {!isMobileOrWebView && (
                <a
                  href={pdfPreviewUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-muted hover:text-primary hover:underline"
                >
                  <ExternalLink className="size-3.5" aria-hidden="true" />
                  Xem bản PDF
                </a>
              )}
            </div>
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
              <div className="rounded-lg border border-line bg-cream/60 px-3.5 py-2.5 text-xs text-muted">
                Tên cửa hàng (dùng chung tên tài khoản): <span className="font-semibold text-ink">{session?.name || session?.username || 'Tài khoản của bạn'}</span>
              </div>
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
