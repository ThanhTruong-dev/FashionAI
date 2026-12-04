import apiClient from './api';
import { isRealApi } from '../config/features';

/**
 * Mock Catalog Products (giữ nguyên để không xóa mock)
 */
export const mockCatalogProducts = [
  {
    id: 1,
    name: "Sơ mi Cotton Essential",
    category: "Áo",
    price: 329000,
    currency: "VND",
    source: "sql_server",
    marketplace: null,
    product_url: "https://shopee.vn/search?keyword=so%20mi%20cotton",
    image_url: "/images/outfits/outfit-1.jpg",
    garment_type: "Shirt",
    color: "White",
    pattern: "Solid",
    description: "Sơ mi chất liệu cotton thoáng mát, form dáng thanh lịch.",
    style_tags: ["Minimalist", "Smart casual"],
    occasions: ["Đi làm", "Hằng ngày"],
  },
  {
    id: 2,
    name: "Quần âu dáng thẳng",
    category: "Quần",
    price: 449000,
    currency: "VND",
    source: "external",
    marketplace: "shopee",
    product_url: "https://shopee.vn/search?keyword=quan%20au%20dang%20thang",
    image_url: "/images/outfits/outfit-1.jpg",
    garment_type: "Pants",
    color: "Black",
    pattern: "Solid",
    description: "Quần âu may đo chuẩn form, tôn dáng cho môi trường công sở.",
    style_tags: ["Minimalist", "Classic"],
    occasions: ["Đi làm", "Sự kiện"],
  },
  {
    id: 3,
    name: "Blazer dáng mềm Hàn Quốc",
    category: "Áo",
    price: 680000,
    currency: "VND",
    source: "external",
    marketplace: "lazada",
    product_url: "https://lazada.vn/catalog/?q=blazer",
    image_url: "/images/outfits/outfit-2.jpg",
    garment_type: "Blazer",
    color: "Beige",
    pattern: "Solid",
    description: "Blazer form rộng phong cách Hàn Quốc hiện đại.",
    style_tags: ["Smart casual", "Feminine"],
    occasions: ["Đi làm", "Đi chơi"],
  },
];

/**
 * Lấy danh sách sản phẩm gợi ý từ SQL Server & Sàn TMĐT.
 * @param {object} params
 * @param {number} [params.page=1]
 * @param {number} [params.pageSize=20]
 * @param {string} [params.source='all'] - 'all' | 'sql_server' | 'external'
 * @param {string} [params.search]
 * @param {number} [params.categoryId]
 * @param {number} [params.styleId]
 * @param {number} [params.minPrice]
 * @param {number} [params.maxPrice]
 */
export async function getRecommendationProducts(params = {}, signal) {
  if (!isRealApi('CATALOG_API')) {
    // Dùng Mock Data
    await new Promise((resolve) => setTimeout(resolve, 300));
    return {
      products: mockCatalogProducts,
      page: params.page || 1,
      page_size: params.pageSize || 20,
      total_count: mockCatalogProducts.length,
      total_pages: 1,
      source: "mock",
    };
  }

  // GỌI API THẬT — KHÔNG TỰ ĐỘNG FALLBACK NẾU GẶP LỖI
  const queryParams = new URLSearchParams();
  if (params.page) queryParams.set('page', params.page);
  if (params.pageSize) queryParams.set('page_size', params.pageSize);
  if (params.source) queryParams.set('source', params.source);
  if (params.search) queryParams.set('search', params.search);
  if (params.categoryId) queryParams.set('category_id', params.categoryId);
  if (params.styleId) queryParams.set('style_id', params.styleId);
  if (params.minPrice != null) queryParams.set('min_price', params.minPrice);
  if (params.maxPrice != null) queryParams.set('max_price', params.maxPrice);

  const response = await apiClient.get(`/recommendation-products?${queryParams.toString()}`, { signal });
  return response.data;
}

