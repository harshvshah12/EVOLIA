# EVOLIA — Autonomous Artificial Life, Intelligence, Evolution & Digital Civilization Simulation

**A digital universe that learns to live.**

EVOLIA is a scientific artificial-life simulation platform running locally on your PC. Autonomous artificial organisms inhabit a procedurally generated 2.5D world with seasonal climate cycles, hazards, and finite resources. Each organism carries a 26-gene modular genome, a PyTorch neural-network brain trained via online reinforcement learning and NEAT-style neuroevolution, five distinct memory subsystems, eight computational affective states, social relationships, symbolic communication, structural construction, and emergent community organization.

---

## Quick Start (Local Server on Your PC)

### 1. Start the Persistent Backend & Web Observatory

From `e:\EVOLIA`:

```powershell
.\start-evolia.ps1
```

Or manually:

```powershell
cd e:\EVOLIA\backend
python -m uvicorn evolia.main:app --host 127.0.0.1 --port 8000
```

Because `frontend/dist` is pre-built and mounted by FastAPI, open **http://127.0.0.1:8000** in your browser.

For live frontend HMR development:

```powershell
cd e:\EVOLIA\frontend
npm run dev
```

### 2. Run Scientific Validation Tests

```powershell
cd e:\EVOLIA\backend
python -m pytest tests/test_simulation.py -v
```

---

## Core Architecture

- **Backend Simulation Server** (`backend/evolia/`):
  - `world/terrain.py`, `world/environment.py`: Seeded multi-octave procedural 2.5D terrain (rivers, lakes, valleys, mountains, caves, forests, grasslands, arid zones), seasonal climate, vectorized resource regeneration, atomic per-tick consumption locks, and spatial environmental hazards.
  - `genetics/genome.py`: 26 modular genes across Physical, Cognitive, Social, Construction, and Reproductive traits; asexual mutation, sexual recombination, genetic diversity measurement, speciation divergence, and extinction tracking.
  - `intelligence/brain.py`: PyTorch `EvoliaBrain` with evolvable sparse connection masks (`mask_in`, `mask_hid`), online actor-critic policy gradient learning, and metabolic brain cost.
  - `intelligence/memory.py`: Bounded 5-tier memory (`working`, `episodic`, `semantic`, `spatial`, `social`) with importance-weighted selective retention.
  - `emotions/affect.py`: 8 simulated affective dimensions (`fear`, `curiosity`, `satisfaction`, `frustration`, `attachment`, `loneliness`, `stress`, `excitement`) modulating exploration, memory importance, and policy logits.
  - `social/interactions.py`: Evolving `RelationshipManager` graph (`familiarity`, `trust`, `cooperation`, `conflict`, `attachment`) and emergent 8-symbol `CommunicationSystem`.
  - `innovation/construction.py`: Physically validated construction (`foundation`, `wall`, `support`, `roof`, `platform`, `tunnel`, `storage`) and the `InventionBlueprint` museum.
  - `civilization/engine.py`: Emergent community detector, action-derived role specialization, trade ledger, and cultural blueprint transmission.
  - `db/models.py`, `db/database.py`: 16-table SQLAlchemy relational schema with versioned migrations and compressed deterministic snapshot blobs.
  - `ai/gemini_console.py`: Grounded Google Gemini research assistant equipped with 13 strict read-only tools.
- **2.5D Observatory Frontend** (`frontend/src/`):
  - React 18 + TypeScript + Tailwind CSS v4 + Three.js / React Three Fiber (`InstancedMesh` organism rendering + custom GLSL water shader + 60fps decoupled `useFrame` loop).
  - All 13 scientific observatory sections, deep organism inspection drawer, SVG phylogenetic tree, 8-axis emotion radar, and Web Speech API voice-enabled Gemini console.

---

## Documentation Index

See [`docs/`](docs/) for detailed specifications:
- [Architecture](docs/ARCHITECTURE.md)
- [Simulation Engine](docs/SIMULATION_ENGINE.md)
- [Evolution Model](docs/EVOLUTION_MODEL.md)
- [Intelligence Model](docs/INTELLIGENCE_MODEL.md)
- [Memory and Learning](docs/MEMORY_AND_LEARNING.md)
- [Emotion Model](docs/EMOTION_MODEL.md)
- [Construction and Innovation](docs/CONSTRUCTION_AND_INNOVATION.md)
- [Civilization Model](docs/CIVILIZATION_MODEL.md)
- [AI Integration](docs/AI_INTEGRATION.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Reference](docs/API_REFERENCE.md)
- [Testing](docs/TESTING.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Research Methodology](docs/RESEARCH_METHODOLOGY.md)
- [Roadmap](docs/ROADMAP.md)
