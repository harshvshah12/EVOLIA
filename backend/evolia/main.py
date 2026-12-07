"""EVOLIA FastAPI Simulation Server, WebSocket Streamer, and Grounded AI Console API."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ai.gemini_console import GeminiObservationService
from .config import CONFIG
from .db.database import DatabaseManager
from .intelligence.benchmarks import summarize_population_benchmarks
from .intelligence.governance import build_intelligence_overview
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
    allow_origins=list(CONFIG.cors_origins) + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
        "running": sim_manager.running,
        "active_world_id": world.world_id,
        "tick": world.tick,
        "gemini_configured": bool(CONFIG.gemini_api_key),
        "gemini_model": CONFIG.gemini_model,
        "ai_requests_total": ai_console.limiter.total_requests,
    }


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


@app.post("/api/worlds")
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


@app.post("/api/worlds/{world_id}/activate")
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


@app.post("/api/simulation/pause")
def pause_sim() -> Dict[str, Any]:
    sim_manager.pause()
    return {"running": sim_manager.running, "tick": sim_manager.get_active_world().tick}


@app.post("/api/simulation/resume")
def resume_sim() -> Dict[str, Any]:
    sim_manager.start()
    return {"running": sim_manager.running, "tick": sim_manager.get_active_world().tick}


@app.post("/api/simulation/step")
def step_sim(req: StepRequest) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    world.step(req.steps)
    if world.tick % world.config.snapshot_interval == 0:
        try:
            sim_manager.persist_world(world)
        except Exception:
            pass
    frame = world.live_frame_payload()
    if frame.get("resource_items") is None:
        frame["resource_items"] = world.env.visual_resource_items()
    return {
        "tick": world.tick,
        "frame": frame,
        "summary": world.current_summary(),
        "running": sim_manager.running,
    }


@app.post("/api/simulation/speed")
def set_speed(req: SpeedUpdateRequest) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    world.config.ticks_per_second = req.ticks_per_second
    if req.adaptive_speed is not None:
        world.config.adaptive_speed = req.adaptive_speed
    return {"ticks_per_second": world.config.ticks_per_second, "adaptive_speed": getattr(world.config, "adaptive_speed", True)}


@app.post("/api/prayers/{prayer_id}/answer")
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


@app.post("/api/simulation/snapshot")
def take_snapshot() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    snap_id = sim_manager.persist_world(world)
    return {"snapshot_id": snap_id, "tick": world.tick}


@app.get("/api/simulation/snapshots")
def list_snapshots() -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    return {"world_id": world.world_id, "snapshots": db.list_snapshots(world.world_id)}


@app.post("/api/simulation/restore/{snapshot_id}")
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


@app.post("/api/intelligence/checkpoint")
def create_model_checkpoint(label: str = Query(default="manual")) -> Dict[str, Any]:
    world = sim_manager.get_active_world()
    ckpt = world.governance.create_checkpoint(world, label=label)
    return {"status": "saved", "checkpoint": ckpt, "checkpoints": world.governance.list_checkpoints()}


@app.post("/api/intelligence/rollback/{checkpoint_id}")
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


@app.post("/api/experiments/run")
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

@app.post("/api/god-mode/unlock")
def toggle_god_mode(req: GodModeUnlockRequest) -> Dict[str, Any]:
    global god_mode_unlocked
    if req.unlocked and not req.confirm:
        raise HTTPException(status_code=400, detail="Explicit confirmation required to unlock God Mode.")
    god_mode_unlocked = req.unlocked
    return {"god_mode_enabled": god_mode_unlocked, "mode": "god_mode" if god_mode_unlocked else "observer_mode"}


@app.post("/api/god-mode/intervene")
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


@app.post("/api/god-mode/command")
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
