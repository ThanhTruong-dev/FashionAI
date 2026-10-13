import { Navigate, useLocation } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { useAiQuota } from "../../contexts/AiQuotaContext";
import Card from "../../components/common/Card";
import Button from "../../components/common/Button";
import Badge from "../../components/common/Badge";
import OutfitCard from "../../components/recommendation/OutfitCard";
import LoadingAnalysis from "../../components/recommendation/LoadingAnalysis";
import useGenerateRecommendations from "../../components/recommendation/useGenerateRecommendations";
import formatPrice from "../../utils/formatPrice";
import formatHeight from "../../utils/formatHeight";

export default function AIStylistResult() {
  const location = useLocation();
  const { quota } = useAiQuota();
  const { generate, loading, error } = useGenerateRecommendations();
  const result = location.state?.result;
  if (!result?.criteria || !result.outfits?.length)
    return <Navigate to="/ai-stylist" replace />;
  const { criteria, outfits } = result;
  return (
    <div className="mx-auto w-full max-w-7xl px-5 py-10 sm:px-8 lg:py-12">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-5">
        <div>
          <p className="mb-3 text-xs font-semibold tracking-wide text-primary">
            KẾT QUẢ CÁ NHÂN HÓA · MẪU
          </p>
          <h1 className="font-serif text-3xl leading-tight font-bold sm:text-4xl">
            {outfits.length} outfit, một phong cách của bạn
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            Dựa trên hồ sơ {formatHeight(criteria.height)} / {criteria.weight}kg
            · {criteria.style} · {criteria.occasion} ·{" "}
            {formatPrice(criteria.budgetMin).replace(" ₫", "")}–
            {formatPrice(criteria.budgetMax)}.
          </p>
        </div>
        <Button
          variant="outline"
          to="/ai-stylist"
          state={{ criteria }}
          disabled={loading}
        >
          Điều chỉnh tiêu chí
        </Button>
      </div>
      <Card className="mb-6 flex flex-wrap items-center justify-between gap-3 py-4">
        <p className="text-sm">
          <span className="text-success">✓</span> Đã tạo Top-{outfits.length} ·
          Đã sử dụng 1 lượt AI · Số dư sau tạo:{" "}
          {location.state.quotaAfter ?? quota} lượt
        </p>
        <Badge variant="primary">✦ {quota} lượt còn lại</Badge>
      </Card>
      {outfits.length < criteria.topN && (
        <p className="mb-5 text-xs text-muted" role="status">
          Bộ dữ liệu mẫu hiện có {outfits.length} outfit; đã hiển thị toàn bộ
          gợi ý.
        </p>
      )}
      <div className="grid items-stretch gap-5 md:grid-cols-2 xl:grid-cols-3">
        {outfits.map((outfit) => (
          <OutfitCard
            key={`${location.key}-${outfit.id}`}
            outfit={outfit}
            budgetMax={criteria.budgetMax}
          />
        ))}
      </div>
      <Card className="mt-8 flex flex-wrap items-center justify-between gap-5">
        <div>
          <h2 className="text-lg font-semibold">
            Bạn muốn thêm một hướng phối khác?
          </h2>
          <p className="mt-2 text-sm text-muted">
            Thử một cách phối mới với tiêu chí hiện tại. Mỗi lần tạo thành công
            dùng 1 lượt AI.
          </p>
        </div>
        <Button
          icon={<RefreshCw size={16} aria-hidden="true" />}
          onClick={() => generate(criteria)}
          loading={loading}
          disabled={quota === 0}
        >
          Tạo lại · 1 lượt AI
        </Button>
        {error && (
          <p className="w-full text-xs text-danger" role="alert">
            {error}
          </p>
        )}
        {quota === 0 && (
          <p className="w-full text-xs text-muted" role="status">
            Bạn đã hết lượt AI.
          </p>
        )}
      </Card>
      {loading && <LoadingAnalysis />}
    </div>
  );
}
