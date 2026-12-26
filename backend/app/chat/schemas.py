from typing import Literal
from pydantic import BaseModel, Field, model_validator
from shared import Medication, Symptom
from triage.red_flags import RedFlagMatch

MAX_TURNS = 40
MAX_MESSAGE_CHARS = 2000


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class ChatRequest(BaseModel):
    """The full conversation so far. The server keeps no chat state."""

    messages: list[ChatMessage] = Field(min_length=1, max_length=MAX_TURNS)

    @model_validator(mode="after")
    def ends_with_user(self) -> "ChatRequest":
        if self.messages[-1].role != "user":
            raise ValueError("the last message must be from the user")
        return self


# ---------------------------------------------------------------------------
# Symptom chat
# ---------------------------------------------------------------------------

class SymptomChatResponse(BaseModel):
    reply: str

    # ML-ready: names are dataset columns, severity 1-10. Send these as
    # TriageRequest.symptoms once ready_for_prediction is true.
    symptoms: list[Symptom]

    # Mapped to a known symptom, but the user hasn't rated severity yet
    pending_severity: list[str]

    # Things the user described that have no matching model feature. The model
    # can't use them; the app can still show them or pass them along as notes.
    unmatched: list[str]

    # Deterministic rules from triage/red_flags.py, never the LLM's judgment
    red_flags: list[RedFlagMatch]
    emergency: bool

    ready_for_prediction: bool


# ---------------------------------------------------------------------------
# Medication chat
# ---------------------------------------------------------------------------

class MedicationChatRequest(ChatRequest):
    # What the user's profile already lists, e.g. "Lisinopril 10 mg, once daily".
    # The chat starts from this list so the user can add to it or remove from it.
    current_medications: list[str] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def short_entries(self) -> "MedicationChatRequest":
        self.current_medications = [m.strip()[:200] for m in self.current_medications if m.strip()]
        return self


class MedicationDraft(BaseModel):
    """A medication the user mentioned that can't become a shared.Medication yet."""

    name: str
    missing: list[str]  # e.g. ["frequency"], ["unit"]


class MedicationChatResponse(BaseModel):
    reply: str

    # ML-ready: send as Demographic.medications
    medications: list[Medication]

    incomplete: list[MedicationDraft]

    # The user has confirmed their list (possibly empty: "I don't take anything")
    ready_for_prediction: bool
