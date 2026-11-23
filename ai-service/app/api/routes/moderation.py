from typing import List

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(tags=["content-moderation"])


class ModeratePostRequest(BaseModel):
    caption: str = Field(max_length=2000)
    imageUrls: List[str] = Field(min_length=1, max_length=6)


class ModeratePostResponse(BaseModel):
    decision: str
    nsfwScore: float
    toxicScore: float
    flags: List[str]


@router.post("/moderate-post", response_model=ModeratePostResponse)
def moderate_post(request: ModeratePostRequest, http_request: Request):
    try:
        return http_request.app.state.moderation_service.moderate_post_content(request.caption, request.imageUrls)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Moderation models are unavailable") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Moderation could not be completed; manual review is required") from exc
