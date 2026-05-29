"""FastAPI server: the glue between the browser and the ASR -> LLM -> TTS pipeline.

Endpoints
---------
GET  /                -> serves the single-page web UI (static index.html)
POST /api/voice       -> multipart audio in, JSON {audio_b64, transcript, reply, latency} out
POST /api/text        -> text in, same JSON out (handy for debugging without a mic)
GET  /api/health      -> liveness probe
GET  /api/intro       -> first assistant turn (so the UI can greet the user on load)
"""

from __future__ import annotations

import asyncio
import base64
import os
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

from llm import generate_reply           # noqa: E402
from prompts import SYSTEM_PROMPT, build_messages  # noqa: E402
from stt import transcribe               # noqa: E402
from tts import synthesize               # noqa: E402

# ---------------------------------------------------------------------------

app = FastAPI(title="Voice Interview Coach")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store. For a 1-user demo this is fine. For production,
# back it with Redis or SQLite keyed by a session cookie.
_SESSIONS: dict[str, list[dict]] = {}


def _session(session_id: str) -> list[dict]:
    return _SESSIONS.setdefault(session_id, [])


# ---------------------------------------------------------------------------
# Static frontend
# ---------------------------------------------------------------------------

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@app.get("/")
async def root() -> FileResponse:
    index = FRONTEND_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="frontend/index.html missing")
    return FileResponse(index)


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

class TextRequest(BaseModel):
    text: str
    session_id: str = "default"


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "llm_model": os.getenv("LLM_MODEL"),
        "llm_base_url": os.getenv("LLM_BASE_URL"),
        "stt_model": os.getenv("STT_MODEL"),
        "tts_voice": os.getenv("TTS_VOICE"),
    }


@app.get("/api/intro")
async def intro(session_id: str = "default") -> dict[str, Any]:
    """Generate the assistant's opening turn and reset the session."""
    _SESSIONS[session_id] = []
    seed = "Please greet me in one sentence and then ask which area I want to practise."
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": seed}]

    reply, llm_ms = generate_reply(messages)
    audio_bytes, tts_ms = await synthesize(reply)

    _session(session_id).append({"role": "user", "content": seed})
    _session(session_id).append({"role": "assistant", "content": reply})

    return {
        "transcript": "(session start)",
        "reply": reply,
        "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
        "audio_mime": "audio/mpeg",
        "latency": {"stt_ms": 0, "llm_ms": int(llm_ms * 1000), "tts_ms": int(tts_ms * 1000)},
    }


@app.post("/api/text")
async def text_turn(req: TextRequest) -> dict[str, Any]:
    """Same flow as /api/voice but skips ASR. Useful for debugging on phone keyboards
    or when the mic is misbehaving."""
    history = _session(req.session_id)
    messages = build_messages(history, req.text)

    reply, llm_ms = generate_reply(messages)
    audio_bytes, tts_ms = await synthesize(reply)

    history.append({"role": "user", "content": req.text})
    history.append({"role": "assistant", "content": reply})

    return {
        "transcript": req.text,
        "reply": reply,
        "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
        "audio_mime": "audio/mpeg",
        "latency": {"stt_ms": 0, "llm_ms": int(llm_ms * 1000), "tts_ms": int(tts_ms * 1000)},
    }


@app.post("/api/voice")
async def voice_turn(
    audio: UploadFile = File(...),
    session_id: str = "default",
) -> dict[str, Any]:
    """Full pipeline: audio in -> transcript + reply + spoken reply out."""
    raw = await audio.read()
    if not raw:
        raise HTTPException(status_code=400, detail="empty audio")

    total_t0 = time.perf_counter()

    # 1) ASR (runs on a thread so the event loop stays responsive)
    transcript, stt_s = await asyncio.to_thread(transcribe, raw)
    if not transcript:
        return JSONResponse(
            status_code=200,
            content={
                "transcript": "",
                "reply": "I didn't catch that. Could you repeat please?",
                "audio_b64": None,
                "audio_mime": None,
                "latency": {"stt_ms": int(stt_s * 1000), "llm_ms": 0, "tts_ms": 0},
            },
        )

    # 2) LLM
    history = _session(session_id)
    messages = build_messages(history, transcript)
    reply, llm_s = await asyncio.to_thread(generate_reply, messages)

    # 3) TTS
    audio_bytes, tts_s = await synthesize(reply)

    history.append({"role": "user", "content": transcript})
    history.append({"role": "assistant", "content": reply})

    total_ms = int((time.perf_counter() - total_t0) * 1000)

    return {
        "transcript": transcript,
        "reply": reply,
        "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
        "audio_mime": "audio/mpeg",
        "latency": {
            "stt_ms": int(stt_s * 1000),
            "llm_ms": int(llm_s * 1000),
            "tts_ms": int(tts_s * 1000),
            "total_ms": total_ms,
        },
    }


# Allow `python main.py` for quick dev runs.
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )
