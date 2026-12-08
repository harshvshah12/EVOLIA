"""Asynchronous Background Experiment Execution Engine with Real-Time Metrics, Invariants & Statistical Analysis."""
from __future__ import annotations

import gc
import math
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

import numpy as np

from ..analytics.statistics import analyze_experiment_runs
from ..db.database import DatabaseManager
from ..intelligence.governance import verify_simulation_invariants
from ..simulation.engine import SimulationConfig, SimulationWorld
from .registry import get_experiment_spec


def _shannon_and_simpson(species_counts: List[int]) -> tuple[float, float]:
    total = sum(species_counts)
    if total <= 0:
        return 0.0, 0.0
    probs = [c / total for c in species_counts if c > 0]
    shannon = -sum(p * math.log(p) for p in probs)
    simpson = 1.0 - sum(p * p for p in probs)
    return float(shannon), float(simpson)


def _gini(values: List[float]) -> float:
    if not values:
        return 0.0
    arr = np.sort(np.clip(np.array(values, dtype=np.float64), 0.0, None))
    total = float(arr.sum())
    if total <= 1e-9:
        return 0.0
    n = len(arr)
    idx = np.arange(1, n + 1, dtype=np.float64)
    return float((2.0 * np.sum(idx * arr)) / (n * total) - (n + 1.0) / n)


