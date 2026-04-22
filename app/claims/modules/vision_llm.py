import base64
import io
import json
from pathlib import Path

from loguru import logger
from openai import OpenAI
from PIL import Image
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.claims.api.claims_models import DamageReport, ImageAnalysisResponse
from app.claims.modules.prompts.vision_prompts import (
    DAMAGE_ANALYSIS_PROMPT,
    RECEIPT_EXTRACTION_PROMPT,
    SERIAL_NUMBER_PROMPT,
)
from app.enums import DamageSeverity


def validate_image(image_bytes: bytes, filename: str):
    extension = Path(filename).suffix.lstrip(".").lower()
    if extension not in settings.allowed_image_formats:
        return f"Unsupported format '{extension}'. Allowed: {settings.allowed_image_formats}"
    if len(image_bytes) > settings.max_image_size_bytes:
        return f"Image exceeds maximum size of {settings.max_image_size_mb} MB."
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
    except Exception:
        return "The uploaded file is not a valid image."
    return None


def encode_image_to_base64(image_bytes: bytes) -> str:
    return base64.b64encode(image_bytes).decode("utf-8")


def parse_json_response(raw: str) -> dict:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = [ln for ln in cleaned.split("\n") if not ln.strip().startswith("```")]
        cleaned = "\n".join(lines)
    return json.loads(cleaned)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
def call_vision_model(base64_image: str, prompt: str) -> str:
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}", "detail": "high"}},
            ],
        }],
        max_tokens=1024,
        temperature=0.1,
    )
    return response.choices[0].message.content or ""


def analyse_damage_image(image_bytes: bytes, filename: str) -> ImageAnalysisResponse:
    error = validate_image(image_bytes, filename)
    if error:
        return ImageAnalysisResponse(success=False, image_type="damage", error=error)
    try:
        raw = call_vision_model(encode_image_to_base64(image_bytes), DAMAGE_ANALYSIS_PROMPT)
        data = parse_json_response(raw)
        report = DamageReport(
            damage_detected=data.get("damage_detected", False),
            damage_type=data.get("damage_type"),
            severity=DamageSeverity(data.get("severity", "none")),
            affected_component=data.get("affected_component"),
            description=data.get("description", ""),
            confidence=float(data.get("confidence", 0.0)),
            indicators=data.get("indicators", []),
        )
        return ImageAnalysisResponse(success=True, image_type="damage", report=report)
    except Exception as e:
        logger.error(f"Damage analysis failed: {e}")
        return ImageAnalysisResponse(success=False, image_type="damage", error=f"Analysis failed: {e}")


def analyse_receipt_image(image_bytes: bytes, filename: str) -> ImageAnalysisResponse:
    error = validate_image(image_bytes, filename)
    if error:
        return ImageAnalysisResponse(success=False, image_type="receipt", error=error)
    try:
        raw = call_vision_model(encode_image_to_base64(image_bytes), RECEIPT_EXTRACTION_PROMPT)
        data = parse_json_response(raw)
        return ImageAnalysisResponse(success=True, image_type="receipt", extracted_text=data.get("extracted_text", raw))
    except Exception as e:
        logger.error(f"Receipt analysis failed: {e}")
        return ImageAnalysisResponse(success=False, image_type="receipt", error=f"Analysis failed: {e}")


def analyse_serial_image(image_bytes: bytes, filename: str) -> ImageAnalysisResponse:
    error = validate_image(image_bytes, filename)
    if error:
        return ImageAnalysisResponse(success=False, image_type="serial_number", error=error)
    try:
        raw = call_vision_model(encode_image_to_base64(image_bytes), SERIAL_NUMBER_PROMPT)
        data = parse_json_response(raw)
        return ImageAnalysisResponse(success=True, image_type="serial_number", extracted_text=data.get("serial_number", ""))
    except Exception as e:
        logger.error(f"Serial number analysis failed: {e}")
        return ImageAnalysisResponse(success=False, image_type="serial_number", error=f"Analysis failed: {e}")
