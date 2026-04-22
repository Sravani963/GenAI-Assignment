from typing import Optional

from pydantic import BaseModel, Field

from app.enums import ClaimStatus
from app.claims.api.claims_models import ClaimDecision, DamageReport


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=5000)


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    claim_status: Optional[ClaimStatus] = None
    damage_report: Optional[DamageReport] = None
    decision: Optional[ClaimDecision] = None
