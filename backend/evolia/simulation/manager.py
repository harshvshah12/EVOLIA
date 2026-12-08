"""Persistent Background Simulation Daemon & World Lifecycle Manager."""
from __future__ import annotations

import gc
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

from ..db.database import DatabaseManager
from .engine import SimulationConfig, SimulationWorld


class SimulationManager:
    """Runs the active universe continuously on the host PC and syncs periodic snapshots to DB."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.worlds: Dict[str, SimulationWorld] = {}
        self.active_world_id: Optional[str] = None
        self.running: bool = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._listeners: List[Any] = []
        self._zero_pop_streak: int = 0

        self._restore_or_bootstrap()

    def _restore_or_bootstrap(self) -> None:
        existing_worlds = self.db.list_worlds()
        if existing_worlds:
            has_planetary = any(w.get("preset") == "planetary_continents" for w in existing_worlds)
            # Upgrade legacy default pre-globe database to Gaia Continents once while preserving custom worlds
            if has_planetary or existing_worlds[0].get("name") != "Aethelgard Genesis":
                ordered = (
                    sorted(existing_worlds, key=lambda w: 0 if w.get("preset") == "planetary_continents" else 1)
                    if has_planetary
                    else existing_worlds
                )
                for w_meta in ordered:
                    snaps = [s for s in self.db.list_snapshots(w_meta["world_id"]) if s.get("restorable", True)]
                    if snaps:
                        blob = self.db.get_snapshot_blob(snaps[-1]["snapshot_id"])
                        if blob:
                            try:
                                world = SimulationWorld.from_snapshot_blob(blob)
                                world.config.max_population = min(world.config.max_population, 130)
                                self.worlds[world.world_id] = world
                                self.active_world_id = world.world_id
                                del blob
                                gc.collect()
                                return
                            except Exception:
                                pass

        # Create default spherical continents & oceans planet so EVOLIA boots with oceans and continents
        self.create_world(
            name="Gaia Continents",
            seed=108,
            width=64,
            height=64,
            preset="planetary_continents",
            initial_population=100,
            auto_start=False,
        )

    def create_world(
        self,
        name: str = "Genesis Universe",
        seed: int = 42,
        width: int = 64,
        height: int = 64,
        preset: str = "temperate_archipelago",
        initial_population: int = 90,
        scarcity_factor: float = 1.0,
        learning_enabled: bool = True,
        policy_mode: str = "ppo_sparse",
        auto_start: bool = True,
    ) -> SimulationWorld:
        cfg = SimulationConfig(
            world_id=f"world-{uuid.uuid4().hex[:8]}",
            name=name,
            seed=seed,
            width=width,
            height=height,
            preset=preset,
            initial_population=initial_population,
            scarcity_factor=scarcity_factor,
            learning_enabled=learning_enabled,
            policy_mode=policy_mode,
        )
        world = SimulationWorld(cfg)
        self.worlds[world.world_id] = world
        self.active_world_id = world.world_id
        self.db.upsert_world(
            world.world_id,
            cfg.name,
            cfg.seed,
            cfg.width,
            cfg.height,
            cfg.preset,
            {
                "initial_population": cfg.initial_population,
                "scarcity_factor": cfg.scarcity_factor,
                "learning_enabled": cfg.learning_enabled,
                "ticks_per_second": cfg.ticks_per_second,
            },
        )
        self.persist_world(world)
        if auto_start:
            self.start()
        return world

    def get_active_world(self) -> SimulationWorld:
        if self.active_world_id and self.active_world_id in self.worlds:
            return self.worlds[self.active_world_id]
        if self.worlds:
            first_id = next(iter(self.worlds.keys()))
            self.active_world_id = first_id
            return self.worlds[first_id]
        return self.create_world()

    def persist_world(self, world: SimulationWorld) -> str:
        snap_id = f"snap-{world.world_id}-{world.tick:06d}"
        summary = world.current_summary()
        metrics = summary["metrics"]
        blob = world.to_snapshot_blob()
        self.db.save_snapshot(
            snapshot_id=snap_id,
            world_id=world.world_id,
            tick=world.tick,
            generation_max=metrics.get("generation_max", 0),
            population=metrics.get("population", 0),
            species_count=metrics.get("active_species", 0),
            genetic_diversity=metrics.get("genetic_diversity", 0.0),
            avg_intelligence=metrics.get("avg_intelligence", 0.0),
            metrics=metrics,
            state_blob=blob,
        )
        sp_map = world.taxonomy.species
        living_counts: Dict[str, int] = {}
        for o in world.organisms.values():
            if o.alive:
                living_counts[o.species_id] = living_counts.get(o.species_id, 0) + 1
        sp_list = [sp.to_dict(living_counts.get(sid, 0)) for sid, sp in sp_map.items()]
        rel_list = [e.to_dict() for e in world.relationships.edges.values()]
        st_list = [s.to_dict() for s in world.construction.structures.values()]
        inv_list = [i.to_dict() for i in world.construction.inventions.values()]
        com_list = [c.to_dict() for c in world.civilization.communities.values()]
        events_to_flush = list(world.pending_db_events)
        world.pending_db_events.clear()

        self.db.sync_simulation_entities(
            world_id=world.world_id,
            tick=world.tick,
            species_list=sp_list,
            organisms_list=list(world.organisms.values())[-250:],  # Keep recent/living synced cleanly
            relationships_list=rel_list,
            structures_list=st_list,
            inventions_list=inv_list,
            communities_list=com_list,
            new_events=events_to_flush,
        )
        return snap_id

    def restore_snapshot(self, snapshot_id: str) -> SimulationWorld:
        blob = self.db.get_snapshot_blob(snapshot_id)
        if not blob:
            raise ValueError(f"Snapshot {snapshot_id} not found")
        world = SimulationWorld.from_snapshot_blob(blob)
        self.worlds[world.world_id] = world
        self.active_world_id = world.world_id
        return world

    def switch_world(self, world_id: str) -> SimulationWorld:
        if world_id in self.worlds:
            self.active_world_id = world_id
            return self.worlds[world_id]
        snaps = self.db.list_snapshots(world_id)
        if not snaps:
            raise ValueError(f"World {world_id} has no saved snapshots")
        return self.restore_snapshot(snaps[-1]["snapshot_id"])

    def start(self) -> None:
        self.running = True
        if self._thread is None or not self._thread.is_alive():
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run_loop, daemon=True, name="evolia-sim-daemon")
            self._thread.start()

    def pause(self) -> None:
        self.running = False

    def shutdown(self) -> None:
        self.running = False
        self._stop_event.set()
        if self.active_world_id and self.active_world_id in self.worlds:
            try:
                self.persist_world(self.worlds[self.active_world_id])
            except Exception:
                pass

    def _run_loop(self) -> None:
        from ..experiments import EXPERIMENT_RUNNER

        while not self._stop_event.is_set():
            if EXPERIMENT_RUNNER.is_busy():
                time.sleep(0.5)
                continue
            world = self.worlds.get(self.active_world_id or "")
            if self.running and world is not None:
                t0 = time.perf_counter()
                try:
                    world.step(1)
                    if len(world.living_organisms()) == 0:
                        self._zero_pop_streak += 1
                        if self._zero_pop_streak >= 15 and float(world.env.resources["food"].sum()) > 20.0:
                            world.seed_ecological_founders(count=36)
                            self._zero_pop_streak = 0
                            try:
                                self.persist_world(world)
                            except Exception:
                                pass
                    else:
                        self._zero_pop_streak = 0
                    if world.tick % world.config.snapshot_interval == 0:
                        try:
                            self.persist_world(world)
                        except Exception:
                            pass
                except Exception:
                    import traceback
                    traceback.print_exc()
                    time.sleep(0.25)
                    continue
                if getattr(world.config, "adaptive_speed", True):
                    # Adaptive speed: target ~10 tps by default, dynamically balancing CPU tick cost
                    desired_tps = max(1.0, min(30.0, world.config.ticks_per_second))
                    if world.last_tick_ms > 90.0:
                        desired_tps = min(desired_tps, 1000.0 / (world.last_tick_ms * 1.4))
                    target_dt = 1.0 / max(1.0, desired_tps)
                else:
                    target_dt = 1.0 / max(0.5, min(30.0, world.config.ticks_per_second))
                elapsed = time.perf_counter() - t0
                if elapsed < target_dt:
                    time.sleep(target_dt - elapsed)
            else:
                time.sleep(0.1)
