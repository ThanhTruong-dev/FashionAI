import { Link } from "react-router-dom";

export default function MerchantFooter({ spacing }) {
  return (
    <footer className={`${spacing} flex flex-wrap items-center justify-between gap-3 border-t border-divider py-4 text-[10px] text-muted`}>
      <span>© 2026 FashionAI Studio</span>
      <nav aria-label="Thông tin cuối trang" className="flex items-center gap-2">
        <Link to="/profile/merchant-registration" className="hover:text-primary hover:underline">Hợp đồng Studio</Link>
        <span>·</span>
        <Link to="/terms" className="hover:text-primary hover:underline">Điều khoản</Link>
        <span>·</span>
        <Link to="/privacy" className="hover:text-primary hover:underline">Quyền riêng tư</Link>
        <span>·</span>
        <span>Tiếng Việt</span>
      </nav>
    </footer>
  );
}
