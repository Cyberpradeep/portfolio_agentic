"""
Conversational 3D Agentic Portfolio | FastAPI Gateway
------------------------------------------------------
Acts as the central HTTP/WebSocket gateway orchestrating:
- Modular Voice AI Pipeline (/audio)
- Modular Secondary Text Agent (/text)
- Deterministic Contact & Resume Dispatch (/api/contact, /api/resume)
- Multi-User Session-Scoped Event Stream (/events)
- 3D Assets & Static File Hosting
"""

import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

import asyncio
import json
import re
import time
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pipecat.frames.frames import InterruptionFrame

from config import (
    ALLOWED_ORIGINS,
    CONTACT_RATE_LIMIT_PER_MIN,
    FRONTEND_DIR,
    HOST,
    MAX_VOICE_SESSIONS,
    MAX_VOICE_SESSIONS_PER_IP,
    MODEL_PATH,
    PORT,
    TEXT_RATE_LIMIT_PER_MIN,
    VOICE_MODEL,
)
from core.connection_registry import connection_registry
from core.rate_limiter import VoiceConcurrencyGuard, get_client_ip, rate_limiter
from core.services import email_service
from core.services.data_service import preload_all_data
from core.session_manager import session_manager
from text.agent import handle_text_query
from voice.pipeline import run_voice_session

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
voice_guard = VoiceConcurrencyGuard(
    max_total=MAX_VOICE_SESSIONS,
    max_per_ip=MAX_VOICE_SESSIONS_PER_IP,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Preload knowledge base JSONs into memory for zero-latency queries
    preload_all_data()
    yield


app = FastAPI(title="Pradeep Selladurai AI Digital Twin", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS if ALLOWED_ORIGINS else ["*"],
    allow_credentials=bool(ALLOWED_ORIGINS),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


# --------------------------------------------------------------------------
# Static Assets & Navigation Endpoints
# --------------------------------------------------------------------------
@app.get("/")
async def root():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/favicon.ico")
async def favicon_ico():
    fav = FRONTEND_DIR / "favicon.ico"
    if fav.exists():
        return FileResponse(str(fav), media_type="image/x-icon")
    fav_svg = FRONTEND_DIR / "favicon.svg"
    if fav_svg.exists():
        return FileResponse(str(fav_svg), media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="Favicon not found")


@app.get("/favicon.svg")
async def favicon_svg():
    fav = FRONTEND_DIR / "favicon.svg"
    if fav.exists():
        return FileResponse(str(fav), media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="Favicon not found")


@app.get("/favicon.png")
async def favicon_png():
    fav = FRONTEND_DIR / "favicon.png"
    if fav.exists():
        return FileResponse(str(fav), media_type="image/png")
    raise HTTPException(status_code=404, detail="Favicon not found")


@app.get("/model.glb")
async def model_glb():
    if not MODEL_PATH.exists():
        raise HTTPException(status_code=404, detail="GLB model not found")
    return FileResponse(str(MODEL_PATH), media_type="model/gltf-binary")


@app.get("/health")
async def health():
    return {"ok": True, "model": VOICE_MODEL}


# --------------------------------------------------------------------------
# Multi-User Session-Scoped SSE Channel
# --------------------------------------------------------------------------
@app.get("/events")
async def events(session_id: Optional[str] = Query(None)):
    """
    Server-Sent Events channel scoped strictly to session_id,
    preventing event bleed between different users.
    """
    sid = session_id or "default_session"
    queue = asyncio.Queue()
    connection_registry.register_sse_queue(sid, queue)

    async def stream():
        try:
            await queue.put({"type": "status", "state": "ready", "session_id": sid})
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            connection_registry.unregister_sse_queue(sid, queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive"
        }
    )


# --------------------------------------------------------------------------
# Secondary Text Agent Endpoint
# --------------------------------------------------------------------------
class TextMessage(BaseModel):
    text: str
    session_id: Optional[str] = None


@app.post("/text")
async def send_text(message: TextMessage, request: Request):
    client_ip = get_client_ip(request)
    allowed, retry_after = rate_limiter.allow("text", client_ip, TEXT_RATE_LIMIT_PER_MIN)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Please wait {retry_after}s before sending another query.",
            headers={"Retry-After": str(retry_after)},
        )

    text = (message.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    if len(text) > 1500:
        raise HTTPException(status_code=400, detail="Query exceeds maximum length of 1500 characters")

    sid = message.session_id or "default_session"
    session_manager.reset_activity(sid)

    # Clean interruption: if the user was actively speaking on voice, interrupt voice output
    voice_task = connection_registry.get_task(sid)
    if voice_task:
        try:
            await voice_task.queue_frames([InterruptionFrame()])
        except Exception:
            pass

    print(f"[TEXT_INPUT] session={sid} query={text!r}")
    res = await handle_text_query(text, session_id=sid)
    return {"ok": True, "mode": "text", **res}


# --------------------------------------------------------------------------
# Deterministic Contact & Resume Endpoints
# --------------------------------------------------------------------------
class ContactRequest(BaseModel):
    email: str
    message: str
    subject: Optional[str] = "Portfolio Inquiry"


class ResumeRequest(BaseModel):
    email: str


@app.post("/api/contact")
async def submit_contact(payload: ContactRequest, request: Request):
    client_ip = get_client_ip(request)
    allowed, retry_after = rate_limiter.allow("contact", client_ip, CONTACT_RATE_LIMIT_PER_MIN)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests. Please wait {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    email = (payload.email or "").strip()
    msg = (payload.message or "").strip()
    subj = (payload.subject or "Portfolio Inquiry").strip()[:100]

    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(msg) < 3 or len(msg) > 2000:
        raise HTTPException(status_code=400, detail="Message must be between 3 and 2000 characters.")

    res = await email_service.send_contact_email_async(email, msg, subj)
    if not res.get("success"):
        detail = res.get("message") or res.get("error") or "Unable to send email right now."
        status_code = 503 if "not configured" in detail.lower() else 502
        raise HTTPException(status_code=status_code, detail=detail)

    return {"ok": True, "message": "Your message has been delivered to Pradeep."}


@app.post("/api/resume")
async def request_resume(payload: ResumeRequest, request: Request):
    client_ip = get_client_ip(request)
    allowed, retry_after = rate_limiter.allow("resume", client_ip, CONTACT_RATE_LIMIT_PER_MIN)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests. Please wait {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    email = (payload.email or "").strip()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    res = await email_service.send_resume_async(email)
    if not res.get("success"):
        detail = res.get("message") or res.get("error") or "Unable to dispatch resume right now."
        status_code = 503 if "not configured" in detail.lower() else 502
        raise HTTPException(status_code=status_code, detail=detail)

    return {"ok": True, "message": f"Resume sent to {email}."}


# --------------------------------------------------------------------------
# Voice AI WebSocket Endpoint
# --------------------------------------------------------------------------
@app.websocket("/audio")
async def audio_socket(websocket: WebSocket):
    client_ip = get_client_ip(websocket)
    allowed, reason = voice_guard.try_acquire(client_ip)
    await websocket.accept()
    if not allowed:
        try:
            await websocket.send_json({"type": "error", "message": reason})
            await websocket.close(code=1013, reason=reason)
        except Exception:
            pass
        return

    try:
        query_params = dict(websocket.query_params)
        session_id = query_params.get("session_id")
        if not session_id or not session_id.strip():
            session_id = f"sess_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        await run_voice_session(websocket, session_id)
    finally:
        voice_guard.release(client_ip)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
