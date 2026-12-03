# EVOLIA System Architecture

## High-Level Design

EVOLIA separates high-frequency scientific simulation from real-time 2.5D WebGL rendering and relational persistence:

1. **In-Memory Simulation Daemon (`evolia/simulation/manager.py`)**:
   - Runs a continuous background thread on the host PC advancing the active `SimulationWorld` at configurable `ticks_per_second` (0.5 to 30 tps).
   - Periodically serializes full deterministic state snapshots (`gzip` + `pickle` blob) and syncs entity summaries to SQLite/PostgreSQL without blocking the tick loop.
2. **Spatial & Neural Core (`evolia/simulation/engine.py`)**:
   - Uses a `SpatialGrid` spatial hash (`cell_size = 6.0`) for $O(1)$ neighborhood lookups.
   - Evaluates 24-dimensional environmental/social observations through per-organism PyTorch `EvoliaBrain` modules.
3. **Read-Only AI Observation Boundary (`evolia/ai/gemini_console.py`)**:
   - Server-side `GEMINI_API_KEY` loaded from `backend/.env`.
   - Uses Gemini `v1beta` `generateContent` with `functionDeclarations` restricted to 13 read-only query handlers.
   - God Mode interventions (`POST /api/god-mode/intervene`) remain locked (`HTTP 403`) unless explicitly enabled via `EVOLIA_GOD_MODE_ENABLED=true`.
4. **Decoupled 2.5D WebGL Observatory (`frontend/src/components/WorldCanvas25D.tsx`)**:
   - Receives compact WebSocket state frames over `/ws/world`.
   - Interpolates organism positions and animates custom GLSL water shaders directly inside React Three Fiber's `useFrame` without triggering React state updates per frame.
