# API Reference (`evolia/main.py`)

## REST Endpoints

- `GET /api/health` — Server status, Observer/God Mode state, Gemini configuration status.
- `GET /api/worlds` — List persisted worlds.
- `POST /api/worlds` — Generate and activate a new seeded world.
- `POST /api/worlds/{world_id}/activate` — Switch active world from persisted snapshots.
- `GET /api/world/current` — Full summary, terrain payload, and live frame.
- `POST /api/simulation/pause` / `POST /api/simulation/resume` — Pause or resume background daemon.
- `POST /api/simulation/step` — Advance deterministic ticks manually (`{ "steps": 10 }`).
- `POST /api/simulation/speed` — Configure `ticks_per_second` (`0.5` to `30.0`).
- `POST /api/simulation/snapshot` / `GET /api/simulation/snapshots` — Save and list checkpoints.
- `POST /api/simulation/restore/{snapshot_id}` — Restore exact simulation state from checkpoint.
- `GET /api/organisms` / `GET /api/organisms/{organism_id}` — List and deep-inspect organisms.
- `GET /api/evolution` — Species list, phylogenetic edges, and diversity history.
- `GET /api/social` — Affective averages, relationship edges, communication convention matrix.
- `GET /api/innovation` — Invention museum, structures, and civilization summary.
- `GET /api/events` — Filterable chronological event log.
- `GET /api/experiments` / `POST /api/experiments/run` — Run multi-seed controlled comparisons.
- `POST /api/ai/ask` — Query the grounded Gemini observation assistant.
- `POST /api/god-mode/intervene` — Locked (`403 Forbidden`) while `EVOLIA_GOD_MODE_ENABLED=false`.

## WebSocket

- `WS /ws/world` — Streams `world_init` on connect, then `world_frame` JSON updates whenever `world.tick` advances.
