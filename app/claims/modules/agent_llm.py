import json
from typing import Optional

from loguru import logger
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.claims.api.claims_models import ChatMessage, ClaimDecision, ConversationState, DamageReport
from app.claims.modules.rag_retriever import retrieve_policy
from app.claims.modules.prompts.agent_prompts import AGENT_SYSTEM_PROMPT
from app.enums import ClaimStatus, ConversationRole


def build_message_history(state: ConversationState, policy_context: str) -> list[dict]:
    messages = [{"role": "system", "content": AGENT_SYSTEM_PROMPT}]

    if policy_context:
        messages.append({
            "role": "system",
            "content": f"## Relevant VoltEdge Policy Context\n\n{policy_context}\n\nUse the above policy sections to justify your answers."
        })

    if state.claim_context.damage_report:
        report = state.claim_context.damage_report
        messages.append({
            "role": "system",
            "content": f"## Damage Report from Vision System\n\n```json\n{report.model_dump_json(indent=2)}\n```\n\nUse this damage assessment in your reasoning."
        })

    for msg in state.messages:
        messages.append({"role": msg.role.value, "content": msg.content})

    return messages


def extract_decision(text: str) -> Optional[ClaimDecision]:
    marker = "```decision"
    if marker not in text:
        return None
    try:
        start = text.index(marker) + len(marker)
        end = text.index("```", start)
        raw = text[start:end].strip()
        data = json.loads(raw)
        return ClaimDecision(
            status=ClaimStatus(data["status"]),
            reasoning=data["reasoning"],
            policy_references=data.get("policy_references", []),
            recommended_action=data.get("recommended_action", ""),
            confidence=float(data.get("confidence", 0.0)),
        )
    except Exception as e:
        logger.warning(f"Decision parse failed: {e}")
        return None


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
def call_llm(messages: list[dict]) -> str:
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=messages,
        max_tokens=2048,
        temperature=0.3,
    )
    return response.choices[0].message.content or ""


def run_reasoning_turn(state: ConversationState, user_message: str, damage_report: Optional[DamageReport] = None):
    state.messages.append(ChatMessage(role=ConversationRole.USER, content=user_message))

    if damage_report:
        state.claim_context.damage_report = damage_report
        state.claim_context.has_damage_photo = True

    rag_result = retrieve_policy(user_message)
    if rag_result.chunks:
        state.claim_context.policy_references = [c.content[:120] for c in rag_result.chunks]

    messages = build_message_history(state, rag_result.combined_context)
    assistant_reply = call_llm(messages)

    state.messages.append(ChatMessage(role=ConversationRole.ASSISTANT, content=assistant_reply))

    decision = extract_decision(assistant_reply)
    if decision:
        state.claim_context.decision = decision

    logger.info(f"Reasoning turn complete — session: {state.session_id}, has_decision: {decision is not None}")
    return assistant_reply, decision
