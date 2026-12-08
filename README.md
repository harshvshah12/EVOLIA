# EVOLIA — Autonomous Artificial Life, Intelligence, Evolution & Digital Civilization Simulation

**A digital universe that learns to live.**

EVOLIA is a reproducible artificial-life simulation and experimental research platform deployed on Vercel (`https://evolia-observatory.vercel.app`) backed by a persistent Railway FastAPI + PyTorch engine (`/data` SQLite persistence). Autonomous artificial organisms inhabit a procedurally generated spherical 2.5D/3D planetary ecosystem with seasonal climate cycles, hazards, and finite resources. Each organism carries a 26-gene modular genome, a PyTorch neural policy (`ppo_sparse`, `gru_ppo`, `mappo`, `neat_pure`), five memory subsystems, explicit self-modeling (`SelfModelState`), metacognitive calibration (`MetacognitionState`), non-conscious VAD affective regulation, social relationships, symbolic communication, structural construction, and emergent community organization.

## Scientific Integrity & Statistical Engine (v2.0)

- **Confirmatory vs. Exploratory Stratification:** Six isolated single-variable / 2x2 factorial protocols (`Exp 1, 2, 4, 5, 6, 18`) are marked `confirmatory`; the remaining 12 protocols are cleanly labeled `exploratory_workspace`.
- **Exact Hypothesis Testing:** Exact Student's *t* two-sided Welch tests (Welch-Satterthwaite df $\nu$), pooled-variance Cohen's $d$ + Hedges' $g$, Holm-Bonferroni & BH FDR multiple-testing adjustment (`p_adjusted_holm`), unique-seed deduplication, and 2x2 factorial interaction inference (`SE`, `t`, `p`).
- **Direct Measurement:** Founder cohort survival $S(t)$ bounded in $[0, 1]$ separated from `population_ratio`; true empirical Shannon mutual information $I(S; E)$ from context $\times$ symbol counts; non-null calibration (`None` when $0$ trials); true competitive signaling deception; decoupled vertical vs. horizontal cultural inheritance.
- **Publication Readiness Gate & Auth:** Reports generated from user-selected runs classify transparently as `RESEARCH-READY MANUSCRIPT` vs. `DRAFT / EXPLORATORY REPORT` with zero hardcoded empirical claims. Mutating API endpoints support operator secret protection via `EVOLIA_ADMIN_KEY` (`X-EVOLIA-Admin-Key`) and per-IP sliding-window rate limiting.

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
