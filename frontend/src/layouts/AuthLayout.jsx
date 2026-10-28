import { Link, Outlet, useLocation } from "react-router-dom";

/**
 * AuthLayout — Layout dành cho trang Đăng nhập / Đăng ký.
 * Hiển thị header nhỏ với logo và link đăng ký.
 * Nội dung trang con được render qua <Outlet />.
 */
export default function AuthLayout() {
  const isRegister = useLocation().pathname === "/register";
  return (
    <div className="min-h-svh bg-[#f7f5f3] font-sans text-sm text-ink">
      {/* Header */}
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-3.5 sm:px-8">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 font-serif text-xl font-bold text-ink focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
            aria-label="FashionAI — Trang chủ"
          >
            FashionAI
            <span aria-hidden="true" className="text-primary">✦</span>
          </Link>
          <Link
            to={isRegister ? "/login" : "/register"}
            className="text-xs text-muted hover:text-primary focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
          >
            {isRegister ? "Đã có tài khoản? Đăng nhập" : "Khám phá phong cách của bạn ↗"}
          </Link>
        </div>
      </header>

      {/* Page content */}
      <main id="auth-content" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
