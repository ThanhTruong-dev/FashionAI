import { Link } from "react-router-dom";
const currentYear = new Date().getFullYear();
const linkClass =
  "hover:text-primary focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4";

export default function Footer() {
  return (
    <footer className="mx-auto flex w-full max-w-7xl flex-col items-start justify-between gap-3 px-5 py-6 text-xs text-muted md:flex-row md:items-center md:gap-5 md:px-10 md:py-8">
      <p>© {currentYear} FashionAI • Thể hiện phong cách của bạn</p>
      <nav
        className="flex flex-wrap items-center gap-3"
        aria-label="Thông tin website"
      >
        <Link className={linkClass} to="/privacy">
          Quyền riêng tư
        </Link>
        <span aria-hidden="true">·</span>
        <Link className={linkClass} to="/help">
          Trợ giúp
        </Link>
        <span aria-hidden="true">·</span>
        <span lang="vi">Tiếng Việt</span>
      </nav>
    </footer>
  );
}
