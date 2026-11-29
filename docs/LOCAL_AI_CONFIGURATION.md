# Local AI Configuration (Phase 2 Plan)

## Hardware & Runtime
- **Ollama Endpoint:** `http://127.0.0.1:11434`
- **Model:** `qwen2.5:3b`
- **Context Length:** `2048` tokens
- **Temperature:** `0`
- **Max Tokens:** `512`
- **Max Concurrent Requests:** `1`
- **Timeout:** `60` seconds
- **Speech Recognition (Planned):** `faster-whisper` (`base`, `cpu`, `int8`)

## Phase 1 Readiness
- Backend starts cleanly without Ollama or cloud API keys.
- All structured draft/confirmation APIs are ready to accept Phase 2 AI-parsed proposals.
- Multilingual extraction accuracy and latency benchmarks will be conducted in Phase 2.
