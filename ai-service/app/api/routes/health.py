from fastapi import APIRouter

router = APIRouter(tags=["health"])

@router.get("/health")
def health():
    # Liveness only; this does not assert that model weights are loaded.
    return {"status": "ok"}
