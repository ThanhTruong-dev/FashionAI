import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from app.services.analyze_recommend_service import ModelUnavailableError, UploadInputError
from app.services.upload_images import decode_upload
from app.schemas.vision import FashionNetResponse,PoseResponse,SegResponse

router=APIRouter(prefix='/v1',tags=['vision-3.1-3.3'])
logger=logging.getLogger(__name__)


def get_vision(request: Request):
    return request.app.state.vision_models_service


def get_fashionnet(request: Request):
    return request.app.state.fashionnet_service


def infer(upload,function):
    image=None
    try:
        image=decode_upload(upload.file,upload.content_type)
        return function(image)
    except UploadInputError as exc:
        raise HTTPException(exc.status,detail={'code':exc.code,'message':exc.message}) from exc
    except ModelUnavailableError as exc:
        logger.exception('Vision model unavailable')
        raise HTTPException(503,detail={'code':'model_unavailable','message':'Local model/label assets are unavailable'}) from exc
    except Exception as exc:
        logger.exception('Vision inference failed')
        raise HTTPException(500,detail={'code':'vision_inference_failed','message':'Vision inference failed; inspect service logs'}) from exc
    finally:
        if image is not None:
            image.close()
        upload.file.close()


@router.post('/fashionnet/analyze',response_model=FashionNetResponse,summary='Product image → FashionNet type/colour/pattern, optional embedding')
def fashionnet_analyze(image: UploadFile=File(...),include_embedding: bool=Form(False),service=Depends(get_fashionnet)):
    return infer(image,lambda im: service.analyze(im,include_embedding))


@router.post('/pose',response_model=PoseResponse,summary='Image → all detected people and 17 COCO keypoints')
def pose(image: UploadFile=File(...),service=Depends(get_vision)):
    return infer(image,service.analyze_pose)


@router.post('/segment',response_model=SegResponse,summary='Image → person segmentation metadata and optional PNG masks')
def segment(image: UploadFile=File(...),include_masks: bool=Form(False),service=Depends(get_vision)):
    return infer(image,lambda im: service.segment(im,include_masks))
