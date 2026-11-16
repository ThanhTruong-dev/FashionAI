import { useEffect, useRef, useState } from 'react';

let googleScript;
const DEFAULT_GOOGLE_CLIENT_ID = '190727400309-l6v6off2aoeudrtueeodj62e7c1lrsbd.apps.googleusercontent.com';
function loadGoogle() {
  if (window.google?.accounts?.id) return Promise.resolve(window.google);
  if (!googleScript) googleScript = new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'https://accounts.google.com/gsi/client';
    script.async = true;
    script.onload = () => resolve(window.google);
    script.onerror = () => { script.remove(); googleScript = null; reject(new Error('Không thể tải đăng nhập Google. Hãy kiểm tra kết nối mạng.')); };
    document.head.appendChild(script);
  });
  return googleScript;
}

export default function GoogleSignInButton({ onCredential, disabled = false }) {
  const container = useRef(null);
  const callback = useRef(onCredential);
  const [error, setError] = useState('');
  useEffect(() => { callback.current = onCredential; }, [onCredential]);
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID || DEFAULT_GOOGLE_CLIENT_ID;
  useEffect(() => {
    if (!clientId || disabled) return;
    let active = true;
    const element = container.current;
    loadGoogle().then(google => {
      if (!active || !element) return;
      google.accounts.id.initialize({ client_id: clientId, auto_select: false,
        callback: response => { if (active && response.credential) callback.current(response.credential); } });
      google.accounts.id.renderButton(element, { theme: 'outline', size: 'large', text: 'continue_with', locale: 'vi', width: 300 });
    }).catch(failure => { if (active) setError(failure.message); });
    return () => { active = false; element?.replaceChildren(); };
  }, [clientId, disabled]);
  return <div className="space-y-2">
    {!clientId ? <><button type="button" disabled className="w-full rounded-md border border-line bg-white px-4 py-3 text-sm text-muted">Tiếp tục với Google</button><p className="text-xs text-muted">Đăng nhập Google hiện chưa sẵn sàng.</p></>
      : disabled ? <button type="button" disabled className="w-full rounded-md border border-line px-4 py-3 text-sm text-muted">Tiếp tục với Google</button>
      : <div ref={container} className="min-h-11" />}
    {error && <p role="alert" className="text-xs text-danger">{error}</p>}
  </div>;
}
