"""Statistical Analysis Engine: Exact Student-t Welch Tests, Pooled Cohen's d, Holm-Bonferroni FDR, 2x2 Factorial Inference, and Cohort Survival."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction evaluation for regularized incomplete beta I_x(a, b) (Lentz method)."""
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b) in [0, 1]."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return max(0.0, min(1.0, bt * _betacf(a, b, x) / a))
    return max(0.0, min(1.0, 1.0 - bt * _betacf(b, a, 1.0 - x) / b))


def student_t_p_value(t_abs: float, df: float) -> float:
    """Exact two-sided Student's t-distribution p-value for |t| >= 0 and df > 0."""
    if df <= 0.0 or math.isnan(t_abs) or math.isnan(df):
        return 1.0
    if t_abs <= 0.0:
        return 1.0
    if math.isinf(t_abs):
        return 0.0
    if df > 1e6:
        return max(0.0, min(1.0, math.erfc(t_abs / math.sqrt(2.0))))
    x = df / (df + t_abs * t_abs)
    return max(0.0, min(1.0, _betainc(0.5 * df, 0.5, x)))


def _t_crit_95(df: float) -> float:
    """Exact two-sided 95% critical t-value for arbitrary positive degrees of freedom."""
    if df <= 0.5:
        return 12.7062
    if df > 1e5:
        return 1.95996
    lo, hi = 1.9, 65.0
    for _ in range(48):
        mid = 0.5 * (lo + hi)
        if student_t_p_value(mid, df) > 0.05:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def welch_t_test(a: np.ndarray, b: np.ndarray) -> Dict[str, float]:
    """Welch's unequal-variance t-test with Welch-Satterthwaite df and exact Student-t p-value."""
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return {"t_stat": 0.0, "df": 0.0, "p_value": 1.0}
    va = float(a.var(ddof=1))
    vb = float(b.var(ddof=1))
    diff = float(a.mean() - b.mean())
    se_a = va / na
    se_b = vb / nb
    se2 = se_a + se_b
    if se2 <= 1e-18:
        if abs(diff) <= 1e-12:
            return {"t_stat": 0.0, "df": float(na + nb - 2), "p_value": 1.0}
        # Zero variance within both samples with distinct deterministic means
        df_det = float(na + nb - 2)
        t_det = math.copysign(1e6, diff)
        return {"t_stat": round(t_det, 4), "df": round(df_det, 2), "p_value": 1e-6}
    se = math.sqrt(se2)
    t_stat = diff / se
    denom = (se_a * se_a) / max(1, na - 1) + (se_b * se_b) / max(1, nb - 1)
    df = (se2 * se2 / denom) if denom > 1e-18 else float(na + nb - 2)
    p = student_t_p_value(abs(t_stat), df)
    return {
        "t_stat": round(float(t_stat), 4),
        "df": round(float(df), 3),
        "p_value": float(round(max(1e-6, min(1.0, p)), 6)),
    }


def welch_p_value(a: np.ndarray, b: np.ndarray) -> float:
    return welch_t_test(a, b)["p_value"]


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    """Pooled-variance standardized mean difference for potentially unequal group sizes."""
    na, nb = len(a), len(b)
    if na == 0 or nb == 0 or (na + nb) <= 2:
        return 0.0
    va = float(a.var(ddof=1)) if na > 1 else 0.0
    vb = float(b.var(ddof=1)) if nb > 1 else 0.0
    pooled_var = ((na - 1) * va + (nb - 1) * vb) / max(1, na + nb - 2)
    pooled = math.sqrt(max(0.0, pooled_var))
    if pooled <= 1e-9:
        diff = float(a.mean() - b.mean())
        if abs(diff) <= 1e-9:
            return 0.0
        return round(math.copysign(4.0, diff), 4)
    return round(float((a.mean() - b.mean()) / pooled), 4)


def hedges_g_and_ci(a: np.ndarray, b: np.ndarray) -> Tuple[float, float, float]:
    """Small-sample unbiased Hedges' g and approximate 95% confidence interval."""
    na, nb = len(a), len(b)
    d = cohens_d(a, b)
    df = na + nb - 2
    if df <= 1 or na < 2 or nb < 2:
        return d, d, d
    j = 1.0 - (3.0 / max(1.0, 4.0 * df - 1.0))
    g = d * j
    se_g = math.sqrt((na + nb) / (na * nb) + (g * g) / max(1.0, 2.0 * (na + nb)))
    return round(g, 4), round(g - 1.96 * se_g, 4), round(g + 1.96 * se_g, 4)


