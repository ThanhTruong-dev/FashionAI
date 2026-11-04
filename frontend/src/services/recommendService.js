import apiClient from "./api";
import { isRealApi } from "../config/features";
import { mockFashionProfile, mockOutfits } from "../mocks/recommend";
import { getDemoSession } from "../mocks/auth";

const delay = (milliseconds) =>
  new Promise((resolve) => setTimeout(resolve, milliseconds));

export async function getFashionProfile() {
  await delay(300);
  const storedProfile = getDemoSession()?.fashionProfile;
  const profile = storedProfile || mockFashionProfile;
  return {
    ...mockFashionProfile,
    ...profile,
    styles: profile.styles || (profile.style ? [profile.style] : mockFashionProfile.styles),
    occasions: profile.occasions || mockFashionProfile.occasions,
    style: profile.styles?.[0] || profile.style || mockFashionProfile.style,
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
      outfits: mockOutfits.slice(0, input.topN || 3),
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
    styles: input.style ? [input.style] : (profile.styles || ["Minimalist"]),
    occasions: input.occasion ? [input.occasion] : (profile.occasions || ["Đi làm"]),
    budget_min: Number(input.budgetMin) || 0,
    budget_max: Number(input.budgetMax) || 2000000,
  };

  const filters = {
    gender: "all",
  };

  const limit = Number(input.topN) || 3;
  let response;
  let runId = null;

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

      response = await apiClient.post("/recommendations/analyze", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });
    } else {
      // 2.3 Không có ảnh và không có số đo -> Gọi POST /recommendations (JSON)
      const body = {
        preferences,
        filters,
        source: "all",
        limit,
      };

      response = await apiClient.post("/recommendations", body);
    }

    // Đọc Run ID / Request ID từ Header hoặc Response body để liên kết History, Feedback & Saved Outfits
    const headerRequestId = response.headers["x-analysis-request-Id"] || response.headers["x-analysis-request-id"];
    if (headerRequestId) {
      runId = parseInt(headerRequestId, 10);
    } else if (response.data?.request_id && !isNaN(response.data.request_id)) {
      runId = parseInt(response.data.request_id, 10);
    }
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
  const rawItems = Array.isArray(data.items) ? data.items : [];

  if (rawItems.length === 0) {
    throw new Error("Dịch vụ AI Stylist không tìm thấy sản phẩm phù hợp với tiêu chí hiện tại.");
  }

  // Chuyển đổi sản phẩm trả về từ Backend thành định dạng Outfits cho giao diện React
  const outfits = rawItems.map((item, index) => {
    const itemPrice = Number(item.price) || 0;
    const sourceLabel = item.source === "sql_server" ? "FASHIONAI CỬA HÀNG" : (item.marketplace || item.source || "SÀN TMĐT").toUpperCase();

    return {
      id: `real-outfit-${item.product_id || index + 1}`,
      rank: item.rank || index + 1,
      title: item.name || `Outfit phong cách ${input.style || "thanh lịch"}`,
      isSponsored: false,
      image: item.image_url || `/images/outfits/outfit-${(index % 3) + 1}.jpg`,
      runId: runId,
      items: [
        {
          id: item.product_id || index + 1,
          productId: item.source === "sql_server" ? item.product_id : null,
          externalProductId: item.source !== "sql_server" ? item.product_id : null,
          externalProductCode: item.source_product_code || null,
          name: item.name,
          price: itemPrice,
          source: sourceLabel,
          shopUrl: item.product_url || "https://shopee.vn",
          category: item.category,
        },
      ],
      reasons: [
        item.reason || `Phù hợp với tiêu chí ${input.occasion || "đi làm"} và ngân sách của bạn.`,
        data.analysis?.predicted_shape
          ? `AI nhận diện vóc dáng: Dáng ${data.analysis.predicted_shape} — Trang phục giúp tôn dáng cân đối.`
          : `Gợi ý theo chuẩn tỉ lệ ${criteria.height}cm / ${criteria.weight}kg.`,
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
    outfits,
    analysis: data.analysis,
    bodyShape: data.analysis?.predicted_shape || data.body_shape,
    runId,
    isMock: false,
  };
}
