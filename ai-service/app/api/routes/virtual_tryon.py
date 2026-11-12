import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile

from app.services.analyze_recommend_service import UploadInputError
from app.services.upload_images import decode_upload
from app.services.virtual_tryon import TryOnUnavailable, readiness
from app.schemas.vision import TryOnReadiness

router=APIRouter(prefix='/v1/virtual-try-on',tags=['virtual-try-on-3.6'])
logger=logging.getLogger(__name__)


def get_service(request: Request):
    return request.app.state.virtual_tryon_service


@router.get('/readiness',response_model=TryOnReadiness,summary='VTO prerequisites; configured is not an inference or quality guarantee')
def get_readiness():
    return readiness()


@router.post('',response_class=Response,summary='Research VTO: uploaded person, garment and explicit replacement mask',
             responses={200:{'content':{'image/png':{}},'description':'Actual generated preview only'},
                        413:{'description':'Image too large'},415:{'description':'Unsupported MIME'},
                        422:{'description':'Invalid image/mask/options'},429:{'description':'Worker busy'},
                        503:{'description':'VTO unavailable; no generated image'},504:{'description':'Inference timeout'}})
def virtual_try_on(person_image: UploadFile=File(...),garment_image: UploadFile=File(...),
                   mask_image: UploadFile=File(...),
                   seed: Annotated[int,Form(ge=0,le=4294967295)]=42,
                   steps: Annotated[int,Form(ge=10,le=50)]=30,service=Depends(get_service)):
    images=[]
    try:
        for upload in (person_image,garment_image,mask_image):
            images.append(decode_upload(upload.file,upload.content_type))
        content=service.generate(*images,seed=seed,steps=steps)
        return Response(content,media_type='image/png',headers={'Cache-Control':'no-store',
                        'X-FashionAI-Model':'catvton_sd15','X-FashionAI-Usage':'noncommercial_research'})
    except UploadInputError as exc:
        raise HTTPException(exc.status,detail={'code':exc.code,'message':exc.message}) from exc
    except TryOnUnavailable as exc:
        raise HTTPException(503,detail={'code':'try_on_unavailable','message':'Virtual Try-On is blocked by runtime/model prerequisites',
                            'readiness':exc.readiness}) from exc
    except Exception as exc:
        logger.exception('VTO failed')
        raise HTTPException(500,detail={'code':'try_on_failed','message':'Try-on inference failed; no preview generated'}) from exc
    finally:
        for image in images:
            image.close()
        for upload in (person_image,garment_image,mask_image):
            upload.file.close()
