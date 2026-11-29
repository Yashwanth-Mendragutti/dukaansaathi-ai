# DukaanSaathi AI — GitHub Release Readiness Checklist

- [x] `.gitignore` excludes `.env`, `data/*.db`, `test_audio/`, `models/`, `node_modules/`, `__pycache__/`, `.pytest_cache/`.
- [x] `.env.example` and `frontend/.env.example` provided without secrets.
- [x] Application starts without cloud API keys.
- [x] Backend regression suite (`25/25`) and frontend build (`tsc -b && vite build`) pass.
- [x] Single-shop local prototype limitations documented.
