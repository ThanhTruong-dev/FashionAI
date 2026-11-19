import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';
import { enrollMerchant, getMerchantContract, getMerchantEnrollment } from '../../services/onboardingService';
import { errorMessage } from '../../services/apiErrors';
import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import Card from '../../components/common/Card';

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
      setStatus({ isMerchant: true, shopName: form.shopName, contractVersion: contract.version });
      setSuccess(true);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  return <div className="mx-auto max-w-3xl space-y-5 px-5 py-10">
    <Link to="/profile" className="text-sm text-primary hover:underline">← Trang cá nhân</Link>
    <header><h1 className="font-serif text-3xl font-bold">Đăng ký nhà bán hàng</h1><p className="mt-3 text-sm text-muted">Dùng tài khoản {session?.email} để mở Studio. Bạn tiếp tục sử dụng cộng đồng, AI Stylist và các chức năng người dùng.</p></header>
    {loading && <p role="status">Đang tải thông tin đăng ký…</p>}
    {error && <div role="alert" className="rounded-lg bg-danger/10 p-4 text-sm text-danger">{error}<button type="button" disabled={loading || busy} onClick={() => { setLoading(true); setError(''); setReload(value => value + 1); }} className="ml-3 underline">Tải lại</button></div>}
    {success && <Card><h2 role="status" className="font-semibold text-success">Đăng ký Studio thành công</h2><p className="mt-2 text-sm">Bạn đã có quyền nhà bán hàng trên cùng tài khoản. Hồ sơ cửa hàng chưa có dấu xác minh.</p><div className="mt-4 flex flex-wrap gap-3"><Button to="/merchant/products">Vào Studio</Button><Button to="/" variant="outline">Tiếp tục khám phá</Button></div></Card>}
    {!loading && !success && status?.isMerchant && status.contractVersion && <Card><h2 className="font-semibold">Bạn đã đăng ký Studio</h2><p className="mt-2 text-sm">Cửa hàng: {status.shopName}</p><p className="mt-1 text-xs text-muted">Hợp đồng: {status.contractVersion}{status.acceptedAt ? ` · ${new Date(status.acceptedAt).toLocaleString('vi-VN')}` : ''}</p>{hasMerchantRole ? <Button className="mt-4" to="/merchant">Mở Studio</Button> : <><p className="mt-3 text-xs text-muted">Phiên hiện tại chưa nhận quyền nhà bán hàng. Đăng nhập lại để làm mới quyền truy cập.</p><Link className="mt-4 inline-flex rounded-md bg-primary px-4 py-2 text-sm font-semibold text-white" to="/login" state={{ from: '/merchant' }}>Đăng nhập lại và mở Studio</Link></>}</Card>}
    {!loading && contract && <Card><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold">{contract.title}</h2><span className="text-xs text-muted">{contract.version}</span></div><pre className="mt-4 max-h-96 overflow-y-auto whitespace-pre-wrap rounded-md border border-line bg-cream p-4 font-sans text-sm leading-7" tabIndex={0} aria-label="Nội dung hợp đồng nhà bán hàng">{contract.content}</pre><button type="button" className="mt-3 text-xs text-primary underline" onClick={() => { const url = URL.createObjectURL(new Blob([contract.content], { type: 'text/plain;charset=utf-8' })); const link = document.createElement('a'); link.href = url; link.download = `hop-dong-${contract.version}.txt`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); }}>Tải bản hợp đồng</button></Card>}
    {!loading && contract && status && !success && !status.contractVersion && <Card><form onSubmit={submit}><fieldset disabled={busy} className="space-y-4"><Input label="Tên cửa hàng" name="shopName" value={form.shopName} onChange={update} required minLength={2} maxLength={200} /><Input label="Họ tên người đại diện" name="legalName" value={form.legalName} onChange={update} required minLength={2} maxLength={150} autoComplete="name" /><Input label="Số điện thoại liên hệ" name="contactPhone" type="tel" value={form.contactPhone} onChange={update} required maxLength={30} autoComplete="tel" /><label className="flex items-start gap-3 text-sm leading-6"><input type="checkbox" name="acceptContract" checked={form.acceptContract} onChange={update} required className="mt-1 accent-primary" /><span>Tôi đã đọc và đồng ý với hợp đồng phiên bản {contract.version}; tôi có quyền đại diện cửa hàng và xác nhận thông tin đăng ký chính xác.</span></label><Button type="submit" loading={busy} disabled={!form.acceptContract}>Đồng ý và đăng ký Studio</Button></fieldset></form></Card>}
  </div>;
}
