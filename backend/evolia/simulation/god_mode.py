"""Validated God Mode Action Engine & Gemini Natural-Language Command Router."""
from __future__ import annotations

import json
import time
from typing import Any, Callable, Dict, List, Optional

import httpx
import numpy as np
import torch

from ..ai.gemini_console import TOOL_DECLARATIONS as READONLY_DECLARATIONS
from ..ai.gemini_console import build_readonly_tools, gemini_model_candidates, post_gemini_with_fallback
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

            world.terrain_version = getattr(world, "terrain_version", 1) + 1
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
                    policy_mode=getattr(world.config, "policy_mode", "ppo_sparse"),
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
            if not hasattr(world, "active_vfx"):
                world.active_vfx = []
            vfx_obj = {
                "vfx_id": f"vfx-{world.tick}-{len(world.active_vfx) + 1}",
                "kind": "boon_aura",
                "x": cx,
                "y": cy,
                "radius": rad,
                "tick": world.tick,
                "duration": 16,
            }
            world.active_vfx.append(vfx_obj)
            return {"status": "ok", "boon": boon, "affected_organisms": len(targets), "vfx": vfx_obj}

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
                    org.brain.experience_buffer.clear()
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

            if kind in ("meteor_strike", "earthquake", "inferno", "flood"):
                world.terrain_version = getattr(world, "terrain_version", 1) + 1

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

    def spawn_temple(args: Dict[str, Any]) -> Dict[str, Any]:
        """Manifest a Sacred Temple / Shrine where organisms gather to worship and request Boons."""
        cx = int(_clamp(float(args.get("x", world.terrain.width // 2)), 0, world.terrain.width - 1))
        cy = int(_clamp(float(args.get("y", world.terrain.height // 2)), 0, world.terrain.height - 1))
        with world._lock:
            living = world.living_organisms()
            builder = living[0] if living else None
            inv_bag = {"stone": 5.0, "minerals": 5.0, "wood": 5.0, "organic": 5.0}
            res = world.construction.attempt_experiment_or_construct(
                tick=world.tick,
                organism_id=builder.organism_id if builder else "creator",
                species_id=builder.species_id if builder else "sp-001",
                generation=builder.generation if builder else 0,
                x=cx,
                y=cy,
                inventory=inv_bag,
                known_blueprints=builder.known_blueprints if builder else [],
                building_efficiency=1.8,
                preferred_material="minerals",
                problem="sacred_sanctuary",
                rng=world.rng,
                is_experiment=True,
            )
            if not hasattr(world, "active_vfx"):
                world.active_vfx = []
            world.active_vfx.append({
                "vfx_id": f"temple-{world.tick}",
                "kind": "magic_cast",
                "x": cx,
                "y": cy,
                "radius": 6.0,
                "tick": world.tick,
                "duration": 12,
            })
            world._log_event("god_mode", f"Sacred Temple Shrine erected at ({cx}, {cy}).")
            return {"status": "ok", "x": cx, "y": cy, "structure": res[0].to_dict() if res else None}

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
        "spawn_temple": spawn_temple,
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
                "emotions": {
                    "type": "object",
                    "properties": {
                        "fear": {"type": "number"},
                        "curiosity": {"type": "number"},
                        "satisfaction": {"type": "number"},
                        "frustration": {"type": "number"},
                        "attachment": {"type": "number"},
                        "loneliness": {"type": "number"},
                        "stress": {"type": "number"},
                        "excitement": {"type": "number"},
                    },
                },
                "memory_target": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string"},
                        "x": {"type": "number"},
                        "y": {"type": "number"},
                    },
                },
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
    {
        "name": "spawn_temple",
        "description": "Erect a Sacred Temple Shrine at (x, y) where organisms worship and pray for Boons.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "number"},
                "y": {"type": "number"},
            },
        },
    },
]

GOD_SYSTEM_INSTRUCTION = """You are the EVOLIA God Mode Executive Interface.
The user has explicitly authorized God Mode and wants their natural-language commands translated immediately into real, validated universe interventions.
- Use read-only inspection tools first if you need coordinates or organism IDs.
- Use the God Mode action tools (`invoke_wrath`, `cast_boon`, `cast_bane`, `sculpt_terrain`, `spawn_resources`, `trigger_event`, `set_climate`, `spawn_organisms`, `control_bones_and_posture`, `control_brain_and_mind`, `set_physics_rules`) to execute the user's command directly in the live universe.
- Report concisely what actions were executed and their exact effect."""


def _execute_local_god_command(
    command: str,
    world: SimulationWorld,
    god_handlers: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]],
    zone_x: int,
    zone_y: int,
    zone_radius: float,
    selected_org_id: Optional[str],
) -> List[Dict[str, Any]]:
    """Compound multi-clause natural-language parser handling any combination of simultaneous intents."""
    import re

    raw_clauses = re.split(r"\b(?:and|while|at the same time|then|plus)\b|[,;]", command.lower())
    clauses = [c.strip() for c in raw_clauses if c.strip()] or [command.lower()]
    executed: List[Dict[str, Any]] = []

    def run_act(tool: str, args: Dict[str, Any]) -> None:
        res = god_handlers[tool](args)
        executed.append({"tool": tool, "args": args, "result": res})

    for txt in clauses:
        m_xy = re.search(r"\b(\d{1,2})\s*[, ]\s*(\d{1,2})\b", txt)
        cx = int(_clamp(int(m_xy.group(1)), 0, world.terrain.width - 1)) if m_xy else zone_x
        cy = int(_clamp(int(m_xy.group(2)), 0, world.terrain.height - 1)) if m_xy else zone_y
        is_entire = any(w in txt for w in ("entire", "entirety", "everything", "whole world", "all land", "everywhere"))
        rad = 22.0 if is_entire else zone_radius

        m_org = re.search(r"\borg-\d{5}\b", txt)
        target_org = m_org.group(0) if m_org else (selected_org_id if ("selected" in txt or "this organism" in txt or "this creature" in txt) else None)
        scope_target = target_org or ("all" if any(w in txt for w in ("all", "everyone", "everywhere", "people", "beings", "organisms", "entire", "universe", "world")) else "region")

        # 1. Wrath & Land Destruction
        if any(w in txt for w in ("meteor", "asteroid", "impact", "blow")):
            run_act("invoke_wrath", {"kind": "meteor_strike", "x": cx, "y": cy, "radius": rad, "severity": 0.95, "organism_id": target_org or ""})
        if any(w in txt for w in ("lightning", "thunder", "bolt", "zap")):
            run_act("invoke_wrath", {"kind": "lightning_bolt", "x": cx, "y": cy, "radius": rad, "severity": 0.95, "organism_id": target_org or ""})
        if any(w in txt for w in ("quake", "earthquake", "shake", "shatter", "destroy the land", "destroy land", "cataclysm")):
            run_act("invoke_wrath", {"kind": "earthquake", "x": cx, "y": cy, "radius": rad, "severity": 0.95})
        if any(w in txt for w in ("volcano", "inferno", "lava", "erupt", "burn", "fire")):
            run_act("invoke_wrath", {"kind": "inferno", "x": cx, "y": cy, "radius": rad, "severity": 0.95})
        if any(w in txt for w in ("flood", "tsunami", "deluge", "tidal")):
            run_act("invoke_wrath", {"kind": "flood", "x": cx, "y": cy, "radius": rad, "severity": 0.9})
        if any(w in txt for w in ("plague", "pestilence", "virus", "disease", "blight")):
            run_act("invoke_wrath", {"kind": "plague_nova", "x": cx, "y": cy, "radius": rad, "severity": 0.9})
        if any(w in txt for w in ("smite", "destroy", "kill", "obliterate", "wipe")) and not any(w in txt for w in ("land", "quake", "meteor", "fire", "flood", "plague")):
            run_act("invoke_wrath", {"kind": "smite", "x": cx, "y": cy, "radius": rad, "organism_id": target_org or ""})

        # 2. Temple / Worship / Magic
        if any(w in txt for w in ("temple", "shrine", "altar", "sanctuary")):
            run_act("spawn_temple", {"x": cx, "y": cy})
        if any(w in txt for w in ("worship", "pray", "prayer")):
            run_act("control_brain_and_mind", {"organism_id": scope_target, "forced_action": "worship"})
        if any(w in txt for w in ("magic", "arcane", "spell", "wizard", "sorcery", "mana")):
            run_act("control_brain_and_mind", {"organism_id": scope_target, "forced_action": "channel_magic", "emotions": {"curiosity": 0.95, "excitement": 0.9}})

        # 3. Boons & Banes & Collective Harmony
        if any(w in txt for w in ("vitality", "heal", "bless", "bloom", "abundance", "energize", "revive", "boon")):
            run_act("cast_boon", {"boon": "vitality", "organism_id": scope_target, "x": cx, "y": cy, "radius": rad})
        if any(w in txt for w in ("genius", "smart", "intelligent", "wisdom", "illuminate", "curious")):
            run_act("cast_boon", {"boon": "genius", "organism_id": scope_target, "x": cx, "y": cy, "radius": rad})
        if any(w in txt for w in ("harmony", "peace", "love", "cooperate", "fertile", "reproduce", "baby", "unite")):
            run_act("cast_boon", {"boon": "harmony", "organism_id": scope_target, "x": cx, "y": cy, "radius": rad})
            run_act("control_brain_and_mind", {"organism_id": scope_target, "forced_action": "cooperate"})
        if any(w in txt for w in ("mastercraft", "build", "shelter", "construct", "craft", "invent")):
            if target_org:
                run_act("control_brain_and_mind", {"organism_id": target_org, "forced_action": "construct"})
            else:
                run_act("cast_boon", {"boon": "mastercraft", "organism_id": scope_target, "x": cx, "y": cy, "radius": rad})
        if any(w in txt for w in ("famine", "starve", "drought")):
            run_act("cast_bane", {"bane": "famine", "organism_id": scope_target, "x": cx, "y": cy, "radius": rad})
        if any(w in txt for w in ("discord", "madness", "chaos", "fight", "war")):
            run_act("cast_bane", {"bane": "discord", "organism_id": scope_target, "x": cx, "y": cy, "radius": rad})

        # 4. Posture / Spawn
        if any(w in txt for w in ("upright", "human", "sapient", "evolve", "uplift", "ascend", "stand", "stage 4", "stage 3")):
            st = 4 if any(w in txt for w in ("4", "sapient", "human", "upright", "straight")) else 3
            if any(w in txt for w in ("spawn", "create", "add", "summon")):
                m_cnt = re.search(r"\b(\d{1,2})\b", txt)
                cnt = int(m_cnt.group(1)) if m_cnt and int(m_cnt.group(1)) <= 30 else 6
                run_act("spawn_organisms", {"x": cx, "y": cy, "count": cnt, "evo_stage": st, "new_species": True})
            else:
                run_act("control_bones_and_posture", {"organism_id": scope_target, "evo_stage": st})
        elif any(w in txt for w in ("monkey", "primate", "hunched", "quadruped", "stage 0", "stage 1", "stage 2")):
            st = 0 if "0" in txt or "quadruped" in txt else (1 if "1" in txt or "monkey" in txt or "primate" in txt else 2)
            run_act("control_bones_and_posture", {"organism_id": scope_target, "evo_stage": st})
        elif any(w in txt for w in ("spawn", "summon", "create")) and any(w in txt for w in ("creature", "organism", "life", "species", "being", "people")):
            run_act("spawn_organisms", {"x": cx, "y": cy, "count": 6, "new_species": True})

        # 5. Terrain & Resources
        if any(w in txt for w in ("forest", "tree", "trees", "woods")):
            run_act("sculpt_terrain", {"x": cx, "y": cy, "radius": rad, "biome": "forest", "elevation_delta": 0.04})
        if any(w in txt for w in ("mountain", "peak", "hill", "raise")):
            run_act("sculpt_terrain", {"x": cx, "y": cy, "radius": rad, "biome": "mountain", "elevation_delta": 0.25})
        if any(w in txt for w in ("lake", "water", "river", "ocean")):
            run_act("sculpt_terrain", {"x": cx, "y": cy, "radius": rad, "biome": "water", "elevation_delta": -0.25})
        if any(w in txt for w in ("food", "berry", "berries", "fruit", "grove")):
            run_act("spawn_resources", {"kind": "food", "x": cx, "y": cy, "radius": rad, "amount": 6.0})
        if any(w in txt for w in ("crystal", "mineral", "minerals", "gem")):
            run_act("spawn_resources", {"kind": "minerals", "x": cx, "y": cy, "radius": rad, "amount": 6.0})
        if any(w in txt for w in ("stone", "rock", "boulder")):
            run_act("spawn_resources", {"kind": "stone", "x": cx, "y": cy, "radius": rad, "amount": 6.0})

        # 6. Climate
        if "winter" in txt or "freeze" in txt or "cold" in txt:
            run_act("set_climate", {"global_temp": 0.12, "season_name": "Winter"})
        elif "summer" in txt or "heat" in txt or "hot" in txt:
            run_act("set_climate", {"global_temp": 0.90, "season_name": "Summer"})
        if "rain" in txt:
            run_act("set_climate", {"rainfall": 0.92, "humidity": 0.92})

    return executed


class GeminiGodCommandService:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    async def execute_command(
        self,
        command: str,
        world: SimulationWorld,
        zone_x: Optional[int] = None,
        zone_y: Optional[int] = None,
        zone_radius: float = 8.0,
        selected_organism_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not command or not command.strip():
            raise ValueError("Command cannot be empty.")

        cx = int(_clamp(float(zone_x if zone_x is not None else world.terrain.width // 2), 0, world.terrain.width - 1))
        cy = int(_clamp(float(zone_y if zone_y is not None else world.terrain.height // 2), 0, world.terrain.height - 1))
        rad = float(_clamp(float(zone_radius), 2.0, 24.0))

        ro_handlers = build_readonly_tools(world, self.db)
        god_handlers = build_god_mode_actions(world)
        all_handlers = {**ro_handlers, **god_handlers}
        all_decls = READONLY_DECLARATIONS + GOD_TOOL_DECLARATIONS

        context_prompt = (
            f"[Active Selected Zone: x={cx}, y={cy}, radius={rad:.1f}; "
            f"Selected Organism: {selected_organism_id or 'none'}]\n"
            f"User Command: {command.strip()}"
        )
        actions_trace: List[Dict[str, Any]] = []
        t0 = time.perf_counter()

        if CONFIG.gemini_api_key:
            contents: List[Dict[str, Any]] = [{"role": "user", "parts": [{"text": context_prompt}]}]
            candidates_models = gemini_model_candidates(CONFIG.gemini_model)
            active_model = candidates_models[0]
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    for _ in range(4):
                        payload = {
                            "systemInstruction": {"parts": [{"text": GOD_SYSTEM_INSTRUCTION}]},
                            "contents": contents,
                            "tools": [{"functionDeclarations": all_decls}],
                            "generationConfig": {"temperature": 0.15, "maxOutputTokens": 900},
                        }
                        resp, active_model, _, _ = await post_gemini_with_fallback(
                            client, active_model, candidates_models, CONFIG.gemini_api_key, payload
                        )
                        if resp is None:
                            break
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if not candidates:
                            break
                        parts = candidates[0].get("content", {}).get("parts", [])
                        contents.append({"role": "model", "parts": parts})

                        fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
                        if not fn_calls:
                            txt = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
                            if actions_trace:
                                return {
                                    "answer": txt or "Divine command executed.",
                                    "actions_executed": actions_trace,
                                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                                    "tick": world.tick,
                                    "engine": "gemini",
                                }
                            break

                        fn_responses = []
                        for fc in fn_calls:
                            name = fc.get("name", "")
                            args = fc.get("args", {}) or {}
                            fn = all_handlers.get(name)
                            result = fn(args) if fn else {"error": f"Unknown tool {name}"}
                            actions_trace.append({"tool": name, "args": args, "result": result})
                            fn_responses.append({"functionResponse": {"name": name, "response": {"result": result}}})
                        contents.append({"role": "user", "parts": fn_responses})
            except Exception:
                pass

        # Fallback or completion via deterministic local God Command parser so text/voice ALWAYS works
        if not actions_trace:
            actions_trace = _execute_local_god_command(
                command=command,
                world=world,
                god_handlers=god_handlers,
                zone_x=cx,
                zone_y=cy,
                zone_radius=rad,
                selected_org_id=selected_organism_id,
            )

        if actions_trace:
            summary_names = ", ".join(a["tool"] for a in actions_trace)
            return {
                "answer": f"Executed {len(actions_trace)} divine intervention(s) [{summary_names}] around zone ({cx}, {cy}) r={rad:.0f}.",
                "actions_executed": actions_trace,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "tick": world.tick,
                "engine": "local_fallback" if len(actions_trace) else "gemini",
            }

        return {
            "answer": "No matching universe action recognized. Try naming a disaster (meteor, lightning, earthquake, inferno, flood, plague), boon (vitality, genius, ascension, harmony, mastercraft), terrain (forest, mountain, water, food, crystal), or spawn/uplift command.",
            "actions_executed": [],
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "tick": world.tick,
        }
