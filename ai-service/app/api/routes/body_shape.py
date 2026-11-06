import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from app.schemas.body_shape import AnalyzeAndRecommendResponse
from app.services.analyze_recommend_service import ModelUnavailableError, UploadInputError

router = APIRouter(tags=["body-analysis"])
logger = logging.getLogger(__name__)

@router.post("/analyze-body")
def analyze_body():
    raise HTTPException(status_code=501, detail="Body analysis is not implemented yet")


def get_analyze_recommend_service(request: Request):
    return request.app.state.analyze_recommend_service


@router.post('/analyze-and-recommend', response_model=AnalyzeAndRecommendResponse,
             summary='RGB → dự đoán dáng tham khảo → Top 10 H&M',
             responses={413: {'description': 'Ảnh vượt 10 MiB'}, 415: {'description': 'MIME không hỗ trợ'},
                        422: {'description': 'Ảnh hoặc sở thích không hợp lệ'},
                        503: {'description': 'Model/catalog chưa sẵn sàng'}})
def analyze_and_recommend(image: UploadFile = File(..., description='Một ảnh JPEG/PNG/WEBP, tối đa 10 MiB'),
                          preferences: str | None = Form(None, description='JSON sở thích/bộ lọc theo preferences.example.json; tùy chọn'),
                          service=Depends(get_analyze_recommend_service)):
    # Sync route runs in FastAPI's thread pool; /health stays responsive.
    try:
        return service.analyze(image.file, image.content_type, preferences)
    except UploadInputError as exc:
        raise HTTPException(status_code=exc.status, detail={'code': exc.code, 'message': exc.message}) from exc
    except ModelUnavailableError as exc:
        logger.exception('Could not initialize analysis models/catalog')
        raise HTTPException(status_code=503, detail={'code': 'model_unavailable', 'message': 'Model hoặc catalog chưa sẵn sàng; kiểm tra log AI service.'}) from exc
    except Exception as exc:
        logger.exception('Analyze-and-recommend failed')
        raise HTTPException(status_code=500, detail={'code': 'analysis_failed', 'message': 'Không thể hoàn tất phân tích; kiểm tra log AI service.'}) from exc
    finally:
        image.file.close()
