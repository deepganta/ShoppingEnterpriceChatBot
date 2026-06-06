from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any

import jwt
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from chatbot.auth import authenticate_customer, load_customer_context
from chatbot.graph import build_graph


load_dotenv()

ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"
DEFAULT_DB_PATH = ROOT_DIR / os.getenv("CHATBOT_DB_PATH", "database/ecommerce.db")
security = HTTPBearer(auto_error=False)


def _use_azure_sql() -> bool:
    return bool(
        os.getenv("AZURE_SQL_CONNECTION_STRING")
        or (
            os.getenv("AZURE_SQL_SERVER")
            and os.getenv("AZURE_SQL_DATABASE")
            and os.getenv("AZURE_SQL_USERNAME")
            and os.getenv("AZURE_SQL_PASSWORD")
        )
    )


def _ensure_local_database(db_path: Path) -> None:
    if _use_azure_sql() or db_path.exists():
        return
    subprocess.run([sys.executable, str(ROOT_DIR / "database" / "setup_db.py")], cwd=ROOT_DIR, check=True)


def _secret_key() -> str:
    secret = os.getenv("SECRET_KEY")
    if not secret:
        raise RuntimeError("SECRET_KEY must be configured before starting the API.")
    return secret


def _token_expiry_hours() -> int:
    return int(os.getenv("JWT_EXPIRY_HOURS", "24"))


def _build_graph():
    return build_graph(str(DEFAULT_DB_PATH))


PIPELINE = _build_graph()

app = FastAPI(title="A to Z Shopping Services Chatbot")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    token: str
    customer_id: str
    first_name: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[dict[str, str]] = Field(default_factory=list)


class ChatResponse(BaseModel):
    response: str
    route: str
    intent: str
    sources: list[str]
    history: list[dict[str, str]]


def create_access_token(customer_id: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(hours=_token_expiry_hours())
    payload = {"customer_id": customer_id, "exp": expires_at}
    return jwt.encode(payload, _secret_key(), algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, _secret_key(), algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired, please log in again.") from exc


def get_customer_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please log in to continue.")
    payload = decode_access_token(credentials.credentials)
    customer_id = payload.get("customer_id")
    if not customer_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token.")
    return customer_id


@app.on_event("startup")
async def startup_event() -> None:
    _ensure_local_database(DEFAULT_DB_PATH)


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "pipeline": "ready"}


@app.post("/auth/login", response_model=LoginResponse)
async def login(payload: LoginRequest) -> LoginResponse:
    result = authenticate_customer(payload.email, payload.password, str(DEFAULT_DB_PATH))
    if result.get("status") != "ok":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    customer_context = load_customer_context(result["customer_id"], str(DEFAULT_DB_PATH))
    if customer_context.get("error"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unable to load customer account.")

    token = create_access_token(result["customer_id"])
    return LoginResponse(token=token, customer_id=result["customer_id"], first_name=customer_context["first_name"])


@app.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    customer_id: Annotated[str, Depends(get_customer_id)],
    response: Response,
) -> ChatResponse:
    response.headers["Cache-Control"] = "no-store"

    if len(payload.history) > 20:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="History exceeds maximum depth.")
    for turn in payload.history:
        if turn.get("role") not in ("user", "assistant") or not isinstance(turn.get("content"), str):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed conversation history.")

    state = await PIPELINE.ainvoke({
        "raw_message": payload.message,
        "customer_id": customer_id,
        "conversation_history": payload.history,
    })

    if state.get("sanitization_status") == "blocked":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=state.get("sanitization_block_reason", "blocked"))
    if state.get("auth_status") == "unauthenticated":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=state.get("error_message", "Please log in to continue."))

    rag_chunks = state.get("rag_chunks") or []
    sources = list(dict.fromkeys(chunk.get("source_file", "") for chunk in rag_chunks if chunk.get("source_file")))
    bot_reply = state.get("generated_response") or "I'm sorry, I couldn't generate a response."
    updated_history = list(payload.history)
    updated_history.append({"role": "user", "content": payload.message})
    updated_history.append({"role": "assistant", "content": bot_reply})
    updated_history = updated_history[-10:]

    return ChatResponse(
        response=bot_reply,
        route=state.get("route", "unknown"),
        intent=state.get("intent", "unknown"),
        sources=sources,
        history=updated_history,
    )