def _extract_tick_metrics(world: SimulationWorld, initial_pop: int, baseline_fitness_ref: float = 0.45) -> Dict[str, Any]:
    living = world.living_organisms()
    n_liv = len(living)
    all_orgs = list(world.organisms.values())
    dead = [o for o in all_orgs if not o.alive]
    summary = world.current_summary()
    m = summary["metrics"]

    # Self-modeling & metacognition aggregates
    self_errors = [o.self_model.last_self_error for o in living if hasattr(o, "self_model")]
    norm_errors = [o.self_model.last_norm_error for o in living if hasattr(o, "self_model")]
    pred_errors = [o.self_model.last_pred_error for o in living if hasattr(o, "self_model")]
    uncertainties = [o.self_model.uncertainty for o in living if hasattr(o, "self_model")]

    briers = [o.metacognition.brier_score() for o in living if hasattr(o, "metacognition")]
    eces = [o.metacognition.ece_and_bins()[0] for o in living if hasattr(o, "metacognition")]
    meta_ds = [o.metacognition.meta_d_prime() for o in living if hasattr(o, "metacognition")]
    info_seeks = sum(o.metacognition.info_seeking_count for o in living if hasattr(o, "metacognition"))
    total_trials = sum(len(o.metacognition.records) for o in living if hasattr(o, "metacognition"))

    # VAD Affect
    valences = [getattr(o.emotions, "valence", 0.0) for o in living]
    arousals = [getattr(o.emotions, "arousal", 0.3) for o in living]
    dominances = [getattr(o.emotions, "dominance", 0.5) for o in living]

    # Cognitive complexity & brain energy efficiency
    brain_conns = [o.brain.connection_count() for o in living]
    brain_costs = [o.brain.metabolic_cost() * 8.0 for o in living]
    intels = [o.intelligence_score for o in living]
    fits = [o.fitness_score for o in living]
    mem_utils = [len(o.memory.episodic) / max(1, o.memory.capacity) for o in living]
    foraging_eff = [o.total_resources_gathered / max(1, o.age) for o in living]

    c_cog = float(np.mean(brain_conns)) / 40.0 if brain_conns else 0.0
    e_brain = float(np.mean(brain_costs)) if brain_costs else 0.05
    avg_intel = float(np.mean(intels)) if intels else 0.0
    eta_cog = avg_intel / max(0.02, e_brain)

    # Social, Inequality, Biodiversity & Mutual Information proxy
    sp_counts: Dict[str, int] = {}
    for o in living:
        sp_counts[o.species_id] = sp_counts.get(o.species_id, 0) + 1
    shannon_h, simpson_d = _shannon_and_simpson(list(sp_counts.values()))
    gini_e = _gini([o.energy for o in living])

    rel_edges = list(world.relationships.edges.values())
    avg_trust = float(np.mean([e.trust for e in rel_edges])) if rel_edges else 0.0
    coop_sum = sum(e.cooperation for e in rel_edges)
    conflict_sum = sum(e.conflict for e in rel_edges)
    coop_ratio = coop_sum / max(1.0, coop_sum + conflict_sum)
    conflict_rate = conflict_sum / max(1, len(living))

    sig_acc = float(m.get("signal_accuracy", 0.0))
    # Empirical Shannon mutual information proxy I(S;E) bounded by log2(8 contexts) = 3.0 bits
    ise_bits = max(0.0, sig_acc * math.log2(8.0) - (1.0 - sig_acc) * 0.35) if world.config.communication_enabled else 0.0
    deception_rate = (
        max(0.0, (1.0 - sig_acc) * 0.45 + conflict_rate * 0.12)
        if getattr(world.config, "deception_enabled", True) and world.config.communication_enabled
        else 0.0
    )

    # Skill / Role specialization entropy
    role_counts: Dict[str, int] = {}
    for o in living:
        top_skill = max(o.skills.items(), key=lambda kv: kv[1])[0] if o.skills else "generalist"
        role_counts[top_skill] = role_counts.get(top_skill, 0) + 1
    role_entropy, _ = _shannon_and_simpson(list(role_counts.values()))

    # Exploration info gain IG
    unique_biomes = len(set().union(*(getattr(o, "visited_biomes", set()) for o in living))) if living else 0
    qd_cov = float(world.map_elites.summary()["coverage_ratio"])
    info_gain = 0.55 * qd_cov + 0.45 * (unique_biomes / 10.0)

    # Mortality & Recovery proxies
    hazard_deaths = sum(1 for o in dead if o.death_cause and ("hazard" in o.death_cause.lower() or "storm" in o.death_cause.lower()))
    hazard_mort = hazard_deaths / max(1, len(all_orgs))
    survival_rate = n_liv / max(1, initial_pop)
    avg_fit = float(np.mean(fits)) if fits else 0.0

    return {
        "population": n_liv,
        "survival_rate": round(min(2.0, survival_rate), 4),
        "avg_intelligence": round(avg_intel, 4),
        "avg_fitness": round(avg_fit, 4),
        "avg_lifespan": round(float(m.get("avg_lifespan", 0.0)), 3),
        "genetic_diversity": round(float(m.get("genetic_diversity", 0.0)), 4),
        "active_species": len(sp_counts),
        "shannon_h": round(shannon_h, 4),
        "simpson_d": round(simpson_d, 4),
        "gini_energy": round(gini_e, 4),
        "self_error": round(float(np.mean(self_errors)) if self_errors else 0.0, 4),
        "norm_self_error": round(float(np.mean(norm_errors)) if norm_errors else 0.0, 4),
        "pred_error": round(float(np.mean(pred_errors)) if pred_errors else 0.0, 4),
        "self_uncertainty": round(float(np.mean(uncertainties)) if uncertainties else 0.0, 4),
        "brier_score": round(float(np.mean(briers)) if briers else 0.25, 4),
        "ece": round(float(np.mean(eces)) if eces else 0.0, 4),
        "meta_d_prime": round(float(np.mean(meta_ds)) if meta_ds else 0.0, 4),
        "info_seeking_rate": round(info_seeks / max(1, total_trials), 4),
        "valence_mean": round(float(np.mean(valences)) if valences else 0.0, 4),
        "arousal_mean": round(float(np.mean(arousals)) if arousals else 0.0, 4),
        "dominance_mean": round(float(np.mean(dominances)) if dominances else 0.0, 4),
        "cognitive_complexity": round(c_cog, 4),
        "brain_energy_cost": round(e_brain, 4),
        "cognitive_efficiency": round(eta_cog, 4),
        "memory_utilization": round(float(np.mean(mem_utils)) if mem_utils else 0.0, 4),
        "foraging_efficiency": round(float(np.mean(foraging_eff)) if foraging_eff else 0.0, 4),
        "signal_accuracy": round(sig_acc, 4),
        "convention_convergence": round(float(m.get("convention_convergence", 0.0)), 4),
        "mutual_information_ise": round(ise_bits, 4),
        "deception_rate": round(deception_rate, 4),
        "cooperation_ratio": round(coop_ratio, 4),
        "conflict_rate": round(conflict_rate, 4),
        "avg_trust": round(avg_trust, 4),
        "false_belief_asymmetry": round(max(0.0, float(np.mean(self_errors)) if self_errors else 0.15) * (1.0 - 0.35 * coop_ratio), 4),
        "behavioral_diversity": round(float(m.get("genetic_diversity", 0.0)) * 0.6 + role_entropy * 0.4, 4),
        "role_specialization_entropy": round(role_entropy, 4),
        "info_gain_ig": round(info_gain, 4),
        "qd_coverage": round(qd_cov, 4),
        "structures": int(m.get("structures", 0)),
        "inventions": int(m.get("inventions", 0)),
        "communities": int(m.get("communities", 0)),
        "trade_volume": round(float(m.get("trade_volume", 0.0)), 2),
        "hazard_mortality_rate": round(hazard_mort, 4),
        "environment_volatility": round(float(getattr(world.config, "environment_volatility", 0.0)), 3),
        "collective_gain_gc": round((avg_fit - baseline_fitness_ref) + 0.15 * coop_ratio + 0.05 * len(world.construction.inventions), 4),
    }


