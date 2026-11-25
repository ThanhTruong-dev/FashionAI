import { useEffect, useState } from "react";
import { Link, Outlet } from "react-router-dom";
import { AlertTriangle, Clock3 } from "lucide-react";
import MerchantHeader from "../components/merchant/MerchantHeader";
import MerchantSidebar from "../components/merchant/MerchantSidebar";
import { getMerchantEnrollment } from "../services/onboardingService";

const APPROVED_MERCHANT_STATUSES = new Set(["verified", "active"]);

function getPendingBannerCopy(status) {
  if (status === "needs_more_info") {
    return {
      title: "Hồ sơ nhà bán hàng cần bổ sung thông tin",
      detail: "Admin đã yêu cầu bổ sung thông tin xác minh. Trong thời gian này, bạn chưa thể thêm/chỉnh sửa sản phẩm, tạo chiến dịch quảng cáo hay gắn thẻ sản phẩm của shop trên Cộng đồng.",
      tone: "border-orange-300 bg-orange-50 text-orange-950",
      iconClass: "text-orange-600",
    };
  }
  if (status === "rejected") {
    return {
      title: "Hồ sơ nhà bán hàng đang bị hạn chế",
      detail: "Hồ sơ cửa hàng hiện không được phê duyệt hoạt động. Vui lòng liên hệ quản trị viên qua mục Phản hồi nhà bán hàng để được hỗ trợ.",
      tone: "border-red-300 bg-red-50 text-red-950",
      iconClass: "text-red-600",
    };
  }
  return {
    title: "Hồ sơ nhà bán hàng đang chờ Admin xét duyệt",
    detail: "Bạn chưa thể thêm/chỉnh sửa sản phẩm, tạo chiến dịch quảng cáo hay gắn thẻ sản phẩm của cửa hàng trên Cộng đồng cho đến khi Admin phê duyệt.",
    tone: "border-amber-300 bg-amber-50 text-amber-950",
    iconClass: "text-amber-600",
  };
}

export default function MerchantLayout() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [enrollment, setEnrollment] = useState({
    loaded: false,
    merchantStatus: null,
    shopName: "",
  });

  useEffect(() => {
    const controller = new AbortController();
    getMerchantEnrollment(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setEnrollment({
          loaded: true,
          merchantStatus: String(data?.merchantStatus || "").trim().toLowerCase() || null,
          shopName: data?.shopName || "",
        });
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setEnrollment((current) => ({ ...current, loaded: true }));
        }
      });
    return () => controller.abort();
  }, []);

  const isMerchantApproved = !enrollment.loaded
    ? true
    : APPROVED_MERCHANT_STATUSES.has(enrollment.merchantStatus);
  const bannerCopy = !isMerchantApproved ? getPendingBannerCopy(enrollment.merchantStatus) : null;

  return (
    <div className="merchant-shell min-h-svh overflow-x-clip bg-cream font-sans text-ink">
      <MerchantHeader />
      <div className="merchant-shell__body">
        <MerchantSidebar open={menuOpen} onClose={() => setMenuOpen(false)} onToggle={() => setMenuOpen((open) => !open)} />
        <main className="merchant-shell__main">
          <div className="mx-auto min-w-0 max-w-[1280px]">
            {bannerCopy && (
              <div
                role="status"
                className={`mb-5 flex flex-wrap items-start justify-between gap-3 rounded-xl border px-4 py-3.5 shadow-xs ${bannerCopy.tone}`}
              >
                <div className="flex items-start gap-2.5">
                  {enrollment.merchantStatus === "pending" ? (
                    <Clock3 className={`mt-0.5 size-5 shrink-0 ${bannerCopy.iconClass}`} aria-hidden="true" />
                  ) : (
                    <AlertTriangle className={`mt-0.5 size-5 shrink-0 ${bannerCopy.iconClass}`} aria-hidden="true" />
                  )}
                  <div>
                    <p className="text-xs font-bold sm:text-sm">
                      {bannerCopy.title}{enrollment.shopName ? ` · ${enrollment.shopName}` : ""}
                    </p>
                    <p className="mt-1 text-xs leading-relaxed opacity-90">{bannerCopy.detail}</p>
                  </div>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-2 text-xs font-semibold">
                  <Link
                    to="/merchant/feedback"
                    className="rounded-md bg-white/90 px-3 py-1.5 text-ink shadow-2xs ring-1 ring-black/10 hover:bg-white"
                  >
                    Gửi phản hồi cho Admin
                  </Link>
                  <Link
                    to="/profile/merchant-registration"
                    className="rounded-md px-2.5 py-1.5 underline hover:opacity-80"
                  >
                    Xem hồ sơ
                  </Link>
                </div>
              </div>
            )}
            <Outlet
              context={{
                merchantStatus: enrollment.merchantStatus,
                shopName: enrollment.shopName,
                isMerchantApproved,
                merchantStatusLoaded: enrollment.loaded,
              }}
            />
          </div>
        </main>
      </div>
    </div>
  );
}
