from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["clip"])

@router.post("/clip-score")
def clip_score():
    raise HTTPException(status_code=501, detail="CLIP scoring is planned for Sprint 3")
