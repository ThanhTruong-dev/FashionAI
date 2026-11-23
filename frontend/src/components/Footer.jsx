import { Link } from "react-router-dom";

const currentYear = new Date().getFullYear();

export default function Footer() {
  return (
    <footer className="mx-auto flex w-full max-w-7xl flex-col items-start justify-between gap-3 px-5 py-6 text-xs text-muted md:flex-row md:items-center md:gap-5 md:px-10 md:py-8">
      <p>© {currentYear} FashionAI • Thể hiện phong cách của bạn</p>
      <nav
        className="flex flex-wrap items-center gap-3"
        aria-label="Thông tin website"
      >
        <Link to="/terms" className="hover:text-primary hover:underline">
          Điều khoản
        </Link>
        <span aria-hidden="true">·</span>
        <Link to="/privacy" className="hover:text-primary hover:underline">
          Quyền riêng tư
        </Link>
        <span aria-hidden="true">·</span>
        <a href="mailto:support@fashionai.example" className="hover:text-primary hover:underline">
          Trợ giúp
        </a>
        <span aria-hidden="true">·</span>
        <span lang="vi">Tiếng Việt</span>
      </nav>
    </footer>
  );
}
