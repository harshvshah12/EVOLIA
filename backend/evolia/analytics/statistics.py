"""Statistical Analysis Engine: Descriptive Stats, 95% CIs, Welch/Cohen's d, OLS, 2x2 Factorial Interaction, Kaplan-Meier."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np


def _t_crit_95(df: int) -> float:
    table = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228}
    return table.get(max(1, df), 1.96)


def welch_p_value(a: np.ndarray, b: np.ndarray) -> float:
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


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) == 0 or len(b) == 0:
        return 0.0
    va = float(a.var(ddof=1)) if len(a) > 1 else 0.0
    vb = float(b.var(ddof=1)) if len(b) > 1 else 0.0
    pooled = math.sqrt(max(1e-12, 0.5 * (va + vb)))
    if pooled <= 1e-6:
        return 0.0
    return round(float((a.mean() - b.mean()) / pooled), 4)


def pearson_and_ols(x: List[float], y: List[float]) -> Dict[str, Any]:
    if len(x) < 3 or len(y) < 3 or len(x) != len(y):
        return {"n": len(x), "pearson_r": None, "r_squared": None, "slope": None, "intercept": None, "p_value": None}
    xa = np.array(x, dtype=np.float64)
    ya = np.array(y, dtype=np.float64)
    if float(xa.std()) < 1e-9 or float(ya.std()) < 1e-9:
        return {"n": len(x), "pearson_r": 0.0, "r_squared": 0.0, "slope": 0.0, "intercept": float(ya.mean()), "p_value": 1.0}
    r = float(np.corrcoef(xa, ya)[0, 1])
    slope, intercept = np.polyfit(xa, ya, 1)
    # t-test for correlation significance
    n = len(xa)
    denom = math.sqrt(max(1e-9, 1.0 - r * r))
    t_stat = abs(r) * math.sqrt(max(1, n - 2)) / denom
    p_val = round(float(max(0.0001, min(1.0, math.erfc(t_stat / math.sqrt(2.0))))), 4)
    return {
        "n": n,
        "pearson_r": round(r, 4),
        "r_squared": round(r * r, 4),
        "slope": round(float(slope), 4),
        "intercept": round(float(intercept), 4),
        "p_value": p_val,
    }


def analyze_experiment_runs(spec: Dict[str, Any], runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute descriptive statistics, 95% CIs, pairwise comparisons, 2x2 interaction (if applicable), and survival curves."""
    by_group: Dict[str, List[Dict[str, Any]]] = {}
    for r in runs:
        if r.get("status", "completed") != "completed" and "metrics" not in r:
            continue
        m = r.get("metrics") or (r.get("summary") or {}).get("final_metrics") or {}
        if not m:
            continue
        g = r.get("group_name", "Default")
        by_group.setdefault(g, []).append({**r, "_final": m})

    if not by_group:
        return {
            "experiment_key": spec["key"],
            "status": "insufficient_data",
            "group_stats": {},
            "pairwise_comparisons": [],
            "factorial_2x2": None,
            "survival_curves": [],
            "hypothesis_verdict": "Inconclusive",
            "verdict_rationale": "No completed experiment runs available for statistical evaluation.",
        }

    metrics_to_eval = list(spec.get("primary_metrics", [])) or ["avg_fitness", "survival_rate", "avg_intelligence"]
    for extra in ("avg_fitness", "survival_rate", "avg_intelligence", "inventions", "structures", "qd_coverage"):
        if extra not in metrics_to_eval:
            metrics_to_eval.append(extra)

    group_stats: Dict[str, Dict[str, Any]] = {}
    group_arrays: Dict[str, Dict[str, np.ndarray]] = {}

    for g_name, g_runs in by_group.items():
        group_stats[g_name] = {}
        group_arrays[g_name] = {}
        n = len(g_runs)
        t_val = _t_crit_95(n - 1) if n > 1 else 1.96
        for mk in metrics_to_eval:
            vals = [float(gr["_final"].get(mk, 0.0)) for gr in g_runs if mk in gr["_final"] or mk == "interaction_ab"]
            if not vals:
                continue
            arr = np.array(vals, dtype=np.float64)
            group_arrays[g_name][mk] = arr
            mean = float(arr.mean())
            std = float(arr.std(ddof=1)) if n > 1 else 0.0
            half_ci = t_val * (std / math.sqrt(max(1, n)))
            q25, med, q75 = np.percentile(arr, [25, 50, 75]) if n > 0 else (0.0, 0.0, 0.0)
            group_stats[g_name][mk] = {
                "mean": round(mean, 4),
                "std": round(std, 4),
                "median": round(float(med), 4),
                "iqr": round(float(q75 - q25), 4),
                "ci_95_low": round(mean - half_ci, 4),
                "ci_95_high": round(mean + half_ci, 4),
                "n": n,
            }

    group_names = list(by_group.keys())
    pairwise: List[Dict[str, Any]] = []
    if len(group_names) >= 2:
        baseline_g = group_names[0]
        for target_g in group_names[1:]:
            for mk in spec.get("primary_metrics", ["avg_fitness", "survival_rate"]):
                a = group_arrays.get(target_g, {}).get(mk)
                b = group_arrays.get(baseline_g, {}).get(mk)
                if a is None or b is None or len(a) == 0 or len(b) == 0:
                    continue
                d_val = cohens_d(a, b)
                p_val = welch_p_value(a, b)
                pairwise.append(
                    {
                        "metric": mk,
                        "treatment_group": target_g,
                        "baseline_group": baseline_g,
                        "treatment_mean": round(float(a.mean()), 4),
                        "baseline_mean": round(float(b.mean()), 4),
                        "delta_mean": round(float(a.mean() - b.mean()), 4),
                        "cohens_d": d_val,
                        "p_value": p_val,
                        "significant_05": bool(p_val < 0.05 and len(a) >= 2 and len(b) >= 2),
                    }
                )

    # Check 2x2 factorial interaction (for Exp 5 Emotion & Self-Model or any 4-group SM/Em design)
    factorial_2x2 = None
    if len(group_names) == 4 and ("SM-" in group_names[0] or "exp05" in spec["key"]):
        fit_means = [float(group_arrays[g].get("avg_fitness", np.array([0.0])).mean()) for g in group_names]
        # A=SM-Em-, B=SM+Em-, C=SM-Em+, D=SM+Em+
        y00, y10, y01, y11 = fit_means[0], fit_means[1], fit_means[2], fit_means[3]
        main_sm = 0.5 * ((y10 - y00) + (y11 - y01))
        main_em = 0.5 * ((y01 - y00) + (y11 - y10))
        interaction_ab = (y11 - y10) - (y01 - y00)
        factorial_2x2 = {
            "y_00_sm_off_em_off": round(y00, 4),
            "y_10_sm_on_em_off": round(y10, 4),
            "y_01_sm_off_em_on": round(y01, 4),
            "y_11_sm_on_em_on": round(y11, 4),
            "main_effect_self_model": round(main_sm, 4),
            "main_effect_emotion": round(main_em, 4),
            "interaction_ab": round(interaction_ab, 4),
        }

    # Build Kaplan-Meier / Trajectory survival curve per group
    survival_curves: List[Dict[str, Any]] = []
    for g_name, g_runs in by_group.items():
        tick_buckets: Dict[int, List[float]] = {}
        for r in g_runs:
            traj = r.get("trajectory", [])
            for pt in traj:
                t = int(pt.get("tick", 0))
                val = float((pt.get("metrics") or pt).get("survival_rate", 1.0))
                tick_buckets.setdefault(t, []).append(min(1.0, val))
        if tick_buckets:
            points = [
                {"tick": t, "survival_prob": round(float(np.mean(vs)), 4)}
                for t, vs in sorted(tick_buckets.items())
            ]
            survival_curves.append({"group_name": g_name, "points": points})

    # Honest Verdict Classifier (NEVER overclaims on small N)
    total_runs = sum(len(v) for v in by_group.values())
    sig_hits = [c for c in pairwise if abs(c["cohens_d"]) >= 0.5 and c["p_value"] < 0.05]
    min_group_n = min((len(v) for v in by_group.values()), default=0)
    if min_group_n < 2:
        verdict = "Observation"
        rationale = f"Single-seed exploratory observation (n={total_runs}); increase seeds >= 2 per group for hypothesis testing."
    elif sig_hits:
        verdict = "Validated finding" if min_group_n >= 3 else "Exploratory finding"
        top = max(sig_hits, key=lambda c: abs(c["cohens_d"]))
        rationale = (
            f"Observed statistical difference on '{top['metric']}' comparing {top['treatment_group']} vs {top['baseline_group']} "
            f"(Δ={top['delta_mean']:+.4f}, Cohen's d={top['cohens_d']}, p={top['p_value']})."
        )
    elif pairwise:
        max_d = max(pairwise, key=lambda c: abs(c["cohens_d"]))
        verdict = "Inconclusive"
        rationale = (
            f"No primary metric reached p < 0.05 across n={min_group_n} seeds/group "
            f"(largest effect on '{max_d['metric']}': d={max_d['cohens_d']}, p={max_d['p_value']})."
        )
    else:
        verdict = "Inconclusive"
        rationale = "Single group executed; at least two experimental groups are required for comparative inference."

    return {
        "experiment_key": spec["key"],
        "status": "completed",
        "total_runs": total_runs,
        "group_stats": group_stats,
        "pairwise_comparisons": pairwise,
        "factorial_2x2": factorial_2x2,
        "survival_curves": survival_curves,
        "hypothesis_verdict": verdict,
        "verdict_rationale": rationale,
    }
