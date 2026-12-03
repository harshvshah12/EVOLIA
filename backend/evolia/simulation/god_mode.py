"""Validated God Mode Action Engine & Gemini Natural-Language Command Router."""
from __future__ import annotations

import json
import time
from typing import Any, Callable, Dict, List, Optional

import httpx
import numpy as np
import torch

from ..ai.gemini_console import TOOL_DECLARATIONS as READONLY_DECLARATIONS
from ..ai.gemini_console import build_readonly_tools
from ..config import CONFIG
from ..db.database import DatabaseManager
from ..emotions.affect import AffectiveState
from ..genetics.genome import GENE_SPECS, Genome
from ..intelligence.brain import ACTIONS, EvoliaBrain
from ..intelligence.memory import OrganismMemory
from ..social.interactions import CommunicationSystem
from ..world.environment import RESOURCE_NAMES, EnvironmentalEvent
from ..world.terrain import BIOME_IDS
from .engine import SimulationWorld
from .organism import Organism


def _clamp(val: float, lo: float, hi: float) -> float:
    return float(max(lo, min(hi, val)))


def build_god_mode_actions(world: SimulationWorld) -> Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]]:
    """Build strictly validated, typed simulation interventions (never arbitrary code)."""

    def sculpt_terrain(args: Dict[str, Any]) -> Dict[str, Any]:
        cx = int(_clamp(float(args.get("x", world.terrain.width // 2)), 0, world.terrain.width - 1))
        cy = int(_clamp(float(args.get("y", world.terrain.height // 2)), 0, world.terrain.height - 1))
        rad = float(_clamp(float(args.get("radius", 6.0)), 1.0, 24.0))
        elev_delta = float(_clamp(float(args.get("elevation_delta", 0.0)), -0.6, 0.6))
        biome_name = args.get("biome")

        with world._lock:
            h, w = world.terrain.height, world.terrain.width
            y0, y1 = max(0, int(cy - rad)), min(h, int(cy + rad + 1))
            x0, x1 = max(0, int(cx - rad)), min(w, int(cx + rad + 1))
            yy, xx = np.ogrid[y0:y1, x0:x1]
            dist2 = (xx - cx) ** 2 + (yy - cy) ** 2
            mask = dist2 <= rad * rad

            if abs(elev_delta) > 1e-4:
                falloff = np.clip(1.0 - np.sqrt(dist2) / max(1.0, rad), 0.0, 1.0)
                world.terrain.elevation[y0:y1, x0:x1][mask] = np.clip(
                    world.terrain.elevation[y0:y1, x0:x1][mask] + elev_delta * falloff[mask], 0.0, 1.0
                )

            if biome_name and biome_name in BIOME_IDS:
                bid = BIOME_IDS[biome_name]
                world.terrain.biome[y0:y1, x0:x1][mask] = bid
                if biome_name == "forest":
                    world.env.resources["wood"][y0:y1, x0:x1][mask] = np.clip(world.env.resources["wood"][y0:y1, x0:x1][mask] + 5.0, 0, 12.0)
                    world.env.resources["food"][y0:y1, x0:x1][mask] = np.clip(world.env.resources["food"][y0:y1, x0:x1][mask] + 3.0, 0, 12.0)
                elif biome_name in ("water", "river"):
                    world.env.resources["water"][y0:y1, x0:x1][mask] = 12.0
                elif biome_name in ("mountain", "cave"):
                    world.env.resources["stone"][y0:y1, x0:x1][mask] = np.clip(world.env.resources["stone"][y0:y1, x0:x1][mask] + 6.0, 0, 14.0)
                    world.env.resources["minerals"][y0:y1, x0:x1][mask] = np.clip(world.env.resources["minerals"][y0:y1, x0:x1][mask] + 5.0, 0, 10.0)

            affected = int(mask.sum())
            world._log_event("god_mode", f"Divine terrain sculpt at ({cx}, {cy}) r={rad:.1f} biome={biome_name or 'keep'} delta={elev_delta:+.2f}")
            return {"status": "ok", "tiles_modified": affected, "x": cx, "y": cy, "biome": biome_name, "elevation_delta": elev_delta}

    def spawn_resources(args: Dict[str, Any]) -> Dict[str, Any]:
        kind = str(args.get("kind", "food"))
        if kind not in RESOURCE_NAMES:
            return {"error": f"Unknown resource '{kind}'. Choose from {RESOURCE_NAMES}"}
        cx = int(_clamp(float(args.get("x", world.terrain.width // 2)), 0, world.terrain.width - 1))
        cy = int(_clamp(float(args.get("y", world.terrain.height // 2)), 0, world.terrain.height - 1))
        rad = float(_clamp(float(args.get("radius", 6.0)), 1.0, 24.0))
        amount = float(_clamp(float(args.get("amount", 5.0)), 0.5, 12.0))

        with world._lock:
            h, w = world.terrain.height, world.terrain.width
            y0, y1 = max(0, int(cy - rad)), min(h, int(cy + rad + 1))
            x0, x1 = max(0, int(cx - rad)), min(w, int(cx + rad + 1))
            yy, xx = np.ogrid[y0:y1, x0:x1]
            mask = ((xx - cx) ** 2 + (yy - cy) ** 2) <= rad * rad
            world.env.resources[kind][y0:y1, x0:x1][mask] = np.clip(
                world.env.resources[kind][y0:y1, x0:x1][mask] + amount, 0.0, 14.0
            )
            world._log_event("god_mode", f"Spawned {kind} (+{amount:.1f}) at ({cx}, {cy}) radius {rad:.1f}.")
            return {"status": "ok", "kind": kind, "tiles": int(mask.sum()), "amount": amount}

    def trigger_event(args: Dict[str, Any]) -> Dict[str, Any]:
        kind = str(args.get("kind", "storm"))
        valid = {"drought", "flood", "storm", "fire", "scarcity", "contamination", "disease"}
        if kind not in valid:
            return {"error": f"Invalid event kind '{kind}'. Allowed: {sorted(valid)}"}
        cx = int(_clamp(float(args.get("x", world.terrain.width // 2)), 0, world.terrain.width - 1))
        cy = int(_clamp(float(args.get("y", world.terrain.height // 2)), 0, world.terrain.height - 1))
        rad = float(_clamp(float(args.get("radius", 9.0)), 2.0, 24.0))
        sev = float(_clamp(float(args.get("severity", 0.75)), 0.1, 1.0))
        dur = int(_clamp(float(args.get("duration", 45)), 5, 200))

        with world._lock:
            world.env._event_counter += 1
            ev = EnvironmentalEvent(
                event_id=f"god-env-{world.tick}-{world.env._event_counter}",
                kind=kind,
                x=cx,
                y=cy,
                radius=rad,
                severity=sev,
                start_tick=world.tick,
                duration=dur,
                remaining=dur,
                description=f"Divine {kind} invoked at ({cx}, {cy}) severity {sev:.2f}",
            )
            world.env.active_events.append(ev)
            world._log_event("god_mode", ev.description, payload=ev.to_dict())
            return {"status": "ok", "event": ev.to_dict()}

    def set_climate(args: Dict[str, Any]) -> Dict[str, Any]:
        with world._lock:
            if "global_temp" in args:
                world.env.climate.global_temp = _clamp(float(args["global_temp"]), 0.05, 0.98)
            if "rainfall" in args:
                world.env.climate.rainfall = _clamp(float(args["rainfall"]), 0.02, 0.98)
            if "humidity" in args:
                world.env.climate.humidity = _clamp(float(args["humidity"]), 0.05, 0.98)
            if "season_name" in args and args["season_name"] in ("Spring", "Summer", "Autumn", "Winter"):
                world.env.climate.season_name = str(args["season_name"])
            world._log_event("god_mode", f"Climate altered: {world.env.climate.to_dict()}")
            return {"status": "ok", "climate": world.env.climate.to_dict()}

    def spawn_organisms(args: Dict[str, Any]) -> Dict[str, Any]:
        count = int(_clamp(float(args.get("count", 5)), 1, 30))
        cx = float(_clamp(float(args.get("x", world.terrain.width // 2)), 1, world.terrain.width - 2))
        cy = float(_clamp(float(args.get("y", world.terrain.height // 2)), 1, world.terrain.height - 2))
        evo_stage = args.get("evo_stage")
        new_species = bool(args.get("new_species", True))
        gene_overrides: Dict[str, float] = args.get("genes", {}) or {}

        with world._lock:
            g_base = Genome.random(world.rng, generation=int(evo_stage * 2) if evo_stage is not None else 0)
            for k, v in gene_overrides.items():
                if k in GENE_SPECS:
                    lo, hi, _ = GENE_SPECS[k]
                    g_base.genes[k] = round(_clamp(float(v), lo, hi), 5)

            sp_id = next(iter(world.taxonomy.species.keys())) if world.taxonomy.species else "sp-001"
            created_ids: List[str] = []
            for i in range(count):
                oid = world._next_org_id()
                if i == 0 and new_species:
                    sp = world.taxonomy.register_founder_species(g_base, oid, world.tick, world.rng)
                    sp_id = sp.species_id
                g = g_base if i == 0 else g_base.reproduce(world.rng, mutation_scale=0.3)
                b = EvoliaBrain(
                    hidden_size=int(round(g.genes["hidden_neurons"])),
                    learning_rate=g.genes["learning_rate"],
                )
                org = Organism(
                    organism_id=oid,
                    species_id=sp_id,
                    parent_a_id=None,
                    parent_b_id=None,
                    generation=g.generation,
                    birth_tick=world.tick,
                    x=float(_clamp(cx + world.rng.uniform(-2.5, 2.5), 0.5, world.terrain.width - 1.5)),
                    y=float(_clamp(cy + world.rng.uniform(-2.5, 2.5), 0.5, world.terrain.height - 1.5)),
                    genome=g,
                    brain=b,
                    memory=OrganismMemory(capacity=int(round(g.genes["memory_capacity"]))),
                    emotions=AffectiveState(curiosity=g.genes["curiosity_drive"]),
                    lexicon=CommunicationSystem.create_lexicon(world.rng),
                    energy=90.0,
                    health=100.0,
                )
                if evo_stage is not None:
                    org.evo_stage_override = int(_clamp(float(evo_stage), 0, 4))
                org.compute_metrics()
                org.add_lifetime_event(world.tick, "birth", "Created via God Mode Genesis")
                world.organisms[oid] = org
                world.total_births += 1
                created_ids.append(oid)

            world._log_event("god_mode", f"Spawned {count} organism(s) at ({cx:.1f}, {cy:.1f}) in species {sp_id}.")
            return {"status": "ok", "species_id": sp_id, "created_ids": created_ids}

    def control_bones_and_posture(args: Dict[str, Any]) -> Dict[str, Any]:
        """Directly shape skeletal posture stage (0..4), body_size, speed, or bone joint pose overrides."""
        target = str(args.get("organism_id", "all")).strip()
        evo_stage = args.get("evo_stage")
        clear_override = bool(args.get("clear_override", False))
        body_size = args.get("body_size")
        movement_speed = args.get("movement_speed")
        bone_pose = args.get("bone_pose")  # { spine_pitch, head_tilt, arm_raise, leg_spread }

        with world._lock:
            targets = (
                world.living_organisms()
                if target in ("all", "*")
                else ([world.organisms[target]] if target in world.organisms else [])
            )
            if not targets:
                return {"error": f"Organism '{target}' not found."}

            for org in targets:
                if clear_override:
                    org.evo_stage_override = None
                    org.bone_pose_override = None
                if evo_stage is not None:
                    org.evo_stage_override = int(_clamp(float(evo_stage), 0, 4))
                if body_size is not None:
                    lo, hi, _ = GENE_SPECS["body_size"]
                    org.genome.genes["body_size"] = round(_clamp(float(body_size), lo, hi), 4)
                if movement_speed is not None:
                    lo, hi, _ = GENE_SPECS["movement_speed"]
                    org.genome.genes["movement_speed"] = round(_clamp(float(movement_speed), lo, hi), 4)
                if isinstance(bone_pose, dict):
                    cur_pose = dict(org.bone_pose_override or {})
                    for bk in ("spine_pitch", "head_tilt", "arm_raise", "leg_spread"):
                        if bk in bone_pose and bone_pose[bk] is not None:
                            cur_pose[bk] = round(_clamp(float(bone_pose[bk]), -1.6, 1.6), 3)
                    org.bone_pose_override = cur_pose
                org.compute_metrics()

            world._log_event("god_mode", f"Adjusted skeletal posture/bones on {len(targets)} organism(s) (target={target}).")
            return {"status": "ok", "modified": len(targets), "evo_stage": evo_stage, "bone_pose": bone_pose}

    def control_brain_and_mind(args: Dict[str, Any]) -> Dict[str, Any]:
        """Directly command an organism's brain: force next action, tune emotions, plasticity, synapses, or memory target."""
        target = str(args.get("organism_id", "all")).strip()
        forced_action = args.get("forced_action")
        emotions_patch = args.get("emotions")
        learning_rate = args.get("learning_rate")
        synapse_density = args.get("synapse_density")
        memory_target = args.get("memory_target")  # { kind, x, y }
        boost_energy_health = bool(args.get("boost_vitals", False))

        if forced_action and forced_action not in ACTIONS:
            return {"error": f"Invalid action '{forced_action}'. Allowed: {ACTIONS}"}

        with world._lock:
            targets = (
                world.living_organisms()
                if target in ("all", "*")
                else ([world.organisms[target]] if target in world.organisms else [])
            )
            if not targets:
                return {"error": f"Organism '{target}' not found."}

            for org in targets:
                if forced_action:
                    org.forced_action = forced_action
                if isinstance(emotions_patch, dict):
                    for ek, ev in emotions_patch.items():
                        if hasattr(org.emotions, ek):
                            setattr(org.emotions, ek, _clamp(float(ev), 0.0, 1.0))
                if learning_rate is not None:
                    lr = _clamp(float(learning_rate), 0.0005, 0.15)
                    org.genome.genes["learning_rate"] = lr
                    org.brain.learning_rate = lr
                    for pg in org.brain.optimizer.param_groups:
                        pg["lr"] = lr
                if synapse_density is not None:
                    dens = _clamp(float(synapse_density), 0.15, 1.0)
                    with torch.no_grad():
                        new_mask = (torch.rand_like(org.brain.mask_hid) < dens).float()
                        org.brain.mask_hid.copy_(new_mask)
                        org.brain.topology_mutations += 1
                if isinstance(memory_target, dict) and "x" in memory_target and "y" in memory_target:
                    mkind = str(memory_target.get("kind", "food"))
                    mx = int(_clamp(float(memory_target["x"]), 0, world.terrain.width - 1))
                    my = int(_clamp(float(memory_target["y"]), 0, world.terrain.height - 1))
                    org.memory.record_spatial(mkind, mx, my, 12.0, world.tick)
                if boost_energy_health:
                    org.energy = org.max_energy
                    org.health = org.max_health
                    org.hydration = 100.0
                org.compute_metrics()

            world._log_event("god_mode", f"Modified brain/mind parameters for {len(targets)} organism(s) (action={forced_action}).")
            return {"status": "ok", "modified": len(targets), "forced_action": forced_action}

    def set_physics_rules(args: Dict[str, Any]) -> Dict[str, Any]:
        with world._lock:
            if "mutation_scale" in args:
                world.config.mutation_scale = _clamp(float(args["mutation_scale"]), 0.0, 4.0)
            if "scarcity_factor" in args:
                sf = _clamp(float(args["scarcity_factor"]), 0.2, 3.0)
                world.config.scarcity_factor = sf
                world.env.scarcity_factor = sf
            for flag in ("learning_enabled", "communication_enabled", "construction_enabled", "social_learning_enabled", "enable_hazards"):
                if flag in args:
                    setattr(world.config, flag, bool(args[flag]))
                    if flag == "enable_hazards":
                        world.env.enable_hazards = bool(args[flag])
            if "ticks_per_second" in args:
                world.config.ticks_per_second = _clamp(float(args["ticks_per_second"]), 0.5, 30.0)
            world._log_event("god_mode", f"Universe physics updated: mut={world.config.mutation_scale}, scarcity={world.config.scarcity_factor}, learning={world.config.learning_enabled}")
            return {
                "status": "ok",
                "mutation_scale": world.config.mutation_scale,
                "scarcity_factor": world.config.scarcity_factor,
                "learning_enabled": world.config.learning_enabled,
                "communication_enabled": world.config.communication_enabled,
                "construction_enabled": world.config.construction_enabled,
            }

    def cast_boon(args: Dict[str, Any]) -> Dict[str, Any]:
        """Bestow a divine Boon (vitality, genius, ascension, harmony, mastercraft) on an organism, region, or all."""
        boon = str(args.get("boon", "vitality")).lower()
        target = str(args.get("organism_id", "all")).strip()
        cx = int(_clamp(float(args.get("x", world.terrain.width // 2)), 0, world.terrain.width - 1))
        cy = int(_clamp(float(args.get("y", world.terrain.height // 2)), 0, world.terrain.height - 1))
        rad = float(_clamp(float(args.get("radius", 8.0)), 2.0, 25.0))

        with world._lock:
            if target not in ("all", "*", "region") and target in world.organisms:
                targets = [world.organisms[target]]
            elif target == "region":
                targets = [
                    o for o in world.living_organisms()
                    if ((o.x - cx) ** 2 + (o.y - cy) ** 2) <= rad * rad
                ]
            else:
                targets = world.living_organisms()

            for org in targets:
                if boon in ("vitality", "abundance", "healing"):
                    org.energy = org.max_energy
                    org.health = org.max_health
                    org.hydration = 100.0
                    org.inventory["food"] += 3.0
                    org.emotions.satisfaction = min(1.0, org.emotions.satisfaction + 0.45)
                    org.emotions.stress = max(0.0, org.emotions.stress - 0.4)
                elif boon in ("genius", "illumination", "wisdom"):
                    org.genome.genes["learning_rate"] = min(0.08, org.genome.genes["learning_rate"] * 1.4)
                    org.brain.learning_rate = org.genome.genes["learning_rate"]
                    org.emotions.curiosity = min(1.0, org.emotions.curiosity + 0.45)
                    org.emotions.excitement = min(1.0, org.emotions.excitement + 0.35)
                    org.skills["innovation"] = min(2.0, org.skills["innovation"] + 0.35)
                    org.skills["communication"] = min(2.0, org.skills["communication"] + 0.25)
                elif boon in ("ascension", "uplift", "evolution"):
                    cur = org.evo_stage_override if org.evo_stage_override is not None else org.evo_stage
                    org.evo_stage_override = min(4, cur + 1)
                    org.genome.genes["energy_efficiency"] = min(1.8, org.genome.genes["energy_efficiency"] + 0.2)
                    org.genome.genes["strength"] = min(2.5, org.genome.genes["strength"] + 0.2)
                elif boon in ("harmony", "fertility", "peace"):
                    org.emotions.attachment = min(1.0, org.emotions.attachment + 0.45)
                    org.emotions.fear = max(0.0, org.emotions.fear - 0.5)
                    org.emotions.frustration = max(0.0, org.emotions.frustration - 0.5)
                    org.genome.genes["cooperation_tendency"] = min(1.0, org.genome.genes["cooperation_tendency"] + 0.25)
                    org.genome.genes["fertility"] = min(1.0, org.genome.genes["fertility"] + 0.2)
                    org.repro_cooldown = 0
                elif boon in ("mastercraft", "creation", "wealth"):
                    org.inventory["wood"] += 3.0
                    org.inventory["stone"] += 2.5
                    org.inventory["minerals"] += 2.0
                    org.inventory["organic"] += 2.0
                    org.skills["construction"] = min(2.0, org.skills["construction"] + 0.4)
                    org.forced_action = "construct"
                org.compute_metrics()
                org.add_lifetime_event(world.tick, "boon", f"Received Divine Boon of {boon.capitalize()}")

            # Regional food/resource bloom on vitality or mastercraft
            if boon in ("vitality", "abundance", "mastercraft"):
                rkind = "food" if boon != "mastercraft" else "wood"
                spawn_resources({"kind": rkind, "x": cx, "y": cy, "radius": rad, "amount": 4.5})

            world._log_event("god_mode", f"Bestowed Boon of {boon.capitalize()} upon {len(targets)} organism(s) (target={target}).")
            return {"status": "ok", "boon": boon, "affected_organisms": len(targets)}

    def cast_bane(args: Dict[str, Any]) -> Dict[str, Any]:
        """Inflict a divine Bane (famine, tempest, wildfire, plague, discord, decay) on an organism, region, or all."""
        bane = str(args.get("bane", "discord")).lower()
        target = str(args.get("organism_id", "region")).strip()
        cx = int(_clamp(float(args.get("x", world.terrain.width // 2)), 0, world.terrain.width - 1))
        cy = int(_clamp(float(args.get("y", world.terrain.height // 2)), 0, world.terrain.height - 1))
        rad = float(_clamp(float(args.get("radius", 9.0)), 2.0, 25.0))

        with world._lock:
            if target not in ("all", "*", "region") and target in world.organisms:
                targets = [world.organisms[target]]
            elif target == "region":
                targets = [
                    o for o in world.living_organisms()
                    if ((o.x - cx) ** 2 + (o.y - cy) ** 2) <= rad * rad
                ]
            else:
                targets = world.living_organisms()

            for org in targets:
                if bane in ("famine", "drought", "hunger"):
                    org.energy = max(5.0, org.energy * 0.45)
                    org.hydration = max(5.0, org.hydration * 0.45)
                    org.inventory["food"] = 0.0
                    org.emotions.stress = min(1.0, org.emotions.stress + 0.5)
                elif bane in ("plague", "decay", "disease"):
                    org.health = max(5.0, org.health * 0.55)
                    org.emotions.fear = min(1.0, org.emotions.fear + 0.55)
                    org.emotions.stress = min(1.0, org.emotions.stress + 0.45)
                elif bane in ("discord", "madness", "chaos"):
                    org.emotions.frustration = min(1.0, org.emotions.frustration + 0.65)
                    org.emotions.fear = min(1.0, org.emotions.fear + 0.4)
                    org.emotions.attachment = max(0.0, org.emotions.attachment - 0.5)
                    org.forced_action = "compete"
                elif bane in ("tempest", "storm", "wildfire", "fire"):
                    org.emotions.fear = min(1.0, org.emotions.fear + 0.6)
                    org.forced_action = "hide"
                org.compute_metrics()
                org.add_lifetime_event(world.tick, "bane", f"Struck by Divine Bane of {bane.capitalize()}")

            # Also spawn the real environmental hazard when regional
            hazard_map = {
                "famine": "drought",
                "drought": "drought",
                "tempest": "storm",
                "storm": "storm",
                "wildfire": "fire",
                "fire": "fire",
                "plague": "disease",
                "disease": "disease",
                "decay": "contamination",
            }
            if bane in hazard_map:
                trigger_event({"kind": hazard_map[bane], "x": cx, "y": cy, "radius": rad, "severity": 0.8, "duration": 45})

            world._log_event("god_mode", f"Inflicted Bane of {bane.capitalize()} on {len(targets)} organism(s) near ({cx}, {cy}).")
            return {"status": "ok", "bane": bane, "affected_organisms": len(targets)}

    def invoke_wrath(args: Dict[str, Any]) -> Dict[str, Any]:
        """Unleash God's Wrath & catastrophic natural disasters with live 3D VFX and physical destruction."""
        kind = str(args.get("kind", "meteor_strike")).lower()
        target_org_id = str(args.get("organism_id", "")).strip()
        cx = int(_clamp(float(args.get("x", world.terrain.width // 2)), 0, world.terrain.width - 1))
        cy = int(_clamp(float(args.get("y", world.terrain.height // 2)), 0, world.terrain.height - 1))
        rad = float(_clamp(float(args.get("radius", 7.5)), 2.0, 22.0))
        severity = float(_clamp(float(args.get("severity", 0.9)), 0.2, 1.0))

        with world._lock:
            # Center on targeted organism if specified
            if target_org_id and target_org_id in world.organisms:
                torg = world.organisms[target_org_id]
                cx = int(_clamp(torg.x, 0, world.terrain.width - 1))
                cy = int(_clamp(torg.y, 0, world.terrain.height - 1))

            h, w = world.terrain.height, world.terrain.width
            y0, y1 = max(0, int(cy - rad)), min(h, int(cy + rad + 1))
            x0, x1 = max(0, int(cx - rad)), min(w, int(cx + rad + 1))
            yy, xx = np.ogrid[y0:y1, x0:x1]
            dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
            mask = dist <= rad
            falloff = np.clip(1.0 - dist / max(1.0, rad), 0.0, 1.0)

            casualties = 0
            structures_destroyed = 0

            def _apply_damage_to_org(org: Organism, dmg: float, cause: str) -> None:
                nonlocal casualties
                if not org.alive:
                    return
                org.health -= dmg
                org.emotions.fear = min(1.0, org.emotions.fear + 0.65)
                org.emotions.stress = min(1.0, org.emotions.stress + 0.65)
                if org.health <= 0.0:
                    org.health = 0.0
                    org.alive = False
                    org.death_tick = world.tick
                    org.death_cause = cause
                    org.lifecycle_stage = "deceased"
                    org.add_lifetime_event(world.tick, "death", f"Destroyed by {cause}")
                    world.total_deaths += 1
                    sp = world.taxonomy.species.get(org.species_id)
                    if sp:
                        sp.total_deaths += 1
                    casualties += 1
                else:
                    org.add_lifetime_event(world.tick, "wrath", f"Survived {cause} ({dmg:.0f} dmg)")

            if kind == "meteor_strike":
                # Crater terrain, scatter stone & minerals, destroy structures, ignite wildfire
                world.terrain.elevation[y0:y1, x0:x1][mask] = np.clip(
                    world.terrain.elevation[y0:y1, x0:x1][mask] - 0.30 * falloff[mask], 0.05, 1.0
                )
                world.env.resources["food"][y0:y1, x0:x1][mask] *= 0.1
                world.env.resources["wood"][y0:y1, x0:x1][mask] *= 0.15
                world.env.resources["stone"][y0:y1, x0:x1][mask] = np.clip(world.env.resources["stone"][y0:y1, x0:x1][mask] + 4.0, 0, 14.0)
                world.env.resources["minerals"][y0:y1, x0:x1][mask] = np.clip(world.env.resources["minerals"][y0:y1, x0:x1][mask] + 3.0, 0, 10.0)
                trigger_event({"kind": "fire", "x": cx, "y": cy, "radius": rad * 0.9, "severity": severity, "duration": 40})
                for sid in list(world.construction.structures.keys()):
                    st = world.construction.structures[sid]
                    if ((st.x - cx) ** 2 + (st.y - cy) ** 2) <= rad * rad:
                        world.construction.tile_index.pop((st.x, st.y), None)
                        del world.construction.structures[sid]
                        structures_destroyed += 1
                for org in world.living_organisms():
                    d = ((org.x - cx) ** 2 + (org.y - cy) ** 2) ** 0.5
                    if d <= rad:
                        _apply_damage_to_org(org, (140.0 * (1.0 - d / (rad + 0.5)) + 20.0) * severity, "divine_meteor")

            elif kind == "lightning_bolt":
                strike_r = 3.5
                trigger_event({"kind": "storm", "x": cx, "y": cy, "radius": rad, "severity": severity, "duration": 25})
                if target_org_id and target_org_id in world.organisms:
                    _apply_damage_to_org(world.organisms[target_org_id], 130.0 * severity, "divine_lightning")
                for org in world.living_organisms():
                    d = ((org.x - cx) ** 2 + (org.y - cy) ** 2) ** 0.5
                    if d <= strike_r:
                        _apply_damage_to_org(org, 110.0 * severity, "divine_lightning")

            elif kind == "earthquake":
                wave = np.sin((xx - cx) * 0.8) * np.cos((yy - cy) * 0.8) * 0.22
                world.terrain.elevation[y0:y1, x0:x1][mask] = np.clip(
                    world.terrain.elevation[y0:y1, x0:x1][mask] + wave[mask], 0.08, 1.0
                )
                for sid in list(world.construction.structures.keys()):
                    st = world.construction.structures[sid]
                    if ((st.x - cx) ** 2 + (st.y - cy) ** 2) <= rad * rad:
                        st.durability -= 0.85 * severity
                        if st.durability <= 0:
                            world.construction.tile_index.pop((st.x, st.y), None)
                            del world.construction.structures[sid]
                            structures_destroyed += 1
                for org in world.living_organisms():
                    d = ((org.x - cx) ** 2 + (org.y - cy) ** 2) ** 0.5
                    if d <= rad:
                        _apply_damage_to_org(org, 55.0 * severity * (1.0 - 0.5 * d / rad), "tectonic_quake")

            elif kind == "inferno":
                world.terrain.elevation[y0:y1, x0:x1][mask] = np.clip(
                    world.terrain.elevation[y0:y1, x0:x1][mask] + 0.22 * falloff[mask], 0.1, 1.0
                )
                world.env.resources["wood"][y0:y1, x0:x1][mask] = 0.0
                world.env.resources["food"][y0:y1, x0:x1][mask] *= 0.15
                trigger_event({"kind": "fire", "x": cx, "y": cy, "radius": rad, "severity": 1.0, "duration": 55})
                for org in world.living_organisms():
                    d = ((org.x - cx) ** 2 + (org.y - cy) ** 2) ** 0.5
                    if d <= rad:
                        _apply_damage_to_org(org, 85.0 * severity * (1.0 - 0.4 * d / rad), "volcanic_inferno")

            elif kind == "flood":
                world.terrain.elevation[y0:y1, x0:x1][mask] = np.clip(
                    world.terrain.elevation[y0:y1, x0:x1][mask] - 0.20 * falloff[mask], 0.0, 1.0
                )
                world.env.resources["water"][y0:y1, x0:x1][mask] = 14.0
                trigger_event({"kind": "flood", "x": cx, "y": cy, "radius": rad, "severity": severity, "duration": 50})
                for org in world.living_organisms():
                    d = ((org.x - cx) ** 2 + (org.y - cy) ** 2) ** 0.5
                    if d <= rad:
                        _apply_damage_to_org(org, 45.0 * severity, "tidal_deluge")

            elif kind == "plague_nova":
                world.env.disease_load[y0:y1, x0:x1][mask] = np.clip(world.env.disease_load[y0:y1, x0:x1][mask] + 0.9, 0, 1.0)
                world.env.contamination[y0:y1, x0:x1][mask] = np.clip(world.env.contamination[y0:y1, x0:x1][mask] + 0.6, 0, 1.0)
                trigger_event({"kind": "disease", "x": cx, "y": cy, "radius": rad, "severity": severity, "duration": 60})
                for org in world.living_organisms():
                    d = ((org.x - cx) ** 2 + (org.y - cy) ** 2) ** 0.5
                    if d <= rad:
                        _apply_damage_to_org(org, 55.0 * severity, "pestilence_plague")

            elif kind == "smite":
                if target_org_id and target_org_id in world.organisms:
                    _apply_damage_to_org(world.organisms[target_org_id], 500.0, "divine_smite")
                else:
                    for org in world.living_organisms():
                        if ((org.x - cx) ** 2 + (org.y - cy) ** 2) <= 16.0:
                            _apply_damage_to_org(org, 500.0, "divine_smite")

            # Push live 3D VFX event to stream
            if not hasattr(world, "active_vfx"):
                world.active_vfx = []
            vfx_obj = {
                "vfx_id": f"vfx-{world.tick}-{len(world.active_vfx) + 1}",
                "kind": kind,
                "x": cx,
                "y": cy,
                "radius": rad,
                "tick": world.tick,
                "duration": 14,
            }
            world.active_vfx.append(vfx_obj)

            world._log_event(
                "god_wrath",
                f"God's Wrath ({kind.replace('_', ' ')}) struck ({cx}, {cy}): {casualties} casualties, {structures_destroyed} structures destroyed.",
                payload=vfx_obj,
            )
            return {
                "status": "ok",
                "kind": kind,
                "x": cx,
                "y": cy,
                "casualties": casualties,
                "structures_destroyed": structures_destroyed,
                "vfx": vfx_obj,
            }

    return {
        "sculpt_terrain": sculpt_terrain,
        "spawn_resources": spawn_resources,
        "trigger_event": trigger_event,
        "set_climate": set_climate,
        "spawn_organisms": spawn_organisms,
        "control_bones_and_posture": control_bones_and_posture,
        "control_brain_and_mind": control_brain_and_mind,
        "set_physics_rules": set_physics_rules,
        "cast_boon": cast_boon,
        "cast_bane": cast_bane,
        "invoke_wrath": invoke_wrath,
    }


GOD_TOOL_DECLARATIONS = [
    {
        "name": "sculpt_terrain",
        "description": "Modify terrain elevation and biome in a circular area.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "number"},
                "y": {"type": "number"},
                "radius": {"type": "number"},
                "elevation_delta": {"type": "number", "description": "Between -0.6 and 0.6"},
                "biome": {"type": "string", "description": "water, river, grassland, forest, valley, mountain, cave, arid"},
            },
        },
    },
    {
        "name": "spawn_resources",
        "description": "Spawn physical resource items (food berry bushes, wood trees, stone rocks, minerals crystals, organic tufts, or water).",
        "parameters": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "description": "food, water, wood, stone, organic, minerals"},
                "x": {"type": "number"},
                "y": {"type": "number"},
                "radius": {"type": "number"},
                "amount": {"type": "number"},
            },
            "required": ["kind"],
        },
    },
    {
        "name": "trigger_event",
        "description": "Invoke an environmental event at (x, y).",
        "parameters": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "description": "drought, flood, storm, fire, scarcity, contamination, disease"},
                "x": {"type": "number"},
                "y": {"type": "number"},
                "radius": {"type": "number"},
                "severity": {"type": "number"},
                "duration": {"type": "integer"},
            },
            "required": ["kind"],
        },
    },
    {
        "name": "set_climate",
        "description": "Directly alter global temperature, rainfall, humidity, or season name.",
        "parameters": {
            "type": "object",
            "properties": {
                "global_temp": {"type": "number"},
                "rainfall": {"type": "number"},
                "humidity": {"type": "number"},
                "season_name": {"type": "string"},
            },
        },
    },
    {
        "name": "spawn_organisms",
        "description": "Create new organisms or a new founder species at (x, y) with optional evolutionary stage (0..4) and gene values.",
        "parameters": {
            "type": "object",
            "properties": {
                "count": {"type": "integer"},
                "x": {"type": "number"},
                "y": {"type": "number"},
                "evo_stage": {"type": "integer", "description": "0=Quadruped, 1=Hunched Climber, 2=Rising Hominid, 3=Upright Walker, 4=Sapient Builder"},
                "new_species": {"type": "boolean"},
            },
        },
    },
    {
        "name": "control_bones_and_posture",
        "description": "Control skeletal evolutionary posture stage (0..4), bone pose overrides (spine_pitch, head_tilt, arm_raise, leg_spread), body_size, or movement_speed for an organism ID or 'all'.",
        "parameters": {
            "type": "object",
            "properties": {
                "organism_id": {"type": "string", "description": "Specific ID like org-00012 or 'all'"},
                "evo_stage": {"type": "integer"},
                "body_size": {"type": "number"},
                "movement_speed": {"type": "number"},
                "clear_override": {"type": "boolean"},
                "bone_pose": {
                    "type": "object",
                    "properties": {
                        "spine_pitch": {"type": "number"},
                        "head_tilt": {"type": "number"},
                        "arm_raise": {"type": "number"},
                        "leg_spread": {"type": "number"},
                    },
                },
            },
            "required": ["organism_id"],
        },
    },
    {
        "name": "control_brain_and_mind",
        "description": "Command an organism's brain (or 'all'): force next action, edit emotions, adjust learning_rate, tune synapse_density, boost vitals, or inject a spatial memory target.",
        "parameters": {
            "type": "object",
            "properties": {
                "organism_id": {"type": "string"},
                "forced_action": {"type": "string", "description": "One of: move_forage, explore, search, gather, consume, rest, hide, defend, communicate, cooperate, compete, trade, construct, repair, experiment, reproduce"},
                "learning_rate": {"type": "number"},
                "synapse_density": {"type": "number"},
                "boost_vitals": {"type": "boolean"},
                "emotions": {"type": "object"},
                "memory_target": {"type": "object"},
            },
            "required": ["organism_id"],
        },
    },
    {
        "name": "set_physics_rules",
        "description": "Change universe-wide rules like mutation_scale, scarcity_factor, learning_enabled, construction_enabled, or ticks_per_second.",
        "parameters": {
            "type": "object",
            "properties": {
                "mutation_scale": {"type": "number"},
                "scarcity_factor": {"type": "number"},
                "learning_enabled": {"type": "boolean"},
                "communication_enabled": {"type": "boolean"},
                "construction_enabled": {"type": "boolean"},
                "ticks_per_second": {"type": "number"},
            },
        },
    },
    {
        "name": "cast_boon",
        "description": "Bestow a divine Boon (vitality, genius, ascension, harmony, mastercraft) on an organism ID, 'region' at (x, y), or 'all'.",
        "parameters": {
            "type": "object",
            "properties": {
                "boon": {"type": "string", "description": "vitality, genius, ascension, harmony, mastercraft"},
                "organism_id": {"type": "string", "description": "Organism ID, 'region', or 'all'"},
                "x": {"type": "number"},
                "y": {"type": "number"},
                "radius": {"type": "number"},
            },
            "required": ["boon"],
        },
    },
    {
        "name": "cast_bane",
        "description": "Inflict a divine Bane (famine, tempest, wildfire, plague, discord, decay) on an organism ID, 'region' at (x, y), or 'all'.",
        "parameters": {
            "type": "object",
            "properties": {
                "bane": {"type": "string", "description": "famine, tempest, wildfire, plague, discord, decay"},
                "organism_id": {"type": "string", "description": "Organism ID, 'region', or 'all'"},
                "x": {"type": "number"},
                "y": {"type": "number"},
                "radius": {"type": "number"},
            },
            "required": ["bane"],
        },
    },
    {
        "name": "invoke_wrath",
        "description": "Unleash a destructive God's Wrath catastrophe with 3D animations and physical destruction (meteor_strike, lightning_bolt, earthquake, inferno, flood, plague_nova, smite).",
        "parameters": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "description": "meteor_strike, lightning_bolt, earthquake, inferno, flood, plague_nova, smite"},
                "organism_id": {"type": "string", "description": "Optional target organism ID to strike directly"},
                "x": {"type": "number"},
                "y": {"type": "number"},
                "radius": {"type": "number"},
                "severity": {"type": "number"},
            },
            "required": ["kind"],
        },
    },
]

GOD_SYSTEM_INSTRUCTION = """You are the EVOLIA God Mode Executive Interface.
The user has explicitly authorized God Mode and wants their natural-language commands translated immediately into real, validated universe interventions.
- Use read-only inspection tools first if you need coordinates or organism IDs.
- Use the God Mode action tools (`invoke_wrath`, `cast_boon`, `cast_bane`, `sculpt_terrain`, `spawn_resources`, `trigger_event`, `set_climate`, `spawn_organisms`, `control_bones_and_posture`, `control_brain_and_mind`, `set_physics_rules`) to execute the user's command directly in the live universe.
- Report concisely what actions were executed and their exact effect."""


class GeminiGodCommandService:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    async def execute_command(self, command: str, world: SimulationWorld) -> Dict[str, Any]:
        if not command or not command.strip():
            raise ValueError("Command cannot be empty.")
        if not CONFIG.gemini_api_key:
            return {
                "answer": "GEMINI_API_KEY is not configured. Use the direct God Mode controls or add your key to backend/.env.",
                "actions_executed": [],
            }

        ro_handlers = build_readonly_tools(world, self.db)
        god_handlers = build_god_mode_actions(world)
        all_handlers = {**ro_handlers, **god_handlers}
        all_decls = READONLY_DECLARATIONS + GOD_TOOL_DECLARATIONS

        actions_trace: List[Dict[str, Any]] = []
        contents: List[Dict[str, Any]] = [{"role": "user", "parts": [{"text": command.strip()}]}]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{CONFIG.gemini_model}:generateContent"
        t0 = time.perf_counter()

        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(4):
                payload = {
                    "systemInstruction": {"parts": [{"text": GOD_SYSTEM_INSTRUCTION}]},
                    "contents": contents,
                    "tools": [{"functionDeclarations": all_decls}],
                    "generationConfig": {"temperature": 0.15, "maxOutputTokens": 900},
                }
                resp = await client.post(url, params={"key": CONFIG.gemini_api_key}, json=payload)
                if resp.status_code != 200:
                    return {"answer": f"Gemini returned HTTP {resp.status_code}.", "actions_executed": actions_trace}
                data = resp.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    break
                parts = candidates[0].get("content", {}).get("parts", [])
                contents.append({"role": "model", "parts": parts})

                fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
                if not fn_calls:
                    txt = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
                    return {
                        "answer": txt or "Command executed.",
                        "actions_executed": actions_trace,
                        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                        "tick": world.tick,
                    }

                fn_responses = []
                for fc in fn_calls:
                    name = fc.get("name", "")
                    args = fc.get("args", {}) or {}
                    fn = all_handlers.get(name)
                    result = fn(args) if fn else {"error": f"Unknown tool {name}"}
                    actions_trace.append({"tool": name, "args": args, "result": result})
                    fn_responses.append({"functionResponse": {"name": name, "response": {"result": result}}})
                contents.append({"role": "user", "parts": fn_responses})

        return {
            "answer": "Divine interventions executed.",
            "actions_executed": actions_trace,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "tick": world.tick,
        }
