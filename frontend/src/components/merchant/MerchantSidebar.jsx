import { LayoutDashboard, Megaphone, Menu, ShoppingBag, X } from "lucide-react";
import { NavLink } from "react-router-dom";

const navigation = [
  [LayoutDashboard, "Tổng quan & CTR", "/merchant/analytics"],
  [ShoppingBag, "Danh mục sản phẩm", "#"],
  [Megaphone, "Chiến dịch tài trợ", "/merchant/campaigns"],
];

export default function MerchantSidebar({ open, onClose, onToggle }) {
  return (
    <>
      <button className="merchant-menu-toggle" onClick={onToggle} aria-expanded={open} aria-controls="merchant-navigation"><Menu size={16} /> Danh mục</button>
      <aside id="merchant-navigation" className={`merchant-sidebar ${open ? "is-open" : ""}`}>
        <div className="mb-4 flex items-center justify-between">
          <p className="text-[9px] font-bold tracking-[.08em] text-muted">KHÔNG GIAN NHÀ BÁN HÀNG</p>
          <button className="min-[801px]:hidden" aria-label="Đóng danh mục" onClick={onClose}><X size={17} /></button>
        </div>
        <nav aria-label="Điều hướng nhà bán hàng" className="grid gap-1.5">
          {navigation.map(([Icon, label, to]) => (
            to === "#" ? <a key={label} href="#" onClick={(event) => event.preventDefault()} className="flex items-center gap-2.5 rounded-md px-3 py-2.5 text-[11px] text-muted transition hover:bg-neutral-soft"><Icon size={16} />{label}</a> :
              <NavLink key={label} to={to} end={to === "/merchant/analytics"} onClick={onClose} className={({ isActive }) => `flex items-center gap-2.5 rounded-md px-3 py-2.5 text-[11px] transition ${isActive ? "bg-primary-soft font-semibold text-primary" : "text-muted hover:bg-neutral-soft"}`}><Icon size={16} />{label}</NavLink>
          ))}
        </nav>
        <div className="mt-auto border-t border-line py-4 text-[10px] text-muted">
          <p className="mb-3 font-medium text-ink">Linen Studio <span className="text-success">• Đã xác minh</span></p>
          <span className="rounded bg-neutral-soft px-2 py-1">Dữ liệu minh họa</span>
          <p className="mt-4"><a href="mailto:help@fashionai.local" className="hover:text-primary">Trung tâm trợ giúp ↗</a></p>
        </div>
      </aside>
      {open && <button aria-label="Đóng menu" onClick={onClose} className="merchant-sidebar-backdrop" />}
    </>
  );
}
