from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["body-analysis"])

@router.post("/analyze-body")
def analyze_body():
    raise HTTPException(status_code=501, detail="Body analysis is not implemented yet")
