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
      <header className="sticky top-0 z-40 border-b border-white/12 bg-gradient-to-r from-[#3f0b19] via-[#64172b] to-[#4a0f20] text-[#faf7f2] shadow-[0_6px_24px_rgba(38,6,15,0.22)]">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-3.5 sm:px-8">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 font-serif text-xl font-bold text-[#faf7f2] transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-4 sm:text-2xl"
            aria-label="FashionAI — Trang chủ"
          >
            FashionAI
            <span aria-hidden="true" className="text-[#e7d2b8]">✦</span>
          </Link>
          <Link
            to={isRegister ? "/login" : "/register"}
            className="text-xs font-medium text-[#f2e4e7]/90 transition hover:text-white focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-2"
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
