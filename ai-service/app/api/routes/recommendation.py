"""Versioned push-catalog API; legacy routes keep their original contract."""
import json
import logging
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError

from app.api.routes.body_shape import get_analyze_recommend_service
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.services.analyze_recommend_service import ModelUnavailableError, UploadInputError
from app.services.body_measurements_classifier import (
    classify_from_measurements,
    fuse_image_and_measurements,
)
from app.services.catalog_hybrid import get_hm_catalog_image_audit, resolve_hm_image_path
from app.services.unified_recommendation import recommend

router = APIRouter(prefix='/v1', tags=['recommendation-3.5'])
logger = logging.getLogger(__name__)


@router.get('/hm-images/{article_id}.jpg', summary='Serve verified local H&M product image by article_id')
def get_hm_product_image(article_id: str):
    path = resolve_hm_image_path(article_id)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail={'code': 'hm_image_not_found', 'message': f'Local H&M image for article_id {article_id} does not exist on disk.'}
        )
    return FileResponse(path, media_type='image/jpeg')


@router.get('/hm-images-audit', summary='Report H&M catalog and local image coverage statistics')
def hm_images_audit():
    return get_hm_catalog_image_audit()


@router.post('/recommendations', response_model=RecommendationResponse,
             summary='Rank caller-supplied SQL Server and external products without an image')
def recommendations(
    request: RecommendationRequest,
    engine: Optional[str] = Query(None, description="Recommendation engine override: 'heuristic' or 'ml'"),
    include_hm_catalog: Optional[bool] = Query(None, description="Merge H&M catalog for joint ranking"),
    x_recommendation_engine: Optional[str] = Header(None, alias="X-Recommendation-Engine"),
    x_include_hm_catalog: Optional[str] = Header(None, alias="X-Include-Hm-Catalog"),
):
    selected_engine = engine or x_recommendation_engine
    use_hm = (
        include_hm_catalog
        if include_hm_catalog is not None
        else str(x_include_hm_catalog or '').strip().lower() in ('true', '1', 'yes', 'on')
    )
    return recommend(request, engine_override=selected_engine, include_hm_catalog=use_hm)


def parse_field(raw, name, limit):
    if len(raw.encode('utf-8')) > limit:
        raise UploadInputError(413, 'catalog_payload_too_large' if name == 'products' else 'field_too_large',
                                f'{name} exceeds {limit} bytes')
    try:
        return json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite JSON number')))
    except (ValueError, RecursionError) as exc:
        raise UploadInputError(422, 'invalid_json', f'{name} must contain valid JSON') from exc


@router.post('/analyze-and-recommend', response_model=RecommendationResponse,
             summary='Analyze uploaded image and/or body measurements and rank caller-supplied products',
             responses={413: {'description': 'Image or JSON exceeds limits'},
                        415: {'description': 'Unsupported image MIME'},
                        503: {'description': 'Model unavailable'}, 500: {'description': 'Inference failed'}})
def analyze_and_recommend(
    image: UploadFile | None = File(None), products: str = Form(...),
    measurements: str = Form('{}'),
    preferences: str = Form('{}'), filters: str = Form('{}'),
    catalog_status: str = Form('{}'),
    top_n: int = Form(3, ge=1, le=5),
    engine: Optional[str] = Query(None, description="Recommendation engine override: 'heuristic' or 'ml'"),
    include_hm_catalog: Optional[bool] = Query(None, description="Merge H&M catalog for joint ranking"),
    x_recommendation_engine: Optional[str] = Header(None, alias="X-Recommendation-Engine"),
    x_include_hm_catalog: Optional[str] = Header(None, alias="X-Include-Hm-Catalog"),
    service=Depends(get_analyze_recommend_service),
):
    try:
        payload = {'products': parse_field(products, 'products', 512 * 1024),
                   'preferences': parse_field(preferences, 'preferences', 16 * 1024),
                   'filters': parse_field(filters, 'filters', 16 * 1024),
                   'catalog_status': parse_field(catalog_status, 'catalog_status', 1024),
                   'top_n': top_n}
        request = RecommendationRequest.model_validate(payload)

        meas_dict = parse_field(measurements, 'measurements', 4096) if measurements and measurements.strip() != '{}' else {}
        has_meas_values = bool(meas_dict and any(meas_dict.get(k) is not None for k in ('bust', 'waist', 'hip')))

        # Check if an actual image file was uploaded
        has_image = bool(image and image.filename and image.file)

        if not has_image and not has_meas_values:
            raise UploadInputError(422, 'missing_input', 'Vui lòng cung cấp ảnh toàn thân hoặc số đo 3 vòng (ngực, eo, hông).')

        image_result = None
        if has_image:
            image_result = service.analyze(image.file, image.content_type, '{}')

        meas_result = None
        if has_meas_values:
            meas_result = classify_from_measurements(meas_dict.get('bust'), meas_dict.get('waist'), meas_dict.get('hip'))

        fused = fuse_image_and_measurements(image_result, meas_result)

        analysis = {
            'predicted_shape': fused['predicted_shape'],
            'confidence': fused['confidence'],
            'reliability_level': fused['reliability_level'],
            'prediction_kind': 'measurement_prediction' if fused['analysis_method'] == 'measurements_rule' else (
                'hybrid_prediction' if fused['analysis_method'] == 'hybrid_fusion' else 'reference_prediction'
            ),
            'shape_verified': fused['shape_verified'],
            'confidence_is_accuracy': False,
            'image_processing': image_result.get('image_processing') if image_result else None,
            'warnings': fused['warnings'],
            'warning_codes': image_result.get('warning_codes', []) if image_result else [],
            'unknown_reasons': fused['reasons'] if fused['predicted_shape'] == 'unknown' else [],
            'reasons': fused.get('reasons', []),
            'analysis_method': fused['analysis_method'],
            'measurement_ratios': fused['measurement_ratios'],
            'body_shape_source': fused['body_shape_source'],
        }

        selected_engine = engine or x_recommendation_engine
        use_hm = (
            include_hm_catalog
            if include_hm_catalog is not None
            else str(x_include_hm_catalog or '').strip().lower() in ('true', '1', 'yes', 'on')
        )
        return recommend(request, analysis, engine_override=selected_engine, include_hm_catalog=use_hm)
    except UploadInputError as exc:
        raise HTTPException(exc.status, detail={'code': exc.code, 'message': exc.message}) from exc
    except ValidationError as exc:
        raise HTTPException(422, detail={'code': 'invalid_contract', 'message': 'Invalid product/preferences contract',
                            'errors': exc.errors(include_url=False, include_context=False, include_input=False)}) from exc
    except ModelUnavailableError as exc:
        logger.exception('Model initialization failed')
        raise HTTPException(503, detail={'code': 'model_unavailable', 'message': 'Analysis models are unavailable'}) from exc
    except Exception as exc:
        logger.exception('Unified analysis failed')
        raise HTTPException(500, detail={'code': 'analysis_failed', 'message': 'Analysis failed; see server logs'}) from exc
    finally:
        if image and image.file:
            image.file.close()
