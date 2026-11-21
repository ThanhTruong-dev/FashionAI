import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  RefreshCw,
  Ruler,
  Sparkles,
} from "lucide-react";
import { useAiQuota } from "../../contexts/AiQuotaContext";
import Card from "../../components/common/Card";
import Button from "../../components/common/Button";
import Badge from "../../components/common/Badge";
import OutfitCard from "../../components/recommendation/OutfitCard";
import TryOn3DModal from "../../components/recommendation/TryOn3DModal";
import LoadingAnalysis from "../../components/recommendation/LoadingAnalysis";
import useGenerateRecommendations from "../../components/recommendation/useGenerateRecommendations";
import formatPrice from "../../utils/formatPrice";
import formatHeight from "../../utils/formatHeight";
import { recordRecommendationEvent } from "../../services/feedbackService";

const SHAPE_NAMES = {
  hourglass: "Đồng hồ cát (Hourglass)",
  pear: "Quả lê (Pear)",
  apple: "Quả táo (Apple)",
  rectangle: "Thước kẻ / Chữ nhật (Rectangle)",
  inverted_triangle: "Tam giác ngược (Inverted Triangle)",
  unknown: "Chưa xác định rõ dáng",
};

const METHOD_LABELS = {
  hybrid_fusion: "Hai phương pháp đồng thuận (Ảnh + Số đo)",
  measurements_rule: "Số đo 3 vòng (Người dùng cung cấp)",
  image_resnet18: "Thị giác máy tính (ResNet18 RGB)",
  none: "Dựa trên hồ sơ thời trang cơ bản",
};

