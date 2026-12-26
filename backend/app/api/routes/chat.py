from fastapi import APIRouter, HTTPException
from app.chat import medication_bot, symptom_bot
from app.chat.llm import ChatUnavailableError
from app.chat.schemas import ChatRequest, MedicationChatRequest, MedicationChatResponse, SymptomChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])

# used for symptom chatbot
@router.post("/symptoms", response_model=SymptomChatResponse)
async def symptom_chat(request: ChatRequest) -> SymptomChatResponse:
    try:
        return await symptom_bot.run_turn(request)
    except ChatUnavailableError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

# used for medication chatbot
@router.post("/medications", response_model=MedicationChatResponse)
async def medication_chat(request: MedicationChatRequest) -> MedicationChatResponse:
    try:
        return await medication_bot.run_turn(request)
    except ChatUnavailableError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e
