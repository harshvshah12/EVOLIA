"""Core EVOLIA Simulation Engine: Deterministic Tick Loop, Spatial Hash, Batched Decisioning, Snapshots."""
from __future__ import annotations

import base64
import gc
import gzip
import hashlib
import json
import math
import pickle
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch

try:
    torch.set_num_threads(1)
except Exception:
    pass

from ..civilization.engine import CivilizationEngine
from ..emotions.affect import AffectiveState
from ..genetics.genome import Genome, TaxonomyTracker
from ..innovation.construction import PROBLEMS, ConstructionEngine
from ..intelligence.benchmarks import summarize_population_benchmarks
from ..intelligence.brain import ACTIONS, OBS_DIM, EvoliaBrain
from ..intelligence.governance import MAPElitesArchive, ModelGovernanceRegistry, SpeciesCognitiveHub
from ..intelligence.memory import OrganismMemory
from ..intelligence.metacognition import MetacognitionState
from ..intelligence.self_model import SelfModelState
from ..social.interactions import CommunicationSystem, RelationshipManager
from ..world.environment import EnvironmentState
from ..world.terrain import BIOME_IDS, ID_TO_BIOME, generate_terrain
from .organism import Organism


@dataclass
class SimulationConfig:
    world_id: str = ""
    name: str = "Genesis Prime"
    seed: int = 42
    width: int = 64
    height: int = 64
    preset: str = "planetary_continents"
    initial_population: int = 80
    max_population: int = 180
    scarcity_factor: float = 1.0
    mutation_scale: float = 1.0
    learning_enabled: bool = True
    communication_enabled: bool = True
    construction_enabled: bool = True
    social_learning_enabled: bool = True
    enable_hazards: bool = True
    ticks_per_second: float = 10.0
    adaptive_speed: bool = True
    snapshot_interval: int = 50
    policy_mode: str = "ppo_sparse"  # ppo_sparse | gru_ppo | mappo | neat_pure
    self_model_mode: str = "adaptive"  # none | fixed | adaptive | evolvable
    metacognition_mode: str = "active_control"  # off | passive | active_control
    emotion_enabled: bool = True
    emotional_contagion: bool = False
    environment_volatility: float = 0.0
    deception_enabled: bool = True
    cultural_transmission: bool = True


