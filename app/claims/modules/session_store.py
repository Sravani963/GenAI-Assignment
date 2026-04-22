import threading
from typing import Optional

from loguru import logger

from app.claims.api.claims_models import ChatMessage, ConversationState
from app.enums import ConversationRole


class SessionStore:
    """Thread-safe in-memory store for warranty claim conversations."""

    def __init__(self):
        self.sessions: dict[str, ConversationState] = {}
        self.lock = threading.Lock()

    def get_or_create(self, session_id: Optional[str] = None) -> ConversationState:
        with self.lock:
            if session_id and session_id in self.sessions:
                return self.sessions[session_id]
            state = ConversationState()
            if session_id:
                state.session_id = session_id
            self.sessions[state.session_id] = state
            logger.info(f"Session created: {state.session_id}")
            return state

    def get(self, session_id: str) -> Optional[ConversationState]:
        with self.lock:
            return self.sessions.get(session_id)

    def add_message(self, session_id: str, role: ConversationRole, content: str):
        with self.lock:
            state = self.sessions.get(session_id)
            if state is None:
                raise KeyError(f"Session {session_id} not found")
            state.messages.append(ChatMessage(role=role, content=content))

    def delete(self, session_id: str) -> bool:
        with self.lock:
            return self.sessions.pop(session_id, None) is not None


session_store = SessionStore()
