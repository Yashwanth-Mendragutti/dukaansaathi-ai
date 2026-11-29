# DukaanSaathi AI — Frontend Architecture

- **Framework:** React 18 + Vite 5 + TypeScript + Tailwind CSS v4.
- **Routing:** `react-router-dom` (`/` Home, `/voice` Voice Workspace, `/sales` Sales History, `/khata` Digital Khata, `/inventory` Inventory, `/settings` Settings).
- **State & Trust Boundary:** All financial calculations, validation findings, and conversation state originate from the FastAPI backend (`src/services/api.ts`). The frontend never computes authoritative totals or commits transactions without explicit merchant confirmation and an `Idempotency-Key`.
- **Voice & TTS:** `VoiceRecorder.tsx` uses `MediaRecorder` (`audio/webm;codecs=opus` with fallback) and stops all tracks on stop/cancel/unmount. `useSpeechSynthesis.ts` stops TTS before recording begins.
