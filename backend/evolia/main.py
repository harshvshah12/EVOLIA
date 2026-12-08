"""EVOLIA FastAPI Simulation Server, WebSocket Streamer, and Grounded AI Console API."""
from __future__ import annotations

import asyncio
import ctypes
import gc
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

import torch

torch.set_num_threads(1)
try:
    torch.set_num_interop_threads(1)
except Exception:
    pass

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import hmac
import os
from collections import deque

from .ai.gemini_console import GeminiObservationService
from .analytics.discovery import compute_cross_experiment_analyses, run_discovery_engine
from .analytics.statistics import analyze_experiment_runs
from .config import CONFIG
from .db.database import DatabaseManager
from .experiments import EXPERIMENT_RUNNER, get_experiment_spec, list_experiment_specs
from .intelligence.benchmarks import summarize_population_benchmarks
from .intelligence.governance import build_intelligence_overview
from .reporting.explainability import build_five_layer_explainability
from .reporting.export_engine import (
    export_paper_docx,
    export_paper_json,
    export_paper_markdown,
    export_paper_pdf,
    export_runs_csv,
)
from .reporting.paper_generator import generate_research_paper
from .simulation.experiments import EXPERIMENT_PRESETS, run_controlled_experiment
from .simulation.god_mode import GeminiGodCommandService, build_god_mode_actions
from .simulation.manager import SimulationManager

db = DatabaseManager()
sim_manager = SimulationManager(db)
if CONFIG.is_vercel:
    sim_manager.running = True
ai_console = GeminiObservationService(db)
god_console = GeminiGodCommandService(db)
god_mode_unlocked: bool = CONFIG.god_mode_enabled
_manual_step_lock = threading.Lock()
_report_lock = threading.Lock()
_last_step_ts: float = 0.0
_rate_lock = threading.Lock()
_rate_buckets: Dict[str, deque] = {}


def _effective_admin_key() -> str:
    return os.getenv("EVOLIA_ADMIN_KEY", CONFIG.admin_api_key).strip().strip('"').strip("'")


def _auth_is_enforced() -> bool:
    if _effective_admin_key():
        return True
    if os.getenv("EVOLIA_REQUIRE_AUTH", "false").lower() == "true":
        return True
    if os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("VERCEL") == "1":
        return True
    return False


def _enforce_rate_limit(request: Request, bucket: str, max_per_min: int) -> None:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    key = f"{bucket}:{ip}"
    now = time.monotonic()
    with _rate_lock:
        dq = _rate_buckets.setdefault(key, deque())
        while dq and (now - dq[0]) > 60.0:
            dq.popleft()
        if len(dq) >= max(1, max_per_min):
            raise HTTPException(status_code=429, detail=f"Rate limit exceeded for {bucket}. Retry shortly.")
        dq.append(now)


def require_operator(
    request: Request,
    x_evolia_admin_key: Optional[str] = Header(default=None, alias="X-EVOLIA-Admin-Key"),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """Protect mutating and compute-intensive endpoints via server secret + rate limiting."""
    _enforce_rate_limit(request, "mutating", CONFIG.mutating_rate_limit_per_min)
    if not _auth_is_enforced():
        return
    expected = _effective_admin_key()
    if not expected:
        raise HTTPException(
            status_code=403,
            detail="Administrative writes disabled in this deployment: configure EVOLIA_ADMIN_KEY on server.",
        )
    token = (x_evolia_admin_key or "").strip()
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Operator credentials required (X-EVOLIA-Admin-Key).")
    if not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=403, detail="Invalid operator credentials.")


def require_heavy_rate_limit(request: Request) -> None:
    _enforce_rate_limit(request, "heavy_compute", 20)


def _trim_heap() -> None:
    gc.collect()
    if sys.platform.startswith("linux"):
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except Exception:
            pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Start persistent simulation daemon on PC startup
    sim_manager.start()
    try:
        yield
    finally:
        sim_manager.shutdown()


