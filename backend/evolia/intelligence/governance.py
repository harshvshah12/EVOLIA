"""Modules 1, 5, 6, 7 & 9 Integration: SpeciesCognitiveHub, MAP-Elites QD, Governance & Invariant Auditor."""
from __future__ import annotations

import copy
import hashlib
import json
import uuid
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .algorithm_registry import summarize_algorithm_registry
from .perception import PerceptionEncoder
from .social_gnn import SocialGAT
from .world_model import EnsembleWorldModel

GOVERNANCE_VERSION = "gov-v2.0"
REWARD_SCHEMA_VERSION = "homeostatic-rl-v2.0"


class SpeciesCognitiveHub:
    """
    Shared species-level neural modules (2D CNN Autoencoder + RND + Deep-Ensemble WorldModel + Social GAT + MAPPO Critic)
    so hundreds of organisms share heavy representations cleanly without per-organism weight explosion.
    """

    def __init__(self, species_id: str, seed: int = 42) -> None:
        self.species_id = species_id
        self.perception = PerceptionEncoder(seed=seed)
        self.world_model = EnsembleWorldModel(seed=seed)
        self.social_gat = SocialGAT(seed=seed)

    def train_shared_modules(self) -> Dict[str, Any]:
        p_res = self.perception.train_step()
        w_res = self.world_model.train_step()
        g_res = self.social_gat.train_step()
        return {"perception": p_res, "world_model": w_res, "social_gat": g_res}

    def summary(self) -> Dict[str, Any]:
        return {
            "species_id": self.species_id,
            "perception": self.perception.summary(),
            "world_model": self.world_model.calibration_summary(),
            "social_gat": self.social_gat.summary(),
        }


class MAPElitesArchive:
    """
    Quality-Diversity Behavioral Archive partitioning phenotypes into 3x3x3x3 = 81 niches:
    [foraging_efficiency x social_cooperation x creative_innovation x arcane_exploration].
    """

    def __init__(self) -> None:
        self.grid: Dict[Tuple[int, int, int, int], Dict[str, Any]] = {}
        self.total_niches = 81

    @staticmethod
    def _bin(val: float, hi: float) -> int:
        r = max(0.0, min(0.999, val / max(1e-6, hi)))
        return int(r * 3)

    def update(self, organisms: List[Any], tick: int) -> None:
        for o in organisms:
            if not o.alive:
                continue
            b_for = self._bin(o.skills.get("foraging", 0.1), 1.5)
            b_soc = self._bin(o.skills.get("communication", 0.1) + o.emotions.attachment, 2.0)
            b_inv = self._bin(o.inventions_created * 0.5 + o.structures_built * 0.25 + o.skills.get("innovation", 0.1), 2.0)
            b_arc = self._bin(o.skills.get("arcane", 0.05) + o.genome.genes.get("exploration_tendency", 0.5), 2.0)
            niche = (b_for, b_soc, b_inv, b_arc)
            quality = round(float(0.5 * o.fitness_score + 0.5 * o.intelligence_score), 4)
            cur = self.grid.get(niche)
            if cur is None or quality > cur["quality"]:
                self.grid[niche] = {
                    "niche": list(niche),
                    "elite_id": o.organism_id,
                    "species_id": o.species_id,
                    "quality": quality,
                    "tick": tick,
                }

    def summary(self) -> Dict[str, Any]:
        occupied = len(self.grid)
        qd_score = round(sum(cell["quality"] for cell in self.grid.values()), 4)
        top_elites = sorted(self.grid.values(), key=lambda c: c["quality"], reverse=True)[:8]
        return {
            "total_niches": self.total_niches,
            "occupied_niches": occupied,
            "coverage_ratio": round(occupied / self.total_niches, 4),
            "qd_score": qd_score,
            "top_elites": top_elites,
        }


