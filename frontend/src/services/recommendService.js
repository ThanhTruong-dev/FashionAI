import { getFashionAccount, fashionView } from "./accountService";
import apiClient from "./api";
import { isRealApi } from "../config/features";
import { mockFashionProfile, mockOutfits } from "../mocks/recommend";
import { getDemoSession } from "../mocks/auth";
import { normalizeAppAssetUrl } from "./communityService";

const delay = (milliseconds) =>
  new Promise((resolve) => setTimeout(resolve, milliseconds));

let nextMockOutfitIndex = 0;

function getNextMockOutfits(topN) {
  if (mockOutfits.length === 0) return [];

  const requestedCount = Number.isInteger(Number(topN)) && Number(topN) > 0
    ? Number(topN)
    : 3;
  const count = Math.min(requestedCount, mockOutfits.length);
  const start = nextMockOutfitIndex % mockOutfits.length;
  nextMockOutfitIndex = (start + 1) % mockOutfits.length;

  return Array.from({ length: count }, (_, index) => ({
    ...mockOutfits[(start + index) % mockOutfits.length],
    rank: index + 1,
  }));
}

export async function getFashionProfile() {
  if (isRealApi("RECOMMENDATION_API")) {
    try {
      const account = await getFashionAccount();
      return { ...fashionView(account), hasProfile: Boolean(account) };
    }
    catch (failure) { if (failure.response?.status === 404) return { styles: [], occasions: [], style: "", hasProfile: false }; throw failure; }
  }
  await delay(300);
  const storedProfile = isRealApi('RECOMMENDATION_API') ? null : getDemoSession()?.fashionProfile;
  // The demo profile is only a mock-mode default. In real mode do not silently
  // label 160cm/50kg as user data when the current session has no such profile.
  const profile = storedProfile || (!isRealApi('RECOMMENDATION_API') ? mockFashionProfile : {});
  return {
    ...(!isRealApi('RECOMMENDATION_API') ? mockFashionProfile : {}),
    ...profile,
    hasProfile: Boolean(profile && (profile.height || profile.weight || profile.style || profile.styles?.length || profile.budgetMax > 0)),
    styles: profile.styles || (profile.style ? [profile.style] : []),
    occasions: profile.occasions || [],
    style: profile.styles?.[0] || profile.style || '',
  };
}

/**
 * Gọi API gợi ý trang phục AI (Hỗ trợ cả chế độ có ảnh và không ảnh).
 * 
 * QUY TẮC:
 * - Khi isRealApi('RECOMMENDATION_API') === true: Gọi API Backend C# thật.
 *   Nếu Backend gặp lỗi, NÉM LỖI TRỰC TIẾP, KHÔNG TỰ ĐỘNG FALLBACK VỀ MOCK.
 * - Khi isRealApi('RECOMMENDATION_API') === false: Trả về Mock Data nguyên bản.
 * 
 * @param {object} input - Tiêu chí gợi ý từ form (style, occasion, budgetMin, budgetMax, topN, image)
 * @returns {Promise<{ criteria: object, outfits: Array, analysis?: object, runId?: number }>}
 */