app = FastAPI(
    title="EVOLIA Digital Universe Server",
    version="1.0.0",
    description="Autonomous Artificial Life, Intelligence, Evolution & Digital Civilization Simulation",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CONFIG.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-EVOLIA-Admin-Key"],
)


# ---------- Pydantic Request Models ----------

class CreateWorldRequest(BaseModel):
    name: str = Field(default="Aethelgard Prime", min_length=2, max_length=100)
    seed: int = Field(default=42, ge=1, le=9999999)
    width: int = Field(default=64, ge=32, le=128)
    height: int = Field(default=64, ge=32, le=128)
    preset: str = Field(default="temperate_archipelago")
    initial_population: int = Field(default=90, ge=10, le=500)
    scarcity_factor: float = Field(default=1.0, ge=0.3, le=2.5)
    learning_enabled: bool = Field(default=True)
    policy_mode: str = Field(default="ppo_sparse")


class SpeedUpdateRequest(BaseModel):
    ticks_per_second: float = Field(ge=0.5, le=30.0)
    adaptive_speed: Optional[bool] = None


class PrayerAnswerRequest(BaseModel):
    decision: str = Field(default="grant")  # grant | reject


class StepRequest(BaseModel):
    steps: int = Field(default=10, ge=1, le=500)


class AiAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1500)


class ExperimentRunRequest(BaseModel):
    preset_key: str
    seeds: Optional[List[int]] = None
    ticks: int = Field(default=80, ge=20, le=400)
    initial_population: int = Field(default=45, ge=15, le=150)


class GodModeInterventionRequest(BaseModel):
    action: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class GodModeUnlockRequest(BaseModel):
    unlocked: bool
    confirm: bool = False


class GodModeCommandRequest(BaseModel):
    command: str = Field(min_length=2, max_length=1500)
    zone_x: Optional[int] = None
    zone_y: Optional[int] = None
    zone_radius: float = 8.0
    selected_organism_id: Optional[str] = None


# ---------- System & Health ----------

@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    return {
        "status": "ok",
        "mode": "god_mode" if god_mode_unlocked else "observer_mode",
        "god_mode_enabled": god_mode_unlocked,
        "admin_auth_required": _auth_is_enforced(),
        "running": sim_manager.running,
        "active_world_id": world.world_id,
        "tick": world.tick,
        "gemini_configured": bool(CONFIG.gemini_api_key),
        "gemini_model": CONFIG.gemini_model,
        "ai_requests_total": ai_console.limiter.total_requests,
    }


