# DukaanSaathi AI — 3-Minute Hackathon Demo Runbook

1. **Start Ollama:** Ensure `ollama serve` is running with `qwen2.5:3b`.
2. **Start Backend:**
   ```powershell
   C:\Users\yashw\anaconda3\envs\dukaansaathi\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   ```
3. **Start Frontend:**
   ```powershell
   cd frontend
   npm run dev
   ```
4. **Live Demo Flow (`http://127.0.0.1:5173/voice`):**
   - Speak or click: *"Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."*
   - Resolve clarification: **Fortune** → **Cash**.
   - Show **Transaction Guardian** & **₹270 Preview** → Click **Confirm & Save**.
   - Submit correction: *"Ramesh ne 100 nahi, 150 rupaye diye the."* → Confirm.
   - Submit repayment: *"Ramesh ne purane udhaar ke 50 rupaye cash diye."* → Confirm.
   - Ask: *"Aaj kitni bikri hui?"* and *"Ramesh ka kitna udhaar baaki hai?"*
   - Show **Sales**, **Khata** (Ramesh ₹70), and **Inventory** (Rice 48 kg, Fortune oil 19 L).
