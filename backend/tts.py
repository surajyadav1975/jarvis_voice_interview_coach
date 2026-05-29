"""Text-to-speech using Microsoft Edge TTS - with browser-TTS fallback.

Edge TTS is a free, high-quality neural TTS service (no API key needed). It
returns MP3 audio that the browser plays directly with an <audio> element.

Sometimes Edge TTS returns a 403 (e.g. expired Sec-MS-GEC token from certain
regions, or transient Microsoft outage). When that happens we still want the
demo to work, so we return (b"", elapsed). The frontend treats empty audio as
a signal to use the browser's built-in speechSynthesis instead. The user still
hears the assistant; the only difference is the voice.

If you want a strictly self-hosted / open-source pipeline for production, swap
this module for Piper TTS (https://github.com/rhasspy/piper). The function
signature stays the same.
"""

from __future__ import annotations

import io
import os
import time
import traceback

import edge_tts


async def synthesize(text: str) -> tuple[bytes, float]:
    """Convert text to MP3 audio bytes.

    Returns (mp3_bytes, elapsed_seconds). If synthesis fails for any reason,
    returns (b"", elapsed_seconds) so the caller can fall back to browser TTS.
    """
    voice = os.getenv("TTS_VOICE", "en-US-AriaNeural")
    t0 = time.perf_counter()

    try:
        communicate = edge_tts.Communicate(text, voice)
        buf = io.BytesIO()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                buf.write(chunk["data"])
        audio = buf.getvalue()
        if not audio:
            print("[tts] Edge TTS returned no audio - falling back to browser TTS.")
        return audio, time.perf_counter() - t0
    except Exception as e:  # noqa: BLE001 - we want to swallow any TTS failure
        print(f"[tts] Edge TTS failed ({e.__class__.__name__}: {e}). "
              "Falling back to browser TTS.")
        traceback.print_exc()
        return b"", time.perf_counter() - t0