@app.get("/api/auth/status")
def auth_status(
    x_evolia_admin_key: Optional[str] = Header(default=None, alias="X-EVOLIA-Admin-Key"),
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    enforced = _auth_is_enforced()
    expected = _effective_admin_key()
    token = (x_evolia_admin_key or "").strip()
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    authorized = (not enforced) or (bool(expected) and bool(token) and hmac.compare_digest(token, expected))
    return {"admin_auth_required": enforced, "authorized": authorized}


# ---------- Universe & Simulation Controls ----------

@app.get("/api/worlds")
def list_worlds() -> Dict[str, Any]:
    db_worlds = db.list_worlds()
    active = sim_manager.get_active_world()
    return {
        "active_world_id": active.world_id,
        "running": sim_manager.running,
        "worlds": db_worlds,
    }


@app.post("/api/worlds", dependencies=[Depends(require_operator)])
def create_world(req: CreateWorldRequest) -> Dict[str, Any]:
    world = sim_manager.create_world(
        name=req.name,
        seed=req.seed,
        width=req.width,
        height=req.height,
        preset=req.preset,
        initial_population=req.initial_population,
        scarcity_factor=req.scarcity_factor,
        learning_enabled=req.learning_enabled,
        policy_mode=req.policy_mode,
        auto_start=True,
    )
    return {
        "world": world.current_summary(),
        "terrain": world.terrain.to_compact_payload(),
    }


@app.post("/api/worlds/{world_id}/activate", dependencies=[Depends(require_operator)])
def activate_world(world_id: str) -> Dict[str, Any]:
    try:
        world = sim_manager.switch_world(world_id)
        return {"world": world.current_summary(), "terrain": world.terrain.to_compact_payload()}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/api/world/terrain")
def get_world_terrain() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    return {
        "terrain_version": getattr(world, "terrain_version", 1),
        "terrain": world.terrain.to_compact_payload(),
    }


@app.get("/api/world/current")
def get_current_world() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    frame = world.live_frame_payload()
    if frame.get("resource_items") is None:
        frame["resource_items"] = world.env.visual_resource_items()
    return {
        "summary": world.current_summary(),
        "terrain": world.terrain.to_compact_payload(),
        "terrain_version": getattr(world, "terrain_version", 1),
        "frame": frame,
        "running": sim_manager.running,
        "ticks_per_second": world.config.ticks_per_second,
    }


@app.post("/api/simulation/pause", dependencies=[Depends(require_operator)])
def pause_sim() -> Dict[str, Any]:
    sim_manager.pause()
    return {"running": sim_manager.running, "tick": sim_manager.get_active_world().tick}


@app.post("/api/simulation/resume", dependencies=[Depends(require_operator)])
def resume_sim() -> Dict[str, Any]:
    sim_manager.start()
    return {"running": sim_manager.running, "tick": sim_manager.get_active_world().tick}


@app.post("/api/simulation/step", dependencies=[Depends(require_operator)])
def step_sim(req: StepRequest) -> Dict[str, Any]:
    global _last_step_ts
    world = sim_manager.get_active_world()
    # Ignore automated stale-client background polling (steps <= 8 while daemon is already running)
    is_auto_poll = sim_manager.running and req.steps <= 8
    now = time.monotonic()
    if not is_auto_poll and (now - _last_step_ts) >= 0.8 and _manual_step_lock.acquire(blocking=False):
        try:
            _last_step_ts = now
            world.step(min(req.steps, 25))
            if world.tick % world.config.snapshot_interval == 0:
                try:
                    sim_manager.persist_world(world)
                except Exception:
                    pass
        finally:
            _manual_step_lock.release()
    frame = world.live_frame_payload()
    if frame.get("resource_items") is None:
        frame["resource_items"] = world.env.visual_resource_items()
    return {
        "tick": world.tick,
        "frame": frame,
        "summary": world.current_summary(),
        "running": sim_manager.running,
    }


@app.post("/api/simulation/speed", dependencies=[Depends(require_operator)])
def set_speed(req: SpeedUpdateRequest) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    world.config.ticks_per_second = req.ticks_per_second
    if req.adaptive_speed is not None:
        world.config.adaptive_speed = req.adaptive_speed
    return {"ticks_per_second": world.config.ticks_per_second, "adaptive_speed": getattr(world.config, "adaptive_speed", True)}


@app.post("/api/prayers/{prayer_id}/answer", dependencies=[Depends(require_operator)])
def answer_prayer(prayer_id: str, req: PrayerAnswerRequest) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    prayers = getattr(world, "prayers_log", [])
    target_prayer = next((p for p in prayers if p["prayer_id"] == prayer_id), None)
    if target_prayer is None:
        raise HTTPException(status_code=404, detail="Prayer not found")
    target_prayer["answered"] = True
    actions = build_god_mode_actions(world)
    if req.decision == "grant":
        res = actions["cast_boon"]({
            "boon": target_prayer["requested_boon"],
            "organism_id": target_prayer["organism_id"],
            "x": target_prayer["x"],
            "y": target_prayer["y"],
        })
    else:
        res = actions["invoke_wrath"]({
            "kind": "lightning_bolt",
            "organism_id": target_prayer["organism_id"],
            "x": target_prayer["x"],
            "y": target_prayer["y"],
            "radius": 4.0,
            "severity": 0.65,
        })
    return {"status": req.decision, "prayer": target_prayer, "result": res, "frame": world.live_frame_payload()}


@app.post("/api/simulation/snapshot", dependencies=[Depends(require_operator)])
def take_snapshot() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    snap_id = sim_manager.persist_world(world)
    return {"snapshot_id": snap_id, "tick": world.tick}


@app.get("/api/simulation/snapshots")
def list_snapshots() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    return {"world_id": world.world_id, "snapshots": db.list_snapshots(world.world_id)}


@app.post("/api/simulation/restore/{snapshot_id}", dependencies=[Depends(require_operator)])
def restore_snapshot(snapshot_id: str) -> Dict[str, Any]:
    try:
        world = sim_manager.restore_snapshot(snapshot_id)
        return {"world": world.current_summary(), "terrain": world.terrain.to_compact_payload(), "frame": world.live_frame_payload()}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ---------- Organisms, Brains, Evolution ----------

@app.get("/api/organisms")
def list_organisms(
    alive_only: bool = Query(default=False),
    species_id: Optional[str] = Query(default=None),
    limit: int = Query(default=150, ge=1, le=600),
) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    orgs = list(world.organisms.values())
    if alive_only:
        orgs = [o for o in orgs if o.alive]
    if species_id:
        orgs = [o for o in orgs if o.species_id == species_id]
    orgs.sort(key=lambda o: (o.alive, o.intelligence_score, o.age), reverse=True)
    sp_map = world.taxonomy.species
    return {
        "total": len(orgs),
        "organisms": [
            o.to_compact_state(
                species_color=sp_map[o.species_id].color_hex if o.species_id in sp_map else "#06B6D4",
                species_shape=sp_map[o.species_id].morphology_shape if o.species_id in sp_map else "hex",
            )
            | {
                "offspring_count": o.offspring_count,
                "fitness_score": o.fitness_score,
                "death_tick": o.death_tick,
                "death_cause": o.death_cause,
                "learning_updates": o.brain.learning_updates,
                "inventions_created": o.inventions_created,
            }
            for o in orgs[:limit]
        ],
    }


@app.get("/api/organisms/{organism_id}")
def get_organism(organism_id: str) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    org = world.organisms.get(organism_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organism not found")
    sp = world.taxonomy.species.get(org.species_id)
    profile = org.to_full_profile(sp.name if sp else org.species_id, sp.color_hex if sp else "#06B6D4")
    profile["relationships"] = world.relationships.neighbors_for(organism_id)
    return profile


@app.get("/api/evolution")
def get_evolution() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    living_counts: Dict[str, int] = {}
    for o in world.organisms.values():
        if o.alive:
            living_counts[o.species_id] = living_counts.get(o.species_id, 0) + 1
    species_list = [sp.to_dict(living_counts.get(sid, 0)) for sid, sp in world.taxonomy.species.items()]
    edges = [
        {"from": sp.parent_species_id, "to": sp.species_id}
        for sp in world.taxonomy.species.values()
        if sp.parent_species_id is not None
    ]
    return {
        "species": species_list,
        "lineage_edges": edges,
        "metrics_history": world.metrics_history,
        "latest": world.metrics_history[-1] if world.metrics_history else {},
    }


# ---------- Social, Emotions, Communication ----------

@app.get("/api/social")
def get_social() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    living = world.living_organisms()
    avg_emotions: Dict[str, float] = {}
    if living:
        keys = ("fear", "curiosity", "satisfaction", "frustration", "attachment", "loneliness", "stress", "excitement")
        for k in keys:
            avg_emotions[k] = round(sum(getattr(o.emotions, k) for o in living) / len(living), 3)
    edges = sorted(world.relationships.edges.values(), key=lambda e: e.interaction_count, reverse=True)[:120]
    return {
        "avg_emotions": avg_emotions,
        "relationships_summary": world.relationships.summary_stats(),
        "relationship_edges": [e.to_dict() for e in edges],
        "communication": world.comms.metrics(),
    }


# ---------- Construction, Innovation Museum, Civilization ----------

@app.get("/api/innovation")
def get_innovation() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    invs = sorted(world.construction.inventions.values(), key=lambda i: (i.adoption_count, i.utility_score), reverse=True)
    structs = list(world.construction.structures.values())
    return {
        "inventions": [i.to_dict() for i in invs],
        "structures": [s.to_dict() for s in structs],
        "civilization": world.civilization.summary(),
    }


@app.get("/api/events")
def get_events(event_type: Optional[str] = Query(default=None), limit: int = Query(default=100, ge=1, le=500)) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    evs = world.events_log
    if event_type:
        evs = [e for e in evs if e["event_type"] == event_type]
    return {"events": list(reversed(evs[-limit:]))}


@app.get("/api/intelligence/overview")
def intelligence_overview() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    ov = build_intelligence_overview(world)
    ov["population_benchmarks"] = summarize_population_benchmarks(list(world.organisms.values()))
    ov["construction_validation"] = world.construction.validation_summary()
    return ov


@app.post("/api/intelligence/checkpoint", dependencies=[Depends(require_operator)])
def create_model_checkpoint(label: str = Query(default="manual")) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    ckpt = world.governance.create_checkpoint(world, label=label)
    return {"status": "saved", "checkpoint": ckpt, "checkpoints": world.governance.list_checkpoints()}


@app.post("/api/intelligence/rollback/{checkpoint_id}", dependencies=[Depends(require_operator)])
def rollback_model_checkpoint(checkpoint_id: str) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    try:
        rec = world.governance.rollback_checkpoint(world, checkpoint_id)
        return {"status": "rolled_back", "rollback": rec}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ---------- Experiments ----------

@app.get("/api/experiments")
def list_experiments() -> Dict[str, Any]:
    return {
        "presets": EXPERIMENT_PRESETS,
        "history": db.list_experiments(),
    }


@app.post("/api/experiments/run", dependencies=[Depends(require_operator), Depends(require_heavy_rate_limit)])
def run_experiment(req: ExperimentRunRequest) -> Dict[str, Any]:
    try:
        res = run_controlled_experiment(
            preset_key=req.preset_key,
            seeds=req.seeds,
            ticks=req.ticks,
            initial_population=req.initial_population,
        )
        db.save_experiment(
            experiment_id=res["experiment_id"],
            name=res["name"],
            hypothesis=res["hypothesis"],
            config=res["config"],
            results=res["results"],
        )
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ---------- Grounded Gemini AI Observation Console ----------

@app.post("/api/ai/ask")
async def ai_ask(req: AiAskRequest) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    try:
        return await ai_console.ask(req.question, world)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=429, detail=str(e))


# ---------- Extensible Observer / God Mode Gate ----------

@app.post("/api/god-mode/unlock", dependencies=[Depends(require_operator)])
def toggle_god_mode(req: GodModeUnlockRequest) -> Dict[str, Any]:
    global god_mode_unlocked
    if req.unlocked and not req.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation required to unlock God Mode.")
    if req.unlocked and _auth_is_enforced():
        # Operator key already verified by require_operator; optionally forbid unlock if EVOLIA_GOD_MODE_DISABLED=true
        if os.getenv("EVOLIA_GOD_MODE_DISABLED", "false").lower() == "true":
            raise HTTPException(status_code=403, detail="God Mode is disabled by server policy.")
    god_mode_unlocked = req.unlocked
    return {"god_mode_enabled": god_mode_unlocked, "mode": "god_mode" if god_mode_unlocked else "observer_mode"}


@app.post("/api/god-mode/intervene", dependencies=[Depends(require_operator)])
def god_mode_intervene(req: GodModeInterventionRequest) -> Dict[str, Any]:
    if not god_mode_unlocked:
        raise HTTPException(
            status_code=403,
            detail="God Mode is disabled in Observer Mode. Unlock God Mode first to invoke divine interventions.",
        )
    world = sim_manager.get_active_world()
    actions = build_god_mode_actions(world)
    fn = actions.get(req.action)
    if fn is None:
        raise HTTPException(status_code=400, detail=f"Unknown God Mode action '{req.action}'")
    res = fn(req.payload)
    return {"status": "executed", "action": req.action, "result": res, "frame": world.live_frame_payload()}


@app.post("/api/god-mode/command", dependencies=[Depends(require_operator)])
async def god_mode_command(req: GodModeCommandRequest) -> Dict[str, Any]:
    if not god_mode_unlocked:
        raise HTTPException(
            status_code=403,
            detail="God Mode is disabled in Observer Mode. Unlock God Mode before issuing commands.",
        )
    world = sim_manager.get_active_world()
    res = await god_console.execute_command(
        req.command,
        world,
        zone_x=req.zone_x,
        zone_y=req.zone_y,
        zone_radius=req.zone_radius,
        selected_organism_id=req.selected_organism_id,
    )
    frame = world.live_frame_payload()
    if frame.get("resource_items") is None:
        frame["resource_items"] = world.env.visual_resource_items()
    res["frame"] = frame
    return res


# ---------- PRD v1.0 Research Observatory, Discovery & Scientific Papers ----------

class ObservatoryBatchRequest(BaseModel):
    experiment_key: str
    seeds: List[int] = Field(default_factory=lambda: [101, 202])
    ticks: int = Field(default=50, ge=20, le=400)
    initial_population: int = Field(default=22, ge=14, le=60)
    custom_groups: Optional[List[Dict[str, Any]]] = None


class ObservatoryRunAllRequest(BaseModel):
    seeds: List[int] = Field(default_factory=lambda: [101, 202])
    ticks: int = Field(default=40, ge=20, le=200)
    initial_population: int = Field(default=18, ge=14, le=40)
    rerun_all: bool = False


class PaperGenerateRequest(BaseModel):
    selected_experiments: Optional[List[str]] = None
    selected_run_ids: Optional[List[str]] = None
    title: Optional[str] = None
    author: Optional[str] = "Harsh Vipul Shah"
    affiliation: Optional[str] = "School of Computer Engineering and Technology, MIT World Peace University, Pune, India"


class PaperSectionUpdateRequest(BaseModel):
    section_id: str
    content: str


@app.get("/api/observatory/experiments")
def list_observatory_experiments() -> Dict[str, Any]:
    specs = list_experiment_specs()
    runs = db.list_research_runs(limit=300)
    runs_by_exp: Dict[str, List[Dict[str, Any]]] = {}
    for r in runs:
        runs_by_exp.setdefault(r["experiment_key"], []).append(r)

    enriched = []
    for sp in specs:
        exp_runs = runs_by_exp.get(sp["key"], [])
        completed_runs = [r for r in exp_runs if r["status"] == "completed"]
        active_runs = [r for r in exp_runs if r["status"] in ("queued", "running")]
        enriched.append(
            {
                **sp,
                "total_runs": len(exp_runs),
                "completed_runs": len(completed_runs),
                "active_runs": len(active_runs),
                "latest_run_at": exp_runs[0]["started_at"] if exp_runs else None,
            }
        )
    return {"experiments": enriched, "total_completed_runs": sum(e["completed_runs"] for e in enriched)}


@app.get("/api/observatory/experiments/{experiment_key}")
def get_observatory_experiment_detail(experiment_key: str) -> Dict[str, Any]:
    spec = get_experiment_spec(experiment_key)
    if spec is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    runs = db.list_research_runs(experiment_key=experiment_key, limit=80)
    completed_summary = [r for r in runs if r["status"] == "completed"]
    # Hydrate full trajectories only for latest 12 completed runs to prevent SQLite/RAM spikes
    hydrated_map: Dict[str, Dict[str, Any]] = {}
    for cr in completed_summary[:12]:
        det = db.get_run_detail(cr["run_id"])
        if det:
            hydrated_map[cr["run_id"]] = det
    completed = [hydrated_map.get(r["run_id"], r) for r in completed_summary]
    analysis = analyze_experiment_runs(spec, completed)
    explainability = build_five_layer_explainability(spec, analysis, completed)

    org_snapshots: List[Dict[str, Any]] = []
    reliability_bins: List[Dict[str, Any]] = []
    for cr in list(hydrated_map.values())[:3]:
        snaps = cr.get("organism_snapshots", [])
        if snaps:
            org_snapshots.extend(snaps)
        rb = (cr.get("summary") or {}).get("reliability_bins", [])
        if rb and not reliability_bins:
            reliability_bins = rb

    return {
        "spec": spec,
        "runs": runs[:40],
        "analysis": analysis,
        "explainability": explainability,
        "organism_snapshots": org_snapshots[:80],
        "reliability_bins": reliability_bins,
    }


@app.post("/api/observatory/experiments/run", dependencies=[Depends(require_operator), Depends(require_heavy_rate_limit)])
def start_observatory_batch(req: ObservatoryBatchRequest) -> Dict[str, Any]:
    try:
        return EXPERIMENT_RUNNER.start_batch(
            db=db,
            experiment_key=req.experiment_key,
            seeds=req.seeds,
            ticks=req.ticks,
            initial_population=req.initial_population,
            custom_groups=req.custom_groups,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/observatory/run-all", dependencies=[Depends(require_operator), Depends(require_heavy_rate_limit)])
def run_all_observatory_experiments(req: ObservatoryRunAllRequest) -> Dict[str, Any]:
    return EXPERIMENT_RUNNER.start_all_suite(
        db=db,
        seeds=req.seeds,
        ticks=req.ticks,
        initial_population=req.initial_population,
        rerun_all=req.rerun_all,
    )


@app.post("/api/observatory/cleanup", dependencies=[Depends(require_operator)])
def cleanup_stale_observatory_runs(remove_failed: bool = False) -> Dict[str, Any]:
    deleted = db.cleanup_stale_runs(remove_failed=remove_failed)
    return {"deleted_runs": deleted, "failed_runs_preserved": not remove_failed}


@app.get("/api/observatory/batches/{batch_id}")
def get_observatory_batch_status(batch_id: str) -> Dict[str, Any]:
    st = EXPERIMENT_RUNNER.get_batch_status(batch_id, db)
    if st is None:
        raise HTTPException(status_code=404, detail="Batch job not found")
    return st


@app.post("/api/observatory/batches/{batch_id}/cancel", dependencies=[Depends(require_operator)])
def cancel_observatory_batch(batch_id: str) -> Dict[str, Any]:
    ok = EXPERIMENT_RUNNER.cancel_batch(batch_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Batch job not found")
    return {"batch_id": batch_id, "status": "cancelled"}


@app.get("/api/observatory/runs/{run_id}")
def get_observatory_run_detail(run_id: str) -> Dict[str, Any]:
    detail = db.get_run_detail(run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return detail


@app.get("/api/observatory/experiments/{experiment_key}/export/{fmt}")
def export_experiment_dataset(experiment_key: str, fmt: str) -> Response:
    spec = get_experiment_spec(experiment_key)
    if spec is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    runs = db.list_research_runs(experiment_key=experiment_key, limit=200)
    completed = [r for r in runs if r["status"] == "completed"]
    if fmt == "csv":
        data = export_runs_csv(completed)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{experiment_key}_runs.csv"'},
        )
    elif fmt == "json":
        analysis = analyze_experiment_runs(spec, completed)
        payload = {"spec": spec, "analysis": analysis, "runs": completed}
        import json as _json
        return Response(
            content=_json.dumps(payload, indent=2).encode("utf-8"),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{experiment_key}_dataset.json"'},
        )
    raise HTTPException(status_code=400, detail="Supported experiment export formats: csv, json")


@app.get("/api/observatory/cross-analysis")
def get_cross_experiment_analysis() -> Dict[str, Any]:
    return compute_cross_experiment_analyses(db)


@app.get("/api/observatory/discoveries")
def get_discovery_graph() -> Dict[str, Any]:
    return run_discovery_engine(db)


@app.get("/api/observatory/papers")
def list_observatory_papers() -> Dict[str, Any]:
    return {"papers": db.list_research_papers()}


@app.get("/api/observatory/papers/{paper_id}")
def get_observatory_paper(paper_id: str) -> Dict[str, Any]:
    paper = db.get_research_paper(paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper


@app.post("/api/observatory/papers/generate", dependencies=[Depends(require_operator), Depends(require_heavy_rate_limit)])
def create_research_paper(req: PaperGenerateRequest) -> Dict[str, Any]:
    with _report_lock:
        was_running = sim_manager.running
        if was_running:
            sim_manager.pause()
        _trim_heap()
        try:
            paper = generate_research_paper(
                db=db,
                selected_experiments=req.selected_experiments,
                selected_run_ids=req.selected_run_ids,
                title=req.title,
                author=req.author,
                affiliation=req.affiliation,
            )
            _trim_heap()
            return paper
        finally:
            if was_running:
                sim_manager.start()


@app.put("/api/observatory/papers/{paper_id}/sections", dependencies=[Depends(require_operator)])
def update_paper_section(paper_id: str, req: PaperSectionUpdateRequest) -> Dict[str, Any]:
    paper = db.get_research_paper(paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    updated = False
    for sec in paper.get("sections", []):
        if sec["id"] == req.section_id:
            sec["content"] = req.content
            updated = True
            break
    if not updated:
        raise HTTPException(status_code=404, detail="Section not found")
    db.save_research_paper(paper)
    return paper


@app.get("/api/observatory/papers/{paper_id}/export/{fmt}")
def export_generated_paper(paper_id: str, fmt: str) -> Response:
    with _report_lock:
        was_running = sim_manager.running
        if was_running and fmt in ("pdf", "docx"):
            sim_manager.pause()
        try:
            return _export_generated_paper_impl(paper_id, fmt)
        finally:
            _trim_heap()
            if was_running and fmt in ("pdf", "docx"):
                sim_manager.start()


def _export_generated_paper_impl(paper_id: str, fmt: str) -> Response:
    paper = db.get_research_paper(paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    all_runs = db.list_research_runs(limit=400)
    run_set = set(paper.get("selected_runs", []))
    matched_runs = [r for r in all_runs if r["run_id"] in run_set]

    try:
        if fmt == "md":
            return Response(
                content=export_paper_markdown(paper),
                media_type="text/markdown",
                headers={"Content-Disposition": f'attachment; filename="{paper_id}.md"'},
            )
        elif fmt == "pdf":
            return Response(
                content=export_paper_pdf(paper),
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{paper_id}.pdf"'},
            )
        elif fmt == "docx":
            return Response(
                content=export_paper_docx(paper),
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                headers={"Content-Disposition": f'attachment; filename="{paper_id}.docx"'},
            )
        elif fmt == "csv":
            return Response(
                content=export_runs_csv(matched_runs),
                media_type="text/csv",
                headers={"Content-Disposition": f'attachment; filename="{paper_id}_runs.csv"'},
            )
        elif fmt == "json":
            return Response(
                content=export_paper_json(paper, matched_runs),
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{paper_id}.json"'},
            )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Paper export ({fmt}) error: {exc}")
    raise HTTPException(status_code=400, detail="Unsupported export format; use pdf, docx, md, csv, or json")


# ---------- Real-Time WebSocket Stream ----------

@app.websocket("/ws/world")
async def world_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    if sim_manager.running:
        sim_manager.start()
    last_sent_tick = -1
    try:
        # Send initial terrain + frame immediately
        world = sim_manager.get_active_world()
        init_frame = world.live_frame_payload()
        if init_frame.get("resource_items") is None:
            init_frame["resource_items"] = world.env.visual_resource_items()
        await websocket.send_json(
            {
                "type": "world_init",
                "summary": world.current_summary(),
                "terrain": world.terrain.to_compact_payload(),
                "frame": init_frame,
                "running": sim_manager.running,
            }
        )
        last_sent_tick = world.tick

        while True:
            await asyncio.sleep(0.18)
            world = sim_manager.get_active_world()
            if world.tick != last_sent_tick:
                payload = world.live_frame_payload()
                payload["running"] = sim_manager.running
                await websocket.send_json(payload)
                last_sent_tick = world.tick
    except WebSocketDisconnect:
        return
    except Exception:
        return


# Serve built frontend bundle if present (for single-command production serving)
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
