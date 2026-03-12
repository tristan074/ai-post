from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routers.costs import router as costs_router
from src.api.routers.dashboard import router as dashboard_router
from src.api.routers.materials import router as materials_router
from src.api.routers.pipeline import router as pipeline_router
from src.api.routers.raw_contents import router as raw_contents_router
from src.api.routers.settings import router as settings_router
from src.api.routers.sources import router as sources_router
from src.api.routers.topics import router as topics_router

app = FastAPI(title="ai-post API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


app.include_router(costs_router)
app.include_router(dashboard_router)
app.include_router(materials_router)
app.include_router(pipeline_router)
app.include_router(raw_contents_router)
app.include_router(settings_router)
app.include_router(sources_router)
app.include_router(topics_router)
