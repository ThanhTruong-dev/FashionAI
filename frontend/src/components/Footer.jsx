const currentYear = new Date().getFullYear();

export default function Footer() {
  return (
    <footer className="mx-auto flex w-full max-w-7xl flex-col items-start justify-between gap-3 px-5 py-6 text-xs text-muted md:flex-row md:items-center md:gap-5 md:px-10 md:py-8">
      <p>© {currentYear} FashionAI • Thể hiện phong cách của bạn</p>
      <nav
        className="flex flex-wrap items-center gap-3"
        aria-label="Thông tin website"
      >
        <span title="Trang quyền riêng tư chưa có trong bản demo.">
          Quyền riêng tư
        </span>
        <span aria-hidden="true">·</span>
        <span title="Trang trợ giúp chưa có trong bản demo.">
          Trợ giúp
        </span>
        <span aria-hidden="true">·</span>
        <span lang="vi">Tiếng Việt</span>
      </nav>
    </footer>
  );
}