export default function AIStylistResult() {
  const location = useLocation();
  const { quota } = useAiQuota();
  const { generate, loading, error } = useGenerateRecommendations();
  const [tryOn3DOutfit, setTryOn3DOutfit] = useState(null);

  const result = location.state?.result;

  // Ghi nhận sự kiện impression toàn bộ phiên gợi ý
  useEffect(() => {
    if (result?.runId) {
      recordRecommendationEvent({
        runId: result.runId,
        eventType: "impression",
      });
    }
  }, [result?.runId]);

  if (!result?.criteria || !result.outfits?.length)
    return <Navigate to="/ai-stylist" replace />;

  const { criteria, outfits, analysis, isMock, engineVersion } = result;

  const shapeKey = analysis?.predicted_shape?.toLowerCase();
  const shapeTitle = SHAPE_NAMES[shapeKey] || analysis?.predicted_shape || "Chưa xác định";
  const isUnknown = !shapeKey || shapeKey === "unknown";

  const displayWarnings = [...(analysis?.warnings || [])];
  if (
    analysis?.analysis_method === "image_resnet18" &&
    !displayWarnings.some((w) => w.includes("chưa cung cấp số đo"))
  ) {
    displayWarnings.unshift(
      "Bạn chưa cung cấp số đo cơ thể. AI vẫn có thể phân tích dựa trên hình ảnh, tuy nhiên kết quả chỉ mang tính tham khảo và có thể chưa phản ánh chính xác hoàn toàn dáng người thực tế."
    );
  }

  return (
    <div className="mx-auto w-full max-w-7xl px-5 py-10 sm:px-8 lg:py-12">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-5">
        <div>
          <div className="mb-2 flex items-center gap-2">
            <span className="text-xs font-semibold tracking-wide text-primary">
              PERSONAL STYLE INTELLIGENCE
            </span>
            {isMock ? (
              <Badge variant="neutral">Dữ liệu mẫu (Mock)</Badge>
            ) : (
              <Badge variant="primary" className="bg-emerald-50 text-emerald-700 border-emerald-200">
                ✦ Kết nối AI thật
              </Badge>
            )}
            {!isMock && engineVersion && (
              <Badge variant="primary" className="bg-blue-50 text-blue-700 border-blue-200">
                {engineVersion}
              </Badge>
            )}
          </div>
          <h1 className="font-serif text-3xl leading-tight font-bold sm:text-4xl">
            {outfits.length} outfit gợi ý dành riêng cho bạn
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            Dựa trên hồ sơ {criteria.height && criteria.weight ? `${formatHeight(criteria.height)} / ${criteria.weight}kg` : "chưa có chiều cao/cân nặng"}
            · {criteria.style || "chưa chọn phong cách"} · {criteria.occasion || "chưa chọn dịp dùng"} ·{" "}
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

      {result.historyWarning && <p role="alert" className="mb-4 text-amber-800">{result.historyWarning}</p>}
      {/* Khối hiển thị kết quả phân tích vóc dáng toàn diện (AI 3.4 Multi-modal Body Shape) */}
      {analysis && (
        <div className="mb-6 rounded-xl border border-primary/25 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
            <div className="flex items-center gap-2 text-primary font-semibold text-sm">
              <Sparkles size={17} />
              <span>Phân tích hình thể AI 3.4</span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {analysis.analysis_method && (
                <Badge variant="primary" className="text-xs">
                  {METHOD_LABELS[analysis.analysis_method] || analysis.analysis_method}
                </Badge>
              )}
              {analysis.reliability_level === "high" && (
                <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200 text-xs">
                  ✓ Độ tin cậy cao
                </Badge>
              )}
              {analysis.reliability_level === "medium" && (
                <Badge className="bg-amber-50 text-amber-700 border-amber-200 text-xs">
                  ⚠ Độ tin cậy trung bình
                </Badge>
              )}
              {analysis.reliability_level === "low" && (
                <Badge variant="neutral" className="text-xs">
                  Độ tin cậy tham khảo
                </Badge>
              )}
              {(analysis.analysis_method === "measurements_rule" || analysis.analysis_method === "hybrid_fusion" || analysis.body_shape_source === "measurements" || analysis.body_shape_source === "hybrid") && (
                <Badge className="bg-blue-50 text-blue-700 border-blue-200 text-xs">
                  <Ruler size={12} className="inline mr-1" />
                  Có số đo người dùng cung cấp
                </Badge>
              )}
            </div>
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-[1.2fr_1fr]">
            <div>
              <div className="flex items-baseline gap-2">
                <span className="text-xs text-muted">Dáng người nhận diện:</span>
                <span className="text-base font-bold text-ink">
                  {shapeTitle}
                </span>
                {analysis.confidence != null && (
                  <span className="text-xs text-muted font-normal">
                    (Điểm tương đồng thuật toán: {Math.round(analysis.confidence * 100)}% · Tham khảo)
                  </span>
                )}
              </div>
              <p className="text-[11px] text-muted italic mt-0.5">
                * Điểm số phản ánh độ tương đồng thuật toán/mô hình, không phải tỷ lệ chính xác tuyệt đối đã qua kiểm chứng độc lập.
              </p>

              {analysis.advice && (
                <p className="mt-2 text-xs leading-relaxed text-muted">
                  <span className="font-semibold text-ink">Nguyên tắc phối tôn dáng: </span>
                  {analysis.advice}
                </p>
              )}

              {/* Tỷ lệ số đo nhân trắc học (nếu người dùng có cung cấp số đo) */}
              {analysis.measurement_ratios && Object.keys(analysis.measurement_ratios).length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-muted">
                  <span className="font-medium text-ink">Tỷ lệ tương đối (từ số đo bạn nhập):</span>
                  {(analysis.measurement_ratios.waist_to_hip_ratio ?? analysis.measurement_ratios.waist_to_hip) != null && (
                    <span className="rounded bg-neutral-100 px-2 py-0.5 font-mono">
                      WHR (Eo/Hông): {analysis.measurement_ratios.waist_to_hip_ratio ?? analysis.measurement_ratios.waist_to_hip}
                    </span>
                  )}
                  {(analysis.measurement_ratios.waist_to_bust_ratio ?? analysis.measurement_ratios.waist_to_bust) != null && (
                    <span className="rounded bg-neutral-100 px-2 py-0.5 font-mono">
                      WBR (Eo/Ngực): {analysis.measurement_ratios.waist_to_bust_ratio ?? analysis.measurement_ratios.waist_to_bust}
                    </span>
                  )}
                  {(analysis.measurement_ratios.bust_to_hip_ratio ?? analysis.measurement_ratios.bust_to_hip) != null && (
                    <span className="rounded bg-neutral-100 px-2 py-0.5 font-mono">
                      BHR (Ngực/Hông): {analysis.measurement_ratios.bust_to_hip_ratio ?? analysis.measurement_ratios.bust_to_hip}
                    </span>
                  )}
                </div>
              )}

              {/* Giải thích chi tiết */}
              {analysis.reasons && analysis.reasons.length > 0 && (
                <ul className="mt-3 space-y-1 text-[11px] text-muted">
                  {analysis.reasons.map((reason, index) => (
                    <li key={index} className="flex items-start gap-1.5">
                      <CheckCircle2 size={13} className="shrink-0 text-emerald-600 mt-0.5" />
                      <span>{reason}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="space-y-3">
              {/* Cảnh báo (Mâu thuẫn ảnh - số đo, trang phục rủ, hoặc điểm ranh giới) */}
              {displayWarnings && displayWarnings.length > 0 && (
                <div className="rounded-lg bg-amber-50/80 p-3 text-xs text-amber-900 border border-amber-200">
                  <div className="flex items-center gap-1.5 font-semibold text-amber-900 mb-1">
                    <AlertTriangle size={14} className="shrink-0 text-amber-600" />
                    <span>Lưu ý từ hệ thống AI:</span>
                  </div>
                  <ul className="space-y-1 list-disc list-inside text-[11px] leading-relaxed">
                    {displayWarnings.map((warn, index) => (
                      <li key={index}>{warn}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Hướng dẫn khi dáng là unknown */}
              {isUnknown && (
                <div className="rounded-lg bg-blue-50/80 p-3 text-xs text-blue-900 border border-blue-200">
                  <div className="flex items-center gap-1.5 font-semibold text-blue-900 mb-1">
                    <HelpCircle size={14} className="shrink-0 text-blue-600" />
                    <span>Hướng dẫn để AI nhận diện vóc dáng tốt hơn:</span>
                  </div>
                  <p className="text-[11px] leading-relaxed text-blue-800">
                    - <strong>Tải ảnh đứng thẳng toàn thân:</strong> Chụp rõ từ đầu đến chân, ánh sáng đầy đủ, tránh áo khoác quá rộng hoặc góc nghiêng.<br />
                    - <strong>Hoặc nhập số đo 3 vòng:</strong> Thước dây (cm) tại đỉnh ngực, eo nhỏ nhất và đỉnh mông để có thêm căn cứ phân loại dáng chuẩn xác hơn.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <Card className="mb-6 flex flex-wrap items-center justify-between gap-3 py-4">
        <p className="text-sm">
          <span className="text-success font-bold">✓</span> Đã tạo Top-{outfits.length} ·
          {Number.isFinite(quota) ? "Đã sử dụng 1 lượt AI · Số dư sau tạo: " : "Số dư lượt chưa được máy chủ cung cấp: "}
          {Number.isFinite(quota) ? (location.state.quotaAfter ?? quota) : "—"} lượt
        </p>
        <Badge variant="primary">✦ {Number.isFinite(quota) ? `${quota} lượt còn lại` : "Chưa có số dư lượt từ máy chủ"}</Badge>
      </Card>

      <div className="grid items-stretch gap-5 md:grid-cols-2 xl:grid-cols-3">
        {outfits.map((outfit) => (
          <OutfitCard
            key={`${location.key}-${outfit.id}`}
            outfit={outfit}
            budgetMax={criteria.budgetMax}
            onTryOn3D={(selected) => setTryOn3DOutfit(selected)}
          />
        ))}
      </div>

      <TryOn3DModal
        isOpen={Boolean(tryOn3DOutfit)}
        onClose={() => setTryOn3DOutfit(null)}
        outfit={tryOn3DOutfit}
        initialBodyShape={shapeKey && shapeKey !== "unknown" ? shapeKey : "hourglass"}
      />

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
