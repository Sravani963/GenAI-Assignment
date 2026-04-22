import os
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

from loguru import logger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.claims.api.claims_router import claims_router
from app.claims.modules.rag_indexer import index_policy_document


app = FastAPI(
    title="VoltEdge Warranty & Claims Agent",
    description=(
        "Multimodal autonomous agent for customer warranty support, "
        "policy reasoning (RAG), and visual damage verification."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(claims_router)

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.on_event("startup")
async def startup_event():
    logger.info(f"Starting VoltEdge Warranty Agent — env: {settings.app_env}")
    try:
        count = index_policy_document()
        logger.info(f"Policy index ready — {count} chunks loaded")
    except Exception as e:
        logger.error(f"Policy index failed: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("VoltEdge Warranty Agent shutting down")


@app.get("/health")
async def health_check():
    return JSONResponse(
        status_code=200,
        content={"status": "healthy", "version": "1.0.0", "service": "VoltEdge Warranty Agent"},
    )


@app.get("/")
async def serve_ui():
    return FileResponse("static/index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
    )
