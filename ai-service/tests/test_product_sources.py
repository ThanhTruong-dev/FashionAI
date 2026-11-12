import sys
import unittest
from pathlib import Path

service_root = str(Path(__file__).resolve().parents[1])
if service_root not in sys.path:
    # Preserve unittest discovery's tests/ precedence over similarly named CLI files.
    sys.path.append(service_root)

from experiments.recommendation_v1.product_sources import (
    ExternalCatalogAdapter, ExternalCatalogConnectorNotConfigured,
    SqlServerBackendAdapter, UnifiedProduct, attach_source_metadata,
    fetch_external_catalog, merge_products,
)


class ProductSourceContractTests(unittest.TestCase):
    def test_marketplace_ids_are_distinct(self):
        products = ExternalCatalogAdapter().normalize([
            {'product_id': '01', 'name': 'Shopee mock', 'marketplace': 'shopee'},
            {'product_id': '01', 'name': 'Lazada mock', 'marketplace': 'lazada'},
        ])
        self.assertEqual(len(merge_products(products)), 2)
        self.assertEqual(products[0].namespaced_id, 'external:shopee:01')

    def test_ambiguous_bare_id_never_gets_another_sources_link(self):
        products = [UnifiedProduct(product_id='1', source=source, name=source)
                    for source in ('sql_server', 'external')]
        output = attach_source_metadata([{'product_id': '1'}, {'product_id': 'sql_server:1'}], iter(products))
        self.assertEqual(output[0]['source'], 'unknown')
        self.assertEqual(output[1]['source'], 'sql_server')

    def test_nonfinite_price_rejected(self):
        for price in (float('nan'), float('inf'), -1, True):
            with self.assertRaises(ValueError):
                UnifiedProduct(product_id='1', source='sql_server', name='test', price=price)

    def test_sql_normalization_does_not_need_db(self):
        p = SqlServerBackendAdapter().normalize({"items": [{
            "id": 42, "name": "Linen", "price": 459000,
            "imageUrl": "https://fashionai.example/p/42.jpg",
            "storeUrl": "https://fashionai.example/products/42",
            "isPublished": True, "merchantId": 7,
        }]})[0]
        self.assertEqual(p.namespaced_id, "sql_server:42")
        self.assertTrue(p.purchaseable)
        self.assertEqual(p.merchant_id, "7")

    def test_external_adapter_and_fail_closed_connector(self):
        p = ExternalCatalogAdapter().normalize({"products": [{
            "product_id": "shopee:abc", "name": "Item",
            "product_url": "https://shopee.example/item/abc", "availability": "available",
        }]})[0]
        self.assertEqual(p.source, "external")
        with self.assertRaises(ExternalCatalogConnectorNotConfigured):
            fetch_external_catalog()

    def test_invalid_url_fails_closed(self):
        with self.assertRaises(ValueError):
            UnifiedProduct(product_id="1", source="external", name="x", product_url="javascript:bad")

    def test_merge_namespaces_ids(self):
        sql = SqlServerBackendAdapter().normalize([{"id": 1, "name": "SQL"}])[0]
        ext = ExternalCatalogAdapter().normalize([{"product_id": "1", "name": "External"}])[0]
        self.assertEqual([p.namespaced_id for p in merge_products([sql], [ext])], ["sql_server:1", "external:1"])

    def test_enrichment_does_not_fabricate_missing_links(self):
        sql = SqlServerBackendAdapter().normalize([{"id": 1, "name": "SQL", "storeUrl": "https://fashionai.example/p/1", "isPublished": True}])
        result = attach_source_metadata([{"rank": 1, "product_id": "1"}, {"rank": 2, "product_id": "missing"}], sql)
        self.assertEqual([x["rank"] for x in result], [1, 2])
        self.assertTrue(result[0]["purchaseable"])
        self.assertEqual(result[1]["source"], "unknown")
        self.assertIsNone(result[1]["product_url"])


if __name__ == "__main__":
    unittest.main()
