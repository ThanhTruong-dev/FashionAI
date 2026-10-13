import { Link } from 'react-router-dom';

const currentYear = new Date().getFullYear();

export default function Footer() {
  return (
    <footer className="site-footer">
      <p>© {currentYear} FashionAI • Thể hiện phong cách của bạn</p>
      <nav aria-label="Thông tin website">
        <Link to="/privacy">Quyền riêng tư</Link>
        <span aria-hidden="true">·</span>
        <Link to="/help">Trợ giúp</Link>
        <span aria-hidden="true">·</span>
        <span lang="vi">Tiếng Việt</span>
      </nav>
    </footer>
  );
}
