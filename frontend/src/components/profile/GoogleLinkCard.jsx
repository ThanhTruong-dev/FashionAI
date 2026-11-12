import { useState } from 'react';
import GoogleSignInButton from '../auth/GoogleSignInButton';
import { linkGoogle } from '../../services/onboardingService';
import { errorMessage } from '../../services/apiErrors';

export default function GoogleLinkCard() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  async function link(credential) {
    setBusy(true); setError('');
    try { await linkGoogle(credential); setMessage('Đã liên kết Google. Lần sau bạn có thể đăng nhập bằng Google với cùng tài khoản.'); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  return <section className="mt-5 rounded-lg border border-line bg-white p-5"><h2 className="font-semibold">Đăng nhập nhanh bằng Google</h2><p className="my-3 text-xs text-muted">Liên kết Google có cùng email để tiếp tục dùng tài khoản và dữ liệu hiện tại.</p>{message ? <p role="status" className="text-sm text-success">{message}</p> : <GoogleSignInButton onCredential={link} disabled={busy} />}{error && <p role="alert" className="mt-2 text-xs text-danger">{error}</p>}</section>;
}
