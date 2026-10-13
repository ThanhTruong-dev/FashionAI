import { Link, NavLink } from 'react-router-dom';

export default function Navbar() {
  return (
    <header className="border-b border-[#ece6e7] bg-white">
      <div className="mx-auto flex min-h-18 max-w-[1440px] items-center gap-9 px-8 py-4 max-[760px]:flex-wrap max-[760px]:gap-4 max-[760px]:px-5 max-[760px]:py-3.5 max-[380px]:gap-2.5 max-[380px]:px-3">
        <Link to="/" className="inline-flex items-center gap-1.5 whitespace-nowrap font-[Georgia,serif] text-2xl font-bold max-[760px]:text-[22px] [&_span]:text-[27px] [&_span]:text-[#69172d]" aria-label="FashionAI — Trang chủ">
          FashionAI<span aria-hidden="true">✦</span>
        </Link>
        <nav className="flex items-center gap-7 [&_a]:whitespace-nowrap [&_a]:py-2 [&_a.active]:font-bold [&_a.active]:text-[#69172d] [&_a:hover]:text-[#69172d] max-[760px]:order-3 max-[760px]:w-full max-[760px]:gap-6 max-[760px]:text-[13px]" aria-label="Điều hướng chính">
          <NavLink to="/" end>Khám phá</NavLink>
          <NavLink to="/ai-stylist">AI Stylist</NavLink>
          <NavLink to="/community">Cộng đồng</NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-[22px] max-[760px]:gap-3 max-[380px]:gap-1.5">
          <span className="whitespace-nowrap rounded-[5px] bg-[#f7eaed] px-2.5 py-1.5 text-xs font-bold text-[#69172d] max-[380px]:px-1.5 max-[380px]:py-[5px] max-[380px]:text-[10px]">✦ 12 lượt AI</span>
          <details className="relative [&_summary]:cursor-pointer [&_summary]:list-none [&_summary]:p-1.5 [&_summary:focus-visible]:outline-2 [&_summary:focus-visible]:outline-[#69172d] [&_summary:focus-visible]:outline-offset-4">
            <summary aria-label="Thông báo">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9Z" />
                <path d="M10 21h4" />
              </svg>
            </summary>
            <div className="absolute top-[calc(100%+12px)] right-0 z-20 w-[230px] rounded-lg border border-[#ece6e7] bg-white p-5 text-[#73696b] shadow-[0_8px_24px_#29131b12]">Chưa có thông báo mới.</div>
          </details>
          <Link to="/login" className="flex items-center gap-3 whitespace-nowrap max-[760px]:[&>span:last-child]:hidden" aria-label="Đăng nhập tài khoản">
            <span className="grid size-[30px] place-items-center rounded-full border-2 border-white bg-[#e4e1d9] font-[Georgia,serif] text-[#655548] outline outline-[#e8e3e2]" aria-hidden="true">M</span>
            <span>Minh Anh</span>
          </Link>
        </div>
      </div>
    </header>
  );
}
