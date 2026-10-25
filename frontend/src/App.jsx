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

export default function App() {
  return (
    <BrowserRouter>
      <AiQuotaProvider>
        <Routes>
          <Route path="/merchant" element={<MerchantLayout />}>
            <Route path="analytics" element={<MerchantAnalyticsPage />} />
            <Route path="campaigns" element={<MerchantCampaignsPage />} />
          </Route>
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<AdminDashboard />} />
            <Route path="accounts" element={<AdminAccountsPage />} />
            <Route path="*" element={<NotFound />} />
          </Route>
          <Route element={<UserLayout />}>
            <Route index element={<Home />} />
            <Route path="ai-stylist" element={<AIStylist />} />
            <Route path="ai-stylist/result" element={<AIStylistResult />} />
            {/* Thêm các trang user khác ở đây để dùng chung layout. */}
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AiQuotaProvider>
    </BrowserRouter>
  );
}
