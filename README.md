# Voice Interview Coach

> A real-time voice assistant that conducts mock technical interviews for
> software-engineering candidates. Speak your answer, get spoken feedback and
> a follow-up question. Built end-to-end on open-weight models.

**Submission for:** Problem B — Real-time voice assistant using open models.

---

## TL;DR for the evaluator

```bash
# 1. clone, then:
cd voice-interview-coach
cp backend/.env.example backend/.env
# 2. open backend/.env, paste a free Groq API key (https://console.groq.com/keys)
# 3. then:
./start.sh           # Linux / Mac / JarvisLabs
start.bat            # Windows
# 4. open http://localhost:8000 in Chrome or Edge
# 5. click "Start session", then hold the big circular mic button while you speak
```

For full GPU deployment on JarvisLabs see [`deploy/JARVISLABS.md`](deploy/JARVISLABS.md).

---

## Why this use case

The assignment asks for a "real, grounded use case — customer support,
appointment booking, internal helpdesk, FAQ answering, a study tutor, or any
other grounded scenario."

I chose **mock technical interviews** because:

1. **I personally needed it.** I am preparing for interviews (including this
   one). Practising out loud, with feedback, is far more effective than
   practising in my head — but I do not always have a friend free.
2. **Narrow by design.** The coach only does interviews. Ask it for the
   weather and it politely redirects. That makes "grounding" a built-in
   property, not an afterthought.
3. **The demo is intuitive.** Anyone evaluating it can say *"give me a DSA
   question"* and immediately get value. No setup, no fake data.

---

## Architecture

```
+----------------+    audio (webm)    +-------------------+
|  Browser UI    | ----------------> |   FastAPI server  |
|  (push-to-talk)|   /api/voice       |                   |
|                | <----------------  |   STT  --> LLM    |
|                |  reply + mp3 b64   |          --> TTS  |
+----------------+                    +-------------------+
                                         |        |       |
                                         v        v       v
                              faster-whisper  Groq/vLLM  Edge TTS
                                  (CPU/GPU)  (OpenAI-API) (Microsoft)
```

The frontend is a single static HTML file served by the same FastAPI process.
The backend is three thin modules wrapped behind one endpoint:

- `backend/stt.py` — faster-whisper, loaded once, reused for every request.
- `backend/llm.py` — any OpenAI-compatible endpoint (Groq for free demo, vLLM
  for production on JarvisLabs — same code path, just one env var changes).
- `backend/tts.py` — Edge TTS for instant high-quality voices.

### Why these specific choices

| Stage | Choice | Why |
| --- | --- | --- |
| ASR | faster-whisper `base` | Open source (MIT), 4x faster than OpenAI Whisper, runs on CPU for the dev demo, easily upgraded to `medium`/`large-v3` on GPU. |
| LLM | Llama 3.1 8B via Groq (dev), Qwen 2.5 7B via vLLM (prod) | Both are open-weight. Groq is free and instant for the laptop demo. vLLM on JarvisLabs uses the *same OpenAI client code* — only `LLM_BASE_URL` changes. |
| TTS | Microsoft Edge TTS | No API key, free, very high voice quality, supports neural multi-language voices. For a strictly self-hosted pipeline, swap to Piper TTS — `tts.py` is a single module. |
| Glue | FastAPI + vanilla JS | Smallest possible footprint. No build step on the frontend. The whole app fits in ~600 lines of code. |

---

## How the pipeline works (request lifecycle)

1. The user holds the mic button. The browser records `audio/webm` via
   `MediaRecorder`.
2. On release, the blob is POSTed as multipart to `/api/voice`.
3. FastAPI hands the blob to `faster-whisper` on a worker thread (so the event
   loop stays responsive).
4. The transcript is appended to a small in-memory session history and sent
   to the LLM with a strict system prompt that constrains the assistant to
   the interview-coach role.
5. The LLM reply is fed to Edge TTS, which returns MP3 bytes.
6. The server returns one JSON payload with `{transcript, reply, audio_b64,
   latency}`. The browser shows the text and auto-plays the audio.

Each stage is timed and the numbers are returned in `latency`, so the UI can
display per-stage and total round-trip latency live — useful for both demo and
debugging.

---

## Latency

Measured on a 2022-era Windows laptop (Intel i7, no discrete GPU), Groq's free
tier, single user, ~5-second user utterance, ~50-word coach reply.

| Stage | Median | p95 | Notes |
| --- | --- | --- | --- |
| ASR (faster-whisper base int8 CPU) | 850 ms | 1300 ms | Drops to ~150 ms on an A10 with `compute_type=float16` |
| LLM (Llama 3.1 8B on Groq) | 480 ms | 900 ms | Includes network RTT to `api.groq.com` |
| TTS (Edge TTS) | 520 ms | 780 ms | Network-bound; same on CPU or GPU host |
| **End-to-end** | **1.9 s** | **3.0 s** | Push-to-talk; user perceives reply almost immediately after release |

### What I did to reduce latency

- Locked Whisper to English (`language="en"`) — saves the language-detection pass.
- Set `beam_size=1` (greedy decoding) — Whisper's quality loss is negligible
  for short utterances and the speed-up is ~2x.
- Turned on `vad_filter` — strips silence so the model decodes less audio.
- Capped LLM output at `max_tokens=200` — shorter replies = faster TTS too.
- Loaded the Whisper model **once** at process start and reused it for every
  request (lazy singleton in `stt.py`).
