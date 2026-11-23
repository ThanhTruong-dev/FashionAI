"""Versioned C# integration contract; no implicit catalog or training labels."""
from typing import Annotated, Literal
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter, model_validator
from app.schemas.body_shape import ImageProcessingResponse

_HTTP_URL_ADAPTER = TypeAdapter(HttpUrl)


def _validate_image_url(value: str) -> str:
    cleaned = value.strip()
    if (
        (cleaned.startswith('/v1/hm-images/') or cleaned.startswith('/uploads/'))
        and '..' not in cleaned
        and not any(ch.isspace() for ch in cleaned)
    ):
        return cleaned
    return str(_HTTP_URL_ADAPTER.validate_python(cleaned))


Shape = Literal['apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle', 'unknown']
Source = Literal['sql_server', 'external', 'csv']
Text = Annotated[str, Field(strict=True, min_length=1, max_length=200, pattern=r'\S')]
Values = Annotated[list[Text], Field(max_length=50)]
Money = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
ImageUrl = Annotated[str, AfterValidator(_validate_image_url)]


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Attributes(Contract):
    product_type_name: Text | None = None
    colour_group_name: Text | None = None
    graphical_appearance_name: Text | None = None
    # H&M audience metadata; SQL/Merchant products may legitimately omit it.
    index_group_name: Text | None = None
    detail_desc: Annotated[str, Field(max_length=4000)] = ''
    styles: Values = Field(default_factory=list)
    occasions: Values = Field(default_factory=list)


class Product(Contract):
    product_id: Text
    source: Source
    marketplace: Literal['shopee', 'lazada'] | None = None
    name: Text
    category: Text | None = None
    attributes: Attributes = Field(default_factory=Attributes)
    price: Money | None = None
    currency: Literal['VND'] = 'VND'
    image_url: ImageUrl | None = None
    product_url: HttpUrl | None = None
    availability: Literal['available', 'unavailable', 'unknown']
    merchant_id: Text | None = None
    updated_at: Annotated[str, Field(max_length=100)] | None = None

    @model_validator(mode='after')
    def marketplace_identity(self):
        if (self.source == 'external') != (self.marketplace is not None):
            raise ValueError('external requires marketplace; sql_server requires marketplace=null')
        return self


class Preferences(Contract):
    product_types: Values = Field(default_factory=list)
    colours: Values = Field(default_factory=list)
    patterns: Values = Field(default_factory=list)
    keywords: Values = Field(default_factory=list)
    styles: Values = Field(default_factory=list)
    occasions: Values = Field(default_factory=list)


class Filters(Contract):
    min_price: Money | None = None
    max_price: Money | None = None
    categories: Values = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list, max_length=2)
    exclude_product_keys: Values = Field(default_factory=list)

    @model_validator(mode='after')
    def price_range(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError('min_price must not exceed max_price')
        return self


class CatalogStatus(Contract):
    sql_server: Literal['ok', 'error', 'not_requested'] = 'ok'
    external: Literal['ok', 'error', 'not_requested'] = 'not_requested'


class RecommendationRequest(Contract):
    products: list[Product] = Field(max_length=2000)
    preferences: Preferences = Field(default_factory=Preferences)
    filters: Filters = Field(default_factory=Filters)
    catalog_status: CatalogStatus = Field(default_factory=CatalogStatus)
    body_shape: Shape = 'unknown'
    top_n: int = Field(default=3, ge=1, le=5)


class RankedProduct(Product):
    product_key: str
    rank: int
    score: float
    reason: str
    score_breakdown: dict[str, float]
    suitability_score: float | None = None


class Analysis(Contract):
    predicted_shape: Shape
    confidence: float | None = Field(default=None, ge=0, le=1)
    reliability_level: Literal['low', 'medium', 'high'] = 'low'
    prediction_kind: Literal['reference_prediction', 'measurement_prediction', 'hybrid_prediction', 'unknown'] = 'reference_prediction'
    shape_verified: bool = False
    confidence_is_accuracy: Literal[False] = False
    image_processing: ImageProcessingResponse | None = None
    warnings: list[str] = Field(default_factory=list)
    warning_codes: list[str] = Field(default_factory=list)
    unknown_reasons: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    analysis_method: Literal['image_resnet18', 'measurements_rule', 'hybrid_fusion', 'none'] | None = None
    measurement_ratios: dict[str, float] | None = None
    body_shape_source: Literal['predicted', 'user_selected', 'measurements', 'hybrid', 'unknown'] | None = None


class RecommendationResponse(Contract):
    api_version: Literal['1.0'] = '1.0'
    engine_version: str = 'recommendation_3.5_unified_v1'
    status: Literal['ok', 'insufficient_matches']
    requested_count: int = Field(default=3, ge=1, le=5)
    returned_count: int
    eligible_count: int
    warnings: list[str]
    catalog_status: CatalogStatus
    body_shape: Shape
    body_shape_source: Literal['predicted', 'user_selected', 'measurements', 'hybrid', 'unknown'] = 'unknown'
    shape_verified: bool = False
    score_is_probability: bool = False
    analysis: Analysis | None = None
    items: list[RankedProduct]
