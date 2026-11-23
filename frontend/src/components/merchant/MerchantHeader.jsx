import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import MerchantSupportBell from "../common/MerchantSupportBell";

export default function MerchantHeader() {
  const { session, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <header className="sticky top-0 z-40 flex h-[60px] items-center border-b border-white/12 bg-gradient-to-r from-[#3f0b19] via-[#64172b] to-[#4a0f20] px-6 text-[#faf7f2] shadow-[0_6px_20px_rgba(38,6,15,0.2)] max-[600px]:px-4">
      <Link to="/" className="font-serif text-[20px] font-bold text-[#faf7f2] transition hover:opacity-90">FashionAI <span className="text-[#e7d2b8]">✦</span></Link>
      <span className="ml-5 rounded-full border border-[#e7d2b8]/40 bg-white/10 px-3 py-1 text-[9px] font-bold tracking-wider text-[#f5ebed] max-[500px]:ml-2 max-[420px]:hidden">STUDIO NHÀ BÁN HÀNG</span>
      <div className="ml-auto flex items-center gap-3 text-xs">
        <Link to="/profile" className="text-[#f2e4e7] transition hover:text-white hover:underline">Trang cá nhân</Link>
        <MerchantSupportBell dark />
        <span className="grid size-8 place-items-center rounded-full border border-[#e7d2b8]/50 bg-white/15 font-serif font-semibold text-[#faf7f2]">
          {session?.name ? session.name.charAt(0).toUpperCase() : "M"}
        </span>
        <span className="font-medium text-[#faf7f2] max-[500px]:hidden">{session?.name || "Merchant"}</span>
        <button type="button" onClick={handleLogout} className="rounded-full border border-white/25 px-3 py-1 text-[10px] font-medium text-[#faf7f2] transition hover:border-[#e7d2b8] hover:bg-white/15">
          Đăng xuất
        </button>
      </div>
    </header>
  );
}
