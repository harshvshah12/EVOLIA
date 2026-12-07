"""Module 5 & Sec 5: Multi-Dimensional 12-Benchmark Cognitive Suite & Capability Decomposition."""
from __future__ import annotations

import math
from typing import Any, Dict, List

import numpy as np

BENCHMARK_VERSION = "bench-v2.0"

BENCHMARK_AXES = (
    "navigation_spatial",
    "memory_retention",
    "learning_speed",
    "generalization",
    "problem_solving",
    "planning",
    "environmental_adaptation",
    "social_learning",
    "cooperation",
    "communication",
    "construction",
    "novelty_innovation",
)


def _se(p: float, trials: int) -> float:
    n = max(1, trials)
    p_c = max(0.02, min(0.98, p))
    return round(float(math.sqrt((p_c * (1.0 - p_c)) / n)), 4)


def compute_organism_benchmarks(org: Any) -> Dict[str, Any]:
    """
    Derive all 12 independent raw cognitive & behavioral benchmarks strictly from observed telemetry,
    keeping inherited capability, lifetime learning, calculated RL reward, and reproductive success separate.
    """
    age_safe = max(1, org.age)
    bank = org.memory.ensure_diff_bank()
    g = org.genome.genes
    ac = org.action_counts

    nav_trials = max(1, ac.get("move_forage", 0) + ac.get("explore", 0) + ac.get("search", 0))
    nav_raw = min(1.0, (len(org.memory.spatial) * 0.08 + org.total_resources_gathered * 0.03) / max(1.0, math.sqrt(age_safe) * 0.45))

    mem_trials = max(1, bank.queries_count)
    mem_raw = min(
        1.0,
        0.45 * (bank.decisions_influenced / mem_trials)
        + 0.35 * ((len(org.memory.episodic) + len(org.memory.semantic)) / max(8.0, float(org.memory.capacity * 1.5)))
        + 0.20 * min(1.0, getattr(org.memory, "spatial_recall_hits", 0) / 6.0),
    )

    learn_trials = max(1, org.brain.learning_updates)
    slope = org.brain.learning_speed_slope()
    learn_raw = max(0.0, min(1.0, 0.45 + slope * 1.5 + 0.35 * min(1.0, org.brain.learning_updates / 30.0)))

    visited_biomes = len(getattr(org, "visited_biomes", set()) or {"baseline"})
    gen_trials = max(1, visited_biomes)
    gen_raw = min(1.0, (visited_biomes / 5.0) * 0.6 + min(1.0, len(org.memory.semantic) / 14.0) * 0.4)

    ps_trials = max(1, ac.get("hide", 0) + ac.get("consume", 0) + ac.get("repair", 0) + ac.get("defend", 0))
    ps_raw = min(1.0, (org.health / org.max_health) * 0.45 + (org.energy / org.max_energy) * 0.30 + min(1.0, org.structures_built * 0.15))

    plan_trials = max(1, getattr(org, "mpc_steps", 1))
    plan_raw = max(0.0, min(1.0, 1.0 - min(1.0, getattr(org, "mean_world_model_error", 0.35))))

    env_trials = age_safe
    env_raw = min(1.0, (org.age / 120.0) * 0.50 + (org.energy / org.max_energy) * 0.30 + (org.hydration / 100.0) * 0.20)

    sl_trials = max(1, org.social_transmissions + len(org.known_blueprints))
    sl_raw = min(1.0, (len(org.known_blueprints) * 0.15) + (org.social_transmissions * 0.08))

    coop_trials = max(1, ac.get("cooperate", 0) + ac.get("trade", 0) + ac.get("compete", 0))
    coop_raw = min(1.0, ((ac.get("cooperate", 0) + ac.get("trade", 0)) / coop_trials) * 0.7 + org.emotions.attachment * 0.3)

    comm_trials = max(1, ac.get("communicate", 0))
    comm_raw = min(1.0, (org.skills.get("communication", 0.1) * 0.55) + min(1.0, comm_trials / 15.0) * 0.45)

    const_trials = max(1, ac.get("construct", 0) + ac.get("repair", 0))
    const_raw = min(1.0, org.structures_built / max(1.0, const_trials * 0.4 + 1.0))

    nov_trials = max(1, ac.get("experiment", 0) + ac.get("channel_magic", 0))
    nov_raw = min(1.0, 0.38 * min(1.0, org.inventions_created * 0.5) + 0.32 * min(1.0, getattr(org, "magic_discoveries", 0) * 0.2) + 0.30 * min(1.0, org.skills.get("innovation", 0.1) / 1.5))

    diff_env = min(1.0, 0.35 + getattr(org, "last_hazard_pressure", 0.0) * 0.65)
    axes: Dict[str, Dict[str, Any]] = {
        "navigation_spatial": {"raw": round(nav_raw, 4), "trials": nav_trials, "difficulty": 0.45, "uncertainty_se": _se(nav_raw, nav_trials)},
        "memory_retention": {"raw": round(mem_raw, 4), "trials": mem_trials, "difficulty": 0.55, "uncertainty_se": _se(mem_raw, mem_trials)},
        "learning_speed": {"raw": round(learn_raw, 4), "trials": learn_trials, "difficulty": 0.60, "uncertainty_se": _se(learn_raw, learn_trials)},
        "generalization": {"raw": round(gen_raw, 4), "trials": gen_trials, "difficulty": 0.70, "uncertainty_se": _se(gen_raw, gen_trials)},
        "problem_solving": {"raw": round(ps_raw, 4), "trials": ps_trials, "difficulty": round(diff_env, 3), "uncertainty_se": _se(ps_raw, ps_trials)},
        "planning": {"raw": round(plan_raw, 4), "trials": plan_trials, "difficulty": 0.75, "uncertainty_se": _se(plan_raw, plan_trials)},
        "environmental_adaptation": {"raw": round(env_raw, 4), "trials": env_trials, "difficulty": round(diff_env, 3), "uncertainty_se": _se(env_raw, env_trials)},
        "social_learning": {"raw": round(sl_raw, 4), "trials": sl_trials, "difficulty": 0.50, "uncertainty_se": _se(sl_raw, sl_trials)},
        "cooperation": {"raw": round(coop_raw, 4), "trials": coop_trials, "difficulty": 0.60, "uncertainty_se": _se(coop_raw, coop_trials)},
        "communication": {"raw": round(comm_raw, 4), "trials": comm_trials, "difficulty": 0.65, "uncertainty_se": _se(comm_raw, comm_trials)},
        "construction": {"raw": round(const_raw, 4), "trials": const_trials, "difficulty": 0.70, "uncertainty_se": _se(const_raw, const_trials)},
        "novelty_innovation": {"raw": round(nov_raw, 4), "trials": nov_trials, "difficulty": 0.80, "uncertainty_se": _se(nov_raw, nov_trials)},
    }
    for v in axes.values():
        v["version"] = BENCHMARK_VERSION

    # Explicit decomposition separating genetics, lifetime learning, internal reward, and reproductive outcomes
    inherited_cap = round(
        float(
            0.30 * (g["hidden_neurons"] / 32.0)
            + 0.25 * (g["memory_capacity"] / 48.0)
            + 0.25 * (g["sensory_range"] / 10.0)
            + 0.20 * min(1.0, g["learning_rate"] / 0.05)
        ),
        4,
    )
    lifetime_learned = round(float(0.4 * learn_raw + 0.35 * mem_raw + 0.25 * sl_raw), 4)
    composite_index = round(float(np.mean([a["raw"] for a in axes.values()])), 4)

    return {
        "benchmark_version": BENCHMARK_VERSION,
        "composite_note": "Aggregate summary across 12 distinct benchmarks; inspect individual sub-benchmarks rather than treating composite as a single scalar capability.",
        "composite_index": composite_index,
        "axes": axes,
        "separation": {
            "inherited_genetic_prior": inherited_cap,
            "lifetime_learning_score": lifetime_learned,
            "calculated_rl_avg_reward": round(float(org.brain.avg_reward), 4),
            "calculated_rl_cumulative_reward": round(float(org.brain.cumulative_reward), 3),
            "actual_reproductive_success": int(org.offspring_count),
            "actual_living_offspring_links": len(org.descendant_ids),
        },
    }


