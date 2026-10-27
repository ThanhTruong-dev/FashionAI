import { Outlet } from "react-router-dom";
import Header from "../components/Header";
import Footer from "../components/Footer";

export default function UserLayout() {
    return (
        <div className="flex min-h-screen flex-col bg-white font-sans text-sm text-gray-900">
            {/* Nút hỗ trợ phím Tab cho người khuyết tật */}
            <a
                className="fixed -top-24 left-4 z-50 bg-white p-3 text-rose-600 focus:top-3 focus-visible:outline-2 focus-visible:outline-rose-600 transition-all"
                href="#page-content"
            >
                Đến nội dung chính
      </a>

            {/* Thanh Header dùng chung */}
            <Header />

            {/* Nội dung thay đổi động tùy theo URL (/home, /ai-stylist, v.v.) */}
            <main id="page-content" className="w-full flex-1" tabIndex={-1}>
                <Outlet />
            </main>

            {/* Chân trang dùng chung */}
            <Footer />
        </div>
    );
}