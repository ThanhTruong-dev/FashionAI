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
import TryOn2DModal from "../../components/recommendation/TryOn2DModal";
import TryOn3DModal from "../../components/recommendation/TryOn3DModal";
import LoadingAnalysis from "../../components/recommendation/LoadingAnalysis";
import useGenerateRecommendations from "../../components/recommendation/useGenerateRecommendations";
import formatPrice from "../../utils/formatPrice";
import formatHeight from "../../utils/formatHeight";
import { formatStyleLabel } from "../../utils/fashionLabels";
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
  hybrid_fusion: "Kết hợp ảnh & số đo",
  measurements_rule: "Theo số đo 3 vòng",
  image_resnet18: "Phân tích từ ảnh",
  none: "Theo hồ sơ thời trang",
};

const INTERNAL_MODEL_PATTERN = /(ResNet18|SegFormer|YOLOv8|BodyM|tổ hợp đa mô hình|\bV3\b|RGB)/i;

function sanitizeReason(reason) {
  if (!reason || typeof reason !== "string") return "";
  if (INTERNAL_MODEL_PATTERN.test(reason)) {
    if (reason.toLowerCase().includes("ảnh")) {
      return "Phân tích từ ảnh toàn thân của bạn.";
    }
    return "";
  }
  return reason;
}

function sanitizeWarnings(rawWarnings) {
  return (rawWarnings || [])
    .filter((w) => typeof w === "string" && w.trim() && !INTERNAL_MODEL_PATTERN.test(w))
    .filter((w) => !w.toLowerCase().includes("chưa cung cấp số đo"));
}

export default function AIStylistResult() {
  const location = useLocation();
  const { quota } = useAiQuota();
  const { generate, loading, error } = useGenerateRecommendations();
  const [tryOn2DOutfit, setTryOn2DOutfit] = useState(null);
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

  const { criteria, outfits, analysis } = result;

  const shapeKey = analysis?.predicted_shape?.toLowerCase();
  const shapeTitle = SHAPE_NAMES[shapeKey] || analysis?.predicted_shape || "Chưa xác định";
  const isUnknown = !shapeKey || shapeKey === "unknown";

  const cleanReasons = [...new Set((analysis?.reasons || []).map(sanitizeReason).filter(Boolean))];
  const displayWarnings = sanitizeWarnings(analysis?.warnings);
  const needsMeasurementTip = analysis?.analysis_method === "image_resnet18";

  const summaryParts = [];
  if (criteria.height && criteria.weight) {
    summaryParts.push(`${formatHeight(criteria.height)} / ${criteria.weight}kg`);
  }
  if (criteria.style) {
    summaryParts.push(formatStyleLabel(criteria.style));
  }
  if (criteria.budgetMin != null && criteria.budgetMax != null) {
    summaryParts.push(
      `Ngân sách ${formatPrice(criteria.budgetMin).replace(" ₫", "")}–${formatPrice(criteria.budgetMax)}`
    );
  }

  return (
    <div className="mx-auto w-full max-w-7xl px-5 py-10 sm:px-8 lg:py-12">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-5">
        <div>
          <p className="mb-2 text-xs font-semibold tracking-wide text-primary">
            TƯ VẤN PHONG CÁCH CÁ NHÂN
          </p>
          <h1 className="font-serif text-3xl leading-tight font-bold sm:text-4xl">
            {outfits.length} outfit gợi ý dành riêng cho bạn
          </h1>
          {summaryParts.length > 0 && (
            <p className="mt-2.5 text-sm leading-relaxed text-muted">
              {summaryParts.join(" · ")}
            </p>
          )}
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

      {/* Khối hiển thị kết quả phân tích vóc dáng AI */}
      {analysis && (
        <div className="mb-6 rounded-xl border border-primary/20 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
            <div className="flex items-center gap-2 text-primary font-semibold text-sm">
              <Sparkles size={17} />
              <span>Phân tích vóc dáng AI</span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {analysis.analysis_method && (
                <Badge variant="primary" className="text-xs">
                  {METHOD_LABELS[analysis.analysis_method] || "Phân tích AI"}
                </Badge>
              )}
              {analysis.reliability_level === "high" && (
                <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200 text-xs">
                  ✓ Độ tin cậy cao
                </Badge>
              )}
              {(analysis.analysis_method === "measurements_rule" || analysis.analysis_method === "hybrid_fusion" || analysis.body_shape_source === "measurements" || analysis.body_shape_source === "hybrid") && (
                <Badge className="bg-blue-50 text-blue-700 border-blue-200 text-xs">
                  <Ruler size={12} className="inline mr-1" />
                  Đã dùng số đo 3 vòng
                </Badge>
              )}
            </div>
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-[1.25fr_1fr]">
            <div>
              <div className="flex flex-wrap items-baseline gap-2">
                <span className="text-xs text-muted">Dáng người nhận diện:</span>
                <span className="text-base font-bold text-ink">
                  {shapeTitle}
                </span>
                {analysis.confidence != null && (
                  <span className="rounded-full bg-primary-soft px-2.5 py-0.5 text-[11px] font-semibold text-primary">
                    Độ phù hợp {Math.round(analysis.confidence * 100)}%
                  </span>
                )}
              </div>

              {analysis.advice && (
                <p className="mt-2.5 text-xs leading-relaxed text-muted">
                  <span className="font-semibold text-ink">Nguyên tắc phối tôn dáng: </span>
                  {analysis.advice}
                </p>
              )}

              {/* Tỷ lệ số đo (nếu người dùng có cung cấp số đo) */}
              {analysis.measurement_ratios && Object.keys(analysis.measurement_ratios).length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-muted">
                  <span className="font-medium text-ink">Tỷ lệ từ số đo của bạn:</span>
                  {(analysis.measurement_ratios.waist_to_hip_ratio ?? analysis.measurement_ratios.waist_to_hip) != null && (
                    <span className="rounded bg-neutral-100 px-2 py-0.5 font-mono">
                      Eo/Hông: {analysis.measurement_ratios.waist_to_hip_ratio ?? analysis.measurement_ratios.waist_to_hip}
                    </span>
                  )}
                  {(analysis.measurement_ratios.waist_to_bust_ratio ?? analysis.measurement_ratios.waist_to_bust) != null && (
                    <span className="rounded bg-neutral-100 px-2 py-0.5 font-mono">
                      Eo/Ngực: {analysis.measurement_ratios.waist_to_bust_ratio ?? analysis.measurement_ratios.waist_to_bust}
                    </span>
                  )}
                  {(analysis.measurement_ratios.bust_to_hip_ratio ?? analysis.measurement_ratios.bust_to_hip) != null && (
                    <span className="rounded bg-neutral-100 px-2 py-0.5 font-mono">
                      Ngực/Hông: {analysis.measurement_ratios.bust_to_hip_ratio ?? analysis.measurement_ratios.bust_to_hip}
                    </span>
                  )}
                </div>
              )}

              {cleanReasons.length > 0 && (
                <ul className="mt-3 space-y-1 text-xs text-muted">
                  {cleanReasons.map((reason, index) => (
                    <li key={index} className="flex items-start gap-1.5">
                      <CheckCircle2 size={13} className="shrink-0 text-emerald-600 mt-0.5" />
                      <span>{reason}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="space-y-3">
              {displayWarnings.length > 0 && (
                <div className="rounded-lg bg-amber-50/80 p-3 text-xs text-amber-900 border border-amber-200">
                  <div className="flex items-center gap-1.5 font-semibold text-amber-900 mb-1">
                    <AlertTriangle size={14} className="shrink-0 text-amber-600" />
                    <span>Lưu ý:</span>
                  </div>
                  <ul className="space-y-1 list-disc list-inside text-[11px] leading-relaxed">
                    {displayWarnings.map((warn, index) => (
                      <li key={index}>{warn}</li>
                    ))}
                  </ul>
                </div>
              )}

              {needsMeasurementTip && !isUnknown && (
                <div className="rounded-lg border border-line bg-cream/60 p-3 text-xs leading-relaxed text-muted">
                  <span className="font-semibold text-ink">Mẹo nhỏ: </span>
                  Cập nhật thêm số đo 3 vòng trong hồ sơ cá nhân để AI gợi ý sát dáng hơn.
                </div>
              )}

              {isUnknown && (
                <div className="rounded-lg bg-blue-50/80 p-3 text-xs text-blue-900 border border-blue-200">
                  <div className="flex items-center gap-1.5 font-semibold text-blue-900 mb-1">
                    <HelpCircle size={14} className="shrink-0 text-blue-600" />
                    <span>Gợi ý để AI nhận diện dáng tốt hơn:</span>
                  </div>
                  <p className="text-[11px] leading-relaxed text-blue-800">
                    - <strong>Tải ảnh đứng thẳng toàn thân:</strong> Chụp rõ từ đầu đến chân, đủ sáng, tránh áo khoác quá rộng.<br />
                    - <strong>Hoặc nhập số đo 3 vòng</strong> trong hồ sơ để có kết quả chính xác hơn.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <Card className="mb-6 flex flex-wrap items-center justify-between gap-3 py-4">
        <p className="text-sm">
          <span className="text-success font-bold">✓</span> Đã tạo Top-{outfits.length} outfit · Đã sử dụng 1 lượt AI
        </p>
        {Number.isFinite(quota) && (
          <Badge variant="primary">✦ {quota} lượt còn lại</Badge>
        )}
      </Card>

      <div className="grid items-stretch gap-5 md:grid-cols-2 xl:grid-cols-3">
        {outfits.map((outfit) => (
          <OutfitCard
            key={`${location.key}-${outfit.id}`}
            outfit={outfit}
            budgetMax={criteria.budgetMax}
            onTryOn2D={(selected) => setTryOn2DOutfit(selected)}
            onTryOn3D={(selected) => setTryOn3DOutfit(selected)}
          />
        ))}
      </div>

      <TryOn2DModal
        isOpen={Boolean(tryOn2DOutfit)}
        onClose={() => setTryOn2DOutfit(null)}
        outfit={tryOn2DOutfit}
        initialPersonImage={criteria.image}
      />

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
