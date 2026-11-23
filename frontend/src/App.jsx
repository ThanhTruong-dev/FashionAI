import RequireAuth from "./components/auth/RequireAuth";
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
import MerchantEnrollmentPage from "./pages/user/MerchantEnrollmentPage";
import LegalDocumentPage from "./pages/user/LegalDocumentPage";
import MerchantFeedbackPage from "./pages/merchant/MerchantFeedbackPage";
import CommunityPage from "./pages/user/CommunityPage";
import CommunityPostDetail from "./pages/user/CommunityPostDetail";
import CommunityCreatePost from "./pages/user/CommunityCreatePost";
import CommunityCreatorProfilePage from "./pages/user/CommunityCreatorProfilePage";
import AdminModerationPage from "./pages/admin/AdminModerationPage";
import AuthLayout from "./layouts/AuthLayout";
import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";
import ResetPasswordPage from "./pages/auth/ResetPasswordPage";
import VipPlansPage from "./pages/user/VipPlansPage";
import VipCheckoutPage from "./pages/user/VipCheckoutPage";
import { AuthProvider } from "./contexts/AuthContext";
import RequireRole from "./components/auth/RequireRole";
import ErrorBoundary from "./components/common/ErrorBoundary";

const UserProfilePage = lazy(() => import("./pages/user/UserProfilePage"));
const AdminMasterDataPage = lazy(() => import("./pages/admin/AdminMasterDataPage"));
const AdminFinancialAnalyticsPage = lazy(() => import("./pages/admin/AdminFinancialAnalyticsPage"));
const AdminProductTrendsPage = lazy(() => import("./pages/admin/AdminProductTrendsPage"));

export default function App() {
  return (
    <ErrorBoundary>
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

            <Route path="/merchant" element={<RequireRole role="merchant"><MerchantLayout /></RequireRole>}>
              <Route index element={<Navigate to="analytics" replace />} />
              <Route path="analytics" element={<MerchantAnalyticsPage />} />
              <Route path="data" element={<Navigate to="/merchant/products" replace />} />
              <Route path="inventory" element={<Navigate to="/merchant/products" replace />} />
              <Route path="products" element={<MerchantProductsPage />} />
              <Route path="campaigns" element={<MerchantCampaignsPage />} />
              <Route path="feedback" element={<MerchantFeedbackPage />} />
            </Route>
            <Route path="/admin" element={<RequireRole role="admin"><AdminLayout /></RequireRole>}>
              <Route index element={<AdminDashboard />} />
              <Route path="accounts" element={<AdminAccountsPage />} />
              <Route path="merchant-feedback" element={<MerchantFeedbackPage admin />} />
              <Route path="moderation" element={<AdminModerationPage />} />
              <Route path="financial-analytics" element={<Suspense fallback={<p className="px-4 py-8 text-xs text-muted">Đang tải báo cáo tài chính…</p>}><AdminFinancialAnalyticsPage /></Suspense>} />
              <Route path="product-trends" element={<Suspense fallback={<p className="px-4 py-8 text-xs text-muted">Đang tải phân tích xu hướng AI…</p>}><AdminProductTrendsPage /></Suspense>} />
              <Route path="master-data" element={<Suspense fallback={<p className="px-4 py-8 text-xs text-muted">Đang tải dữ liệu nền…</p>}><AdminMasterDataPage /></Suspense>} />
              <Route path="*" element={<NotFound />} />
            </Route>
            <Route element={<UserLayout />}>
              <Route index element={<Home />} />
              <Route path="terms" element={<LegalDocumentPage type="terms" />} />
              <Route path="privacy" element={<LegalDocumentPage type="privacy" />} />
              <Route path="profile/merchant-registration" element={<RequireAuth><MerchantEnrollmentPage /></RequireAuth>} />
              <Route path="vip" element={<RequireAuth><VipPlansPage /></RequireAuth>} />
              <Route path="vip/checkout" element={<RequireAuth><VipCheckoutPage /></RequireAuth>} />
              <Route path="ai-stylist" element={<RequireAuth><AIStylist /></RequireAuth>} />
              <Route path="ai-stylist/result" element={<RequireAuth><AIStylistResult /></RequireAuth>} />
              <Route path="community" element={<RequireAuth><CommunityPage /></RequireAuth>} />
              <Route path="community/create" element={<RequireAuth><CommunityCreatePost /></RequireAuth>} />
              <Route path="community/:postId" element={<RequireAuth><CommunityPostDetail /></RequireAuth>} />
              <Route path="profile/:creatorId" element={<RequireAuth><CommunityCreatorProfilePage /></RequireAuth>} />
              <Route path="profile" element={<Suspense fallback={<p className="mx-auto max-w-6xl px-5 py-12 text-sm text-muted">Đang tải tài khoản…</p>}><RequireAuth><UserProfilePage /></RequireAuth></Suspense>} />
              <Route path="*" element={<NotFound />} />
            </Route>
            </Routes>
          </AiQuotaProvider>
        </AuthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
