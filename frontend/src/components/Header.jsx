import { Link, NavLink, useNavigate } from "react-router-dom";
import { Bell, ChevronDown, LogOut, ShieldCheck, Store, UserRound, UserRoundPlus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAiQuota } from "../contexts/AiQuotaContext";
import Badge from "./common/Badge";
import { useAuth } from "../hooks/useAuth";
import MerchantSupportBell from "./common/MerchantSupportBell";

const focus =
  "focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4";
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
    <header className="border-b border-line bg-white">
      <div className="mx-auto flex min-h-18 max-w-[1440px] flex-wrap items-center gap-4 px-5 py-4 sm:px-8 md:flex-nowrap md:gap-9">
        <Link
          to="/"
          className={`inline-flex items-center gap-1.5 whitespace-nowrap font-serif text-2xl font-bold ${focus}`}
          aria-label="FashionAI — Trang chủ"
        >
          FashionAI
          <span aria-hidden="true" className="text-primary">
            ✦
          </span>
        </Link>
        <nav
          className="order-3 flex w-full items-center gap-6 text-sm md:order-none md:w-auto md:gap-7"
          aria-label="Điều hướng chính"
        >
          {[
            ["/", "Khám phá"],
            ["/ai-stylist", "AI Stylist"],
            ["/community", "Cộng đồng"],
          ].map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `whitespace-nowrap py-2 hover:text-primary ${focus} ${isActive ? "font-semibold text-primary" : "text-ink"}`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-3 md:gap-5">
          {isAdmin && (
            <Link
              to="/admin"
              aria-label="Trang quản trị"
              title="Trang quản trị"
              className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border border-line bg-white px-2.5 py-2 text-[10px] font-semibold text-primary transition hover:border-primary hover:bg-primary-soft ${focus}`}
            >
              <ShieldCheck size={14} aria-hidden="true" />
              <span className="hidden sm:inline">Trang quản trị</span>
            </Link>
          )}
          <Link to="/vip" aria-label={`Nâng cấp lượt AI, hiện có ${quota} lượt`} className={focus}>
            <Badge variant="primary" className="whitespace-nowrap hover:bg-primary/10">
              ✦ {quota} lượt AI
            </Badge>
          </Link>
          {role === "merchant" || role === "admin" ? (
            <MerchantSupportBell />
          ) : (
            <details className="relative">
              <summary
                className={`cursor-pointer list-none p-1.5 ${focus}`}
                aria-label="Thông báo"
              >
                <Bell size={18} strokeWidth={1.5} aria-hidden="true" />
              </summary>
              <div className="absolute top-full right-0 z-20 mt-3 w-56 rounded-lg border border-line bg-white p-5 text-xs text-muted shadow-lg">
                Chưa có thông báo mới.
              </div>
            </details>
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
                className={`flex cursor-pointer items-center gap-2 whitespace-nowrap rounded-md ${focus}`}
              >
                {session.avatar ? (
                  <img src={session.avatar} alt="" className="size-8 rounded-full border border-line object-cover" />
                ) : (
                  <span className="grid size-8 place-items-center rounded-full border border-line bg-neutral-soft font-serif text-neutral" aria-hidden="true">
                    {(session.name || "M").charAt(0).toLocaleUpperCase("vi")}
                  </span>
                )}
                <span className="hidden text-sm md:inline">{session.name || "Tài khoản"}</span>
                <ChevronDown
                  size={14}
                  className={`text-muted transition ${accountMenuOpen ? "rotate-180" : ""}`}
                  aria-hidden="true"
                />
              </button>
              {accountMenuOpen && (
                <div
                  id="account-menu"
                  role="menu"
                  className="absolute top-full right-0 z-30 mt-3 w-56 overflow-hidden rounded-lg border border-line bg-white py-1.5 shadow-lg"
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
              className={`flex items-center gap-2 whitespace-nowrap rounded-md ${focus}`}
              aria-label="Đăng nhập tài khoản"
            >
              <span className="grid size-8 place-items-center rounded-full border border-line bg-neutral-soft font-serif text-neutral" aria-hidden="true">M</span>
              <span className="hidden text-sm md:inline">Đăng nhập</span>
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
