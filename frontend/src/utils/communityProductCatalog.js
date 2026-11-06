import matchesCatalogQuery from './catalogSearch.js';

export function toCommunityProducts(products, storeName) {
  return products.filter(product => product.isActive && !product.isSample).map(product => ({
    ...product,
    id: `catalog:${product.id}`,
    catalogId: product.id,
    shopName: storeName,
    shopUrl: product.storeUrl,
    image: product.imageUrl,
    source: 'catalog',
  }));
}

export function hasShopeeLink(value) {
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) &&
      (url.hostname === 'shopee.vn' || url.hostname.endsWith('.shopee.vn') || url.hostname === 'shope.ee');
  } catch { return false; }
}

export function matchesCommunityProduct(product, query, categoryId, platform) {
  return (!categoryId || String(product.categoryId) === categoryId) &&
    (platform !== 'shopee' || hasShopeeLink(product.shopUrl)) &&
    matchesCatalogQuery({ ...product, description: [product.description, product.sku, product.shopName, product.shopUrl, product.marketplace].join(' '), tags: product.tags ?? [] }, query);
}
