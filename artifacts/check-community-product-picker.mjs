import assert from 'node:assert/strict';
import { toCommunityProducts, matchesCommunityProduct, hasShopeeLink } from '../frontend/src/utils/communityProductCatalog.js';
const products = [
  { id: 1, name: 'Quần jeans xanh', sku: 'JEAN-001', categoryId: 7, category: 'Quần dài', style: 'Streetwear', tags: ['denim'], isActive: true, isSample: false, storeUrl: 'https://shopee.vn/product/123/456', marketplace: 'Shopee' },
  { id: 2, name: 'Áo sơ mi', categoryId: 8, category: 'Áo sơ mi', style: 'Classic', tags: [], isActive: false, isSample: false },
  { id: 3, name: 'Mẫu giả', tags: [], isActive: true, isSample: true },
  { id: 4, name: 'Đầm linen', sku: 'DAM-1', categoryId: 9, category: 'Đầm', style: 'Classic', tags: [], isActive: true, isSample: false, storeUrl: 'https://example.com/real-product', marketplace: 'Khác' },
];
const catalog = toCommunityProducts(products, 'Cửa hàng của tôi');
assert.deepEqual(catalog.map(p => p.catalogId), [1, 4]);
assert.equal(catalog[0].id, 'catalog:1'); assert.equal(catalog[0].shopName, 'Cửa hàng của tôi');
for (const query of ['quan jean', 'JEAN-001', 'denim', 'cua hang cua toi', 'streetwear']) assert(matchesCommunityProduct(catalog[0], query, '', ''));
assert(matchesCommunityProduct(catalog[0], '', '7', 'shopee'));
assert(!matchesCommunityProduct(catalog[1], '', '', 'shopee'));
assert(!matchesCommunityProduct(catalog[0], '', '9', ''));
assert(hasShopeeLink('https://s.shopee.vn/abc')); assert(hasShopeeLink('https://shope.ee/abc'));
assert(!hasShopeeLink('https://shopee.vn.evil.example/product')); assert(!hasShopeeLink('javascript:alert(1)'));
console.log('PASS: real catalog only, hidden/demo excluded, stable IDs, name/SKU/tag/category/store search without accents, category filter, actual Shopee host filter.');
