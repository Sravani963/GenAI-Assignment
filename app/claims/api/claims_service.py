from loguru import logger

from app.claims.api.claims_requests import ChatRequest
from app.claims.api.claims_models import ImageAnalysisResponse
from app.claims.modules.agent_llm import run_reasoning_turn
from app.claims.modules.session_store import session_store
from app.claims.modules.vision_llm import (
    analyse_damage_image,
    analyse_receipt_image,
    analyse_serial_image,
)
from app.enums import ConversationRole


async def handle_chat(payload: ChatRequest) -> dict:
    try:
        state = session_store.get_or_create(payload.session_id)
        assistant_reply, decision = run_reasoning_turn(state, payload.message)

        response_data = {
            "session_id": state.session_id,
            "reply": assistant_reply,
            "claim_status": decision.status.value if decision else None,
            "decision": decision.model_dump() if decision else None,
        }

        logger.info(f"Chat handled — session: {state.session_id}")
        return {"status": True, "status_code": 200, "message": "Success", "data": response_data}

    except Exception as e:
        logger.error(f"handle_chat error: {e}")
        return {"status": False, "status_code": 500, "message": str(e), "data": None}


async def handle_image_upload(
    session_id: str,
    image_type: str,
    image_bytes: bytes,
    filename: str,
) -> dict:
    allowed_types = {"damage", "receipt", "serial_number"}

    if image_type not in allowed_types:
        return {
            "status": False,
            "status_code": 400,
            "message": f"image_type must be one of {allowed_types}",
            "data": None,
        }

    state = session_store.get(session_id)
    if state is None:
        return {
            "status": False,
            "status_code": 404,
            "message": "Session not found. Start a chat first.",
            "data": None,
        }

    try:
        if image_type == "damage":
            result = analyse_damage_image(image_bytes, filename)
            if result.success and result.report:
                state.claim_context.damage_report = result.report
                state.claim_context.has_damage_photo = True
                session_store.add_message(
                    session_id,
                    ConversationRole.SYSTEM,
                    f"[Vision System] Damage analysis complete: {result.report.description}",
                )
        elif image_type == "receipt":
            result = analyse_receipt_image(image_bytes, filename)
            if result.success:
                state.claim_context.has_proof_of_purchase = True
                session_store.add_message(
                    session_id,
                    ConversationRole.SYSTEM,
                    f"[Vision System] Receipt processed. Extracted: {result.extracted_text}",
                )
        else:
            result = analyse_serial_image(image_bytes, filename)
            if result.success and result.extracted_text:
                state.claim_context.serial_number = result.extracted_text
                state.claim_context.has_serial_photo = True
                session_store.add_message(
                    session_id,
                    ConversationRole.SYSTEM,
                    f"[Vision System] Serial number read: {result.extracted_text}",
                )

        logger.info(f"Image upload handled — session: {session_id}, type: {image_type}")
        return {
            "status": True,
            "status_code": 200,
            "message": "Image analysed successfully",
            "data": result.model_dump(),
        }

    except Exception as e:
        logger.error(f"handle_image_upload error: {e}")
        return {"status": False, "status_code": 500, "message": str(e), "data": None}


async def get_session_snapshot(session_id: str) -> dict:
    try:
        state = session_store.get(session_id)
        if state is None:
            return {
                "status": False,
                "status_code": 404,
                "message": "Session not found.",
                "data": None,
            }

        snapshot = {
            "session_id": state.session_id,
            "message_count": len(state.messages),
            "claim_context": state.claim_context.model_dump(),
            "created_at": state.created_at.isoformat(),
        }

        return {"status": True, "status_code": 200, "message": "Success", "data": snapshot}

    except Exception as e:
        logger.error(f"get_session_snapshot error: {e}")
        return {"status": False, "status_code": 500, "message": str(e), "data": None}
