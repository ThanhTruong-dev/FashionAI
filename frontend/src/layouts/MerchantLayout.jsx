import { useState } from "react";
import { Outlet } from "react-router-dom";
import MerchantHeader from "../components/merchant/MerchantHeader";
import MerchantSidebar from "../components/merchant/MerchantSidebar";

export default function MerchantLayout() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="merchant-shell min-h-svh bg-cream font-sans text-ink">
      <MerchantHeader />
      <div className="merchant-shell__body">
        <MerchantSidebar open={menuOpen} onClose={() => setMenuOpen(false)} onToggle={() => setMenuOpen((open) => !open)} />
        <main className="merchant-shell__main">
          <div className="mx-auto max-w-[1280px]"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}
