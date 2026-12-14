
from uuid import uuid4
from voice.twilio_voice import router as twilio_router
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from voice.conversation import CareCallConversation
from voice.safety import check_emergency

app = FastAPI(
    title="CareCall API",
    description="A free-first AI assistant for basic health guidance.",
    version="0.2.0",
)
app.include_router(twilio_router)

sessions = {}


class ChatRequest(BaseModel):
    session_id: str
    message: str


@app.get("/")
def home():
    return {
        "message": "Welcome to CareCall!",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": "CareCall",
    }


@app.post("/sessions")
def create_session():
    session_id = str(uuid4())
    conversation = CareCallConversation()
    sessions[session_id] = conversation

    return {
        "session_id": session_id,
        "carecall_response": conversation.start(),
    }


@app.post("/chat")
def chat(request: ChatRequest):
    conversation = sessions.get(request.session_id)

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found. Start a new conversation.",
        )

    safety_result = check_emergency(request.message)

    if safety_result["emergency"]:
        conversation.finished = True

        return {
            "session_id": request.session_id,
            "user_message": request.message,
            "emergency": True,
            "carecall_response": safety_result["message"],
            "category": conversation.category,
        }

    response = conversation.process_message(request.message)

    return {
        "session_id": request.session_id,
        "user_message": request.message,
        "emergency": False,
        "carecall_response": response,
        "category": conversation.category,
        "decision_assessment": conversation.decision_assessment,
    }
