# Deployment & Local Persistent Execution

## Local PC Persistent Server (Recommended)

1. Configure `backend/.env` (never commit `.env`):
   - `GEMINI_API_KEY=<server-side key>`
   - `GEMINI_MODEL=gemini-3-flash-preview`
   - `DATABASE_URL=sqlite:///./evolia_universe.db` (or PostgreSQL connection string)
   - `EVOLIA_GOD_MODE_ENABLED=false`
2. Build the frontend bundle:
   ```powershell
   cd e:\EVOLIA\frontend
   npm run build
   ```
3. Launch the unified FastAPI + WebSocket + Static Observatory server:
   ```powershell
   cd e:\EVOLIA
   .\start-evolia.ps1
   ```
4. Open `http://127.0.0.1:8000`. The simulation daemon automatically resumes the last persisted universe or bootstraps `Aethelgard Genesis` and checkpoints periodic snapshots to disk.
