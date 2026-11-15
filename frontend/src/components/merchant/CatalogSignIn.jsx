import { useState } from 'react';
import { useAuth } from '../../hooks/useAuth';
import Button from '../common/Button';
import Input from '../common/Input';

export default function CatalogSignIn() {
  const { login } = useAuth();
  const [email, setEmail] = useState('merchant@fashionai.local');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async event => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const result = await login({ email, password, remember: false });
      if (!result.ok) setError(result.error);
      else if (!sessionStorage.getItem('catalogAccessToken')) setError('Vui lòng dùng tài khoản quản lý sản phẩm được cấu hình khi chạy backend.');
      else setPassword('');
    } finally { setBusy(false); }
  };
  return <details className="mb-4 rounded-md border border-line bg-white p-3 text-xs">
    <summary className="cursor-pointer font-semibold text-primary">Đăng nhập để lưu thay đổi sản phẩm</summary>
    <form onSubmit={submit} className="mt-3 flex flex-wrap items-end gap-3">
      <Input label="Email quản lý" type="email" autoComplete="username" required value={email} onChange={e => setEmail(e.target.value)} />
      <Input label="Mật khẩu" type="password" autoComplete="current-password" required value={password} onChange={e => setPassword(e.target.value)} />
      <Button type="submit" size="sm" loading={busy}>Đăng nhập</Button>
      {error && <p role="alert" className="w-full text-danger">{error}</p>}
    </form>
  </details>;
}