def apply_multiple_testing_correction(comparisons: List[Dict[str, Any]]) -> None:
    """Apply Holm-Bonferroni FWER and Benjamini-Hochberg FDR adjustments in-place."""
    m = len(comparisons)
    if m == 0:
        return
    indexed = sorted(enumerate(comparisons), key=lambda kv: kv[1]["p_value"])
    # Holm-Bonferroni step-down
    running_max = 0.0
    for rank, (orig_idx, item) in enumerate(indexed):
        adj = min(1.0, item["p_value"] * (m - rank))
        running_max = max(running_max, adj)
        comparisons[orig_idx]["p_adjusted_holm"] = round(float(running_max), 6)

    # Benjamini-Hochberg step-up
    running_min = 1.0
    for rank in range(m - 1, -1, -1):
        orig_idx, item = indexed[rank]
        adj = min(1.0, item["p_value"] * m / (rank + 1))
        running_min = min(running_min, adj)
        comparisons[orig_idx]["p_adjusted_fdr"] = round(float(running_min), 6)


def pearson_and_ols(x: List[float], y: List[float]) -> Dict[str, Any]:
    """Compute Pearson correlation, OLS regression, and exact Student-t p-value (df = n - 2)."""
    if len(x) < 3 or len(y) < 3 or len(x) != len(y):
        return {"n": len(x), "pearson_r": None, "r_squared": None, "slope": None, "intercept": None, "p_value": None, "df": 0}
    xa = np.array(x, dtype=np.float64)
    ya = np.array(y, dtype=np.float64)
    if float(xa.std()) < 1e-12 or float(ya.std()) < 1e-12:
        return {"n": len(x), "pearson_r": 0.0, "r_squared": 0.0, "slope": 0.0, "intercept": float(ya.mean()), "p_value": 1.0, "df": len(x) - 2}
    r = float(np.clip(np.corrcoef(xa, ya)[0, 1], -0.99999999, 0.99999999))
    slope, intercept = np.polyfit(xa, ya, 1)
    n = len(xa)
    df = max(1, n - 2)
    denom = math.sqrt(max(1e-12, 1.0 - r * r))
    t_stat = abs(r) * math.sqrt(df) / denom
    p_val = round(float(max(1e-6, min(1.0, student_t_p_value(t_stat, float(df))))), 6)
    return {
        "n": n,
        "df": df,
        "t_stat": round(float(t_stat), 4),
        "pearson_r": round(r, 4),
        "r_squared": round(r * r, 4),
        "slope": round(float(slope), 4),
        "intercept": round(float(intercept), 4),
        "p_value": p_val,
    }


def _deduplicate_runs_by_seed(runs: List[Dict[str, Any]]) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, int]]:
    """
    Exclude failed/cancelled/incomplete runs and deduplicate repeated (group_name, seed) runs
    so identical seeds cannot artificially inflate independent sample size n.
    Returns (deduped_by_group, raw_count_by_group).
    """
    by_group_seed: Dict[str, Dict[int, Dict[str, Any]]] = {}
    raw_counts: Dict[str, int] = {}
    for r in runs:
        status = r.get("status", "completed")
        if status != "completed":
            continue
        m = r.get("metrics") or (r.get("summary") or {}).get("final_metrics") or {}
        if not m:
            continue
        g = str(r.get("group_name", "Default"))
        raw_counts[g] = raw_counts.get(g, 0) + 1
        seed = int(r.get("seed", 0))
        by_group_seed.setdefault(g, {})[seed] = {**r, "_final": m}
    deduped = {g: list(smap.values()) for g, smap in by_group_seed.items()}
    return deduped, raw_counts


