import uuid
from datetime import UTC, datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.enums import ClaimStatus, ConversationRole, DamageSeverity


class DamageReport(BaseModel):
    damage_detected: bool = False
    damage_type: Optional[str] = None
    severity: DamageSeverity = DamageSeverity.NONE
    affected_component: Optional[str] = None
    description: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    indicators: list[str] = Field(default_factory=list)


class ClaimDecision(BaseModel):
    status: ClaimStatus
    reasoning: str
    policy_references: list[str] = Field(default_factory=list)
    recommended_action: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ClaimContext(BaseModel):
    serial_number: Optional[str] = None
    component: Optional[str] = None
    issue_description: Optional[str] = None
    purchase_date: Optional[str] = None
    has_proof_of_purchase: bool = False
    has_damage_photo: bool = False
    has_serial_photo: bool = False
    damage_report: Optional[DamageReport] = None
    policy_references: list[str] = Field(default_factory=list)
    decision: Optional[ClaimDecision] = None


class ChatMessage(BaseModel):
    role: ConversationRole
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ConversationState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    messages: list[ChatMessage] = Field(default_factory=list)
    claim_context: ClaimContext = Field(default_factory=ClaimContext)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PolicyChunk(BaseModel):
    content: str
    source: str
    chunk_id: str
    relevance_score: float = 0.0


class RAGResult(BaseModel):
    query: str
    chunks: list[PolicyChunk] = Field(default_factory=list)
    combined_context: str = ""


class ImageAnalysisResponse(BaseModel):
    success: bool
    image_type: str
    report: Optional[DamageReport] = None
    extracted_text: Optional[str] = None
    error: Optional[str] = None
