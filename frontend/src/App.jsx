import { Routes, Route, Navigate } from "react-router-dom";
import UserLayout from "./layouts/UserLayout";
import Home from "./pages/user/Home";
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import VendorDashboard from "./pages/VendorDashboard";
import AiStylist from "./pages/user/AiStylist"; // <-- 1. Import file AI Stylist đã làm của bạn
import ProductCatalog from "./pages/ProductCatalog";
import SponsoredCampaigns from "./pages/SponsoredCampaigns";

export default function App() {
    return (
        <Routes>
            {/* Trang Đăng nhập */}
            <Route path="/" element={<Login />} />
            <Route path="/login" element={<Navigate to="/" />} />

            {/* Trang Đăng ký */}
            <Route path="/register" element={<Register />} />

            {/* Trang Studio Nhà Bán Hàng */}
            <Route path="/vendor/dashboard" element={<VendorDashboard />} />

            {/* Các trang dành cho User (Nằm trong UserLayout) */}
            <Route element={<UserLayout />}>
                <Route path="/home" element={<Home />} />
                
                {/* 2. Thêm Route cho AI Stylist tại đây */}
                <Route path="/ai-stylist" element={<AiStylist />} />
            </Route>

            <Route path="/vendor/products" element={<ProductCatalog />} /> {/* danh mục sản phẩm */}
            <Route path="/vendor/campaigns" element={<SponsoredCampaigns />} />  {/* chiến dịch tài trợ */}

        </Routes>
    );
}