class ModelGovernanceRegistry:
    """Tracks model versions, hyperparams hashes, checkpoints/rollbacks, and reward-hacking audits."""

    def __init__(self) -> None:
        self.checkpoints: List[Dict[str, Any]] = []
        self.rollback_history: List[Dict[str, Any]] = []

    @staticmethod
    def hyperparams_fingerprint(world: Any) -> str:
        cfg = world.config
        payload = {
            "policy_mode": getattr(cfg, "policy_mode", "ppo_sparse"),
            "learning_enabled": cfg.learning_enabled,
            "mutation_scale": cfg.mutation_scale,
            "social_learning_enabled": cfg.social_learning_enabled,
            "communication_enabled": cfg.communication_enabled,
            "reward_schema": REWARD_SCHEMA_VERSION,
            "governance_version": GOVERNANCE_VERSION,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:12]

    def create_checkpoint(self, world: Any, label: str = "manual") -> Dict[str, Any]:
        """Store compact rollback checkpoint of species hubs + top organism PPO weights."""
        ckpt_id = f"ckpt-{uuid.uuid4().hex[:8]}"
        hub_states = {}
        for sid, hub in getattr(world, "species_hubs", {}).items():
            hub_states[sid] = {
                "perception": copy.deepcopy(hub.perception.state_dict()),
                "world_model": copy.deepcopy(hub.world_model.state_dict()),
                "social_gat": copy.deepcopy(hub.social_gat.state_dict()),
            }
        living = world.living_organisms()
        top_brains = {}
        for org in sorted(living, key=lambda o: o.intelligence_score, reverse=True)[:12]:
            top_brains[org.organism_id] = {
                "hidden_size": org.brain.hidden_size,
                "policy_mode": getattr(org.brain, "policy_mode", "ppo_sparse"),
                "state_dict": copy.deepcopy(org.brain.state_dict()),
            }

        m = world.metrics_history[-1] if world.metrics_history else {}
        entry = {
            "checkpoint_id": ckpt_id,
            "label": label,
            "tick": world.tick,
            "world_id": world.world_id,
            "hyperparams_hash": self.hyperparams_fingerprint(world),
            "avg_intelligence": m.get("avg_intelligence", 0.0),
            "avg_fitness": m.get("avg_fitness", 0.0),
            "population": len(living),
            "hub_states": hub_states,
            "top_brains": top_brains,
        }
        self.checkpoints.append(entry)
        if len(self.checkpoints) > 10:
            self.checkpoints.pop(0)
        return self._public_ckpt(entry)

    @staticmethod
    def _public_ckpt(c: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "checkpoint_id": c["checkpoint_id"],
            "label": c["label"],
            "tick": c["tick"],
            "world_id": c["world_id"],
            "hyperparams_hash": c["hyperparams_hash"],
            "avg_intelligence": c["avg_intelligence"],
            "avg_fitness": c["avg_fitness"],
            "population": c["population"],
            "species_hubs_saved": len(c["hub_states"]),
            "brains_saved": len(c["top_brains"]),
        }

    def list_checkpoints(self) -> List[Dict[str, Any]]:
        return [self._public_ckpt(c) for c in reversed(self.checkpoints)]

    def rollback_checkpoint(self, world: Any, checkpoint_id: str) -> Dict[str, Any]:
        target = next((c for c in self.checkpoints if c["checkpoint_id"] == checkpoint_id), None)
        if target is None:
            raise ValueError(f"Checkpoint '{checkpoint_id}' not found")
        restored_hubs = 0
        restored_brains = 0
        for sid, states in target["hub_states"].items():
            hub = getattr(world, "species_hubs", {}).get(sid)
            if hub is not None:
                hub.perception.load_state_dict(copy.deepcopy(states["perception"]))
                hub.world_model.load_state_dict(copy.deepcopy(states["world_model"]))
                hub.social_gat.load_state_dict(copy.deepcopy(states["social_gat"]))
                restored_hubs += 1
        for oid, binfo in target["top_brains"].items():
            org = world.organisms.get(oid)
            if org is not None and org.alive and org.brain.hidden_size == binfo["hidden_size"]:
                try:
                    org.brain.load_state_dict(copy.deepcopy(binfo["state_dict"]), strict=False)
                    restored_brains += 1
                except Exception:
                    pass
        rec = {
            "checkpoint_id": checkpoint_id,
            "at_tick": world.tick,
            "restored_hubs": restored_hubs,
            "restored_brains": restored_brains,
        }
        self.rollback_history.append(rec)
        return rec

    @staticmethod
    def audit_reward_hacking(world: Any) -> Dict[str, Any]:
        """Compare internal RL reward against objective real-world survival, energy, and reproduction outcomes."""
        living = world.living_organisms()
        if len(living) < 3:
            return {"status": "insufficient_sample", "reward_outcome_corr": 0.0, "flagged_mismatch_count": 0}
        rewards = np.array([o.brain.avg_reward for o in living], dtype=np.float64)
        real_outcomes = np.array(
            [0.5 * (o.energy / o.max_energy) + 0.3 * (o.health / o.max_health) + 0.2 * min(1.0, o.offspring_count / 3.0) for o in living],
            dtype=np.float64,
        )
        corr = 0.0
        if rewards.std() > 1e-6 and real_outcomes.std() > 1e-6:
            corr = float(np.corrcoef(rewards, real_outcomes)[0, 1])

        # Flag any organisms enjoying high positive RL reward while starving/unhealthy (potential wireheading)
        flagged = [
            o.organism_id
            for o in living
            if o.brain.avg_reward > 0.25 and (o.energy < 22.0 or o.health < 35.0)
        ]
        return {
            "status": "aligned" if len(flagged) <= max(2, len(living) * 0.05) else "divergence_detected",
            "reward_outcome_corr": round(corr, 4),
            "flagged_mismatch_count": len(flagged),
            "flagged_sample": flagged[:8],
            "mean_rl_reward": round(float(rewards.mean()), 4),
            "mean_objective_outcome": round(float(real_outcomes.mean()), 4),
        }


