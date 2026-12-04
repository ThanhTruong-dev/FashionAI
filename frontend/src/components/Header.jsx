import { Link, NavLink, useNavigate } from "react-router-dom";
import { ChevronDown, LogOut, ShieldCheck, Store, UserRound, UserRoundPlus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAiQuota } from "../contexts/AiQuotaContext";
import { useAuth } from "../hooks/useAuth";
import MerchantSupportBell from "./common/MerchantSupportBell";
import UserNotificationBell from "./common/UserNotificationBell";
import { normalizeImageUrl } from "../services/communityService";

const focus =
  "focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-4";
export default function Header() {
  const { quota } = useAiQuota();
  const { session, logout } = useAuth();
  const navigate = useNavigate();
  const accountMenuRef = useRef(null);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const role = String(session?.role || "").trim().toLowerCase();
  const isAdmin = role === "admin" || role === "administrator";

  useEffect(() => {
    if (!accountMenuOpen) return undefined;

    function handlePointerDown(event) {
      if (!accountMenuRef.current?.contains(event.target)) setAccountMenuOpen(false);
    }

    function handleKeyDown(event) {
      if (event.key === "Escape") setAccountMenuOpen(false);
    }

    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [accountMenuOpen]);

  function closeAccountMenu() {
    setAccountMenuOpen(false);
  }

  function handleLogout() {
    closeAccountMenu();
    logout();
    navigate("/login", { replace: true });
  }

  return (
    <header className="sticky top-0 z-40 border-b border-white/12 bg-gradient-to-r from-[#3f0b19] via-[#64172b] to-[#4a0f20] text-[#faf7f2] shadow-[0_6px_24px_rgba(38,6,15,0.22)] backdrop-blur-md">
      <div className="mx-auto flex min-h-16 max-w-[1440px] flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 sm:min-h-18 sm:px-6 sm:py-3.5 lg:flex-nowrap lg:gap-8 lg:px-8">
        <Link
          to="/"
          className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap font-serif text-xl font-bold tracking-tight text-[#faf7f2] transition hover:opacity-90 sm:text-2xl ${focus}`}
          aria-label="FashionAI — Trang chủ"
        >
          FashionAI
          <span aria-hidden="true" className="text-[#e7d2b8]">
            ✦
          </span>
        </Link>
        <nav
          className="order-3 flex w-full items-center gap-4 overflow-x-auto text-xs sm:gap-6 sm:text-sm lg:order-none lg:w-auto lg:gap-7"
          aria-label="Điều hướng chính"
        >
          {[
            ["/", "Khám phá"],
            ["/catalog", "Sản phẩm"],
            ["/ai-stylist", "AI Stylist"],
            ["/community", "Cộng đồng"],
          ].map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `relative whitespace-nowrap py-2 transition hover:text-white ${focus} ${
                  isActive
                    ? "font-semibold text-white after:absolute after:inset-x-0 after:bottom-0 after:h-[2px] after:rounded-full after:bg-[#e7d2b8]"
                    : "text-[#f2e4e7]/85"
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-3 md:gap-4">
          {isAdmin && (
            <Link
              to="/admin"
              aria-label="Trang quản trị"
              title="Trang quản trị"
              className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-white/25 bg-white/10 px-3 py-1.5 text-[11px] font-semibold text-[#faf7f2] transition hover:border-[#e7d2b8] hover:bg-white/20 ${focus}`}
            >
              <ShieldCheck size={14} aria-hidden="true" />
              <span className="hidden sm:inline">Trang quản trị</span>
            </Link>
          )}
          <Link to="/vip" aria-label={`Nâng cấp lượt AI, hiện có ${quota} lượt`} className={focus}>
            <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full border border-[#e7d2b8]/50 bg-[#faf7f2] px-3 py-1 text-xs font-semibold text-[#64172b] shadow-sm transition hover:bg-white">
              ✦ {quota} lượt AI
            </span>
          </Link>
          {isAdmin ? (
            <MerchantSupportBell dark />
          ) : (
            <UserNotificationBell />
          )}
          {session ? (
            <div ref={accountMenuRef} className="relative">
              <button
                type="button"
                aria-expanded={accountMenuOpen}
                aria-haspopup="menu"
                aria-controls="account-menu"
                aria-label="Mở menu tài khoản"
                onClick={() => setAccountMenuOpen((open) => !open)}
                className={`flex cursor-pointer items-center gap-2 whitespace-nowrap rounded-full py-0.5 pr-2 pl-0.5 text-[#faf7f2] transition hover:bg-white/10 ${focus}`}
              >
                {session.avatar ? (
                  <img src={normalizeImageUrl(session.avatar)} alt="" className="size-8 rounded-full border border-[#e7d2b8]/60 object-cover" />
                ) : (
                  <span className="grid size-8 place-items-center rounded-full border border-[#e7d2b8]/50 bg-[#faf7f2]/15 font-serif text-sm font-semibold text-[#faf7f2]" aria-hidden="true">
                    {(session.name || "M").charAt(0).toLocaleUpperCase("vi")}
                  </span>
                )}
                <span className="hidden max-w-[130px] truncate text-sm font-medium text-[#faf7f2] lg:inline">{session.name || "Tài khoản"}</span>
                <ChevronDown
                  size={14}
                  className={`text-[#e7d2b8] transition ${accountMenuOpen ? "rotate-180" : ""}`}
                  aria-hidden="true"
                />
              </button>
              {accountMenuOpen && (
                <div
                  id="account-menu"
                  role="menu"
                  className="absolute top-full right-0 z-30 mt-3 w-56 overflow-hidden rounded-xl border border-line bg-white py-1.5 text-ink shadow-2xl"
                >
                  <Link
                    to="/profile"
                    onClick={closeAccountMenu}
                    role="menuitem"
                    className={`flex items-center gap-3 px-4 py-2.5 text-xs text-ink hover:bg-neutral-soft hover:text-primary ${focus}`}
                  >
                    <UserRound size={15} aria-hidden="true" />
                    Hồ sơ cá nhân
                  </Link>
                  {role === "merchant" ? (
                    <Link
                      to="/merchant"
                      onClick={closeAccountMenu}
                      role="menuitem"
                      className={`flex items-center gap-3 px-4 py-2.5 text-xs text-ink hover:bg-neutral-soft hover:text-primary ${focus}`}
                    >
                      <Store size={15} aria-hidden="true" />
                      Kênh nhà bán hàng
                    </Link>
                  ) : !isAdmin ? (
                    <Link
                      to="/profile/merchant-registration"
                      onClick={closeAccountMenu}
                      role="menuitem"
                      className={`flex items-center gap-3 px-4 py-2.5 text-xs text-ink hover:bg-neutral-soft hover:text-primary ${focus}`}
                    >
                      <UserRoundPlus size={15} aria-hidden="true" />
                      Đăng ký nhà bán hàng
                    </Link>
                  ) : null}
                  <Link
                    to="/profile?tab=privacy"
                    onClick={closeAccountMenu}
                    role="menuitem"
                    className={`flex items-center gap-3 px-4 py-2.5 text-xs text-ink hover:bg-neutral-soft hover:text-primary ${focus}`}
                  >
                    <ShieldCheck size={15} aria-hidden="true" />
                    Cài đặt bảo mật
                  </Link>
                  <div className="my-1 border-t border-line" />
                  <button
                    type="button"
                    onClick={handleLogout}
                    role="menuitem"
                    className={`flex w-full items-center gap-3 px-4 py-2.5 text-left text-xs text-danger hover:bg-danger/5 ${focus}`}
                  >
                    <LogOut size={15} aria-hidden="true" />
                    Đăng xuất
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Link
              to="/login"
              className={`inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-[#e7d2b8]/45 bg-white/10 px-4 py-1.5 text-xs font-semibold text-[#faf7f2] transition hover:bg-[#faf7f2] hover:text-[#64172b] ${focus}`}
              aria-label="Đăng nhập tài khoản"
            >
              <UserRound size={14} aria-hidden="true" />
              <span>Đăng nhập</span>
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
