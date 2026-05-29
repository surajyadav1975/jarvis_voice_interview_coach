"""Speech-to-text using faster-whisper.

faster-whisper is a CTranslate2 re-implementation of OpenAI Whisper that is
4x faster than the reference implementation and runs on CPU or GPU. The model
weights are open source (MIT licensed).
"""

from __future__ import annotations

import os
import tempfile
import time
from typing import BinaryIO

from faster_whisper import WhisperModel

_MODEL: WhisperModel | None = None


def _get_model() -> WhisperModel:
    """Lazy-load the Whisper model on first use, then keep it in memory."""
    global _MODEL
    if _MODEL is None:
        model_size = os.getenv("STT_MODEL", "base")
        device = os.getenv("STT_DEVICE", "cpu")
        compute_type = os.getenv("STT_COMPUTE_TYPE", "int8")
        print(f"[stt] loading Whisper model={model_size} device={device} compute={compute_type} ...")
        _MODEL = WhisperModel(model_size, device=device, compute_type=compute_type)
        print("[stt] model loaded.")
    return _MODEL


def transcribe(audio_bytes: bytes) -> tuple[str, float]:
    """Transcribe a single audio blob to text.

    Returns (transcript, elapsed_seconds).
    """
    model = _get_model()
    t0 = time.perf_counter()

    # Whisper accepts a file path or numpy array. The simplest robust path is
    # to dump the bytes (could be webm/ogg/wav from the browser) to a temp file
    # and let ffmpeg (bundled with faster-whisper deps) handle the decoding.
    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        segments, _info = model.transcribe(
            tmp_path,
            language="en",          # lock to English; remove for auto-detect
            beam_size=1,            # greedy = fastest
            vad_filter=True,        # drop silence to speed things up
            vad_parameters=dict(min_silence_duration_ms=400),
        )
        text = " ".join(seg.text.strip() for seg in segments).strip()
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    elapsed = time.perf_counter() - t0
    return text, elapsed