export async function getRecommendations(input) {
  // 1. Chế độ Mock Data
  if (!isRealApi('RECOMMENDATION_API')) {
    await delay(1500);
    const profile = await getFashionProfile();
    return {
      criteria: {
        ...input,
        height: profile.height,
        weight: profile.weight,
      },
      outfits: getNextMockOutfits(input.topN),
      isMock: true,
    };
  }

  // 2. Chế độ Real API — Gọi Backend C# ASP.NET Core
  const profile = await getFashionProfile();
  const criteria = {
    ...input,
    height: profile.height,
    weight: profile.weight,
  };

  const preferences = {
    styles: input.style ? [input.style] : (profile.styles || []),
    occasions: input.occasion ? [input.occasion] : (profile.occasions || []),
  };

  const filters = {
    min_price: Number(input.budgetMin) || 0,
    max_price: Number(input.budgetMax) || 2000000,
  };

  const topN = Math.min(5, Math.max(1, Number.parseInt(input.topN, 10) || 3));
  const limit = 1000;
  let response;
  let runId = null;
  let historyItems = [];
  let historyWarning = "";

  const bust = input.bust ? Number(input.bust) : null;
  const waist = input.waist ? Number(input.waist) : null;
  const hip = input.hip ? Number(input.hip) : null;
  const hasMeasurements = Boolean(bust && waist && hip);

  try {
    if (input.image instanceof File || input.image instanceof Blob) {
      // 2.1 Có ảnh hình thể (kèm số đo tùy chọn) -> Gọi POST /recommendations/analyze (Multipart Form)
      const formData = new FormData();
      formData.append("image", input.image);
      formData.append("preferences", JSON.stringify(preferences));
      formData.append("filters", JSON.stringify(filters));
      formData.append("source", "all");
      formData.append("limit", limit.toString());
      formData.append("top_n", topN.toString());

      if (hasMeasurements) {
        formData.append("bust", bust.toString());
        formData.append("waist", waist.toString());
        formData.append("hip", hip.toString());
        formData.append("measurements", JSON.stringify({ bust, waist, hip }));
      }

      response = await apiClient.post("/recommendations/analyze", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });
    } else if (hasMeasurements) {
      // 2.2 Không có ảnh nhưng có số đo 3 vòng -> Gọi POST /recommendations/analyze với số đo
      const formData = new FormData();
      formData.append("bust", bust.toString());
      formData.append("waist", waist.toString());
      formData.append("hip", hip.toString());
      formData.append("measurements", JSON.stringify({ bust, waist, hip }));
      formData.append("preferences", JSON.stringify(preferences));
      formData.append("filters", JSON.stringify(filters));
      formData.append("source", "all");
      formData.append("limit", limit.toString());
      formData.append("top_n", topN.toString());

      response = await apiClient.post("/recommendations/analyze", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });
    } else {
      // 2.3 Không có ảnh và không có số đo -> Gọi POST /recommendations (JSON)
      const resolvedBodyShape = input.bodyShape || input.body_shape || profile.bodyShape || profile.body_shape;
      const body = {
        preferences,
        filters,
        ...(resolvedBodyShape ? { body_shape: resolvedBodyShape } : {}),
        source: "all",
        limit,
        top_n: topN,
      };

      response = await apiClient.post("/recommendations", body);
    }

    // Đọc Run ID / Request ID từ Header hoặc Response body để liên kết History, Feedback & Saved Outfits
    const headerRequestId = response.headers["x-analysis-request-Id"] || response.headers["x-analysis-request-id"];
    const requestId = headerRequestId || response.data?.request_id;
    if (requestId) {
      try { const { data: detail } = await apiClient.get(`/recommendations/history/${requestId}`); runId = detail.run_id; historyItems = detail.items || []; }
      catch (failure) { historyWarning = `Không tải được liên kết lịch sử: ${failure.message}`; }
    } else historyWarning = "Kết quả AI chưa được lưu vào lịch sử máy chủ. Chưa thể gửi feedback/telemetry cho lần này.";
  } catch (err) {
    // KHÔNG TỰ ĐỘNG FALLBACK VỀ MOCK! Ném lỗi để UI hiển thị thông báo lỗi rõ ràng.
    const errorMessage =
      err.response?.data?.detail ||
      err.response?.data?.message ||
      err.message ||
      "Không thể kết nối tới dịch vụ AI Stylist Backend.";
    throw new Error(`[Lỗi AI Stylist]: ${errorMessage}`);
  }

  const data = response.data;
  if (data.items?.some((item) => item.source === "csv")) {
    historyWarning = [historyWarning, "Gợi ý từ catalog tham khảo: chưa có giá hoặc tồn kho, chưa thể xác minh ngân sách và chưa có mặt hàng để mua."].filter(Boolean).join(" ");
  }
  if (data.engine_version !== "recommendation_3.5_ml_rf_v1") {
    throw new Error(
      `Dịch vụ AI trả về engine '${data.engine_version || "không xác định"}' thay vì Random Forest AI 3.5. Kết quả không được hiển thị.`,
    );
  }
  const rawItems = Array.isArray(data.items) ? data.items.slice(0, topN) : [];

  if (rawItems.length === 0) {
    throw new Error("Dịch vụ AI Stylist không tìm thấy sản phẩm phù hợp với tiêu chí hiện tại.");
  }

  // Chuyển đổi sản phẩm trả về từ Backend thành định dạng Outfits cho giao diện React
  const outfits = rawItems.map((item, index) => {
    const itemPrice = Number(item.price) || 0;
    const sourceLabel = item.source === "sql_server" ? "FASHIONAI CỬA HÀNG" : (item.marketplace || item.source || "SÀN TMĐT").toUpperCase();
    const resolvedImageUrl = normalizeAppAssetUrl(item.image_url || item.imageUrl || null);
    const resolvedCategory = item.category || item.attributes?.garment_type || item.attributes?.product_type_name || null;

    return {
      id: `real-outfit-${item.product_id || index + 1}`,
      rank: item.rank || index + 1,
      title: item.name || `Outfit phong cách ${input.style || "thanh lịch"}`,
      category: resolvedCategory,
      isSponsored: item.is_sponsored === true,
      campaignId: item.campaign_id ?? null,
      boostTier: item.boost_tier ?? null,
      image: resolvedImageUrl,
      image_url: resolvedImageUrl,
      runId: runId,
      items: [
        {
          id: item.product_id || index + 1,
          productId: item.source === "sql_server" ? item.product_id : null,
          externalProductId: null,
          externalProductCode: item.source === "sql_server" ? null : item.product_id,
          recommendationItemId: historyItems.find((saved) => saved.rank === item.rank)?.item_id || null,
          marketplace: item.marketplace || null,
          name: item.name,
          price: item.price == null ? null : itemPrice,
          imageUrl: resolvedImageUrl,
          image_url: resolvedImageUrl,
          source: sourceLabel,
          catalogSource: item.source,
          shopUrl: item.source === "csv" ? null : item.product_url || null,
          isPurchasable: item.source !== "csv" && Boolean(item.product_url),
          category: resolvedCategory,
          isHotProduct: item.is_hot_product === true,
          isSponsored: item.is_sponsored === true,
          campaignId: item.campaign_id ?? null,
          boostTier: item.boost_tier ?? null,
          sentimentStatus: item.sentiment_status || null,
          hotnessScore: item.hotness_score ?? null,
        },
      ],
      reasons: [
        item.reason || `Phù hợp với tiêu chí ${input.occasion || "đi làm"} và ngân sách của bạn.`,
        data.analysis?.predicted_shape
          ? `AI nhận diện vóc dáng: Dáng ${data.analysis.predicted_shape} — Trang phục giúp tôn dáng cân đối.`
          : "Gợi ý theo tiêu chí bạn cung cấp.",
      ],
      alternative: {
        text: "Gợi ý lựa chọn bổ trợ phù hợp cho bộ trang phục này",
        newTotal: itemPrice,
        overBudget: Math.max(0, itemPrice - (Number(input.budgetMax) || 0)),
      },
    };
  });

  return {
    criteria,
    historyWarning,
    outfits,
    analysis: data.analysis,
    bodyShape: data.analysis?.predicted_shape || data.body_shape,
    engineVersion: data.engine_version,
    runId,
    isMock: false,
  };
}