def analyze_experiment_runs(spec: Dict[str, Any], runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute unique-seed descriptive statistics, 95% t-CIs, exact Welch tests, Holm-adjusted p-values, 2x2 interaction inference, and survival curves."""
    by_group, raw_counts = _deduplicate_runs_by_seed(runs)
    evidence_tier = spec.get("evidence_tier", "exploratory_workspace")

    if not by_group:
        return {
            "experiment_key": spec["key"],
            "evidence_tier": evidence_tier,
            "status": "insufficient_data",
            "total_runs": 0,
            "unique_seed_groups": {},
            "group_stats": {},
            "pairwise_comparisons": [],
            "factorial_2x2": None,
            "survival_curves": [],
            "hypothesis_verdict": "Inconclusive",
            "verdict_rationale": "No completed experiment runs available for statistical evaluation.",
        }

    metrics_to_eval = list(spec.get("primary_metrics", [])) or ["avg_fitness", "survival_rate", "avg_intelligence"]
    for extra in (
        "avg_fitness",
        "cohort_survival_rate",
        "population_ratio",
        "survival_rate",
        "avg_intelligence",
        "inventions",
        "structures",
        "qd_coverage",
    ):
        if extra not in metrics_to_eval:
            metrics_to_eval.append(extra)

    group_stats: Dict[str, Dict[str, Any]] = {}
    group_arrays: Dict[str, Dict[str, np.ndarray]] = {}
    unique_seed_counts: Dict[str, int] = {g: len(grs) for g, grs in by_group.items()}

    # If collective_task_score exists across multiple groups, normalize collective_gain_gc strictly
    # against the empirical baseline group mean P_baseline rather than a hardcoded constant.
    g_list_tmp = list(by_group.keys())
    if g_list_tmp:
        base_scores = [
            float(gr["_final"]["collective_task_score"])
            for gr in by_group[g_list_tmp[0]]
            if gr["_final"].get("collective_task_score") is not None
        ]
        if base_scores:
            base_mean = float(np.mean(base_scores))
            for gr_list in by_group.values():
                for gr in gr_list:
                    cts = gr["_final"].get("collective_task_score")
                    if cts is not None:
                        gr["_final"] = {**gr["_final"], "collective_gain_gc": round(float(cts) - base_mean, 4)}

    for g_name, g_runs in by_group.items():
        group_stats[g_name] = {}
        group_arrays[g_name] = {}
        for mk in metrics_to_eval:
            vals: List[float] = []
            for gr in g_runs:
                raw_val = gr["_final"].get(mk)
                if raw_val is None:
                    continue
                try:
                    fval = float(raw_val)
                    if not (math.isnan(fval) or math.isinf(fval)):
                        vals.append(fval)
                except (TypeError, ValueError):
                    continue
            if not vals:
                continue
            n_metric = len(vals)
            arr = np.array(vals, dtype=np.float64)
            group_arrays[g_name][mk] = arr
            mean = float(arr.mean())
            std = float(arr.std(ddof=1)) if n_metric > 1 else 0.0
            se = std / math.sqrt(max(1, n_metric))
            t_val = _t_crit_95(n_metric - 1) if n_metric > 1 else 0.0
            half_ci = t_val * se
            q25, med, q75 = np.percentile(arr, [25, 50, 75])
            group_stats[g_name][mk] = {
                "mean": round(mean, 4),
                "std": round(std, 4),
                "se": round(se, 4),
                "median": round(float(med), 4),
                "iqr": round(float(q75 - q25), 4),
                "ci_95_low": round(mean - half_ci, 4) if n_metric > 1 else None,
                "ci_95_high": round(mean + half_ci, 4) if n_metric > 1 else None,
                "n": n_metric,
                "n_unique_seeds": len(g_runs),
                "n_raw_runs": raw_counts.get(g_name, len(g_runs)),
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
                hg, g_lo, g_hi = hedges_g_and_ci(a, b)
                wt = welch_t_test(a, b)
                pairwise.append(
                    {
                        "metric": mk,
                        "treatment_group": target_g,
                        "baseline_group": baseline_g,
                        "n_treatment": len(a),
                        "n_baseline": len(b),
                        "treatment_mean": round(float(a.mean()), 4),
                        "baseline_mean": round(float(b.mean()), 4),
                        "delta_mean": round(float(a.mean() - b.mean()), 4),
                        "cohens_d": d_val,
                        "hedges_g": hg,
                        "hedges_g_ci_low": g_lo,
                        "hedges_g_ci_high": g_hi,
                        "t_stat": wt["t_stat"],
                        "welch_df": wt["df"],
                        "p_value": wt["p_value"],
                        "p_adjusted_holm": wt["p_value"],
                        "p_adjusted_fdr": wt["p_value"],
                        "significant_raw_05": bool(wt["p_value"] < 0.05 and len(a) >= 2 and len(b) >= 2),
                        "significant_05": False,  # populated after Holm adjustment
                    }
                )

    apply_multiple_testing_correction(pairwise)
    for cmp_item in pairwise:
        cmp_item["significant_05"] = bool(
            cmp_item["p_adjusted_holm"] < 0.05 and cmp_item["n_treatment"] >= 2 and cmp_item["n_baseline"] >= 2
        )

    # 2x2 Factorial ANOVA contrast inference (for Exp 5 Emotion & Self-Model)
    factorial_2x2 = None
    if len(group_names) == 4 and ("SM-" in group_names[0] or "exp05" in spec["key"]):
        cells = [group_arrays[g].get("avg_fitness", np.array([], dtype=np.float64)) for g in group_names]
        if all(len(c) > 0 for c in cells):
            y00, y10, y01, y11 = [float(c.mean()) for c in cells]
            main_sm = 0.5 * ((y10 - y00) + (y11 - y01))
            main_em = 0.5 * ((y01 - y00) + (y11 - y10))
            interaction_ab = (y11 - y10) - (y01 - y00)

            var_terms = [float(c.var(ddof=1)) / len(c) if len(c) > 1 else 0.0 for c in cells]
            se2_int = sum(var_terms)
            se_int = math.sqrt(max(0.0, se2_int))
            se_main = 0.5 * se_int
            denom_df = sum((vt * vt) / max(1, len(c) - 1) for vt, c in zip(var_terms, cells) if len(c) > 1)
            df_int = (se2_int * se2_int / denom_df) if denom_df > 1e-18 else float(sum(len(c) - 1 for c in cells))

            t_int = (interaction_ab / se_int) if se_int > 1e-12 else 0.0
            p_int = student_t_p_value(abs(t_int), df_int) if all(len(c) >= 2 for c in cells) else 1.0
            t_sm = (main_sm / se_main) if se_main > 1e-12 else 0.0
            p_sm = student_t_p_value(abs(t_sm), df_int) if all(len(c) >= 2 for c in cells) else 1.0
            t_em = (main_em / se_main) if se_main > 1e-12 else 0.0
            p_em = student_t_p_value(abs(t_em), df_int) if all(len(c) >= 2 for c in cells) else 1.0
            ci_half = (_t_crit_95(df_int) * se_int) if all(len(c) >= 2 for c in cells) else None

            factorial_2x2 = {
                "y_00_sm_off_em_off": round(y00, 4),
                "y_10_sm_on_em_off": round(y10, 4),
                "y_01_sm_off_em_on": round(y01, 4),
                "y_11_sm_on_em_on": round(y11, 4),
                "main_effect_self_model": round(main_sm, 4),
                "main_effect_self_model_p": round(p_sm, 6),
                "main_effect_emotion": round(main_em, 4),
                "main_effect_emotion_p": round(p_em, 6),
                "interaction_ab": round(interaction_ab, 4),
                "interaction_se": round(se_int, 4),
                "interaction_df": round(df_int, 2),
                "interaction_t": round(t_int, 4),
                "interaction_p": round(p_int, 6),
                "interaction_ci_low": round(interaction_ab - ci_half, 4) if ci_half is not None else None,
                "interaction_ci_high": round(interaction_ab + ci_half, 4) if ci_half is not None else None,
            }

    # Build Trajectory survival curve per group (prefer genuine cohort_survival_rate)
    survival_curves: List[Dict[str, Any]] = []
    for g_name, g_runs in by_group.items():
        tick_buckets: Dict[int, List[float]] = {}
        basis = "cohort_survival_rate"
        for r in g_runs:
            traj = r.get("trajectory", [])
            for pt in traj:
                t = int(pt.get("tick", 0))
                m_pt = pt.get("metrics") or pt
                if "cohort_survival_rate" in m_pt and m_pt["cohort_survival_rate"] is not None:
                    val = float(m_pt["cohort_survival_rate"])
                else:
                    basis = "population_ratio_legacy"
                    val = min(1.0, float(m_pt.get("survival_rate", 1.0)))
                tick_buckets.setdefault(t, []).append(max(0.0, min(1.0, val)))
        if tick_buckets:
            points = [
                {"tick": t, "survival_prob": round(float(np.mean(vs)), 4)}
                for t, vs in sorted(tick_buckets.items())
            ]
            survival_curves.append({"group_name": g_name, "basis": basis, "points": points})

    # Three-tier strict verdict classifier (never overclaims confirmatory significance for exploratory or n < 3)
    total_unique_runs = sum(len(v) for v in by_group.values())
    total_raw_runs = sum(raw_counts.values())
    sig_holm_hits = [c for c in pairwise if abs(c["cohens_d"]) >= 0.5 and c["p_adjusted_holm"] < 0.05]
    sig_raw_hits = [c for c in pairwise if abs(c["cohens_d"]) >= 0.5 and c["p_value"] < 0.05]
    min_group_seeds = min((len(v) for v in by_group.values()), default=0)

    if len(group_names) < 2:
        verdict = "Inconclusive"
        rationale = "Single group executed; at least two experimental groups are required for comparative inference."
    elif min_group_seeds < 2:
        verdict = "Observation"
        rationale = (
            f"Single-seed exploratory observation (n_unique={total_unique_runs}); "
            "requires >= 3 unique independent seeds per group for confirmatory hypothesis testing."
        )
    elif min_group_seeds < 3:
        if sig_raw_hits:
            top = max(sig_raw_hits, key=lambda c: abs(c["cohens_d"]))
            verdict = "Exploratory finding"
            rationale = (
                f"Low-N exploratory difference on '{top['metric']}' ({top['treatment_group']} vs {top['baseline_group']}: "
                f"d={top['cohens_d']}, p_raw={top['p_value']}, p_holm={top['p_adjusted_holm']}); "
                f"requires >= 3 unique seeds/group to qualify for confirmatory status (current min={min_group_seeds})."
            )
        else:
            verdict = "Observation"
            rationale = f"Insufficient replication for confirmatory inference (min unique seeds/group={min_group_seeds} < 3)."
    elif sig_holm_hits:
        top = max(sig_holm_hits, key=lambda c: abs(c["cohens_d"]))
        if evidence_tier == "confirmatory":
            verdict = "Replicated finding" if min_group_seeds >= 5 else "Validated finding"
        else:
            verdict = "Exploratory finding"
        rationale = (
            f"Holm-adjusted difference on '{top['metric']}' ({top['treatment_group']} vs {top['baseline_group']}): "
            f"Δ={top['delta_mean']:+.4f}, Cohen's d={top['cohens_d']}, t({top['welch_df']})={top['t_stat']}, "
            f"p_raw={top['p_value']}, p_holm={top['p_adjusted_holm']} across n_unique={min_group_seeds}/group "
            f"[tier={evidence_tier}]."
        )
    elif sig_raw_hits:
        top = max(sig_raw_hits, key=lambda c: abs(c["cohens_d"]))
        verdict = "Exploratory finding"
        rationale = (
            f"Nominal unadjusted signal on '{top['metric']}' (d={top['cohens_d']}, p_raw={top['p_value']}) "
            f"did not survive Holm-Bonferroni correction (p_holm={top['p_adjusted_holm']})."
        )
    else:
        max_d = max(pairwise, key=lambda c: abs(c["cohens_d"]))
        verdict = "Inconclusive"
        rationale = (
            f"No primary metric survived significance testing across n_unique={min_group_seeds} seeds/group "
            f"(largest effect on '{max_d['metric']}': d={max_d['cohens_d']}, p_raw={max_d['p_value']}, p_holm={max_d['p_adjusted_holm']})."
        )

    return {
        "experiment_key": spec["key"],
        "evidence_tier": evidence_tier,
        "status": "completed",
        "total_runs": total_unique_runs,
        "total_raw_runs": total_raw_runs,
        "unique_seed_groups": unique_seed_counts,
        "group_stats": group_stats,
        "pairwise_comparisons": pairwise,
        "factorial_2x2": factorial_2x2,
        "survival_curves": survival_curves,
        "hypothesis_verdict": verdict,
        "verdict_rationale": rationale,
    }
