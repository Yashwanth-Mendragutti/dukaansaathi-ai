# DukaanSaathi AI — Docker Deployment Guide

## Prerequisites
- Docker Desktop (with Docker Compose v2+)
- Internet access for first-time image build and AI model provisioning

## One-Command Startup
```powershell
docker compose up --build -d
```
Open **http://localhost:3000** (served via Nginx reverse-proxying `/api/` to `backend:8000`).

## AI Model Provisioning (One-Time)
```powershell
# 1. Pull Qwen 2.5 3B into Ollama volume
docker compose exec ollama ollama pull qwen2.5:3b

# 2. Download Faster-Whisper Small (CPU INT8) into Whisper cache volume
docker compose exec backend python scripts/setup_whisper.py
```

## Persistent Volumes & Safe Shutdown
- `dukaansaathi_data`: SQLite database (`/app/data/dukaansaathi.db`)
- `ollama_data`: Ollama models (`/root/.ollama`)
- `whisper_cache`: Faster-Whisper models (`/app/hf_cache`)

- **Stop (preserves data & models):** `docker compose stop`
- **Remove containers (preserves volumes):** `docker compose down`
- **DESTRUCTIVE (deletes all financial data & models):** `docker compose down -v`