def verify_simulation_invariants(world: Any) -> Dict[str, Any]:
    """Audit core physical conservation & population accounting invariants across the live universe."""
    living = [o for o in world.organisms.values() if o.alive]
    min_resource = min(float(arr.min()) for arr in world.env.resources.values())
    energy_ok = all(0.0 <= o.energy <= o.max_energy + 1e-5 for o in living)
    health_ok = all(0.0 <= o.health <= o.max_health + 1e-5 for o in living)
    # Both genesis organisms and subsequent offspring/god-spawns increment total_births
    pop_expected = max(0, world.total_births - world.total_deaths)
    pop_ok = len(living) == pop_expected
    dead_stationary_ok = all((not o.alive and len(o.brain.experience_buffer) == 0) for o in world.organisms.values() if not o.alive)

    checks = {
        "non_negative_resources": min_resource >= -1e-6,
        "organism_energy_bounds": energy_ok,
        "organism_health_bounds": health_ok,
        "population_conservation": pop_ok,
        "dead_organisms_halted": dead_stationary_ok,
    }
    return {
        "all_passed": all(checks.values()),
        "checks": checks,
        "living_count": len(living),
        "expected_living_count": pop_expected,
        "min_tile_resource": round(min_resource, 5),
    }


def build_intelligence_overview(world: Any) -> Dict[str, Any]:
    hubs_summary = {
        sid: hub.summary()
        for sid, hub in list(getattr(world, "species_hubs", {}).items())[:8]
    }
    gov: ModelGovernanceRegistry = getattr(world, "governance", ModelGovernanceRegistry())
    qd: MAPElitesArchive = getattr(world, "map_elites", MAPElitesArchive())
    return {
        "tick": world.tick,
        "governance": {
            "governance_version": GOVERNANCE_VERSION,
            "reward_schema_version": REWARD_SCHEMA_VERSION,
            "policy_mode": getattr(world.config, "policy_mode", "ppo_sparse"),
            "hyperparams_hash": gov.hyperparams_fingerprint(world),
            "affective_disclaimer": "Simulated affective metrics (fear, curiosity, attachment, etc.) are strictly non-conscious homeostatic control variables and do not indicate sentience or subjective feelings.",
            "checkpoints": gov.list_checkpoints(),
            "rollback_history": list(gov.rollback_history[-10:]),
            "reward_hacking_audit": gov.audit_reward_hacking(world),
        },
        "invariants": verify_simulation_invariants(world),
        "map_elites": qd.summary(),
        "species_hubs": hubs_summary,
        "algorithm_registry": summarize_algorithm_registry(),
    }
