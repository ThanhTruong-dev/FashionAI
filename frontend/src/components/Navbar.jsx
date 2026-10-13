import { Link, NavLink } from 'react-router-dom';

export default function Navbar() {
  return (
    <header className="site-header">
      <div className="site-header__inner">
        <Link to="/" className="site-brand" aria-label="FashionAI — Trang chủ">
          FashionAI<span aria-hidden="true">✦</span>
        </Link>
        <nav className="site-nav" aria-label="Điều hướng chính">
          <NavLink to="/" end>Khám phá</NavLink>
          <NavLink to="/ai-stylist">AI Stylist</NavLink>
          <NavLink to="/community">Cộng đồng</NavLink>
        </nav>
        <div className="site-account">
          <span className="site-credits">✦ 12 lượt AI</span>
          <details className="site-notifications">
            <summary aria-label="Thông báo">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9Z" />
                <path d="M10 21h4" />
              </svg>
            </summary>
            <div className="site-notifications__panel">Chưa có thông báo mới.</div>
          </details>
          <Link to="/login" className="site-profile" aria-label="Đăng nhập tài khoản">
            <span className="site-avatar" aria-hidden="true">M</span>
            <span>Minh Anh</span>
          </Link>
        </div>
      </div>
    </header>
  );
}
