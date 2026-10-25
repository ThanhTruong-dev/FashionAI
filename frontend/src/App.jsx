import { BrowserRouter, Routes, Route } from "react-router-dom";
import UserLayout from "./layouts/UserLayout";
import Home from "./pages/user/Home";
import NotFound from "./pages/NotFound";
import AdminLayout from "./layouts/AdminLayout";
import AdminDashboard from "./pages/admin/AdminDashboard";
import AiQuotaProvider from "./contexts/AiQuotaContext";
import AIStylist from "./pages/user/AIStylist";
import AIStylistResult from "./pages/user/AIStylistResult";
import Community from "./pages/user/Community";
import CreateOutfitPost from "./pages/user/CreateOutfitPost";
import OutfitPostDetail from "./pages/user/OutfitPostDetail";
import ContentModeration from "./pages/admin/ContentModeration";

export default function App() {
  return (
    <BrowserRouter>
      <AiQuotaProvider>
        <Routes>
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<AdminDashboard />} />
            <Route path="moderation" element={<ContentModeration />} />
            <Route path="*" element={<NotFound />} />
          </Route>
          <Route element={<UserLayout />}>
            <Route index element={<Home />} />
            <Route path="ai-stylist" element={<AIStylist />} />
            <Route path="ai-stylist/result" element={<AIStylistResult />} />
            <Route path="community" element={<Community />} />
            <Route path="community/create" element={<CreateOutfitPost />} />
            <Route path="community/:postId" element={<OutfitPostDetail />} />
            {/* Thêm các trang user khác ở đây để dùng chung layout. */}
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AiQuotaProvider>
    </BrowserRouter>
  );
}