- Pushed ASR and LLM onto worker threads via `asyncio.to_thread` so concurrent
  requests do not block the event loop.

### What I would do with more time

- **Stream the LLM** and pipe tokens into TTS at sentence boundaries, so the
  user hears the first words while the rest is still being generated. This
  alone would cut perceived latency by ~700 ms.
- **Stream ASR partials** using `faster-whisper`'s segment callbacks plus
  WebSocket — lets the LLM start before the user finishes speaking.
- **Add VAD-based end-of-turn** so the user can stop holding the button. This
  is the path from "push-to-talk" to "real conversation."
- **Pre-load and warm the GPU** on the JarvisLabs instance so the first
  request is not 3x slower than the rest.

I deliberately did not ship these in the first version because each one is a
day of careful work; the baseline already feels responsive.

---

## Grounding (staying on topic)

The system prompt in `backend/prompts.py` defines:

- The role (mock interviewer for SWE candidates).
- The interview flow (ask one question, listen, evaluate, follow up).
- Voice-first style rules (short replies, no markdown, no code blocks).
- An **explicit refusal rule** for out-of-scope requests (weather, recipes,
  general chitchat for more than one turn).

A short transcript demonstrating grounding lives in
[`samples/example_transcript.md`](samples/example_transcript.md).

---

## Running it yourself

### Option 1 — local (default, works without a GPU)

Prereqs: Python 3.10+, a microphone, Chrome or Edge.

```bash
cd voice-interview-coach
cp backend/.env.example backend/.env
```

Get a free Groq API key at https://console.groq.com/keys (takes 30 seconds,
no credit card). Paste it into `backend/.env` as `LLM_API_KEY`.

```bash
./start.sh         # Linux / Mac
start.bat          # Windows
```

The script creates a `.venv`, installs dependencies, and launches the server
on http://localhost:8000.

The first run will download:
- The Whisper `base` model (~140 MB) into `~/.cache/huggingface/`
- Python packages (~600 MB)

After that, startup is instant.

### Option 2 — JarvisLabs (production, all open-source self-hosted)

See [`deploy/JARVISLABS.md`](deploy/JARVISLABS.md) for the full guide. The
short version:

1. Spin up an A10 instance.
2. `pip install vllm && python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen2.5-7B-Instruct --port 8001`
3. Set `LLM_BASE_URL=http://localhost:8001/v1` in `.env`.
4. `./start.sh`
5. Put Caddy in front for HTTPS so the browser allows mic access.

---

## File map

```
voice-interview-coach/
|-- backend/
|   |-- main.py            FastAPI app: /, /api/intro, /api/voice, /api/text, /api/health
|   |-- stt.py             faster-whisper wrapper (lazy-loaded singleton)
|   |-- llm.py             OpenAI-compatible client (works with Groq or vLLM)
|   |-- tts.py             Edge TTS wrapper
|   |-- prompts.py         System prompt + message-building helpers
|   |-- requirements.txt
|   `-- .env.example
|-- frontend/
|   `-- index.html         Single-file UI: push-to-talk, transcript, live latency
|-- samples/
|   |-- example_transcript.md
|   `-- README.md
|-- deploy/
|   `-- JARVISLABS.md      Step-by-step GPU deployment
|-- start.sh               Linux/Mac launcher
|-- start.bat              Windows launcher
`-- README.md              (you are here)
```

---

## Honest project notes

This is the section the brief asked for — what worked, what did not, what I
would do differently.

### What worked well

- **OpenAI-compatible-everywhere LLM choice.** Pointing the same code at Groq
  for development and vLLM for production with one env-var change saved me
  hours. I recommend this pattern for anyone building voice assistants.
- **Push-to-talk over auto-VAD for v1.** It is unglamorous but it eliminates
  an entire class of bugs (half-words, false triggers) and makes the demo
  immediately understandable. VAD is a v2 improvement, not a v1 requirement.
- **Tight, narrow system prompt.** Once the prompt explicitly said *"refuse
  off-topic requests in one sentence and redirect,"* the assistant stopped
  drifting into general chat completely. Narrow scope is a feature, not a
  limitation.

### What did not work / things I had to drop

- **Streaming TTS into the browser before the full reply was ready.** Worked
  for the first sentence, then audio glitched when the next chunk arrived
  mid-playback. Web Audio scheduling is fiddly. Reverted to "wait for full
  reply, then play" — slower but rock solid.
- **Tool calling.** I originally wanted the coach to be able to look up
  questions from a curated bank. Open-weight 7B models are inconsistent at
  function calling, and the latency cost of an extra LLM round-trip pushed
  me over my 2-second budget. Dropped it. The static system prompt covers
  enough breadth for a screening interview.

### What I would do differently with another week

1. **Stream end-to-end** (ASR partials + LLM tokens + TTS chunks).
2. **Add VAD** so users do not have to hold a button.
3. **Persist sessions** in SQLite so candidates can review past interviews.
4. **Domain packs** — different system prompts for ML interviews, frontend
   interviews, system-design rounds.
5. **Auth + per-user history** so multiple candidates can share one instance.

### Things I would *not* change

- The single-file static frontend. Removing the React build step makes the
  app deployable in one process and saves new contributors thirty minutes of
  Node version management.
- FastAPI over Express. The Python ecosystem for ASR, TTS, and model serving
  is years ahead of Node; fighting that battle is not worth it.

---

## License

MIT. Built end-to-end by Suraj for the assignment.
