from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict

router = APIRouter(prefix="/api/v1/ai", tags=["product-trends"])


class ProductTrendRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    product_id: int = Field(alias="productId", gt=0)
    product_name: str = Field(alias="productName", min_length=1, max_length=200)
    comments: list[str] = Field(default_factory=list)
    ai_feedbacks: list[dict[str, Any]] = Field(default_factory=list, alias="aiFeedbacks")
    metrics: dict[str, Any] = Field(default_factory=dict)


@router.post("/analyze-product-trends")
def analyze_product_trends(payload: ProductTrendRequest, request: Request):
    service = request.app.state.sentiment_service
    if not service._available:
        raise HTTPException(status_code=503, detail="Local product sentiment model is not available.")
    return service.analyze_product_trends(
        payload.product_id, payload.product_name, payload.comments,
        payload.ai_feedbacks, payload.metrics,
    )