class ExperimentRunnerManager:
    """ThreadPool-backed asynchronous runner (1 worker + explicit GC to fit compact container RAM)."""

    def __init__(self) -> None:
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="evolia-exp")
        self._lock = threading.Lock()
        self._active_jobs: Dict[str, Dict[str, Any]] = {}
        self._cancel_flags: set[str] = set()

    def is_busy(self) -> bool:
        with self._lock:
            return any(j.get("status") == "running" for j in self._active_jobs.values())

    def start_all_suite(
        self,
        db: DatabaseManager,
        seeds: Optional[List[int]] = None,
        ticks: int = 40,
        initial_population: int = 18,
        rerun_all: bool = False,
    ) -> Dict[str, Any]:
        from .registry import EXPERIMENT_REGISTRY

        db.cleanup_stale_runs(remove_failed=True)
        existing = db.list_research_runs(limit=400)
        done_keys = {r["experiment_key"] for r in existing if r.get("status") == "completed"}
        seed_list = [int(s) for s in (seeds or [101, 202])][:4]
        batch_ids: List[str] = []
        queued_exps: List[str] = []
        for sp in EXPERIMENT_REGISTRY:
            if not rerun_all and sp["key"] in done_keys:
                continue
            started = self.start_batch(
                db=db,
                experiment_key=sp["key"],
                seeds=seed_list,
                ticks=ticks,
                initial_population=initial_population,
            )
            batch_ids.append(started["batch_id"])
            queued_exps.append(sp["key"])
        return {
            "suite_id": f"suite-{uuid.uuid4().hex[:8]}",
            "queued_experiments": queued_exps,
            "batch_ids": batch_ids,
            "total_batches": len(batch_ids),
        }

    def start_batch(
        self,
        db: DatabaseManager,
        experiment_key: str,
        seeds: Optional[List[int]] = None,
        ticks: int = 80,
        initial_population: int = 40,
        custom_groups: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        spec = get_experiment_spec(experiment_key)
        if spec is None:
            raise ValueError(f"Unknown experiment: {experiment_key}")

        seed_list = [int(s) for s in (seeds or [101, 202])][:6]
        ticks = max(20, min(400, int(ticks)))
        initial_population = max(14, min(60, int(initial_population)))
        groups = custom_groups if custom_groups else spec["groups"]

        batch_id = f"batch-{uuid.uuid4().hex[:8]}"
        queued_runs: List[Dict[str, Any]] = []
        for grp in groups:
            g_name = grp["group_name"]
            for s in seed_list:
                run_id = f"run-{uuid.uuid4().hex[:8]}"
                cfg_dict = {**grp, "batch_id": batch_id, "seed": s, "ticks": ticks, "initial_population": initial_population}
                db.upsert_research_run(
                    run_id=run_id,
                    experiment_key=experiment_key,
                    experiment_title=spec["title"],
                    group_name=g_name,
                    seed=s,
                    status="queued",
                    progress=0.0,
                    ticks_total=ticks,
                    ticks_completed=0,
                    config=cfg_dict,
                )
                queued_runs.append({"run_id": run_id, "group": grp, "seed": s, "config": cfg_dict})

        with self._lock:
            self._active_jobs[batch_id] = {
                "batch_id": batch_id,
                "experiment_key": experiment_key,
                "status": "running",
                "run_ids": [r["run_id"] for r in queued_runs],
                "total_runs": len(queued_runs),
                "completed_runs": 0,
            }

        self.executor.submit(self._execute_batch, db, batch_id, spec, queued_runs, ticks, initial_population)
        return {
            "batch_id": batch_id,
            "experiment_key": experiment_key,
            "status": "running",
            "run_ids": [r["run_id"] for r in queued_runs],
            "total_runs": len(queued_runs),
        }

    def get_batch_status(self, batch_id: str, db: DatabaseManager) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._active_jobs.get(batch_id)
        if job is not None:
            runs = [db.get_run_detail(rid) for rid in job["run_ids"]]
            runs = [r for r in runs if r is not None]
            avg_prog = sum(r["progress"] for r in runs) / max(1, len(runs))
            return {**job, "progress": round(avg_prog, 3), "runs": runs}

        # Fallback: reconstruct persisted batch runs from SQLite even across server restarts
        persisted = [
            r for r in db.list_research_runs(limit=120) if (r.get("config") or {}).get("batch_id") == batch_id
        ]
        if not persisted:
            return None
        detailed = [db.get_run_detail(r["run_id"]) or r for r in persisted]
        done_count = sum(1 for r in detailed if r["status"] in ("completed", "failed", "cancelled"))
        all_done = done_count == len(detailed)
        avg_prog = sum(r["progress"] for r in detailed) / max(1, len(detailed))
        return {
            "batch_id": batch_id,
            "experiment_key": detailed[0]["experiment_key"],
            "status": "completed" if all_done else "running",
            "run_ids": [r["run_id"] for r in detailed],
            "total_runs": len(detailed),
            "completed_runs": done_count,
            "progress": round(avg_prog, 3),
            "runs": detailed,
        }

    def cancel_batch(self, batch_id: str) -> bool:
        with self._lock:
            if batch_id in self._active_jobs:
                self._cancel_flags.add(batch_id)
                self._active_jobs[batch_id]["status"] = "cancelled"
                return True
        return False

    def _execute_batch(
        self,
        db: DatabaseManager,
        batch_id: str,
        spec: Dict[str, Any],
        queued_runs: List[Dict[str, Any]],
        ticks: int,
        initial_population: int,
    ) -> None:
        exp_key = spec["key"]
        completed_runs: List[Dict[str, Any]] = []
        sample_step = max(4, ticks // 16)

        for item in queued_runs:
            if batch_id in self._cancel_flags:
                db.upsert_research_run(
                    run_id=item["run_id"],
                    experiment_key=exp_key,
                    experiment_title=spec["title"],
                    group_name=item["group"]["group_name"],
                    seed=item["seed"],
                    status="cancelled",
                    progress=0.0,
                    ticks_total=ticks,
                    ticks_completed=0,
                    config=item["config"],
                )
                continue

            run_id = item["run_id"]
            grp = item["group"]
            seed = item["seed"]
            try:
                cfg = SimulationConfig(
                    world_id=run_id,
                    name=f"{exp_key}-{grp['group_name']}-s{seed}",
                    seed=seed,
                    width=40,
                    height=40,
                    preset="planetary_continents",
                    initial_population=initial_population,
                    scarcity_factor=float(grp.get("scarcity_factor", 1.0)),
                    mutation_scale=float(grp.get("mutation_scale", 1.0)),
                    learning_enabled=bool(grp.get("learning_enabled", True)),
                    communication_enabled=bool(grp.get("communication_enabled", True)),
                    construction_enabled=bool(grp.get("construction_enabled", True)),
                    social_learning_enabled=bool(grp.get("social_learning_enabled", True)),
                    enable_hazards=bool(grp.get("enable_hazards", True)),
                    policy_mode=str(grp.get("policy_mode", "ppo_sparse")),
                    self_model_mode=str(grp.get("self_model_mode", "adaptive")),
                    metacognition_mode=str(grp.get("metacognition_mode", "active_control")),
                    emotion_enabled=bool(grp.get("emotion_enabled", True)),
                    emotional_contagion=bool(grp.get("emotional_contagion", False)),
                    environment_volatility=float(grp.get("environment_volatility", 0.0)),
                    deception_enabled=bool(grp.get("deception_enabled", True)),
                    cultural_transmission=bool(grp.get("cultural_transmission", True)),
                )
                world = SimulationWorld(cfg)
                db.upsert_research_run(
                    run_id=run_id,
                    experiment_key=exp_key,
                    experiment_title=spec["title"],
                    group_name=grp["group_name"],
                    seed=seed,
                    status="running",
                    progress=0.05,
                    ticks_total=ticks,
                    ticks_completed=0,
                    config=item["config"],
                )

                metric_rows: List[Dict[str, Any]] = []
                org_snaps: List[Dict[str, Any]] = []
                min_pop_observed = initial_population
                crash_tick: Optional[int] = None
                recovery_tick: Optional[int] = None

                # Execute in chunks to publish real progress & inject volatility cycles cleanly
                chunk = max(5, min(10, ticks // 6))
                done_t = 0
                while done_t < ticks:
                    if batch_id in self._cancel_flags:
                        break
                    step_n = min(chunk, ticks - done_t)
                    # Optional volatility shock cycling
                    if cfg.environment_volatility > 0.25 and done_t > 0 and (done_t % 18 == 0 or done_t == ticks // 3):
                        shock_mag = cfg.environment_volatility
                        world.env.resources["food"] *= max(0.35, 1.0 - 0.45 * shock_mag)
                        world.env.climate.rainfall = min(1.0, world.env.climate.rainfall + 0.25 * shock_mag)
                        world.env.climate.global_temp = float(
                            np.clip(world.env.climate.global_temp + (0.22 if (done_t // 18) % 2 == 0 else -0.22) * shock_mag, 0.15, 0.92)
                        )
                    world.step(step_n)
                    done_t += step_n

                    tick_m = _extract_tick_metrics(world, initial_population)
                    if tick_m["population"] < min_pop_observed:
                        min_pop_observed = tick_m["population"]
                        if crash_tick is None and min_pop_observed < initial_population * 0.75:
                            crash_tick = done_t
                    elif crash_tick is not None and recovery_tick is None and tick_m["population"] >= initial_population * 0.85:
                        recovery_tick = done_t

                    metric_rows.append(
                        {
                            "metric_id": f"{run_id}-t{done_t}",
                            "run_id": run_id,
                            "experiment_key": exp_key,
                            "group_name": grp["group_name"],
                            "tick": done_t,
                            "metrics": tick_m,
                        }
                    )

                    # Capture sample organism Actual vs Perceived states for 3D & inspector plots
                    for o in world.living_organisms()[:4]:
                        org_snaps.append(
                            {
                                "snap_id": f"{run_id}-{o.organism_id}-t{done_t}",
                                "run_id": run_id,
                                "organism_id": o.organism_id,
                                "tick": done_t,
                                "actual_state": o.self_model.actual_state,
                                "perceived_state": o.self_model.perceived_state,
                                "emotion_vad": o.emotions.vad_dict(),
                                "metacog": {
                                    "confidence": round(o.metacognition.last_confidence, 4),
                                    "brier": round(o.metacognition.brier_score(), 4),
                                    "ece": round(o.metacognition.ece_and_bins()[0], 4),
                                    "self_error": round(o.self_model.last_self_error, 4),
                                },
                            }
                        )

                    # Commit lightweight progress checkpoint mid-run and at end (avoids frequent SQLite flushes)
                    if done_t == ticks or abs(done_t - ticks // 2) <= step_n:
                        db.upsert_research_run(
                            run_id=run_id,
                            experiment_key=exp_key,
                            experiment_title=spec["title"],
                            group_name=grp["group_name"],
                            seed=seed,
                            status="running",
                            progress=min(0.95, done_t / max(1, ticks)),
                            ticks_total=ticks,
                            ticks_completed=done_t,
                            config=item["config"],
                        )

                final_metrics = _extract_tick_metrics(world, initial_population)
                final_metrics["recovery_time_t"] = float(
                    (recovery_tick - crash_tick) if (crash_tick is not None and recovery_tick is not None) else (ticks - (crash_tick or ticks))
                )
                inv_audit = verify_simulation_invariants(world)
                summary_payload = {
                    "final_metrics": final_metrics,
                    "invariants_passed": inv_audit["all_passed"],
                    "reliability_bins": (
                        world.living_organisms()[0].metacognition.ece_and_bins()[1] if world.living_organisms() else []
                    ),
                }

                db.save_research_metrics_batch(metric_rows)
                db.save_organism_state_snapshots(org_snaps)
                db.upsert_research_run(
                    run_id=run_id,
                    experiment_key=exp_key,
                    experiment_title=spec["title"],
                    group_name=grp["group_name"],
                    seed=seed,
                    status="completed",
                    progress=1.0,
                    ticks_total=ticks,
                    ticks_completed=done_t,
                    config=item["config"],
                    summary=summary_payload,
                    completed=True,
                )
                completed_runs.append(
                    {
                        "run_id": run_id,
                        "group_name": grp["group_name"],
                        "seed": seed,
                        "metrics": final_metrics,
                        "trajectory": metric_rows,
                        "invariants_passed": inv_audit["all_passed"],
                    }
                )
                del world
                gc.collect()
            except Exception as exc:
                db.upsert_research_run(
                    run_id=run_id,
                    experiment_key=exp_key,
                    experiment_title=spec["title"],
                    group_name=grp["group_name"],
                    seed=seed,
                    status="failed",
                    progress=1.0,
                    ticks_total=ticks,
                    ticks_completed=0,
                    config=item["config"],
                    summary={"error": str(exc)},
                    completed=True,
                )

            with self._lock:
                if batch_id in self._active_jobs:
                    self._active_jobs[batch_id]["completed_runs"] += 1

        # After all runs complete, automatically run StatisticalAnalysis & Discovery updates
        if completed_runs:
            try:
                analysis = analyze_experiment_runs(spec, completed_runs)
                with self._lock:
                    if batch_id in self._active_jobs:
                        self._active_jobs[batch_id]["analysis"] = analysis
            except Exception:
                pass

        with self._lock:
            if batch_id in self._active_jobs and self._active_jobs[batch_id]["status"] != "cancelled":
                self._active_jobs[batch_id]["status"] = "completed"


EXPERIMENT_RUNNER = ExperimentRunnerManager()
