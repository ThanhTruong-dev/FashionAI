import { Bell } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";

export default function MerchantHeader() {
  const { session, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <header className="flex h-[58px] items-center border-b border-line bg-white px-6 max-[600px]:px-4">
      <Link to="/" className="font-serif text-[18px] font-bold text-ink">FashionAI <span className="text-primary">✦</span></Link>
      <span className="ml-5 rounded bg-primary-soft px-2.5 py-1 text-[9px] font-bold tracking-wide text-primary max-[500px]:ml-2 max-[420px]:hidden">STUDIO NHÀ BÁN HÀNG</span>
      <div className="ml-auto flex items-center gap-3 text-xs">
        <button className="rounded p-2 text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary" aria-label="Thông báo"><Bell size={17} /></button>
        <span className="grid size-8 place-items-center rounded-full bg-[#e7ded5] font-semibold text-[#675345]">
          {session?.name ? session.name.charAt(0).toUpperCase() : "M"}
        </span>
        <span className="max-[500px]:hidden">{session?.name || "Merchant"}</span>
        <button type="button" onClick={handleLogout} className="rounded border border-line px-2 py-1 text-[10px] text-muted hover:border-danger hover:text-danger">
          Đăng xuất
        </button>
      </div>
    </header>
  );
}
