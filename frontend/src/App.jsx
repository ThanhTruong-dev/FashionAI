import { BrowserRouter, Routes, Route } from "react-router-dom";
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
import CommunityPage from "./pages/user/CommunityPage";
import CommunityPostDetail from "./pages/user/CommunityPostDetail";
import CommunityCreatePost from "./pages/user/CommunityCreatePost";
import AdminModerationPage from "./pages/admin/AdminModerationPage";

export default function App() {
  return (
    <BrowserRouter>
      <AiQuotaProvider>
        <Routes>
          <Route path="/merchant" element={<MerchantLayout />}>
            <Route path="analytics" element={<MerchantAnalyticsPage />} />
            <Route path="products" element={<MerchantProductsPage />} />
            <Route path="campaigns" element={<MerchantCampaignsPage />} />
          </Route>
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<AdminDashboard />} />
            <Route path="accounts" element={<AdminAccountsPage />} />
            <Route path="moderation" element={<AdminModerationPage />} />
            <Route path="*" element={<NotFound />} />
          </Route>
          <Route element={<UserLayout />}>
            <Route index element={<Home />} />
            <Route path="ai-stylist" element={<AIStylist />} />
            <Route path="ai-stylist/result" element={<AIStylistResult />} />
            <Route path="community" element={<CommunityPage />} />
            <Route path="community/create" element={<CommunityCreatePost />} />
            <Route path="community/:postId" element={<CommunityPostDetail />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AiQuotaProvider>
    </BrowserRouter>
  );
}
