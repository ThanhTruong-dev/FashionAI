from typing import Any,Literal
from pydantic import BaseModel,Field


class AttributePrediction(BaseModel):
    class_id:int
    label:str
    confidence:float=Field(ge=0,le=1)


class FashionNetResponse(BaseModel):
    model:Literal['fashionnet_local_v1']
    status:Literal['ok']
    attributes:dict[str,list[AttributePrediction]]
    embedding:list[float]|None
    embedding_dimension:Literal[256]
    confidence_is_accuracy:Literal[False]
    warnings:list[str]


class ImageCoordinates(BaseModel):
    width:int
    height:int
    coordinates:Literal['exif_corrected_pixels']


class PoseResponse(BaseModel):
    schema_version:int
    stage:Literal['pose_detection']
    model:Literal['yolov8n-pose']
    status:Literal['no_person','multiple_people','insufficient_keypoints','pose_ready']
    message:str
    person_count:int
    image:ImageCoordinates
    thresholds:dict[str,float]
    required_keypoints:list[str]
    persons:list[dict[str,Any]]
    body_shape:None
    body_measurements:None
    limitations:list[str]
    inference:dict[str,Any]


class SegInstance(BaseModel):
    person_id:int
    bbox_xyxy:list[float]=Field(min_length=4,max_length=4)
    confidence:float=Field(ge=0,le=1)
    mask_available:bool
    mask_coverage:float|None=Field(ge=0,le=1)
    mask_png_base64:str|None


class SegResponse(BaseModel):
    model:Literal['yolov8n-seg']
    status:Literal['ok','no_person']
    person_count:int
    image:ImageCoordinates
    mask_encoding:str
    instances:list[SegInstance]
    warnings:list[str]


class TryOnReadiness(BaseModel):
    status:Literal['blocked','configured_unverified']
    model_id:Literal['catvton_sd15']
    available:bool
    blockers:list[str]
    missing_dependencies:list[str]
    cuda_available:bool
    gpu_vram_gib:float|None
    usage_scope:Literal['noncommercial_research']
    real_inference_verified:Literal[False]
    garment_mask_required:Literal[True]
    warnings:list[str]


class TryOn2DStatusResponse(BaseModel):
    available:bool
    status:Literal['ready','blocked']
    model_id:str
    model_version:str
    training_mode:str
    trained_epochs:int|None=None
    validation_metrics:dict[str,Any]|None=None
    supported_categories:list[str]
    device:str
    blockers:list[str]
    warnings:list[str]


class TryOn2DResponse(BaseModel):
    status:Literal['ok']
    model_id:str
    model_version:str
    training_mode:str
    category_used:Literal['upper','lower','dress']
    garment_extraction_mode:str
    inference_ms:int
    image_width:int
    image_height:int
    result_image_base64:str
    warped_garment_base64:str
    warnings:list[str]