def summarize_population_benchmarks(organisms: List[Any]) -> Dict[str, Any]:
    """Compute population-wide mean, std, and uncertainty across all 12 benchmark axes."""
    living = [o for o in organisms if o.alive]
    if not living:
        return {"benchmark_version": BENCHMARK_VERSION, "population_sampled": 0, "axes": {}}

    sampled = living[:120]
    reports = [compute_organism_benchmarks(o) for o in sampled]
    axes_summary: Dict[str, Any] = {}
    for ax in BENCHMARK_AXES:
        vals = np.array([r["axes"][ax]["raw"] for r in reports], dtype=np.float64)
        trials = int(np.sum([r["axes"][ax]["trials"] for r in reports]))
        axes_summary[ax] = {
            "mean": round(float(vals.mean()), 4),
            "std": round(float(vals.std()), 4),
            "se": round(float(vals.std() / max(1.0, math.sqrt(len(vals)))), 4),
            "max": round(float(vals.max()), 4),
            "total_trials": trials,
            "version": BENCHMARK_VERSION,
        }

    # Distinguish genetics vs lifetime learning vs reward vs reproduction across living population
    sep_keys = ("inherited_genetic_prior", "lifetime_learning_score", "calculated_rl_avg_reward", "actual_reproductive_success")
    sep_summary = {
        k: round(float(np.mean([r["separation"][k] for r in reports])), 4)
        for k in sep_keys
    }
    return {
        "benchmark_version": BENCHMARK_VERSION,
        "population_sampled": len(sampled),
        "axes": axes_summary,
        "capability_separation_means": sep_summary,
    }
