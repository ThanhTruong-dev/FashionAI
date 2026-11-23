"""Source-neutral product contract for Recommendation 3.5.

No SQL connection or marketplace HTTP call is made here. SQL data must arrive
from the C# Backend and external data must arrive from an approved connector.
Existing catalog.py and engine.py remain the recommendation baseline.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
import math
from typing import Any, Iterable, Mapping
from urllib.parse import urlparse

SUPPORTED_SOURCES = {"sql_server", "external", "csv"}
SUPPORTED_AVAILABILITY = {"available", "unavailable", "unknown"}

def _text(value: Any, default: str = "") -> str:
    return default if value is None else str(value).strip()

def _url(value: Any) -> str | None:
    value = _text(value)
    if not value:
        return None
    if value.startswith("/v1/hm-images/") or value.startswith("/uploads/"):
        return value
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Invalid URL: {value!r}")
    return value

def _availability(value: Any, is_published: Any = None) -> str:
    if isinstance(value, bool):
        return "available" if value else "unavailable"
    value = _text(value).casefold()
    if value in SUPPORTED_AVAILABILITY:
        return value
    if is_published is not None:
        return "available" if bool(is_published) else "unavailable"
    return "unknown"

@dataclass(frozen=True)
class UnifiedProduct:
    product_id: str
    source: str
    name: str
    category: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    price: float | None = None
    image_url: str | None = None
    product_url: str | None = None
    availability: str = "unknown"
    merchant_id: str | None = None
    currency: str = "VND"
    updated_at: str | None = None
    marketplace: str | None = None

    def __post_init__(self) -> None:
        if not self.product_id or not self.name:
            raise ValueError("product_id and name are required")
        if self.source not in SUPPORTED_SOURCES:
            raise ValueError(f"Unsupported source: {self.source!r}")
        if self.price is not None and (isinstance(self.price, bool) or not math.isfinite(self.price) or self.price < 0):
            raise ValueError("price must be finite and nonnegative")
        if self.marketplace not in {None, 'shopee', 'lazada'}:
            raise ValueError('Unsupported marketplace')
        if self.source == 'sql_server' and self.marketplace is not None:
            raise ValueError('SQL products cannot have a marketplace')
        if self.availability not in SUPPORTED_AVAILABILITY:
            raise ValueError(f"Unsupported availability: {self.availability!r}")
        _url(self.image_url)
        _url(self.product_url)

    @property
    def namespaced_id(self) -> str:
        prefix = f'{self.source}:{self.marketplace}' if self.marketplace else self.source
        return f"{prefix}:{self.product_id}"

    @property
    def purchaseable(self) -> bool:
        return self.source != 'csv' and self.availability == "available" and self.product_url is not None

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result.update(namespaced_id=self.namespaced_id, purchaseable=self.purchaseable)
        return result

def _items(payload: Any) -> list[Mapping[str, Any]]:
    if isinstance(payload, Mapping):
        payload = payload.get("items", payload.get("products", payload))
    if isinstance(payload, Mapping):
        payload = [payload]
    if not isinstance(payload, list) or not all(isinstance(x, Mapping) for x in payload):
        raise ValueError("Product payload must be a list or object containing items")
    return payload

def _normalize(item: Mapping[str, Any], source: str) -> UnifiedProduct:
    product_id = _text(item.get("product_id", item.get("id")))
    attrs = item.get("attributes") or {}
    if not product_id or not isinstance(attrs, Mapping):
        raise ValueError("Each product needs product_id/id and object attributes")
    price = item.get("price")
    return UnifiedProduct(
        product_id=product_id, source=source, name=_text(item.get("name")),
        category=_text(item.get("category")) or None, attributes=dict(attrs),
        price=None if price is None else float(price),
        image_url=_url(item.get("image_url", item.get("imageUrl"))),
        product_url=_url(item.get("product_url", item.get("storeUrl"))),
        availability=_availability(item.get("availability"), item.get("isPublished")),
        merchant_id=_text(item.get("merchant_id", item.get("merchantId"))) or None,
        currency=_text(item.get("currency"), "VND") or "VND",
        updated_at=_text(item.get("updated_at", item.get("updatedAt"))) or None,
        marketplace=_text(item.get('marketplace')) or None,
    )

class SqlServerBackendAdapter:
    source = "sql_server"
    def normalize(self, payload: Any) -> list[UnifiedProduct]:
        return [_normalize(x, self.source) for x in _items(payload)]

class ExternalCatalogAdapter:
    source = "external"
    def normalize(self, payload: Any) -> list[UnifiedProduct]:
        return [_normalize(x, self.source) for x in _items(payload)]

class ExternalCatalogConnectorNotConfigured(RuntimeError):
    pass

def fetch_external_catalog(*_: Any, **__: Any) -> list[UnifiedProduct]:
    raise ExternalCatalogConnectorNotConfigured(
        "No marketplace API was called: external connector is not configured."
    )

def merge_products(*groups: Iterable[UnifiedProduct]) -> list[UnifiedProduct]:
    merged: dict[str, UnifiedProduct] = {}
    for group in groups:
        for product in group:
            merged.setdefault(product.namespaced_id, product)
    return list(merged.values())

def attach_source_metadata(ranked_items: Iterable[Mapping[str, Any]], products: Iterable[UnifiedProduct]) -> list[dict[str, Any]]:
    products = list(products)
    by_id = {}
    for product in products:
        # A bare ID shared by SQL/Shopee/Lazada is ambiguous. Require its full
        # key instead of silently attaching the last source's purchase link.
        by_id[product.product_id] = product if product.product_id not in by_id else None
    by_ns = {p.namespaced_id: p for p in products}
    output = []
    for item in ranked_items:
        result = dict(item)
        product = by_ns.get(_text(item.get("product_id"))) or by_id.get(_text(item.get("product_id")))
        if product is None:
            result.update(source="unknown", product_url=None, purchaseable=False)
        else:
            result.update(product_id=product.namespaced_id, source=product.source,
                         price=product.price, image_url=product.image_url,
                         product_url=product.product_url, availability=product.availability,
                         purchaseable=product.purchaseable)
        output.append(result)
    return output
