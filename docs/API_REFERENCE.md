# API Reference (`evolia/main.py`)

## REST Endpoints

- `GET /api/health` — Server status, Observer/God Mode state, Gemini model & configuration status.
- `GET /api/worlds` / `POST /api/worlds` / `POST /api/worlds/{world_id}/activate` — List, create (with selectable `policy_mode`), or switch persisted worlds.
- `GET /api/world/current` / `GET /api/world/terrain` — Summary, compact terrain payload, and live frame.
- `POST /api/simulation/pause` / `POST /api/simulation/resume` / `POST /api/simulation/step` / `POST /api/simulation/speed` — Simulation controls & adaptive TPS pacing.
- `POST /api/simulation/snapshot` / `GET /api/simulation/snapshots` / `POST /api/simulation/restore/{snapshot_id}` — Checkpoint save, list, and deterministic restore.
- `GET /api/organisms` / `GET /api/organisms/{organism_id}` — List and deep-inspect organisms (including 12-axis benchmarks, capability decomposition, and differentiable memory).
- `GET /api/intelligence/overview` — Complete 77-algorithm evaluation registry, 12-axis population benchmarks, MAP-Elites QD coverage, World-Model calibration, accounting invariants, and reward-hacking audit.
- `POST /api/intelligence/checkpoint` / `POST /api/intelligence/rollback/{checkpoint_id}` — Save and roll back live species-hub and top organism neural weights.
- `GET /api/evolution` / `GET /api/social` / `GET /api/innovation` / `GET /api/events` — Phylogenetic lineages, affective/GAT social metrics, communication conventions, Invention Museum, and event ledger.
- `GET /api/experiments` / `POST /api/experiments/run` — Execute multi-seed architecture benchmarks and ablations returning 95% CIs, Cohen's *d*, *p*-values, ECE, and invariant checks.
- `POST /api/ai/ask` — Query the grounded Gemini observation assistant (15 read-only simulation tools with automatic multi-model cascade).
- `POST /api/god-mode/unlock` / `POST /api/god-mode/intervene` / `POST /api/god-mode/command` / `POST /api/prayers/{prayer_id}/answer` — Explicitly unlocked God Mode controls & Sacred Shrine prayer responses.

## WebSocket

- `WS /ws/world` — Streams `world_init` on connect, then `world_frame` JSON updates whenever `world.tick` advances (with automatic client HTTP Live Sync fallback when running on serverless endpoints).
