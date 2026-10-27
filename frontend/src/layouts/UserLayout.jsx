import { Outlet } from "react-router-dom";
import Header from "../components/Header";
import Footer from "../components/Footer";
import { CommunityProvider } from "../contexts/CommunityContext";

export default function UserLayout() {
  return (
    <div className="flex min-h-svh flex-col bg-cream font-sans text-sm text-ink">
      <a
        className="fixed -top-25 left-4 z-50 bg-white p-3 text-primary focus:top-3 focus-visible:outline-2 focus-visible:outline-primary"
        href="#page-content"
      >
        Đến nội dung chính
      </a>
      <Header />
      <main id="page-content" className="w-full flex-1" tabIndex={-1}>
        <CommunityProvider>
          <Outlet />
        </CommunityProvider>
      </main>
      <Footer />
    </div>
  );
}
