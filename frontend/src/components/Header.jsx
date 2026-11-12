import { Link, NavLink } from "react-router-dom";
import { Bell, ShieldCheck, Store } from "lucide-react";
import { useAiQuota } from "../contexts/AiQuotaContext";
import Badge from "./common/Badge";
import { useAuth } from "../hooks/useAuth";
import MerchantSupportBell from "./common/MerchantSupportBell";

const focus =
  "focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4";
export default function Header() {
  const { quota } = useAiQuota();
  const { session } = useAuth();
  const role = String(session?.role || "").trim().toLowerCase();
  const roleLink = (role === "admin" || role === "administrator")
    ? { to: "/admin", label: "Trang quản trị", Icon: ShieldCheck }
    : role === "merchant"
      ? { to: "/merchant/analytics", label: "Kênh nhà bán hàng", Icon: Store }
      : null;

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
          {roleLink && (
            <Link
              to={roleLink.to}
              aria-label={roleLink.label}
              title={roleLink.label}
              className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border border-line bg-white px-2.5 py-2 text-[10px] font-semibold text-primary transition hover:border-primary hover:bg-primary-soft ${focus}`}
            >
              <roleLink.Icon size={14} aria-hidden="true" />
              <span className="hidden sm:inline">{roleLink.label}</span>
            </Link>
          )}
          <Link to="/vip" aria-label={`Nâng cấp lượt AI, hiện có ${quota} lượt`} className={focus}>
            <Badge variant="primary" className="whitespace-nowrap hover:bg-primary/10">
              ✦ {quota} lượt AI
            </Badge>
          </Link>
          {role === "merchant" || role === "admin" ? <MerchantSupportBell /> : <details className="relative">
            <summary
              className={`cursor-pointer list-none p-1.5 ${focus}`}
              aria-label="Thông báo"
            >
              <Bell size={18} strokeWidth={1.5} aria-hidden="true" />
            </summary>
            <div className="absolute top-full right-0 z-20 mt-3 w-56 rounded-lg border border-line bg-white p-5 text-xs text-muted shadow-lg">
              Chưa có thông báo mới.
            </div>
          </details>}
          <Link
            to={session ? "/profile" : "/login"}
            className={`flex items-center gap-3 whitespace-nowrap ${focus}`}
            aria-label={session ? "Tài khoản cá nhân" : "Đăng nhập tài khoản"}
          >
            {session?.avatar ? (
              <img src={session.avatar} alt="" className="size-8 rounded-full border border-line object-cover" />
            ) : (
              <span className="grid size-8 place-items-center rounded-full border border-line bg-neutral-soft font-serif text-neutral" aria-hidden="true">
                {(session?.name || "M").charAt(0).toLocaleUpperCase("vi")}
              </span>
            )}
            <span className="hidden text-sm md:inline">{session?.name || "Đăng nhập"}</span>
          </Link>
        </div>
      </div>
    </header>
  );
}
