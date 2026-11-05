export default function MerchantFooter({ spacing }) {
  return (
    <footer className={`${spacing} flex flex-wrap items-center justify-between gap-3 border-t border-divider py-4 text-[9px] text-muted`}>
      <span>© 2026 FashionAI • Thiết kế giao diện minh họa</span>
      <nav aria-label="Thông tin cuối trang" className="flex items-center gap-2"><span>Quyền riêng tư</span><span>·</span><span>Trợ giúp</span><span>·</span><span>Tiếng Việt</span></nav>
    </footer>
  );
}
