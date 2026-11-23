from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from app.api.routes import health, body_shape, clip, recommendation, tryon_2d, tryon_3d, vision, moderation
from app.services.analyze_recommend_service import AnalyzeRecommendService
from app.services.tryon_2d_service import TryOn2DService
from app.services.tryon_3d_service import TryOn3DService
from app.services.vision_models import FashionNetService, VisionModelsService
from app.services.sentiment_service import FashionSentimentService
from app.services.moderation_service import ModerationService
from app.api.routes import product_trends

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    service = AnalyzeRecommendService()
    app.state.analyze_recommend_service = service
    app.state.tryon_2d_service = TryOn2DService()
    app.state.tryon_3d_service = TryOn3DService()
    app.state.fashionnet_service = FashionNetService()
    app.state.vision_models_service = VisionModelsService()
    app.state.sentiment_service = FashionSentimentService()
    app.state.sentiment_service.load()
    app.state.moderation_service = ModerationService()
    app.state.moderation_service.load()

    try:
        from app.services.unified_recommendation import is_ml_recommendation_enabled
        from app.services.recommendation_scorer import get_recommendation_scorer
        if is_ml_recommendation_enabled():
            scorer = get_recommendation_scorer()
            app.state.recommendation_scorer = scorer
            logger.info("✓ AI 3.5 RecommendationScorer loaded successfully (model: %s)",
                        scorer.metadata.get("model_name", "RandomForest"))
    except Exception as exc:
        logger.warning("AI 3.5 RecommendationScorer pre-warm note: %s", exc)

    try:
        yield
    finally:
        service.close()


app = FastAPI(title="FashionAI AI Service", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def request_validation_error(request, exc):
    if not request.url.path.startswith('/v1/'):
        return await request_validation_exception_handler(request, exc)
    # Do not echo images/catalog inputs or non-finite JSON numbers into errors.
    errors = [{k: e[k] for k in ('type', 'loc', 'msg')} for e in exc.errors()]
    return JSONResponse(status_code=422, content={'detail': {
        'code': 'invalid_contract', 'message': 'Invalid request contract', 'errors': errors}})


app.include_router(health.router)
app.include_router(body_shape.router)
app.include_router(clip.router)
app.include_router(recommendation.router)
app.include_router(tryon_2d.router)
app.include_router(tryon_3d.router)
app.include_router(vision.router)
app.include_router(product_trends.router)
app.include_router(moderation.router, prefix="/api/v1/ai")