class SpatialGrid:
    """Fast O(1) spatial hash grid supporting longitudinal wrap-around across spherical planets."""

    def __init__(self, cell_size: float = 6.0, world_width: Optional[float] = None) -> None:
        self.cell_size = cell_size
        self.world_width = world_width
        self.cells: Dict[Tuple[int, int], List[Organism]] = defaultdict(list)

    def clear(self) -> None:
        self.cells.clear()

    def _wrap_cx(self, cx: int) -> int:
        if self.world_width and self.world_width > 0:
            n_cols = max(1, int(math.ceil(self.world_width / self.cell_size)))
            return cx % n_cols
        return cx

    def insert(self, org: Organism) -> None:
        x = (org.x % self.world_width) if (self.world_width and self.world_width > 0) else org.x
        cx = self._wrap_cx(int(x // self.cell_size))
        cy = int(org.y // self.cell_size)
        self.cells[(cx, cy)].append(org)

    def query_radius(self, x: float, y: float, radius: float, exclude_id: Optional[str] = None) -> List[Organism]:
        w = self.world_width if (self.world_width and self.world_width > 0) else 0.0
        wx = (x % w) if w > 0 else x
        cx = self._wrap_cx(int(wx // self.cell_size))
        cy = int(y // self.cell_size)
        span = int(math.ceil(radius / self.cell_size))
        r2 = radius * radius
        out: List[Organism] = []
        seen: set = set()
        for dx in range(-span, span + 1):
            nx_cell = self._wrap_cx(cx + dx)
            for dy in range(-span, span + 1):
                key = (nx_cell, cy + dy)
                if key in seen:
                    continue
                seen.add(key)
                for org in self.cells.get(key, ()):
                    if org.organism_id == exclude_id or not org.alive:
                        continue
                    odx = abs(org.x - x)
                    if w > 0 and odx > w * 0.5:
                        odx = w - odx
                    dist2 = odx * odx + (org.y - y) ** 2
                    if dist2 <= r2:
                        out.append(org)
        return out


class SimulationWorld:
    """Self-contained live digital universe with deterministic RNG, AI brains, evolution, and civilization."""

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        if not self.config.world_id:
            self.config.world_id = f"world-{uuid.uuid4().hex[:8]}"
        self.world_id = self.config.world_id

        # Deterministic RNGs
        self.rng = np.random.default_rng(self.config.seed)
        torch.manual_seed(self.config.seed)

        self.tick: int = 0
        self.terrain = generate_terrain(
            width=self.config.width,
            height=self.config.height,
            seed=self.config.seed,
            preset=self.config.preset,
        )
        self.env = EnvironmentState(
            terrain=self.terrain,
            rng=self.rng,
            scarcity_factor=self.config.scarcity_factor,
            enable_hazards=self.config.enable_hazards,
        )
        self.taxonomy = TaxonomyTracker(divergence_threshold=0.22)
        self.relationships = RelationshipManager()
        self.comms = CommunicationSystem()
        self.construction = ConstructionEngine(self.terrain)
        self.civilization = CivilizationEngine()
        self.spatial = SpatialGrid(cell_size=6.0, world_width=float(self.terrain.width))

        self.organisms: Dict[str, Organism] = {}
        self.events_log: List[Dict[str, Any]] = []
        self.pending_db_events: List[Dict[str, Any]] = []
        self.metrics_history: List[Dict[str, Any]] = []
        self.active_vfx: List[Dict[str, Any]] = []  # Short-lived 3D animations (meteor, lightning, quake, etc.)
        self.prayers_log: List[Dict[str, Any]] = []
        self.magic_events_count: int = 0
        self.terrain_version: int = 1

        self._org_counter = 0
        self._event_counter = 0
        self.total_births = 0
        self.total_deaths = 0
        self.initial_pop_created = self.config.initial_population
        self.initial_cohort_ids: set[str] = set()
        self.peer_prediction_errors: List[float] = []
        self.last_tick_ms = 0.0
        self.species_hubs: Dict[str, SpeciesCognitiveHub] = {}
        self.map_elites = MAPElitesArchive()
        self.governance = ModelGovernanceRegistry()
        self._lock = threading.RLock()

        self._spawn_initial_population()
        self.map_elites.update(self.living_organisms(), self.tick)
        self._record_metrics_point()

    def get_species_hub(self, species_id: str) -> SpeciesCognitiveHub:
        if not hasattr(self, "species_hubs"):
            self.species_hubs = {}
        hub = self.species_hubs.get(species_id)
        if hub is None:
            det_offset = int(hashlib.md5(species_id.encode("utf-8")).hexdigest()[:6], 16) % 100000
            hub = SpeciesCognitiveHub(species_id=species_id, seed=self.config.seed + det_offset)
            self.species_hubs[species_id] = hub
        return hub

    def _extract_local_patch(self, tx: int, ty: int) -> np.ndarray:
        """Build 4x5x5 normalized spatial patch around (tx, ty): food, water, hazard, structure."""
        patch = np.zeros((4, 5, 5), dtype=np.float32)
        h, w = self.terrain.height, self.terrain.width
        for dy in range(-2, 3):
            yy = int(np.clip(ty + dy, 0, h - 1))
            for dx in range(-2, 3):
                xx = (tx + dx) % w
                patch[0, dy + 2, dx + 2] = min(1.0, float(self.env.resources["food"][yy, xx]) / 6.0)
                patch[1, dy + 2, dx + 2] = min(1.0, float(self.env.resources["water"][yy, xx]) / 8.0)
                hz, _ = self.env.hazard_at(xx, yy)
                patch[2, dy + 2, dx + 2] = min(1.0, float(hz))
                patch[3, dy + 2, dx + 2] = 1.0 if (xx, yy) in self.construction.tile_index else 0.0
        return patch

    def _next_org_id(self) -> str:
        self._org_counter += 1
        return f"org-{self._org_counter:05d}"

    def _log_event(self, event_type: str, summary: str, subject_id: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> None:
        self._event_counter += 1
        ev = {
            "event_id": f"ev-{self.world_id}-{self._event_counter:06d}",
            "tick": self.tick,
            "event_type": event_type,
            "subject_id": subject_id,
            "summary": summary,
            "payload": payload or {},
        }
        self.events_log.append(ev)
        if len(self.events_log) > 600:
            self.events_log.pop(0)
        self.pending_db_events.append(ev)
        if len(self.pending_db_events) > 300:
            self.pending_db_events.pop(0)

    def _spawn_initial_population(self) -> None:
        n_founders = min(5, max(2, self.config.initial_population // 15))
        self._seed_founder_cohort(
            count=self.config.initial_population,
            n_lineages=n_founders,
            tick=0,
            event_tag="genesis",
            event_summary=f"Universe '{self.config.name}' seeded ({self.config.seed}) with {self.config.initial_population} organisms across {n_founders} lineages.",
        )

    def seed_ecological_founders(self, count: int = 36) -> int:
        """Seed auditable migrating founder lineages if an open universe falls uninhabited."""
        n_lineages = min(4, max(2, count // 12))
        seeded = self._seed_founder_cohort(
            count=count,
            n_lineages=n_lineages,
            tick=self.tick,
            event_tag="ecological_colonization",
            event_summary=(
                f"Ecological colonization seeded {count} wild founder colonists across {n_lineages} lineages "
                f"into uninhabited biome at tick {self.tick}."
            ),
        )
        return len(seeded)

    def _seed_founder_cohort(
        self,
        count: int,
        n_lineages: int,
        tick: int,
        event_tag: str,
        event_summary: str,
    ) -> List[Organism]:
        # Pick habitable starting tiles (not deep water)
        land_coords = np.argwhere(self.terrain.biome != BIOME_IDS["water"])
        if len(land_coords) == 0:
            land_coords = np.argwhere(self.terrain.elevation >= 0.0)

        base_counter = self._org_counter
        founder_species: List[Tuple[str, Genome, EvoliaBrain, np.ndarray]] = []
        for idx in range(n_lineages):
            g = Genome.random(self.rng, generation=0)
            oid_preview = f"org-{base_counter + idx + 1:05d}"
            sp = self.taxonomy.register_founder_species(g, oid_preview, tick=tick, rng=self.rng)
            b = EvoliaBrain(
                hidden_size=int(round(g.genes["hidden_neurons"])),
                learning_rate=g.genes["learning_rate"],
                seed=self.config.seed + base_counter + idx + 1,
                policy_mode=getattr(self.config, "policy_mode", "ppo_sparse"),
            )
            lex = CommunicationSystem.create_lexicon(self.rng)
            founder_species.append((sp.species_id, g, b, lex))

        spawned: List[Organism] = []
        birth_label = "Genesis" if tick == 0 else "Colonist"
        for i in range(count):
            sp_id, base_g, base_b, base_lex = founder_species[i % n_lineages]
            oid = self._next_org_id()
            # Slight variation around founder lineage
            g = base_g.reproduce(self.rng, mutation_scale=0.35) if i >= n_lineages else base_g
            g.generation = 0
            b = (
                base_b.clone_and_mutate(
                    int(round(g.genes["hidden_neurons"])),
                    g.genes["learning_rate"],
                    mutation_rate=0.04,
                    rng=self.rng,
                )
                if i >= n_lineages
                else base_b
            )
            lex = CommunicationSystem.inherit_lexicon(base_lex, self.rng, mutation_rate=0.04)

            coord = land_coords[int(self.rng.integers(0, len(land_coords)))]
            y, x = float(coord[0]) + float(self.rng.uniform(0.1, 0.9)), float(coord[1]) + float(self.rng.uniform(0.1, 0.9))
            org = Organism(
                organism_id=oid,
                species_id=sp_id,
                parent_a_id=None,
                parent_b_id=None,
                generation=0,
                birth_tick=tick,
                x=float(np.clip(x, 0.5, self.terrain.width - 1.5)),
                y=float(np.clip(y, 0.5, self.terrain.height - 1.5)),
                genome=g,
                brain=b,
                memory=OrganismMemory(capacity=int(round(g.genes["memory_capacity"]))),
                emotions=AffectiveState(
                    curiosity=g.genes["curiosity_drive"],
                    enabled=getattr(self.config, "emotion_enabled", True),
                ),
                lexicon=lex,
                self_model=SelfModelState(mode=getattr(self.config, "self_model_mode", "adaptive")),
                metacognition=MetacognitionState(mode=getattr(self.config, "metacognition_mode", "active_control")),
                energy=float(self.rng.uniform(58.0, 82.0)),
                health=100.0,
                is_founder=(tick == 0 and event_tag == "genesis"),
            )
            if org.is_founder:
                self.initial_cohort_ids.add(org.organism_id)
            org.compute_metrics()
            org.add_lifetime_event(tick, "birth", f"{birth_label} organism spawned in {ID_TO_BIOME[int(self.terrain.biome[int(org.y), int(org.x)])]}")
            self.organisms[oid] = org
            self.total_births += 1
            spawned.append(org)

        self._log_event(event_tag, event_summary, payload={"count": count, "lineages": n_lineages})
        return spawned

    def living_organisms(self) -> List[Organism]:
        return [o for o in self.organisms.values() if o.alive]

    def _build_observation(self, org: Organism, neighbors: List[Organism]) -> Tuple[np.ndarray, Optional[Tuple[int, int]], Optional[Organism], float, float]:
        """Build 24-dim observation vector from actual world, spatial memory, and nearby peers."""
        tx = int(np.clip(org.x, 0, self.terrain.width - 1))
        ty = int(np.clip(org.y, 0, self.terrain.height - 1))
        biome_id = int(self.terrain.biome[ty, tx])

        food_here = float(self.env.resources["food"][ty, tx])
        water_here = float(self.env.resources["water"][ty, tx])
        wood_here = float(self.env.resources["wood"][ty, tx])
        stone_here = float(self.env.resources["stone"][ty, tx])
        mineral_here = float(self.env.resources["minerals"][ty, tx])

        hazard_dmg, shelter_need = self.env.hazard_at(tx, ty)
        struct_shelter, struct_def, _ = self.construction.shelter_and_defense_near(tx, ty, radius=2)
        nat_shelter = float(self.terrain.shelter[ty, tx])
        total_shelter = min(1.0, max(nat_shelter, struct_shelter))

        # Find best nearby food tile within sensory range
        s_rad = int(min(6, max(2, round(org.genome.genes["sensory_range"] * 0.6))))
        best_food_pos: Optional[Tuple[int, int]] = None
        best_food_val = 0.2
        y0 = max(0, ty - s_rad)
        y1 = min(self.terrain.height, ty + s_rad + 1)
        x0 = max(0, tx - s_rad)
        x1 = min(self.terrain.width, tx + s_rad + 1)
        food_patch = self.env.resources["food"][y0:y1, x0:x1]
        if food_patch.size > 0:
            max_idx = int(np.argmax(food_patch))
            py, px = divmod(max_idx, food_patch.shape[1])
            val = float(food_patch[py, px])
            if val > best_food_val:
                best_food_val = val
                best_food_pos = (x0 + px, y0 + py)
                org.memory.record_spatial("food", best_food_pos[0], best_food_pos[1], val, self.tick)

        if best_food_pos is None:
            recalled = org.memory.recall_nearest_spatial("food", org.x, org.y, self.tick)
            if recalled is not None:
                best_food_pos = (recalled.x, recalled.y)

        fdx = 0.0
        fdy = 0.0
        if best_food_pos:
            raw_dx = best_food_pos[0] - org.x
            if abs(raw_dx) > self.terrain.width * 0.5:
                raw_dx -= math.copysign(float(self.terrain.width), raw_dx)
            fdx = raw_dx / max(1.0, float(s_rad))
            fdy = (best_food_pos[1] - org.y) / max(1.0, float(s_rad))

        # Nearest neighbor (with spherical longitudinal wrap)
        nearest_peer: Optional[Organism] = None
        best_d2 = 1e9
        w_f = float(self.terrain.width)
        for nb in neighbors:
            odx = abs(nb.x - org.x)
            if odx > w_f * 0.5:
                odx = w_f - odx
            d2 = odx ** 2 + (nb.y - org.y) ** 2
            if d2 < best_d2:
                best_d2 = d2
                nearest_peer = nb

        ndx = 0.0
        ndy = 0.0
        if nearest_peer:
            raw_ndx = nearest_peer.x - org.x
            if abs(raw_ndx) > w_f * 0.5:
                raw_ndx -= math.copysign(w_f, raw_ndx)
            ndx = raw_ndx / max(1.0, float(s_rad))
            ndy = (nearest_peer.y - org.y) / max(1.0, float(s_rad))
        peer_trust = self.relationships.trust_between(org.organism_id, nearest_peer.organism_id) if nearest_peer else 0.0

        heard_signal = 0.0
        if nearest_peer is not None and (self.tick - nearest_peer.last_signal_tick) <= 2 and nearest_peer.last_signal is not None:
            heard_signal = (nearest_peer.last_signal + 1) / 8.0

        obs = np.array(
            [
                org.energy / org.max_energy,
                org.health / org.max_health,
                org.hydration / 100.0,
                min(1.0, org.age / 300.0),
                biome_id / 7.0,
                min(1.0, food_here / 6.0),
                min(1.0, water_here / 8.0),
                min(1.0, wood_here / 6.0),
                min(1.0, (stone_here + mineral_here) / 8.0),
                min(1.0, hazard_dmg + shelter_need),
                total_shelter,
                float(np.clip(fdx, -1.0, 1.0)),
                float(np.clip(fdy, -1.0, 1.0)),
                float(np.clip(ndx, -1.0, 1.0)),
                float(np.clip(ndy, -1.0, 1.0)),
                float(np.clip(peer_trust, -1.0, 1.0)),
                min(1.0, len(neighbors) / 6.0),
                org.emotions.fear,
                org.emotions.curiosity,
                org.emotions.stress,
                org.emotions.attachment,
                min(1.0, org.inventory["food"] / 5.0),
                min(1.0, (org.inventory["wood"] + org.inventory["stone"]) / 6.0),
                heard_signal,
            ],
            dtype=np.float32,
        )
        return obs, best_food_pos, nearest_peer, hazard_dmg, total_shelter

    def _move_organism(self, org: Organism, dx: float, dy: float) -> float:
        w = float(self.terrain.width)
        h = float(self.terrain.height)
        speed = org.genome.genes["movement_speed"] * 0.85
        norm = math.hypot(dx, dy)
        if norm > 1e-5:
            dx, dy = (dx / norm) * speed, (dy / norm) * speed
            org.heading = math.atan2(dx, dy)
        nx = float((org.x + dx) % w)
        ny = float(np.clip(org.y + dy, 0.8, h - 1.5))
        tx, ty = int(nx) % self.terrain.width, int(np.clip(ny, 0, self.terrain.height - 1))
        on_water = int(self.terrain.biome[ty, tx]) == BIOME_IDS["water"]
        # Ocean crossing: boats ("vessel") sail fast across deep sea; unassisted swimming drags
        if on_water and (tx, ty) not in self.construction.tile_index:
            if getattr(org, "has_vessel", False):
                org.is_sailing = True
                nx = float((org.x + dx * 1.15) % w)
                ny = float(np.clip(org.y + dy * 1.15, 0.8, h - 1.5))
                org.x, org.y = nx, ny
                return (0.28 * org.genome.genes["body_size"] * speed) / max(0.5, org.genome.genes["energy_efficiency"])
            org.is_sailing = False
            nx = float((org.x + dx * 0.25) % w)
            ny = float(np.clip(org.y + dy * 0.25, 0.8, h - 1.5))
            org.x, org.y = nx, ny
            return (0.52 * org.genome.genes["body_size"] * speed) / max(0.5, org.genome.genes["energy_efficiency"])
        org.is_sailing = False
        org.x, org.y = nx, ny
        return (0.38 * org.genome.genes["body_size"] * speed) / max(0.5, org.genome.genes["energy_efficiency"])

    def step(self, steps: int = 1) -> None:
        with self._lock:
            for _ in range(steps):
                t0 = time.perf_counter()
                self._step_once()
                self.last_tick_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    def _step_once(self) -> None:
        self.tick += 1
        self.env.reset_tick_locks()
        new_env_events = self.env.step_climate_and_resources(self.tick)
        for nev in new_env_events:
            self._log_event("environment", nev.description, payload=nev.to_dict())

        # Decay short-lived 3D wrath/disaster VFX
        if getattr(self, "active_vfx", None):
            self.active_vfx = [v for v in self.active_vfx if (self.tick - v["tick"]) <= v.get("duration", 12)]

        # Weathering of structures
        collapsed = self.construction.step_structures(self.env.hazard_at)
        if collapsed > 0:
            self._log_event("structure_collapse", f"{collapsed} structure(s) collapsed under environmental wear.")

        # Rebuild spatial index
        self.spatial.clear()
        living = self.living_organisms()
        for org in living:
            self.spatial.insert(org)

        new_offspring: List[Organism] = []

        # Shuffle execution order deterministically so resource access is fair
        order = self.rng.permutation(len(living))
        for idx in order:
            org = living[int(idx)]
            if not org.alive:
                continue

            org.age += 1
            if org.repro_cooldown > 0:
                org.repro_cooldown -= 1
            org.update_lifecycle_stage()

            # Baseline metabolism + brain energy cost
            body_cost = 0.34 * (org.genome.genes["body_size"] ** 1.1) / max(0.5, org.genome.genes["energy_efficiency"])
            brain_cost = org.brain.metabolic_cost() * 8.0
            org.energy -= (body_cost + brain_cost)
            org.hydration = max(0.0, org.hydration - (0.35 + 0.15 * self.env.climate.global_temp))

            neighbors = self.spatial.query_radius(org.x, org.y, org.genome.genes["sensory_range"], exclude_id=org.organism_id)
            obs, best_food_pos, nearest_peer, hazard_dmg, total_shelter = self._build_observation(org, neighbors)

            tx = int(np.clip(org.x, 0, self.terrain.width - 1))
            ty = int(np.clip(org.y, 0, self.terrain.height - 1))
            biome_name = ID_TO_BIOME[int(self.terrain.biome[ty, tx])]
            if not hasattr(org, "visited_biomes") or org.visited_biomes is None:
                org.visited_biomes = set()
            org.visited_biomes.add(biome_name)
            pre_energy = org.energy
            pre_health = org.health
            org.last_hazard_pressure = hazard_dmg

            # Update internal Self-Model (Actual vs Perceived) and Metacognition
            if not hasattr(org, "self_model"):
                org.self_model = SelfModelState(mode=getattr(self.config, "self_model_mode", "adaptive"))
            if not hasattr(org, "metacognition"):
                org.metacognition = MetacognitionState(mode=getattr(self.config, "metacognition_mode", "active_control"))
            org.self_model.observe_and_update(
                tick=self.tick,
                actual_energy=org.energy / org.max_energy,
                actual_health=org.health / org.max_health,
                actual_hazard=min(1.0, hazard_dmg * 1.5),
                actual_capability=min(1.0, org.intelligence_score),
                actual_social=min(1.0, (len(neighbors) * 0.15) + org.skills.get("cooperation", 0.1) * 0.25),
                rng=self.rng,
            )

            hub = self.get_species_hub(org.species_id)
            sample_mod = (self.tick + org.age) % 2 == 0 or hazard_dmg > 0.1
            rnd_nov = getattr(org, "rnd_novelty_last", 0.0)
            if sample_mod:
                patch_np = self._extract_local_patch(tx, ty)
                hub.perception.record_sample(patch_np, obs)
                rnd_nov, _ = hub.perception.rnd_novelty(obs)
                org.rnd_novelty_last = rnd_nov

            # Action selection via Clipped PPO / GRU-PPO / MAPPO + affective + differentiable memory + GAT + MPC
            action_bias = org.emotions.action_bias_vector()
            diff_bank = org.memory.ensure_diff_bank()
            action_bias = action_bias + diff_bank.query_action_bias(obs)

            social_ctx = np.zeros(8, dtype=np.float32)
            if neighbors:
                self_feat = np.array(
                    [
                        org.energy / org.max_energy,
                        org.health / org.max_health,
                        0.5,
                        0.5,
                        min(1.0, org.skills.get("communication", 0.1)),
                        1.0,
                    ],
                    dtype=np.float32,
                )
                nbr_feats = []
                for nb in neighbors[:6]:
                    edge = self.relationships.get_edge(org.organism_id, nb.organism_id)
                    nbr_feats.append(
                        np.array(
                            [
                                nb.energy / nb.max_energy,
                                nb.health / nb.max_health,
                                edge.trust if edge else 0.0,
                                min(1.0, edge.familiarity if edge else 0.0),
                                min(1.0, (edge.cooperation if edge else 0.0) * 0.2),
                                1.0 if nb.species_id == org.species_id else 0.0,
                            ],
                            dtype=np.float32,
                        )
                    )
                social_ctx, gat_bias, _ = hub.social_gat.compute_social_context(self_feat, nbr_feats)
                action_bias = action_bias + gat_bias

            if self.config.learning_enabled and ((self.tick + org.age) % 3 == 0 or hazard_dmg > 0.08 or org.energy < 35.0):
                mpc_bias, _, _ = hub.world_model.mpc_action_biases(obs)
                action_bias = action_bias + mpc_bias * 0.65
                org.mpc_steps = getattr(org, "mpc_steps", 0) + 1

            team_extra = np.array(
                [
                    min(1.0, len(living) / max(1, self.config.max_population)),
                    hazard_dmg,
                    min(1.0, float(obs[5])),
                    min(1.0, len(self.civilization.communities) / 8.0),
                ],
                dtype=np.float32,
            )
            central_val: Optional[float] = None
            if getattr(org.brain, "policy_mode", "ppo_sparse") == "mappo":
                central_val = hub.social_gat.central_value(obs, social_ctx, team_extra)

            # Natural ecological drive: creatures holding surplus materials construct/invent; curious ones may build shrines
            if (org.inventory["wood"] + org.inventory["stone"]) >= 1.2 and org.energy > 38.0:
                action_bias[12] += 0.65 + 0.35 * org.genome.genes["building_efficiency"]
                action_bias[14] += 0.50 * org.genome.genes["experimentation_drive"]
            # Nearby temple strongly invites worship
            near_temple = any(
                "temple" in st.components and ((st.x - org.x) ** 2 + (st.y - org.y) ** 2) <= 25.0
                for st in self.construction.structures.values()
            )
            if near_temple:
                action_bias[16] += 1.45  # worship at shrine
            explore_eps = org.emotions.exploration_modifier() * (0.5 + 0.5 * org.genome.genes["exploration_tendency"])
            if org.metacognition.should_seek_information(org.self_model.uncertainty, hazard_dmg):
                action_bias[1] += 0.90  # explore
                action_bias[2] += 0.55  # search

            # Theory-of-Mind tracking: evaluate previous peer action prediction before next action selection
            if getattr(org, "predicted_peer_id", None) and getattr(org, "predicted_peer_coop", None) is not None:
                prev_peer = self.organisms.get(org.predicted_peer_id)
                if prev_peer is not None and prev_peer.alive:
                    actual_coop = 1.0 if prev_peer.last_action in ("cooperate", "trade", "communicate", "construct") else 0.0
                    p_err = abs(float(org.predicted_peer_coop) - actual_coop)
                    if not hasattr(org, "peer_prediction_errors"):
                        org.peer_prediction_errors = []
                    org.peer_prediction_errors.append(p_err)
                    if len(org.peer_prediction_errors) > 40:
                        org.peer_prediction_errors.pop(0)
                    if not hasattr(self, "peer_prediction_errors"):
                        self.peer_prediction_errors = []
                    self.peer_prediction_errors.append(p_err)
                    if len(self.peer_prediction_errors) > 500:
                        self.peer_prediction_errors.pop(0)

            if nearest_peer is not None:
                p_edge = self.relationships.get_edge(org.organism_id, nearest_peer.organism_id)
                t_val = p_edge.trust if p_edge else 0.0
                # GAT-enhanced prediction uses social_ctx when policy_mode == "mappo" else scalar trust baseline
                ctx_signal = float(social_ctx[0]) * 0.6 if getattr(org.brain, "policy_mode", "ppo_sparse") == "mappo" else 0.0
                p_coop = 1.0 / (1.0 + math.exp(-max(-6.0, min(6.0, 1.8 * t_val + ctx_signal))))
                org.predicted_peer_id = nearest_peer.organism_id
                org.predicted_peer_coop = p_coop
            else:
                org.predicted_peer_id = None
                org.predicted_peer_coop = None

            val_est = 0.0
            if getattr(org, "forced_action", None) in ACTIONS:
                from ..intelligence.brain import ACTION_TO_IDX
                act_idx = ACTION_TO_IDX[org.forced_action]
                log_prob = -0.1
                org.forced_action = None
                org_conf = org.metacognition.estimate_confidence(
                    None,
                    org.self_model.uncertainty,
                    org.energy / org.max_energy,
                )
            else:
                act_idx, log_prob, val_est = org.brain.select_action(
                    obs,
                    action_biases=action_bias,
                    exploration_rate=explore_eps if self.config.learning_enabled else 0.04,
                    rng=self.rng,
                    deterministic=not self.config.learning_enabled and self.rng.random() > 0.1,
                )
                org_conf = org.metacognition.estimate_confidence(
                    getattr(org.brain, "_last_action_probs", None),
                    org.self_model.uncertainty,
                    org.energy / org.max_energy,
                )
            action_name = ACTIONS[act_idx]
            org.last_action = action_name
            org.action_counts[action_name] = org.action_counts.get(action_name, 0) + 1
            reward = 0.0
            discovered_novelty = False

            # Execute chosen action with real physics, resource locks, and constraints
            if action_name == "move_forage":
                if best_food_pos is not None:
                    fdx = best_food_pos[0] - org.x
                    if abs(fdx) > self.terrain.width * 0.5:
                        fdx -= math.copysign(float(self.terrain.width), fdx)
                    move_cost = self._move_organism(org, fdx, best_food_pos[1] - org.y)
                else:
                    angle = float(self.rng.uniform(0, 2 * math.pi))
                    move_cost = self._move_organism(org, math.cos(angle), math.sin(angle))
                org.energy -= move_cost
                reward += 0.05 if best_food_pos else -0.02

            elif action_name == "explore":
                angle = float(self.rng.uniform(0, 2 * math.pi))
                move_cost = self._move_organism(org, math.cos(angle) * 1.4, math.sin(angle) * 1.4)
                org.energy -= move_cost
                ntx, nty = int(np.clip(org.x, 0, self.terrain.width - 1)), int(np.clip(org.y, 0, self.terrain.height - 1))
                f_val = float(self.env.resources["food"][nty, ntx])
                if f_val > 2.5:
                    org.memory.record_spatial("food", ntx, nty, f_val, self.tick)
                    reward += 0.18
                    discovered_novelty = True
                if int(self.terrain.biome[nty, ntx]) == BIOME_IDS["cave"]:
                    org.memory.record_spatial("shelter", ntx, nty, 0.9, self.tick)
                    reward += 0.12

            elif action_name == "search":
                # Search for wood / stone / minerals or water
                angle = float(self.rng.uniform(0, 2 * math.pi))
                org.energy -= self._move_organism(org, math.cos(angle), math.sin(angle))
                ntx, nty = int(np.clip(org.x, 0, self.terrain.width - 1)), int(np.clip(org.y, 0, self.terrain.height - 1))
                for rname in ("water", "wood", "stone", "minerals"):
                    rv = float(self.env.resources[rname][nty, ntx])
                    if rv > 1.5:
                        org.memory.record_spatial(rname, ntx, nty, rv, self.tick)
                        reward += 0.08

            elif action_name == "gather":
                # Gather food/water when needed, and also collect nearby building materials
                gathered_any = 0.0
                if org.energy < 55.0 or org.inventory["food"] < 1.5:
                    taken = self.env.consume_resource("food", tx, ty, 2.2 + org.skills["foraging"])
                    if taken > 0:
                        org.inventory["food"] += taken
                        org.total_resources_gathered += taken
                        org.skills["foraging"] = min(2.0, org.skills["foraging"] + 0.015)
                        gathered_any += taken
                if org.hydration < 60.0:
                    taken_w = self.env.consume_resource("water", tx, ty, 2.5)
                    if taken_w > 0:
                        org.hydration = min(100.0, org.hydration + taken_w * 15.0)
                        org.total_resources_gathered += taken_w
                        gathered_any += taken_w
                # Harvest construction materials (wood, stone, organic, minerals) on tile
                for mat in ("wood", "stone", "organic", "minerals"):
                    t = self.env.consume_resource(mat, tx, ty, 1.4)
                    if t > 0:
                        org.inventory[mat] += t
                        org.total_resources_gathered += t
                        gathered_any += t
                        break
                reward += 0.35 * gathered_any if gathered_any > 0 else -0.05

            elif action_name == "consume":
                ate = False
                if org.inventory["food"] >= 0.4:
                    portion = min(org.inventory["food"], 1.8)
                    org.inventory["food"] -= portion
                    org.energy = min(org.max_energy, org.energy + portion * 16.0)
                    org.health = min(org.max_health, org.health + portion * 3.5)
                    reward += 0.42
                    ate = True
                else:
                    # Try grazing directly from tile
                    taken = self.env.consume_resource("food", tx, ty, 1.5)
                    if taken > 0:
                        org.energy = min(org.max_energy, org.energy + taken * 15.0)
                        org.total_resources_gathered += taken
                        reward += 0.40
                        ate = True
                # Also drink if water on tile
                if org.hydration < 75.0:
                    wt = self.env.consume_resource("water", tx, ty, 2.0)
                    if wt > 0:
                        org.hydration = min(100.0, org.hydration + wt * 18.0)
                        reward += 0.2
                if not ate:
                    reward -= 0.08

            elif action_name == "rest":
                org.energy = min(org.max_energy, org.energy + 0.35)  # saves net metabolism
                if org.energy > 35.0 and org.hydration > 25.0:
                    org.health = min(org.max_health, org.health + 1.8 + 2.0 * total_shelter)
                reward += 0.10 if org.health < 75.0 else 0.01

            elif action_name == "hide":
                # Move toward nearest shelter if known
                sh = org.memory.recall_nearest_spatial("shelter", org.x, org.y, self.tick)
                if sh is not None:
                    org.energy -= self._move_organism(org, sh.x - org.x, sh.y - org.y) * 0.6
                reward += 0.25 if hazard_dmg > 0.1 else -0.02

            elif action_name == "defend":
                org.skills["defense"] = min(2.0, org.skills["defense"] + 0.01)
                reward += 0.15 if len(neighbors) > 0 and org.emotions.fear > 0.3 else -0.02

            elif action_name == "communicate":
                if self.config.communication_enabled and neighbors:
                    # Pick context grounded in organism's immediate state
                    if hazard_dmg > 0.25 or org.emotions.fear > 0.55:
                        ctx = 0  # danger
                    elif float(self.env.resources["food"][ty, tx]) > 2.2:
                        ctx = 1  # food_found
                    elif float(self.env.resources["water"][ty, tx]) > 3.0:
                        ctx = 2  # water_found
                    elif org.energy < 28.0:
                        ctx = 3  # assist_request
                    elif total_shelter > 0.5:
                        ctx = 4  # shelter_ready
                    elif org.inventory["wood"] + org.inventory["stone"] > 2.0:
                        ctx = 5  # trade_offer
                    elif org.community_id is not None:
                        ctx = 6  # rally
                    else:
                        ctx = 7  # greeting

                    listeners = [
                        (nb.organism_id, nb.lexicon, nb.genome.genes["imitation_tendency"])
                        for nb in neighbors[:5]
                    ]
                    listener_intel = {nb.organism_id: float(nb.intelligence_score) for nb in neighbors[:5]}
                    comp_intent = bool(
                        self.config.scarcity_factor < 0.85
                        or org.genome.genes["aggression_tendency"] > 0.60
                        or (nearest_peer is not None and self.relationships.trust_between(org.organism_id, nearest_peer.organism_id) < -0.1)
                    )
                    sym, acc = self.comms.emit_and_receive(
                        self.tick,
                        org.organism_id,
                        org.lexicon,
                        ctx,
                        listeners,
                        self.rng,
                        deception_enabled=getattr(self.config, "deception_enabled", True),
                        competitive_intent=comp_intent,
                        listener_intel=listener_intel,
                    )
                    org.last_signal = sym
                    org.last_signal_tick = self.tick
                    org.skills["communication"] = min(2.0, org.skills["communication"] + 0.02)
                    for nb in neighbors[:3]:
                        self.relationships.record_interaction(org.organism_id, nb.organism_id, "communicate", self.tick)
                    reward += 0.15 + 0.35 * acc
                else:
                    reward -= 0.03

            elif action_name == "cooperate":
                if nearest_peer is not None:
                    # Share energy if well-fed, or perform social learning (imitation / blueprint transfer)
                    shared = False
                    if org.energy > 55.0 and nearest_peer.energy < 45.0:
                        transfer = 8.0
                        org.energy -= transfer
                        nearest_peer.energy = min(nearest_peer.max_energy, nearest_peer.energy + transfer * 0.9)
                        shared = True
                    # Social transmission of blueprints & learned skills
                    if self.config.social_learning_enabled and org.known_blueprints:
                        for bp in org.known_blueprints:
                            if bp not in nearest_peer.known_blueprints:
                                nearest_peer.known_blueprints.append(bp)
                                if bp in self.construction.inventions:
                                    self.construction.inventions[bp].adoption_count += 1
                                org.social_transmissions += 1
                                self.civilization.cultural_transmissions += 1
                                shared = True
                                break
                    self.relationships.record_interaction(org.organism_id, nearest_peer.organism_id, "cooperate", self.tick)
                    org.memory.record_social(nearest_peer.organism_id, 0.5, self.tick)
                    nearest_peer.memory.record_social(org.organism_id, 0.5, self.tick)
                    reward += 0.32 if shared else 0.12
                else:
                    reward -= 0.04

            elif action_name == "compete":
                if nearest_peer is not None:
                    my_pow = org.genome.genes["strength"] * (0.5 + 0.5 * org.energy / 100.0)
                    peer_pow = nearest_peer.genome.genes["strength"] * (0.5 + 0.5 * nearest_peer.energy / 100.0)
                    self.relationships.record_interaction(org.organism_id, nearest_peer.organism_id, "compete", self.tick)
                    org.memory.record_social(nearest_peer.organism_id, -0.5, self.tick)
                    nearest_peer.memory.record_social(org.organism_id, -0.6, self.tick)
                    if my_pow > peer_pow:
                        steal = min(1.0, nearest_peer.inventory["food"])
                        if steal > 0:
                            nearest_peer.inventory["food"] -= steal
                            org.inventory["food"] += steal
                        # Predatory energy transfer when high aggression
                        if org.genome.genes["aggression_tendency"] > 0.55 and org.energy < 75.0:
                            org.energy = min(org.max_energy, org.energy + 10.0)
                            nearest_peer.health = max(0.0, nearest_peer.health - 12.0)
                        else:
                            nearest_peer.health = max(0.0, nearest_peer.health - 6.0)
                        reward += 0.24
                    else:
                        org.health = max(0.0, org.health - 5.0)
                        reward -= 0.18
                else:
                    reward -= 0.04

            elif action_name == "trade":
                if nearest_peer is not None:
                    # Exchange surplus material for needed food/material
                    traded = 0.0
                    for mat in ("wood", "stone", "minerals", "organic"):
                        if org.inventory[mat] > 1.2 and nearest_peer.inventory["food"] > 1.2:
                            amt = 0.8
                            org.inventory[mat] -= amt
                            nearest_peer.inventory[mat] += amt
                            nearest_peer.inventory["food"] -= amt
                            org.inventory["food"] += amt
                            traded += amt
                            break
                    if traded > 0:
                        self.civilization.total_trades += 1
                        self.civilization.total_trade_volume += traded
                        if org.community_id and org.community_id in self.civilization.communities:
                            self.civilization.communities[org.community_id].trade_volume += traded
                        self.relationships.record_interaction(org.organism_id, nearest_peer.organism_id, "trade", self.tick)
                        reward += 0.38
                    else:
                        reward -= 0.03
                else:
                    reward -= 0.04

            elif action_name in ("construct", "experiment"):
                if self.config.construction_enabled:
                    is_exp = action_name == "experiment"
                    # Identify actual problem from local state
                    if hazard_dmg > 0.15:
                        problem = "storm_shelter"
                    elif int(self.terrain.biome[ty, tx]) == BIOME_IDS.get("coast", 8) and getattr(org, "evo_stage", 0) >= 2 and org.inventory.get("wood", 0.0) >= 1.0:
                        problem = "ocean_voyage"
                    elif int(self.terrain.biome[ty, tx]) in (BIOME_IDS["water"], BIOME_IDS["river"]):
                        problem = "ocean_voyage" if (getattr(org, "evo_stage", 0) >= 2 and org.inventory.get("wood", 0.0) >= 1.0) else "wetland_crossing"
                    elif int(self.terrain.biome[ty, tx]) in (BIOME_IDS["mountain"], BIOME_IDS["cave"]):
                        problem = "subterranean_extraction"
                    elif org.inventory["food"] > 2.5:
                        problem = "food_preservation"
                    elif len(neighbors) >= 3 and org.inventory["minerals"] >= 0.4:
                        problem = "sacred_sanctuary"
                    elif len(neighbors) > 2:
                        problem = "perimeter_defense"
                    else:
                        problem = "thermal_exposure"

                    prefs = {
                        "wood": org.genome.genes["wood_preference"],
                        "stone": org.genome.genes["stone_preference"],
                        "minerals": org.genome.genes["mineral_preference"],
                    }
                    pref_mat = max(prefs, key=prefs.get)
                    res = self.construction.attempt_experiment_or_construct(
                        tick=self.tick,
                        organism_id=org.organism_id,
                        species_id=org.species_id,
                        generation=org.generation,
                        x=tx,
                        y=ty,
                        inventory=org.inventory,
                        known_blueprints=org.known_blueprints,
                        building_efficiency=org.genome.genes["building_efficiency"],
                        preferred_material=pref_mat,
                        problem=problem,
                        rng=self.rng,
                        community_id=org.community_id,
                        is_experiment=is_exp,
                    )
                    if res is not None:
                        struct, inv, is_new = res
                        if "vessel" in struct.components:
                            org.has_vessel = True
                        org.structures_built += 1
                        org.skills["construction"] = min(2.0, org.skills["construction"] + 0.05)
                        org.energy -= 2.5
                        if is_new and inv is not None:
                            org.inventions_created += 1
                            org.skills["innovation"] = min(2.0, org.skills["innovation"] + 0.08)
                            discovered_novelty = True
                            reward += 0.85
                            org.add_lifetime_event(self.tick, "invention", f"Discovered {inv.name}")
                            self._log_event(
                                "invention",
                                f"{org.organism_id} discovered '{inv.name}' to solve {problem} at ({tx}, {ty}).",
                                subject_id=org.organism_id,
                                payload=inv.to_dict(),
                            )
                        else:
                            reward += 0.40
                    else:
                        reward -= 0.04
                else:
                    reward -= 0.04

            elif action_name == "repair":
                sid = self.construction.tile_index.get((tx, ty))
                if sid and self.construction.structures[sid].durability < 0.9:
                    st = self.construction.structures[sid]
                    st.durability = min(st.max_durability, st.durability + 0.35)
                    st.usage_count += 1
                    if st.invention_id in self.construction.inventions:
                        self.construction.inventions[st.invention_id].record_utility_feedback(0.75)
                    reward += 0.25
                else:
                    reward -= 0.03

            elif action_name == "reproduce":
                thresh = org.genome.genes["reproduction_threshold"]
                can_repro = (
                    org.alive
                    and org.age >= 15
                    and org.repro_cooldown == 0
                    and org.energy >= thresh
                    and (len(living) + len(new_offspring)) < self.config.max_population
                )
                if can_repro:
                    # Sexual recombination if compatible neighbor & tendency allows
                    partner: Optional[Organism] = None
                    if org.genome.genes["sexual_tendency"] > 0.45 and neighbors:
                        for nb in neighbors:
                            if nb.alive and nb.energy >= 45.0 and nb.species_id == org.species_id:
                                partner = nb
                                break

                    n_kids = int(max(1, min(2, round(org.genome.genes["offspring_count"] * 0.6))))
                    energy_split = org.energy * 0.42
                    org.energy -= energy_split
                    org.repro_cooldown = 18
                    per_kid_energy = energy_split / n_kids

                    for _k in range(n_kids):
                        kid_id = self._next_org_id()
                        kid_genome = org.genome.reproduce(
                            self.rng,
                            partner=partner.genome if partner else None,
                            mutation_scale=self.config.mutation_scale,
                        )
                        kid_species_id, did_speciate = self.taxonomy.classify_offspring(
                            kid_genome, org.species_id, kid_id, self.tick, self.rng
                        )
                        kid_brain = org.brain.clone_and_mutate(
                            new_hidden_size=int(round(kid_genome.genes["hidden_neurons"])),
                            new_lr=kid_genome.genes["learning_rate"],
                            mutation_rate=kid_genome.genes["mutation_rate"] * self.config.mutation_scale,
                            rng=self.rng,
                            partner=partner.brain if partner else None,
                        )
                        kid_lex = CommunicationSystem.inherit_lexicon(
                            org.lexicon, self.rng, mutation_rate=kid_genome.genes["mutation_rate"]
                        )
                        kid = Organism(
                            organism_id=kid_id,
                            species_id=kid_species_id,
                            parent_a_id=org.organism_id,
                            parent_b_id=partner.organism_id if partner else None,
                            generation=kid_genome.generation,
                            birth_tick=self.tick,
                            x=float(np.clip(org.x + self.rng.uniform(-1.0, 1.0), 0.5, self.terrain.width - 1.5)),
                            y=float(np.clip(org.y + self.rng.uniform(-1.0, 1.0), 0.5, self.terrain.height - 1.5)),
                            genome=kid_genome,
                            brain=kid_brain,
                            memory=OrganismMemory(capacity=int(round(kid_genome.genes["memory_capacity"]))),
                            emotions=AffectiveState(
                                curiosity=kid_genome.genes["curiosity_drive"],
                                enabled=getattr(self.config, "emotion_enabled", True),
                            ),
                            lexicon=kid_lex,
                            self_model=org.self_model.inherit(self.rng, self.config.mutation_scale),
                            metacognition=MetacognitionState(mode=getattr(self.config, "metacognition_mode", "active_control")),
                            energy=max(28.0, per_kid_energy),
                            health=100.0,
                            known_blueprints=(
                                list(org.known_blueprints[:6])
                                if getattr(self.config, "cultural_transmission", True)
                                else []
                            ),
                        )
                        kid.compute_metrics()
                        kid.add_lifetime_event(self.tick, "birth", f"Born from {org.organism_id} (Gen {kid.generation})")
                        new_offspring.append(kid)
                        org.offspring_count += 1
                        org.descendant_ids.append(kid_id)
                        self.total_births += 1

                        if did_speciate:
                            sp_name = self.taxonomy.species[kid_species_id].name
                            self._log_event(
                                "speciation",
                                f"New species {sp_name} ({kid_species_id}) diverged from {org.species_id} at Gen {kid.generation}.",
                                subject_id=kid_id,
                                payload={"species_id": kid_species_id, "parent_species_id": org.species_id},
                            )
                    reward += 0.65
                else:
                    reward -= 0.05

            elif action_name == "worship":
                # Pray at nearby Temple/Shrine (or skyward) requesting a Boon based on actual need
                if org.health < 60.0 or org.energy < 40.0:
                    req_boon = "vitality"
                    reason = "Weakness and hunger — seeking Creator's restoration"
                elif org.emotions.stress > 0.55 or org.emotions.fear > 0.5:
                    req_boon = "harmony"
                    reason = "Fear and turmoil — praying for peace and protection"
                elif org.structures_built > 0:
                    req_boon = "mastercraft"
                    reason = "Seeking materials and inspiration to build"
                elif org.emotions.curiosity > 0.6:
                    req_boon = "ascension"
                    reason = "Aspiring toward higher evolutionary form"
                else:
                    req_boon = "genius"
                    reason = "Seeking deeper insight and wisdom"

                org.emotions.fear = max(0.0, org.emotions.fear - 0.12)
                org.emotions.satisfaction = min(1.0, org.emotions.satisfaction + 0.15)
                if near_temple:
                    org.emotions.attachment = min(1.0, org.emotions.attachment + 0.12)
                    reward += 0.30
                else:
                    reward += 0.14

                if not hasattr(self, "prayers_log"):
                    self.prayers_log = []
                # Record prayer without duplicates every tick
                if not self.prayers_log or (self.tick - self.prayers_log[-1]["tick"]) >= 3:
                    p_obj = {
                        "prayer_id": f"pray-{self.tick}-{org.organism_id}",
                        "tick": self.tick,
                        "organism_id": org.organism_id,
                        "species_id": org.species_id,
                        "requested_boon": req_boon,
                        "reason": reason,
                        "at_temple": near_temple,
                        "x": round(org.x, 1),
                        "y": round(org.y, 1),
                        "answered": False,
                    }
                    self.prayers_log.append(p_obj)
                    if len(self.prayers_log) > 40:
                        self.prayers_log.pop(0)
                    org.add_lifetime_event(self.tick, "worship", f"Prayed for Boon of {req_boon}: {reason}")

            elif action_name == "channel_magic":
                # Open-ended unconstrained arcane synthesis driven by neural weights & skills
                org.skills["arcane"] = min(3.0, org.skills.get("arcane", 0.05) + 0.06)
                org.arcane_energy = min(100.0, getattr(org, "arcane_energy", 0.0) + 12.0 + 10.0 * org.skills["arcane"])
                if org.arcane_energy >= 28.0 and org.energy > 30.0:
                    org.arcane_energy -= 25.0
                    org.energy -= 4.0
                    org.magic_discoveries = getattr(org, "magic_discoveries", 0) + 1
                    self.magic_events_count = getattr(self, "magic_events_count", 0) + 1
                    discovered_novelty = True

                    # Manifest emergent phenomenon selected from organism's neural resonance + state
                    roll = float(abs(obs[17] + obs[18] + self.rng.random())) % 4.0
                    if roll < 1.0:
                        # Arcane Bloom: regenerate food & clear contamination/disease in radius 4
                        for dy in range(-3, 4):
                            for dx in range(-3, 4):
                                nx, ny = int(np.clip(tx + dx, 0, self.terrain.width - 1)), int(np.clip(ty + dy, 0, self.terrain.height - 1))
                                self.env.resources["food"][ny, nx] = min(12.0, float(self.env.resources["food"][ny, nx]) + 1.8)
                                self.env.contamination[ny, nx] *= 0.2
                                self.env.disease_load[ny, nx] *= 0.2
                        effect_desc = f"{org.organism_id} channeled Arcane Bloom, purifying and blooming sector ({tx}, {ty})!"
                    elif roll < 2.0:
                        # Telepathic Surge: boost nearby kin energy, curiosity, and share blueprints
                        for nb in neighbors[:6]:
                            nb.energy = min(nb.max_energy, nb.energy + 12.0)
                            nb.emotions.curiosity = min(1.0, nb.emotions.curiosity + 0.2)
                            for bp in org.known_blueprints:
                                if bp not in nb.known_blueprints:
                                    nb.known_blueprints.append(bp)
                        effect_desc = f"{org.organism_id} unleashed a Telepathic Pulse across {len(neighbors[:6])} kin!"
                    elif roll < 3.0:
                        # Alchemical Transmutation: manifest rare minerals & energy
                        org.inventory["minerals"] += 1.5
                        org.inventory["stone"] += 1.2
                        org.energy = min(org.max_energy, org.energy + 18.0)
                        effect_desc = f"{org.organism_id} transmuted ambient matter into crystals and pure energy!"
                    else:
                        # Spontaneous Shrine / Sanctuary manifestation if tile open
                        if (tx, ty) not in self.construction.tile_index:
                            org.inventory["stone"] += 1.5
                            org.inventory["minerals"] += 0.8
                            org.inventory["wood"] += 0.8
                            self.construction.attempt_experiment_or_construct(
                                tick=self.tick, organism_id=org.organism_id, species_id=org.species_id,
                                generation=org.generation, x=tx, y=ty, inventory=org.inventory,
                                known_blueprints=org.known_blueprints, building_efficiency=1.5,
                                preferred_material="minerals", problem="sacred_sanctuary", rng=self.rng,
                                community_id=org.community_id, is_experiment=True,
                            )
                        effect_desc = f"{org.organism_id} manifested an arcane Sacred Sanctuary at ({tx}, {ty})!"

                    if not hasattr(self, "active_vfx"):
                        self.active_vfx = []
                    self.active_vfx.append({
                        "vfx_id": f"magic-{self.tick}-{org.organism_id}",
                        "kind": "magic_cast",
                        "x": tx,
                        "y": ty,
                        "radius": 4.5,
                        "tick": self.tick,
                        "duration": 10,
                    })
                    org.add_lifetime_event(self.tick, "magic", effect_desc)
                    self._log_event("magic", effect_desc, subject_id=org.organism_id)
                    reward += 0.75
                else:
                    reward += 0.15

            elif action_name == "transcend":
                # Autonomous self-evolution beyond baseline constraints
                org.skills["innovation"] = min(3.0, org.skills["innovation"] + 0.08)
                org.genome.genes["energy_efficiency"] = min(1.8, org.genome.genes["energy_efficiency"] + 0.04)
                org.genome.genes["sensory_range"] = min(11.0, org.genome.genes["sensory_range"] + 0.15)
                if org.intelligence_score > 0.45 and org.evo_stage < 4:
                    cur_s = org.evo_stage_override if org.evo_stage_override is not None else org.evo_stage
                    org.evo_stage_override = min(4, cur_s + 1)
                    org.add_lifetime_event(self.tick, "transcend", f"Autonomously ascended evolutionary stage to S{org.evo_stage_override}!")
                reward += 0.45

            # Apply environmental damage mitigated by shelter
            if hazard_dmg > 0.01:
                effective_dmg = max(0.0, hazard_dmg * (1.0 - 0.75 * total_shelter))
                org.health -= effective_dmg * 4.5
                if total_shelter > 0.35:
                    _, _, sh_struct = self.construction.shelter_and_defense_near(tx, ty, radius=2)
                    if sh_struct is not None:
                        sh_struct.usage_count += 1
                        if sh_struct.invention_id in self.construction.inventions:
                            self.construction.inventions[sh_struct.invention_id].record_utility_feedback(0.85)

            # Starvation / dehydration penalties (no arbitrary age elimination; organisms live by their own adaptation)
            if org.energy <= 0.0:
                org.energy = 0.0
                org.health -= 8.0
                reward -= 0.6
            if org.hydration <= 0.0:
                org.health -= 4.5
                reward -= 0.3

            # World-Model prediction evaluation, calibration, ICM curiosity, and differentiable memory write
            icm_surp = 0.0
            if sample_mod or abs(reward) > 0.2:
                delta_e_norm = (org.energy - pre_energy) / 25.0
                delta_h_norm = (org.health - pre_health) / 25.0
                wm_err, _, icm_surp = hub.world_model.evaluate_transition_and_record(
                    obs, act_idx, delta_e_norm, delta_h_norm, hazard_dmg, reward
                )
                org.mean_world_model_error = round(0.85 * getattr(org, "mean_world_model_error", 0.35) + 0.15 * wm_err, 4)
            if central_val is not None:
                hub.social_gat.record_mappo_step(obs, social_ctx, team_extra, reward)
            if abs(reward) > 0.04:
                diff_bank.write(obs, act_idx, reward, self.tick)

            # Update affective state (strictly non-conscious control vector)
            nearby_threats = sum(
                1 for nb in neighbors if self.relationships.trust_between(org.organism_id, nb.organism_id) < -0.2
            )
            nearby_allies = len(neighbors) - nearby_threats
            nbr_valences = [getattr(nb.emotions, "valence", 0.0) for nb in neighbors[:6]]
            avg_nbr_valence = float(np.mean(nbr_valences)) if nbr_valences else 0.0
            org.emotions.update(
                tick=self.tick,
                energy_ratio=org.energy / org.max_energy,
                health_ratio=org.health / org.max_health,
                hazard_pressure=hazard_dmg,
                reward_delta=reward,
                nearby_allies=nearby_allies,
                nearby_threats=nearby_threats,
                curiosity_gene=org.genome.genes["curiosity_drive"],
                attachment_gene=org.genome.genes["attachment_tendency"],
                discovered_novelty=discovered_novelty,
                curiosity_surprise=min(0.4, rnd_nov + icm_surp),
                neighbor_valence=avg_nbr_valence,
                contagion_strength=0.28 if getattr(self.config, "emotional_contagion", False) else 0.0,
            )
            org.metacognition.record_outcome(org_conf, reward, hazard_dmg)

            # Record memory, live inner thought & PPO/MAPPO update
            org.update_thought(action_name, biome_name, hazard_dmg, near_temple)
            org.memory.record_working(self.tick, action_name, biome_name, reward)
            importance = abs(reward) + org.emotions.memory_importance_boost()
            if abs(reward) > 0.25 or discovered_novelty:
                org.memory.record_episodic(
                    tick=self.tick,
                    kind="discovery" if discovered_novelty else ("hazard" if reward < 0 else "success"),
                    action=action_name,
                    x=tx,
                    y=ty,
                    outcome_delta=reward,
                    importance=importance,
                    summary=f"{action_name} in {biome_name} (reward={reward:+.2f})",
                )

            org.brain.record_outcome(
                obs, act_idx, log_prob, reward, value_est=val_est, central_value_est=central_val
            )
            if self.config.learning_enabled and getattr(org.brain, "policy_mode", "ppo_sparse") != "neat_pure" and len(org.brain.experience_buffer) >= 12:
                org.brain.learn_step(learning_enabled=True)

            # Check death
            if org.health <= 0.0:
                org.alive = False
                org.death_tick = self.tick
                org.lifecycle_stage = "deceased"
                if org.energy <= 0.0:
                    org.death_cause = "starvation"
                elif hazard_dmg > 0.35:
                    org.death_cause = "environmental_hazard"
                elif org.age > 340:
                    org.death_cause = "senescence"
                else:
                    org.death_cause = "vital_depletion"
                org.add_lifetime_event(self.tick, "death", f"Died of {org.death_cause} at age {org.age}")
                # Ecological nutrient recycling back into soil on organism death
                dtx = int(np.clip(org.x, 0, self.terrain.width - 1))
                dty = int(np.clip(org.y, 0, self.terrain.height - 1))
                self.env.resources["organic"][dty, dtx] = min(10.0, float(self.env.resources["organic"][dty, dtx]) + 0.9)
                self.env.resources["food"][dty, dtx] = min(12.0, float(self.env.resources["food"][dty, dtx]) + 0.5)
                org.brain.experience_buffer.clear()
                org.brain.optimizer = None  # Free optimizer state on deceased organisms
                self.total_deaths += 1
                sp = self.taxonomy.species.get(org.species_id)
                if sp:
                    sp.total_deaths += 1

            org.compute_metrics()

        # Register newborns
        for kid in new_offspring:
            self.organisms[kid.organism_id] = kid

        # Update species peak populations & extinctions
        sp_counts: Dict[str, int] = defaultdict(int)
        for o in self.organisms.values():
            if o.alive:
                sp_counts[o.species_id] += 1

        for sid, sp in self.taxonomy.species.items():
            cnt = sp_counts.get(sid, 0)
            if cnt > sp.peak_population:
                sp.peak_population = cnt
            if cnt == 0 and sp.extinct_tick is None and self.tick > sp.origin_tick:
                sp.extinct_tick = self.tick
                self._log_event(
                    "extinction",
                    f"Species {sp.name} ({sid}) became extinct at tick {self.tick} (peak pop {sp.peak_population}).",
                    subject_id=sid,
                )

        # Periodic emergent civilization clustering, shared species neural hub training & MAP-Elites QD (every 5 ticks)
        if self.tick % 5 == 0:
            self.civilization.detect_and_update(
                self.tick, self.living_organisms(), self.relationships, self.construction.structures
            )
            if self.config.learning_enabled and getattr(self.config, "policy_mode", "ppo_sparse") != "neat_pure":
                for sid in sp_counts.keys():
                    if sp_counts[sid] > 0:
                        self.get_species_hub(sid).train_shared_modules()
            if not hasattr(self, "map_elites") or self.map_elites is None:
                self.map_elites = MAPElitesArchive()
            self.map_elites.update(self.living_organisms(), self.tick)

        # Bound deceased organisms & stale relationship edges tightly for 512MB container safety
        if self.tick % 25 == 0:
            if len(self.organisms) > 220:
                dead_ids = [oid for oid, o in self.organisms.items() if not o.alive]
                if len(dead_ids) > 40:
                    for did in dead_ids[:-40]:
                        del self.organisms[did]
            stale_edges = [
                k for k in self.relationships.edges.keys()
                if k[0] not in self.organisms or k[1] not in self.organisms
            ]
            for k in stale_edges:
                del self.relationships.edges[k]
            gc.collect()

        # Periodic metrics sample
        if self.tick % 5 == 0:
            self._record_metrics_point()

    def _record_metrics_point(self) -> None:
        living = self.living_organisms()
        pop = len(living)
        deceased = [o for o in self.organisms.values() if not o.alive]
        avg_life = (sum(o.age for o in deceased) / len(deceased)) if deceased else (sum(o.age for o in living) / max(1, pop))
        avg_intel = (sum(o.intelligence_score for o in living) / pop) if pop else 0.0
        avg_fit = (sum(o.fitness_score for o in living) / pop) if pop else 0.0
        avg_energy = (sum(o.energy for o in living) / pop) if pop else 0.0
        gen_max = max((o.generation for o in self.organisms.values()), default=0)
        div = self.taxonomy.compute_genetic_diversity([o.genome for o in living])
        active_sp = sum(1 for sp in self.taxonomy.species.values() if sp.extinct_tick is None)
        extinct_sp = sum(1 for sp in self.taxonomy.species.values() if sp.extinct_tick is not None)
        comms_m = self.comms.metrics()
        civ_m = self.civilization.summary()

        total_mutations = sum(o.genome.mutation_count for o in self.organisms.values())
        evolution_points = int(total_mutations * 3 + len(self.taxonomy.species) * 50 + gen_max * 25)
        civilization_points = int(
            len(self.construction.structures) * 15
            + len(self.construction.inventions) * 40
            + civ_m["active_communities"] * 60
            + civ_m["total_trades"] * 10
            + civ_m["cultural_transmissions"] * 12
            + getattr(self, "magic_events_count", 0) * 20
        )

        point = {
            "tick": self.tick,
            "population": pop,
            "total_births": self.total_births,
            "total_deaths": self.total_deaths,
            "generation_max": gen_max,
            "active_species": active_sp,
            "extinct_species": extinct_sp,
            "genetic_diversity": div,
            "avg_lifespan": round(avg_life, 2),
            "avg_intelligence": round(avg_intel, 4),
            "avg_fitness": round(avg_fit, 4),
            "avg_energy": round(avg_energy, 2),
            "structures": len(self.construction.structures),
            "inventions": len(self.construction.inventions),
            "communities": civ_m["active_communities"],
            "settled_population": civ_m["settled_population"],
            "trade_volume": civ_m["total_trade_volume"],
            "signal_accuracy": comms_m["signal_accuracy"],
            "convention_convergence": comms_m["convention_convergence"],
            "evolution_points": evolution_points,
            "civilization_points": civilization_points,
            "magic_events": getattr(self, "magic_events_count", 0),
            "tick_ms": self.last_tick_ms,
        }
        self.metrics_history.append(point)
        if len(self.metrics_history) > 400:
            self.metrics_history.pop(0)

    def current_summary(self) -> Dict[str, Any]:
        with self._lock:
            latest = self.metrics_history[-1] if self.metrics_history else {}
            return {
                "world_id": self.world_id,
                "name": self.config.name,
                "seed": self.config.seed,
                "width": self.terrain.width,
                "height": self.terrain.height,
                "preset": self.config.preset,
                "tick": self.tick,
                "climate": self.env.climate.to_dict(),
                "active_hazards": [e.to_dict() for e in self.env.active_events],
                "resources_total": self.env.total_resources_summary(),
                "metrics": latest,
                "relationships": self.relationships.summary_stats(),
                "communication": self.comms.metrics(),
                "civilization": self.civilization.summary(),
                "learning_enabled": self.config.learning_enabled,
            }

    def live_frame_payload(self) -> Dict[str, Any]:
        """Compact real-time state frame streamed over WebSocket to the 2.5D Three.js renderer."""
        with self._lock:
            sp_map = self.taxonomy.species
            orgs_payload = [
                o.to_compact_state(
                    species_color=sp_map[o.species_id].color_hex if o.species_id in sp_map else "#06B6D4",
                    species_shape=sp_map[o.species_id].morphology_shape if o.species_id in sp_map else "hex",
                )
                for o in self.organisms.values()
                if o.alive
            ]
            structs_payload = [s.to_dict() for s in self.construction.structures.values()]
            coms_payload = [c.to_dict() for c in self.civilization.communities.values() if c.is_active]
            latest = self.metrics_history[-1] if self.metrics_history else {}

            # Compact resource density overlay (food & wood sampled cleanly)
            return {
                "type": "world_frame",
                "world_id": self.world_id,
                "tick": self.tick,
                "terrain_version": getattr(self, "terrain_version", 1),
                "climate": self.env.climate.to_dict(),
                "metrics": latest,
                "organisms": orgs_payload,
                "structures": structs_payload,
                "communities": coms_payload,
                "hazards": [e.to_dict() for e in self.env.active_events],
                "vfx": list(getattr(self, "active_vfx", [])),
                "prayers": [p for p in getattr(self, "prayers_log", []) if not p.get("answered")][-8:],
                "recent_events": self.events_log[-10:],
                "food_grid": np.round(self.env.resources["food"], 1).tolist() if (self.tick % 10 == 0 or self.tick <= 2) else None,
                "resource_items": self.env.visual_resource_items() if (self.tick % 4 == 0 or self.tick <= 2) else None,
            }

    def __getstate__(self) -> Dict[str, Any]:
        # Strip unpicklable lock and transient spatial grid cleanly without mutating live object attributes
        state = self.__dict__.copy()
        state["_lock"] = None
        state["spatial"] = SpatialGrid(cell_size=6.0)
        return state

    def to_snapshot_blob(self) -> str:
        """Serialize complete simulation state deterministically for persistence and replay."""
        with self._lock:
            raw = pickle.dumps(self)
            compressed = gzip.compress(raw, compresslevel=5)
            return base64.b64encode(compressed).decode("ascii")

    @classmethod
    def from_snapshot_blob(cls, blob: str) -> "SimulationWorld":
        compressed = base64.b64decode(blob.encode("ascii"))
        raw = gzip.decompress(compressed)
        world: SimulationWorld = pickle.loads(raw)
        world._lock = threading.RLock()
        if not hasattr(world.config, "adaptive_speed"):
            world.config.adaptive_speed = True
            if getattr(world.config, "ticks_per_second", 10.0) == 6.0:
                world.config.ticks_per_second = 10.0
        for attr, default_val in (
            ("prayers_log", []),
            ("magic_events_count", 0),
            ("active_vfx", []),
            ("pending_db_events", []),
            ("terrain_version", 1),
            ("species_hubs", {}),
        ):
            if not hasattr(world, attr):
                setattr(world, attr, dict(default_val) if isinstance(default_val, dict) else (list(default_val) if isinstance(default_val, list) else default_val))
        if not hasattr(world.config, "policy_mode"):
            world.config.policy_mode = "ppo_sparse"
        if not hasattr(world, "initial_pop_created"):
            living_cnt = sum(1 for o in world.organisms.values() if o.alive)
            world.initial_pop_created = max(0, living_cnt - world.total_births + world.total_deaths)
        if not hasattr(world, "map_elites") or world.map_elites is None:
            world.map_elites = MAPElitesArchive()
        if not hasattr(world, "governance") or world.governance is None:
            world.governance = ModelGovernanceRegistry()
        if not hasattr(world, "spatial") or world.spatial is None:
            world.spatial = SpatialGrid(cell_size=6.0, world_width=float(world.terrain.width))
        elif getattr(world.spatial, "world_width", None) is None:
            world.spatial.world_width = float(world.terrain.width)
        for org in world.organisms.values():
            org.brain.ensure_action_dim()
            org.memory.ensure_diff_bank()
            org.skills.setdefault("arcane", 0.05)
            for o_attr, o_def in (
                ("arcane_energy", 0.0),
                ("magic_discoveries", 0),
                ("thought", "Sensing the new world..."),
                ("evo_stage", 0),
                ("evo_stage_label", "Basal Quadruped"),
                ("evo_stage_override", None),
                ("bone_pose_override", None),
                ("forced_action", None),
                ("has_vessel", False),
                ("is_sailing", False),
                ("mpc_steps", 0),
                ("mean_world_model_error", 0.35),
                ("last_hazard_pressure", 0.0),
                ("rnd_novelty_last", 0.0),
            ):
                if not hasattr(org, o_attr):
                    setattr(org, o_attr, o_def)
            if not hasattr(org, "visited_biomes") or org.visited_biomes is None:
                org.visited_biomes = set()
            if org.alive:
                org.compute_metrics()
        if not world.metrics_history or "civilization_points" not in world.metrics_history[-1]:
            if world.metrics_history and world.metrics_history[-1].get("tick") == world.tick:
                world.metrics_history.pop()
            world._record_metrics_point()
        return world
