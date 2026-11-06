"""Public contract: reference predictions, never verified anatomy."""
from typing import Any, Literal
from pydantic import BaseModel, Field

Shape = Literal['apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle', 'unknown']


class ImageProcessingResponse(BaseModel):
    status: str
    rgb_invoked: bool
    reasons: list[str]


class RecommendedProduct(BaseModel):
    rank: int
    product_id: str
    name: str
    attributes: dict[str, str | None]
    ranking_score: float
    score_breakdown: dict[str, float]
    reasons: list[dict[str, Any]]
    shape_influence: dict[str, Any]
    selection_score: float | None = None
    diversity: dict[str, Any] | None = None


class RecommendationsResponse(BaseModel):
    status: str
    requested_count: int
    returned_count: int
    body_shape_policy: dict[str, Any]
    shape_influence_summary: dict[str, Any]
    warnings: list[str]
    items: list[RecommendedProduct]
    diversity_summary: dict[str, Any] | None = None


class AnalyzeAndRecommendResponse(BaseModel):
    status: str
    image_processing: ImageProcessingResponse
    predicted_shape: Shape
    confidence: float | None = Field(ge=0, le=1)
    reliability_level: Literal['high', 'medium', 'low']
    prediction_kind: Literal['reference_prediction', 'unknown']
    shape_verified: Literal[False]
    confidence_is_accuracy: Literal[False]
    warnings: list[str]
    warning_codes: list[str]
    unknown_reasons: list[str]
    recommendation_mode: str
    recommendations: RecommendationsResponse
