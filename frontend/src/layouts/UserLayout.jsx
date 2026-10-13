import { Outlet } from 'react-router-dom';
import Navbar from '../components/Navbar';
import Footer from '../components/Footer';

export default function UserLayout() {
  return (
    <div className="flex min-h-svh flex-col bg-[#fbf8f8] font-[Arial,sans-serif] text-sm text-[#292525] [&_a:focus-visible]:outline-2 [&_a:focus-visible]:outline-[#69172d] [&_a:focus-visible]:outline-offset-4">
      <a className="fixed -top-25 left-4 z-50 bg-white p-3 focus:top-3" href="#page-content">Đến nội dung chính</a>
      <Navbar />
      <main id="page-content" className="w-full flex-1" tabIndex={-1}>
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
