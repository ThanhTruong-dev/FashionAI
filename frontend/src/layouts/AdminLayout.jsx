import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import AdminIcon from '../components/admin/AdminIcon';
import { useAuth } from '../hooks/useAuth';
import MerchantSupportBell from '../components/common/MerchantSupportBell';

const navigation = [
  ['/admin', 'grid', 'Tổng quan'],
  ['/admin/accounts', 'users', 'Người dùng & nhà bán hàng'],
  ['/admin/moderation', 'shield', 'Kiểm duyệt nội dung'],
  ['/admin/financial-analytics', 'chart', 'Phân tích tài chính'],
  ['/admin/product-trends', 'sparkles', 'Xu hướng sản phẩm AI'],
  ['/admin/merchant-feedback', 'users', 'Phản hồi nhà bán hàng'],
  ['/admin/master-data', 'database', 'Master Data'],
];

export default function AdminLayout() {
  const { session, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="min-h-svh overflow-x-clip bg-[#fbf8f7] font-[Arial,sans-serif] text-[13px] leading-[1.55] text-[#252424] [&_a:focus-visible]:outline-2 [&_a:focus-visible]:outline-[#68182c] [&_a:focus-visible]:outline-offset-3 [&_summary:focus-visible]:outline-2 [&_summary:focus-visible]:outline-[#68182c] [&_select:focus-visible]:outline-2 [&_select:focus-visible]:outline-[#68182c]">
      <a className="fixed -top-25 left-4 z-30 bg-white p-3 focus:top-2.5" href="#admin-content">Đến nội dung chính</a>
      <header className="sticky top-0 z-40 flex min-h-[68px] items-center gap-8 border-b border-white/12 bg-gradient-to-r from-[#3f0b19] via-[#64172b] to-[#4a0f20] px-7 py-4 text-[#faf7f2] shadow-[0_6px_20px_rgba(38,6,15,0.2)] max-[700px]:flex-wrap max-[700px]:gap-3 max-[700px]:px-[18px] max-[700px]:py-3.5">
        <Link className="whitespace-nowrap font-[Georgia,serif] text-[22px] font-bold text-[#faf7f2] [&_span]:text-[#e7d2b8]" to="/">FashionAI <span>✦</span></Link>
        <span className="rounded-full border border-[#e7d2b8]/40 bg-white/10 px-3 py-1 text-[10px] font-bold tracking-wider text-[#f5ebed] max-[700px]:text-[8px]">
          {session?.isSuperAdmin ? 'SUPER ADMIN' : 'QUẢN TRỊ HỆ THỐNG'}
        </span>
        <div className="ml-auto flex items-center gap-4 text-xs max-[700px]:gap-2 max-[700px]:[&>span:last-child]:hidden">
          <MerchantSupportBell dark />
          <span className="grid size-[30px] place-items-center rounded-full border border-[#e7d2b8]/50 bg-white/15 font-[Georgia,serif] text-[#faf7f2]" aria-hidden="true">
            {session?.name ? session.name.charAt(0).toUpperCase() : 'A'}
          </span>
          <span className="font-medium text-[#faf7f2]">{session?.name || 'Quản trị viên'}</span>
          <button type="button" onClick={handleLogout} className="rounded-full border border-white/25 px-3 py-1 text-[10px] font-medium text-[#faf7f2] transition hover:border-[#e7d2b8] hover:bg-white/15">
            Đăng xuất
          </button>
        </div>
      </header>
      <div className="grid min-h-[calc(100svh-68px)] grid-cols-[186px_minmax(0,1fr)] max-[1000px]:grid-cols-[164px_minmax(0,1fr)] max-[700px]:flex max-[700px]:flex-col">
        <aside className="border-r border-[#e8e2df] bg-white px-3 py-[26px] [&_nav]:grid [&_nav]:gap-2.5 [&_nav_a]:flex [&_nav_a]:items-start [&_nav_a]:gap-2.5 [&_nav_a]:rounded-[5px] [&_nav_a]:p-2.5 [&_nav_a]:text-[11px] [&_nav_svg]:shrink-0 [&_nav_a.active]:bg-[#f5ebed] [&_nav_a.active]:font-bold [&_nav_a.active]:text-[#68182c] [&_nav_a:hover]:bg-[#faf5f6] max-[700px]:border-r-0 max-[700px]:border-b max-[700px]:p-3 max-[700px]:[&_nav]:flex max-[700px]:[&_nav]:gap-1.5 max-[700px]:[&_nav]:overflow-x-auto max-[700px]:[&_nav_a]:items-center max-[700px]:[&_nav_a]:whitespace-nowrap">
          <p className="mb-2.5 text-[10px] text-[#807977] max-[700px]:hidden">VẬN HÀNH NỀN TẢNG</p>
          <nav aria-label="Điều hướng quản trị">
            {navigation.map(([to, icon, label]) => <NavLink key={label} to={to} end={to === '/admin'}><AdminIcon name={icon} /><span>{label}</span></NavLink>)}
          </nav>
          <div className="mt-[18px] border-t border-[#e8e2df] pt-2.5 text-[10px] text-[#827a78] [&_p]:mb-2 [&_details]:mt-3 [&_summary]:cursor-pointer [&_summary]:list-none max-[700px]:hidden">
            <p>Quyền quản trị • Nội bộ</p>
            <span className="inline-block whitespace-nowrap rounded-[5px] px-2 py-1 text-[10px] font-semibold bg-[#f5ebed] text-[#68182c]">Hệ thống trực tiếp</span>
          </div>
        </aside>
        <div className="flex min-w-0 flex-col [&_main]:flex-1 [&_main]:px-[26px] [&_main]:py-7 max-[1000px]:[&_main]:px-[18px] max-[1000px]:[&_main]:py-6 min-[1500px]:[&_main]:mx-auto min-[1500px]:[&_main]:w-full min-[1500px]:[&_main]:max-w-[1300px]">
          <main id="admin-content" tabIndex={-1}><Outlet /></main>
          <footer className="flex justify-between gap-5 px-[26px] pt-3.5 pb-[30px] text-[10px] text-[#807977] [&>div]:flex [&>div]:items-start [&>div]:gap-2.5 [&_details]:relative [&_summary]:cursor-pointer [&_summary]:list-none [&_details_p]:absolute [&_details_p]:right-0 [&_details_p]:bottom-6 [&_details_p]:w-50 [&_details_p]:rounded-md [&_details_p]:border [&_details_p]:border-[#e8e2df] [&_details_p]:bg-white [&_details_p]:p-3 max-[700px]:flex-col max-[700px]:px-[18px] min-[1500px]:mx-auto min-[1500px]:w-full min-[1500px]:max-w-[1300px]">
            <p>© 2026 FashionAI • Quản trị hệ thống</p>
            <div><span>Tiếng Việt</span></div>
          </footer>
        </div>
      </div>
    </div>
  );
}
