from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.management import router as management_router
from app.api.webhooks import router as webhook_router
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="0.2.0")
app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(webhook_router, prefix=settings.api_prefix)
app.include_router(management_router, prefix=settings.api_prefix)


@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    return {"name": settings.app_name, "status": "running", "docs": "/docs"}
