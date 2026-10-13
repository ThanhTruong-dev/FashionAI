import { Link } from 'react-router-dom';

const currentYear = new Date().getFullYear();

export default function Footer() {
  return (
    <footer className="mx-auto flex w-full max-w-7xl items-center justify-between gap-5 px-10 py-8 text-xs text-[#827a7c] [&_p]:m-0 [&_nav]:flex [&_nav]:flex-wrap [&_nav]:items-center [&_nav]:gap-3 [&_a:hover]:text-[#69172d] max-[760px]:flex-col max-[760px]:items-start max-[760px]:gap-3 max-[760px]:px-5 max-[760px]:py-6">
      <p>© {currentYear} FashionAI • Thể hiện phong cách của bạn</p>
      <nav aria-label="Thông tin website">
        <Link to="/privacy">Quyền riêng tư</Link>
        <span aria-hidden="true">·</span>
        <Link to="/help">Trợ giúp</Link>
        <span aria-hidden="true">·</span>
        <span lang="vi">Tiếng Việt</span>
      </nav>
    </footer>
  );
}
