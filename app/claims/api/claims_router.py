from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import JSONResponse
from loguru import logger

from app.claims.api.claims_requests import ChatRequest
from app.claims.api import claims_service

claims_router = APIRouter(prefix="/claims", tags=["Claims"])


@claims_router.post("/chat")
async def chat(payload: ChatRequest):
    response = await claims_service.handle_chat(payload)
    return JSONResponse(status_code=response["status_code"], content=response)


@claims_router.post("/upload-image")
async def upload_image(
    session_id: str = Form(...),
    image_type: str = Form(..., description="One of: damage, receipt, serial_number"),
    file: UploadFile = File(...),
):
    image_bytes = await file.read()
    filename = file.filename or "upload.jpg"
    response = await claims_service.handle_image_upload(session_id, image_type, image_bytes, filename)
    return JSONResponse(status_code=response["status_code"], content=response)


@claims_router.get("/session/{session_id}")
async def get_session(session_id: str):
    response = await claims_service.get_session_snapshot(session_id)
    return JSONResponse(status_code=response["status_code"], content=response)
