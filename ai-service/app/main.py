from fastapi import FastAPI
from app.api.routes import health, body_shape, clip

# TODO: Add lifespan model loading when inference is implemented.
app = FastAPI(title="FashionAI AI Service")
app.include_router(health.router)
app.include_router(body_shape.router)
app.include_router(clip.router)
