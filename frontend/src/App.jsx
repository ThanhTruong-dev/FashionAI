import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Routes, Route } from "react-router-dom";
import UserLayout from "./layouts/UserLayout";
import Home from "./pages/user/Home";
import NotFound from "./pages/NotFound";
import AdminLayout from "./layouts/AdminLayout";
import AdminDashboard from "./pages/admin/AdminDashboard";
import AdminAccountsPage from "./pages/admin/AdminAccountsPage";
import AiQuotaProvider from "./contexts/AiQuotaContext";
import AIStylist from "./pages/user/AIStylist";
import AIStylistResult from "./pages/user/AIStylistResult";
import MerchantLayout from "./layouts/MerchantLayout";
import MerchantCampaignsPage from "./pages/admin/MerchantCampaignsPage";
import MerchantAnalyticsPage from "./pages/merchant/MerchantAnalyticsPage";
import MerchantProductsPage from "./pages/merchant/MerchantProductsPage";
import MerchantInventoryPage from './pages/merchant/MerchantInventoryPage';
import MerchantDataPage from './pages/merchant/MerchantDataPage';
import CommunityCatalogPage from './pages/user/CommunityCatalogPage';
import CommunityLooksPage from './pages/user/CommunityLooksPage';
import CommunityPage from "./pages/user/CommunityPage";
import CommunityPostDetail from "./pages/user/CommunityPostDetail";
import CommunityCreatePost from "./pages/user/CommunityCreatePost";
import AdminModerationPage from "./pages/admin/AdminModerationPage";
import AuthLayout from "./layouts/AuthLayout";
import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";
import ResetPasswordPage from "./pages/auth/ResetPasswordPage";
import VipPlansPage from "./pages/user/VipPlansPage";
import VipCheckoutPage from "./pages/user/VipCheckoutPage";
import { AuthProvider } from "./contexts/AuthContext";
import RequireRole from "./components/auth/RequireRole";

const UserProfilePage = lazy(() => import("./pages/user/UserProfilePage"));
const AdminMasterDataPage = lazy(() => import("./pages/admin/AdminMasterDataPage"));
const AdminFinancialAnalyticsPage = lazy(() => import("./pages/admin/AdminFinancialAnalyticsPage"));

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AiQuotaProvider>
          <Routes>
          {/* Auth routes */}
          <Route element={<AuthLayout />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
          </Route>

          <Route element={<MerchantLayout />}>
            <Route path="/merchant/products" element={<MerchantProductsPage />} />
            <Route path="/merchant/inventory" element={<MerchantInventoryPage />} />
            <Route path="/merchant/data" element={<MerchantDataPage />} />
          </Route>
          <Route path="/merchant" element={<RequireRole role="merchant"><MerchantLayout /></RequireRole>}>
            <Route index element={<Navigate to="analytics" replace />} />
            <Route path="analytics" element={<MerchantAnalyticsPage />} />
            <Route path="campaigns" element={<MerchantCampaignsPage />} />
          </Route>
          <Route path="/admin" element={<RequireRole role="admin"><AdminLayout /></RequireRole>}>
            <Route index element={<AdminDashboard />} />
            <Route path="accounts" element={<AdminAccountsPage />} />
            <Route path="moderation" element={<AdminModerationPage />} />
            <Route path="financial-analytics" element={<Suspense fallback={<p className="px-4 py-8 text-xs text-muted">Đang tải báo cáo tài chính…</p>}><AdminFinancialAnalyticsPage /></Suspense>} />
            <Route path="master-data" element={<Suspense fallback={<p className="px-4 py-8 text-xs text-muted">Đang tải dữ liệu nền…</p>}><AdminMasterDataPage /></Suspense>} />
            <Route path="*" element={<NotFound />} />
          </Route>
          <Route element={<UserLayout />}>
            <Route index element={<Home />} />
            <Route path="vip" element={<VipPlansPage />} />
            <Route path="vip/checkout" element={<VipCheckoutPage />} />
            <Route path="ai-stylist" element={<AIStylist />} />
            <Route path="ai-stylist/result" element={<AIStylistResult />} />
            <Route path="community" element={<CommunityPage />} />
            <Route path="community/create" element={<CommunityCreatePost />} />
            <Route path="community/catalog" element={<CommunityCatalogPage />} />
            <Route path="community/looks" element={<CommunityLooksPage />} />
            <Route path="community/:postId" element={<CommunityPostDetail />} />
            <Route path="profile" element={<Suspense fallback={<p className="mx-auto max-w-6xl px-5 py-12 text-sm text-muted">Đang tải tài khoản…</p>}><UserProfilePage /></Suspense>} />
            <Route path="*" element={<NotFound />} />
          </Route>
          </Routes>
        </AiQuotaProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
