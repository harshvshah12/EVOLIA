"""Controlled Multi-Seed Experiment Runner for Scientific Comparisons."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

import numpy as np

from .engine import SimulationConfig, SimulationWorld


EXPERIMENT_PRESETS: Dict[str, Dict[str, Any]] = {
    "learning_ablation": {
        "name": "Online RL Learning vs Fixed Policy",
        "hypothesis": "Populations with online PyTorch policy updates adapt foraging/shelter behavior faster under seasonal climate shifts than fixed-weight populations.",
        "variants": [
            {"variant_name": "learning_enabled", "learning_enabled": True},
            {"variant_name": "learning_disabled", "learning_enabled": False},
        ],
    },
    "resource_scarcity": {
        "name": "Resource Scarcity vs Abundance",
        "hypothesis": "Scarcity increases selective pressure, foraging efficiency, and competitive/cooperative trade frequency compared to abundant worlds.",
        "variants": [
            {"variant_name": "scarce_world", "scarcity_factor": 0.55},
            {"variant_name": "abundant_world", "scarcity_factor": 1.35},
        ],
    },
    "communication_ablation": {
        "name": "Symbolic Communication vs Silent Ecosystem",
        "hypothesis": "Enabled communication channels support higher cooperative cohesion and faster spread of conventions.",
        "variants": [
            {"variant_name": "comms_on", "communication_enabled": True},
            {"variant_name": "comms_off", "communication_enabled": False},
        ],
    },
    "social_learning_ablation": {
        "name": "Social Blueprint Transmission vs Individual Discovery Only",
        "hypothesis": "Social learning accelerates community blueprint adoption and shelter persistence.",
        "variants": [
            {"variant_name": "social_learning_on", "social_learning_enabled": True},
            {"variant_name": "social_learning_off", "social_learning_enabled": False},
        ],
    },
}


def run_controlled_experiment(
    preset_key: str,
    seeds: List[int] | None = None,
    ticks: int = 80,
    initial_population: int = 45,
) -> Dict[str, Any]:
    """Execute deterministic multi-seed runs for two variants and summarize empirical deltas."""
    preset = EXPERIMENT_PRESETS.get(preset_key)
    if preset is None:
        raise ValueError(f"Unknown experiment preset: {preset_key}")

    seed_list = seeds or [101, 202]
    exp_id = f"exp-{uuid.uuid4().hex[:8]}"
    results: List[Dict[str, Any]] = []

    for var in preset["variants"]:
        v_name = var["variant_name"]
        for s in seed_list:
            cfg = SimulationConfig(
                world_id=f"{exp_id}-{v_name}-{s}",
                name=f"{v_name} (seed {s})",
                seed=int(s),
                width=40,
                height=40,
                initial_population=initial_population,
                learning_enabled=var.get("learning_enabled", True),
                scarcity_factor=var.get("scarcity_factor", 1.0),
                communication_enabled=var.get("communication_enabled", True),
                social_learning_enabled=var.get("social_learning_enabled", True),
                construction_enabled=var.get("construction_enabled", True),
            )
            world = SimulationWorld(cfg)
            world.step(ticks)
            summary = world.current_summary()
            m = summary["metrics"]
            results.append(
                {
                    "result_id": f"res-{uuid.uuid4().hex[:8]}",
                    "variant_name": v_name,
                    "seed": int(s),
                    "ticks_run": ticks,
                    "metrics": {
                        "final_population": m.get("population", 0),
                        "total_births": m.get("total_births", 0),
                        "total_deaths": m.get("total_deaths", 0),
                        "avg_intelligence": m.get("avg_intelligence", 0.0),
                        "avg_lifespan": m.get("avg_lifespan", 0.0),
                        "genetic_diversity": m.get("genetic_diversity", 0.0),
                        "active_species": m.get("active_species", 0),
                        "structures": m.get("structures", 0),
                        "inventions": m.get("inventions", 0),
                        "communities": m.get("communities", 0),
                        "signal_accuracy": m.get("signal_accuracy", 0.0),
                        "trade_volume": m.get("trade_volume", 0.0),
                    },
                }
            )

    # Compute per-variant statistical summary (mean +/- std)
    variant_stats: Dict[str, Dict[str, Any]] = {}
    for var in preset["variants"]:
        v_name = var["variant_name"]
        v_rows = [r["metrics"] for r in results if r["variant_name"] == v_name]
        keys = list(v_rows[0].keys()) if v_rows else []
        stats = {}
        for k in keys:
            arr = np.array([row[k] for row in v_rows], dtype=np.float64)
            stats[k] = {
                "mean": round(float(arr.mean()), 4),
                "std": round(float(arr.std()), 4),
            }
        variant_stats[v_name] = stats

    return {
        "experiment_id": exp_id,
        "preset": preset_key,
        "name": preset["name"],
        "hypothesis": preset["hypothesis"],
        "methodology_note": "Observed differences reflect paired runs across identical random seeds; empirical variance across small sample sizes should be interpreted cautiously without assuming causal proof.",
        "config": {"seeds": seed_list, "ticks": ticks, "initial_population": initial_population},
        "variant_stats": variant_stats,
        "results": results,
    }
