import RequireAuth from "./components/auth/RequireAuth";
import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Routes, Route } from "react-router-dom";
import UserLayout from "./layouts/UserLayout";
import Home from "./pages/user/Home";
import NotFound from "./pages/NotFound";
import AdminLayout from "./layouts/AdminLayout";
import AiQuotaProvider from "./contexts/AiQuotaContext";
import MerchantLayout from "./layouts/MerchantLayout";
import AuthLayout from "./layouts/AuthLayout";
import { AuthProvider } from "./contexts/AuthContext";
import RequireRole from "./components/auth/RequireRole";
import ErrorBoundary from "./components/common/ErrorBoundary";

const LoginPage = lazy(() => import("./pages/auth/LoginPage"));
const RegisterPage = lazy(() => import("./pages/auth/RegisterPage"));
const ResetPasswordPage = lazy(() => import("./pages/auth/ResetPasswordPage"));
const AIStylist = lazy(() => import("./pages/user/AIStylist"));
const AIStylistResult = lazy(() => import("./pages/user/AIStylistResult"));
const MerchantEnrollmentPage = lazy(() => import("./pages/user/MerchantEnrollmentPage"));
const LegalDocumentPage = lazy(() => import("./pages/user/LegalDocumentPage"));
const CommunityPage = lazy(() => import("./pages/user/CommunityPage"));
const CommunityPostDetail = lazy(() => import("./pages/user/CommunityPostDetail"));
const CommunityCreatePost = lazy(() => import("./pages/user/CommunityCreatePost"));
const CommunityCreatorProfilePage = lazy(() => import("./pages/user/CommunityCreatorProfilePage"));
const ProductCatalogPage = lazy(() => import("./pages/user/ProductCatalogPage"));
const PublicShopPage = lazy(() => import("./pages/user/PublicShopPage"));
const MerchantLookbookPage = lazy(() => import("./pages/merchant/MerchantLookbookPage"));
const VipPlansPage = lazy(() => import("./pages/user/VipPlansPage"));
const VipCheckoutPage = lazy(() => import("./pages/user/VipCheckoutPage"));
const UserProfilePage = lazy(() => import("./pages/user/UserProfilePage"));
const MerchantCampaignsPage = lazy(() => import("./pages/admin/MerchantCampaignsPage"));
const MerchantAnalyticsPage = lazy(() => import("./pages/merchant/MerchantAnalyticsPage"));
const MerchantProductsPage = lazy(() => import("./pages/merchant/MerchantProductsPage"));
const MerchantFeedbackPage = lazy(() => import("./pages/merchant/MerchantFeedbackPage"));
const AdminDashboard = lazy(() => import("./pages/admin/AdminDashboard"));
const AdminAccountsPage = lazy(() => import("./pages/admin/AdminAccountsPage"));
const AdminModerationPage = lazy(() => import("./pages/admin/AdminModerationPage"));
const AdminMasterDataPage = lazy(() => import("./pages/admin/AdminMasterDataPage"));
const AdminFinancialAnalyticsPage = lazy(() => import("./pages/admin/AdminFinancialAnalyticsPage"));
const AdminProductTrendsPage = lazy(() => import("./pages/admin/AdminProductTrendsPage"));

const PageFallback = <p className="mx-auto max-w-6xl px-5 py-12 text-sm text-muted">Đang tải trang…</p>;

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AuthProvider>
          <AiQuotaProvider>
            <Suspense fallback={PageFallback}>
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
                <Route path="lookbook" element={<MerchantLookbookPage />} />
                <Route path="campaigns" element={<MerchantCampaignsPage />} />
                <Route path="feedback" element={<MerchantFeedbackPage />} />
              </Route>
              <Route path="/admin" element={<RequireRole role="admin"><AdminLayout /></RequireRole>}>
                <Route index element={<AdminDashboard />} />
                <Route path="accounts" element={<AdminAccountsPage />} />
                <Route path="merchant-feedback" element={<MerchantFeedbackPage admin />} />
                <Route path="moderation" element={<AdminModerationPage />} />
                <Route path="financial-analytics" element={<AdminFinancialAnalyticsPage />} />
                <Route path="product-trends" element={<AdminProductTrendsPage />} />
                <Route path="master-data" element={<AdminMasterDataPage />} />
                <Route path="*" element={<NotFound />} />
              </Route>
              <Route element={<UserLayout />}>
                <Route index element={<Home />} />
                <Route path="catalog" element={<ProductCatalogPage />} />
                <Route path="shops/:ownerId" element={<PublicShopPage />} />
                <Route path="terms" element={<LegalDocumentPage type="terms" />} />
                <Route path="privacy" element={<LegalDocumentPage type="privacy" />} />
                <Route path="profile/merchant-registration/support" element={<RequireAuth><MerchantFeedbackPage /></RequireAuth>} />
                <Route path="profile/merchant-registration" element={<RequireAuth><MerchantEnrollmentPage /></RequireAuth>} />
                <Route path="vip" element={<RequireAuth><VipPlansPage /></RequireAuth>} />
                <Route path="vip/checkout" element={<RequireAuth><VipCheckoutPage /></RequireAuth>} />
                <Route path="ai-stylist" element={<RequireAuth><AIStylist /></RequireAuth>} />
                <Route path="ai-stylist/result" element={<RequireAuth><AIStylistResult /></RequireAuth>} />
                <Route path="community" element={<RequireAuth><CommunityPage /></RequireAuth>} />
                <Route path="community/create" element={<RequireAuth><CommunityCreatePost /></RequireAuth>} />
                <Route path="community/:postId" element={<RequireAuth><CommunityPostDetail /></RequireAuth>} />
                <Route path="profile/:creatorId" element={<RequireAuth><CommunityCreatorProfilePage /></RequireAuth>} />
                <Route path="profile" element={<RequireAuth><UserProfilePage /></RequireAuth>} />
                <Route path="*" element={<NotFound />} />
              </Route>
              </Routes>
            </Suspense>
          </AiQuotaProvider>
        </AuthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
