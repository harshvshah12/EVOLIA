"""Controlled Multi-Seed Experiment Runner with Confidence Intervals, Effect Sizes, Calibration & Invariants."""
from __future__ import annotations

import math
import uuid
from typing import Any, Dict, List

import numpy as np

from ..intelligence.benchmarks import summarize_population_benchmarks
from ..intelligence.governance import verify_simulation_invariants
from .engine import SimulationConfig, SimulationWorld


EXPERIMENT_PRESETS: Dict[str, Dict[str, Any]] = {
    "learning_ablation": {
        "name": "Clipped PPO Learning vs Frozen Policy",
        "hypothesis": "Populations with online Clipped PPO policy updates adapt foraging and survival behavior faster under environmental change than fixed-weight populations.",
        "variants": [
            {"variant_name": "ppo_learning_on", "learning_enabled": True, "policy_mode": "ppo_sparse"},
            {"variant_name": "learning_disabled", "learning_enabled": False, "policy_mode": "neat_pure"},
        ],
    },
    "architecture_comparison": {
        "name": "Architecture Benchmark: PPO Sparse vs GRU-PPO vs MAPPO vs NEAT-Only",
        "hypothesis": "Recurrent GRU memory (`gru_ppo`) and centralized cooperative critics (`mappo`) produce distinct tradeoffs across memory retention, cooperation, and metabolic cost.",
        "variants": [
            {"variant_name": "ppo_sparse", "learning_enabled": True, "policy_mode": "ppo_sparse"},
            {"variant_name": "gru_ppo", "learning_enabled": True, "policy_mode": "gru_ppo"},
            {"variant_name": "mappo", "learning_enabled": True, "policy_mode": "mappo"},
            {"variant_name": "neat_pure", "learning_enabled": False, "policy_mode": "neat_pure"},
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


def _t_crit_95(df: int) -> float:
    """Two-tailed 95% t critical lookup for small-sample multi-seed experiments."""
    table = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228}
    return table.get(max(1, df), 1.96)


def _exact_two_sample_p_approx(a: np.ndarray, b: np.ndarray) -> float:
    """Normal-tail approximation to Welch's two-sample t-test (deterministic, zero extra deps)."""
    if len(a) < 2 or len(b) < 2:
        return 1.0
    var_a = float(a.var(ddof=1))
    var_b = float(b.var(ddof=1))
    se = math.sqrt(max(1e-12, var_a / len(a) + var_b / len(b)))
    if se <= 1e-9:
        return 1.0 if abs(float(a.mean() - b.mean())) < 1e-9 else 0.001
    z = abs(float(a.mean() - b.mean())) / se
    p = math.erfc(z / math.sqrt(2.0))
    return round(float(max(0.0001, min(1.0, p))), 4)


def run_controlled_experiment(
    preset_key: str,
    seeds: List[int] | None = None,
    ticks: int = 80,
    initial_population: int = 45,
) -> Dict[str, Any]:
    """
    Execute deterministic multi-seed runs across variants and compute:
    means, stds, 95% confidence intervals, Cohen's d effect sizes, p-values,
    WorldModel ECE calibration, MAP-Elites QD coverage, and invariant audits.
    """
    preset = EXPERIMENT_PRESETS.get(preset_key)
    if preset is None:
        raise ValueError(f"Unknown experiment preset: {preset_key}")

    seed_list = seeds or [101, 202, 303]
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
                policy_mode=var.get("policy_mode", "ppo_sparse"),
            )
            world = SimulationWorld(cfg)
            world.step(ticks)
            summary = world.current_summary()
            m = summary["metrics"]
            inv_audit = verify_simulation_invariants(world)
            qd_sum = world.map_elites.summary()
            pop_bench = summarize_population_benchmarks(list(world.organisms.values()))

            # Aggregate species world-model calibration error (ECE & MSE)
            eces = [hub.world_model.expected_calibration_error() for hub in world.species_hubs.values()]
            mses = [hub.world_model.last_mse for hub in world.species_hubs.values()]
            mean_ece = round(float(np.mean(eces)), 4) if eces else 0.0
            mean_wm_mse = round(float(np.mean(mses)), 5) if mses else 0.0

            results.append(
                {
                    "result_id": f"res-{uuid.uuid4().hex[:8]}",
                    "variant_name": v_name,
                    "policy_mode": cfg.policy_mode,
                    "seed": int(s),
                    "ticks_run": ticks,
                    "invariants_passed": inv_audit["all_passed"],
                    "world_model_ece": mean_ece,
                    "world_model_mse": mean_wm_mse,
                    "qd_coverage": qd_sum["coverage_ratio"],
                    "qd_score": qd_sum["qd_score"],
                    "benchmarks_summary": pop_bench.get("capability_separation_means", {}),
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
                        "world_model_ece": mean_ece,
                        "qd_coverage": qd_sum["coverage_ratio"],
                    },
                }
            )

    # Compute per-variant statistical summary (mean, std, 95% CI)
    variant_stats: Dict[str, Dict[str, Any]] = {}
    variant_arrays: Dict[str, Dict[str, np.ndarray]] = {}
    for var in preset["variants"]:
        v_name = var["variant_name"]
        v_rows = [r["metrics"] for r in results if r["variant_name"] == v_name]
        keys = list(v_rows[0].keys()) if v_rows else []
        stats: Dict[str, Any] = {}
        variant_arrays[v_name] = {}
        n = max(1, len(v_rows))
        t_val = _t_crit_95(n - 1) if n > 1 else 1.96
        for k in keys:
            arr = np.array([row[k] for row in v_rows], dtype=np.float64)
            variant_arrays[v_name][k] = arr
            mean = float(arr.mean())
            std = float(arr.std(ddof=1)) if n > 1 else 0.0
            half_ci = t_val * (std / math.sqrt(n))
            stats[k] = {
                "mean": round(mean, 4),
                "std": round(std, 4),
                "ci_95_low": round(mean - half_ci, 4),
                "ci_95_high": round(mean + half_ci, 4),
                "n": n,
            }
        variant_stats[v_name] = stats

    # Effect sizes (Cohen's d) & p-values comparing primary variant against baseline variant
    comparisons: Dict[str, Any] = {}
    if len(preset["variants"]) >= 2:
        v_primary = preset["variants"][0]["variant_name"]
        v_baseline = preset["variants"][-1]["variant_name"]
        for metric_k in ("avg_intelligence", "final_population", "structures", "inventions", "signal_accuracy", "qd_coverage"):
            a = variant_arrays[v_primary].get(metric_k)
            b = variant_arrays[v_baseline].get(metric_k)
            if a is not None and b is not None and len(a) > 0 and len(b) > 0:
                pooled = math.sqrt(
                    max(
                        1e-12,
                        0.5 * ((float(a.var(ddof=1)) if len(a) > 1 else 0.0) + (float(b.var(ddof=1)) if len(b) > 1 else 0.0)),
                    )
                )
                cohens_d = (float(a.mean() - b.mean()) / pooled) if pooled > 1e-6 else 0.0
                comparisons[metric_k] = {
                    "primary": v_primary,
                    "baseline": v_baseline,
                    "delta_mean": round(float(a.mean() - b.mean()), 4),
                    "cohens_d": round(cohens_d, 4),
                    "p_value": _exact_two_sample_p_approx(a, b),
                }

    all_inv_ok = all(r["invariants_passed"] for r in results)
    return {
        "experiment_id": exp_id,
        "preset": preset_key,
        "name": preset["name"],
        "hypothesis": preset["hypothesis"],
        "methodology_note": "Paired independent random-seed trials with 95% confidence intervals, Cohen's d effect sizes, and physical invariant checks. Small-N effect sizes indicate directional trends rather than absolute causal proof.",
        "config": {"seeds": seed_list, "ticks": ticks, "initial_population": initial_population},
        "invariants_all_passed": all_inv_ok,
        "variant_stats": variant_stats,
        "statistical_comparisons": comparisons,
        "results": results,
    }
