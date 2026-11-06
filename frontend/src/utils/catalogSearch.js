const fold = value => String(value).toLocaleLowerCase('vi').normalize('NFD').replace(/\p{Diacritic}/gu, '').replaceAll('đ', 'd');

export default function matchesCatalogQuery(product, query) {
  const text = fold([product.name, product.description ?? '', product.category, product.style, ...product.tags].join(' '));
  return fold(query).trim().split(/\s+/).filter(Boolean).every(word => text.includes(word));
}
