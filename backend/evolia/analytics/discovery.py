"""Cross-Experiment Analysis (12 Specified Pairs) & Emergence Discovery Engine (7-Status Knowledge Graph)."""
from __future__ import annotations

import math
import uuid
from typing import Any, Dict, List, Optional

from ..db.database import DatabaseManager
from ..experiments.registry import EXPERIMENT_REGISTRY
from ..reporting.equations import EXPERIMENT_FORMULAS
from ..reporting.explainability import DOMAIN_MECHANISM_DEEP_DIVE
from .statistics import analyze_experiment_runs, apply_multiple_testing_correction, pearson_and_ols

CROSS_COMPARISON_SPECS: List[Dict[str, Any]] = [
    {
        "id": "cx01_self_model_survival",
        "title": "Self-Modeling Error vs Survival Rate",
        "experiments": ["exp01_self_modeling", "exp17_risk_perception"],
        "x_metric": "self_error",
        "y_metric": "survival_rate",
        "x_label": "Normalized Self-Model Error (E_self)",
        "y_label": "Cohort Survival Rate",
        "expected_relation": "Negative correlation: lower self-estimation error associates with higher survival.",
    },
    {
        "id": "cx02_self_model_emotion",
        "title": "Self-Modeling vs Affective Valence Stability",
        "experiments": ["exp01_self_modeling", "exp05_emotion_affect"],
        "x_metric": "self_error",
        "y_metric": "valence_mean",
        "x_label": "Self-Model Error (E_self)",
        "y_label": "Mean Affective Valence",
        "expected_relation": "Accurate internal self-models coincide with higher regulated affective valence.",
    },
    {
        "id": "cx03_metacog_risk",
        "title": "Metacognition (ECE) vs Hazard Mortality",
        "experiments": ["exp02_metacognition", "exp17_risk_perception"],
        "x_metric": "ece",
        "y_metric": "hazard_mortality_rate",
        "x_label": "Expected Calibration Error (ECE)",
        "y_label": "Hazard Mortality Rate",
        "expected_relation": "Better confidence calibration (lower ECE) associates with reduced lethal hazard exposure.",
    },
    {
        "id": "cx04_intelligence_metabolic",
        "title": "Cognitive Complexity vs Metabolic Cost",
        "experiments": ["exp03_intelligence_complexity"],
        "x_metric": "brain_energy_cost",
        "y_metric": "avg_intelligence",
        "x_label": "Brain Metabolic Cost (E_brain)",
        "y_label": "Measured Intelligence Index",
        "expected_relation": "Higher neural capacity elevates intelligence while incurring energetic cost tradeoffs.",
    },
    {
        "id": "cx05_memory_volatility",
        "title": "Memory Utilization vs Environmental Volatility",
        "experiments": ["exp04_memory_learning", "exp14_ecosystem_resilience"],
        "x_metric": "environment_volatility",
        "y_metric": "memory_utilization",
        "x_label": "Environmental Volatility",
        "y_label": "Episodic Memory Utilization",
        "expected_relation": "Volatile regimes pressure experiential retention and rapid adaptation.",
    },
    {
        "id": "cx06_comms_cooperation",
        "title": "Emergent Mutual Information I(S;E) vs Cooperation",
        "experiments": ["exp06_emergent_language", "exp07_cooperation_tradeoff"],
        "x_metric": "mutual_information_ise",
        "y_metric": "cooperation_ratio",
        "x_label": "Signal Mutual Information I(S;E) bits",
        "y_label": "Cooperation Ratio",
        "expected_relation": "Grounded symbolic communication supports higher cooperative ratios.",
    },
    {
        "id": "cx07_tom_trust",
        "title": "False-Belief Asymmetry vs Interpersonal Trust",
        "experiments": ["exp08_theory_of_mind", "exp11_deception_honesty"],
        "x_metric": "false_belief_asymmetry",
        "y_metric": "avg_trust",
        "x_label": "False-Belief Prediction Asymmetry",
        "y_label": "Mean Social Trust",
        "expected_relation": "Lower peer-prediction discrepancy supports stable trust.",
    },
    {
        "id": "cx08_personality_niche",
        "title": "Behavioral Diversity vs Role Specialization",
        "experiments": ["exp09_personality_identity", "exp16_division_of_labor"],
        "x_metric": "behavioral_diversity",
        "y_metric": "role_specialization_entropy",
        "x_label": "Behavioral Diversity",
        "y_label": "Role Specialization Entropy",
        "expected_relation": "Behavioral variance fosters structured division of labor across roles.",
    },
    {
        "id": "cx09_culture_inventions",
        "title": "QD Behavioral Coverage vs Cumulative Inventions",
        "experiments": ["exp10_cultural_evolution", "exp15_exploration_curiosity"],
        "x_metric": "qd_coverage",
        "y_metric": "inventions",
        "x_label": "MAP-Elites QD Coverage",
        "y_label": "Cumulative Inventions",
        "expected_relation": "Broader exploratory coverage and social transmission accelerate invention counts.",
    },
    {
        "id": "cx10_diversity_resilience",
        "title": "Shannon Biodiversity H' vs Ecosystem Survival",
        "experiments": ["exp13_biodiversity_coevolution", "exp14_ecosystem_resilience"],
        "x_metric": "shannon_h",
        "y_metric": "survival_rate",
        "x_label": "Shannon Diversity Index (H')",
        "y_label": "Ecosystem Survival Rate",
        "expected_relation": "Richer species biodiversity buffers ecological shocks.",
    },
    {
        "id": "cx11_roles_surplus",
        "title": "Role Specialization vs Collective Synergy",
        "experiments": ["exp16_division_of_labor", "exp18_collective_intelligence"],
        "x_metric": "role_specialization_entropy",
        "y_metric": "collective_gain_gc",
        "x_label": "Role Specialization Entropy",
        "y_label": "Collective Gain (G_c)",
        "expected_relation": "Specialized division of labor lifts collective problem-solving synergy.",
    },
    {
        "id": "cx12_collective_trade",
        "title": "Cooperation Ratio vs Collective Gain G_c",
        "experiments": ["exp07_cooperation_tradeoff", "exp18_collective_intelligence"],
        "x_metric": "cooperation_ratio",
        "y_metric": "collective_gain_gc",
        "x_label": "Cooperation Ratio",
        "y_label": "Collective Intelligence Synergy (G_c)",
        "expected_relation": "Sustained cooperation amplifies group performance beyond isolated baselines.",
    },
]


def _filter_completed_runs(
    db: DatabaseManager,
    allowed_run_ids: Optional[set[str]] = None,
    allowed_experiments: Optional[set[str]] = None,
) -> List[Dict[str, Any]]:
    all_runs = db.list_research_runs(limit=600)
    out = []
    for r in all_runs:
        if r.get("status") != "completed":
            continue
        if not (r.get("summary") or {}).get("final_metrics"):
            continue
        if allowed_run_ids is not None and r["run_id"] not in allowed_run_ids:
            continue
        if allowed_experiments is not None and r["experiment_key"] not in allowed_experiments:
            continue
        out.append(r)
    return out


def compute_cross_experiment_analyses(
    db: DatabaseManager,
    allowed_run_ids: Optional[set[str]] = None,
    allowed_experiments: Optional[set[str]] = None,
) -> Dict[str, Any]:
    completed = _filter_completed_runs(db, allowed_run_ids=allowed_run_ids, allowed_experiments=allowed_experiments)
    runs_by_exp: Dict[str, List[Dict[str, Any]]] = {}
    for r in completed:
        runs_by_exp.setdefault(r["experiment_key"], []).append(r)

    comparisons: List[Dict[str, Any]] = []
    available_indices: List[int] = []
    for spec in CROSS_COMPARISON_SPECS:
        needed = spec["experiments"]
        missing = [e for e in needed if e not in runs_by_exp]
        # Require at least 1 run from EACH required experiment before claiming a cross-experiment bridge
        matched_runs: List[Dict[str, Any]] = []
        for e in needed:
            matched_runs.extend(runs_by_exp.get(e, []))

        valid_triples = []
        for r in matched_runs:
            fm = r["summary"]["final_metrics"]
            xv = fm.get(spec["x_metric"])
            yv = fm.get(spec["y_metric"])
            if xv is None or yv is None:
                continue
            try:
                xf, yf = float(xv), float(yv)
                if math.isfinite(xf) and math.isfinite(yf):
                    valid_triples.append((r, xf, yf))
            except (TypeError, ValueError):
                continue

        if missing or len(valid_triples) < 3:
            comparisons.append(
                {
                    **spec,
                    "status": "insufficient_data",
                    "evidence_type": "cross_correlation",
                    "missing_experiments": missing,
                    "runs_count": len(valid_triples),
                    "stats": None,
                    "scatter": [],
                    "note": (
                        f"Insufficient matched data ({len(valid_triples)} valid points; missing: {', '.join(missing) or 'none'}). "
                        f"Complete all required experiments without null metrics to compute observational fit."
                    ),
                }
            )
            continue

        xs = [t[1] for t in valid_triples]
        ys = [t[2] for t in valid_triples]
        reg = pearson_and_ols(xs, ys)
        scatter = [
            {
                "run_id": r["run_id"],
                "experiment_key": r["experiment_key"],
                "group_name": r["group_name"],
                "seed": r.get("seed"),
                "x": round(x, 4),
                "y": round(y, 4),
            }
            for r, x, y in valid_triples
        ]
        r_val = reg.get("pearson_r")
        p_val = reg.get("p_value")
        interpretation = (
            f"Observational cross-experiment correlation across n={reg['n']} non-null runs: "
            f"Pearson r={r_val}, R²={reg['r_squared']} (t({reg.get('df')})={reg.get('t_stat')}, p_raw={p_val}). "
            f"Observational association only — does not establish causal necessity outside randomized ablation."
        )
        available_indices.append(len(comparisons))
        comparisons.append(
            {
                **spec,
                "status": "available",
                "evidence_type": "cross_correlation",
                "missing_experiments": missing,
                "runs_count": len(valid_triples),
                "stats": reg,
                "scatter": scatter,
                "assumptions": "Linearity, independent seeded runs, homogeneous measurement scaling across matched experiments.",
                "falsification_test": f"Direct paired perturbation holding {spec['experiments'][0]} covariates constant while varying {spec['x_metric']}.",
                "note": interpretation,
            }
        )

    # Multiple-comparison adjustment across available cross-experiment correlations
    avail_p_rows = [
        {"idx": i, "p_value": comparisons[i]["stats"]["p_value"]}
        for i in available_indices
        if comparisons[i].get("stats") and comparisons[i]["stats"].get("p_value") is not None
    ]
    if avail_p_rows:
        apply_multiple_testing_correction(avail_p_rows)
        for item in avail_p_rows:
            st = comparisons[item["idx"]]["stats"]
            st["p_adjusted_holm"] = item["p_adjusted_holm"]
            st["p_adjusted_fdr"] = item["p_adjusted_fdr"]

    return {
        "total_completed_runs": len(completed),
        "experiments_with_data": sorted(list(runs_by_exp.keys())),
        "comparisons": comparisons,
    }


def run_discovery_engine(
    db: DatabaseManager,
    allowed_run_ids: Optional[set[str]] = None,
    allowed_experiments: Optional[set[str]] = None,
    persist_findings: bool = True,
) -> Dict[str, Any]:
    """Synthesize evidence-scoped findings across selected completed runs & build the Exploratory Evidence Map."""
    completed = _filter_completed_runs(db, allowed_run_ids=allowed_run_ids, allowed_experiments=allowed_experiments)
    runs_by_exp: Dict[str, List[Dict[str, Any]]] = {}
    for r in completed:
        runs_by_exp.setdefault(r["experiment_key"], []).append(r)

    findings: List[Dict[str, Any]] = []
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    exp_map = {e["key"]: e for e in EXPERIMENT_REGISTRY}

    # Add experiment nodes
    for exp_key, exp_runs in runs_by_exp.items():
        spec = exp_map.get(exp_key)
        if not spec:
            continue
        analysis = analyze_experiment_runs(spec, exp_runs)
        verdict = analysis["hypothesis_verdict"]
        top_cmp = max(analysis["pairwise_comparisons"], key=lambda c: abs(c["cohens_d"])) if analysis["pairwise_comparisons"] else None

        # Promote finding status strictly from evidence tier + Holm-adjusted significance + unique seeds
        min_seeds = min((len({r["seed"] for r in exp_runs if r["group_name"] == g}) for g in analysis["group_stats"]), default=0)
        tier = spec.get("evidence_tier", "exploratory_workspace")
        if verdict == "Replicated finding" and tier == "confirmatory" and min_seeds >= 5:
            status = "Replicated finding"
            conf = "high"
        elif verdict == "Validated finding" and tier == "confirmatory" and min_seeds >= 3:
            status = "Validated finding"
            conf = "moderate-high"
        elif verdict == "Exploratory finding":
            status = "Exploratory finding"
            conf = "moderate"
        elif verdict == "Observation":
            status = "Observation"
            conf = "low"
        else:
            status = "Inconclusive"
            conf = "low"

        finding_id = f"find-{exp_key}"
        f_obj = {
            "finding_id": finding_id,
            "title": f"{spec['short_name']}: {status}",
            "status": status,
            "evidence_tier": tier,
            "domain": spec["domain"],
            "hypothesis": spec["hypothesis"],
            "effect_size": top_cmp["cohens_d"] if top_cmp else None,
            "p_value": top_cmp["p_value"] if top_cmp else None,
            "p_adjusted_holm": top_cmp["p_adjusted_holm"] if top_cmp else None,
            "min_unique_seeds": min_seeds,
            "confidence": conf,
            "evidence_runs": [r["run_id"] for r in exp_runs],
            "source_experiments": [exp_key],
            "limitations": f"{analysis['verdict_rationale']} {spec['limitations_note']}",
        }
        findings.append(f_obj)
        if persist_findings:
            db.save_research_finding(f_obj)

        deep_mech = DOMAIN_MECHANISM_DEEP_DIVE.get(exp_key, {})
        formula_ltx = EXPERIMENT_FORMULAS.get(exp_key, "")
        nodes.append(
            {
                "id": exp_key,
                "label": f"Exp {spec['number']}: {spec['short_name']}",
                "kind": "experiment",
                "evidence_tier": tier,
                "domain": spec["domain"],
                "runs": len(exp_runs),
                "unique_seeds": min_seeds,
                "step_order": spec["number"] * 2 - 1,
                "formula_latex": formula_ltx,
                "reasoning": deep_mech.get("analogy", spec["scientific_question"]),
            }
        )
        nodes.append(
            {
                "id": finding_id,
                "label": f"{spec['short_name']} ({status})",
                "kind": "finding",
                "status": status,
                "evidence_tier": tier,
                "domain": spec["domain"],
                "effect_size": f_obj["effect_size"],
                "p_value": f_obj["p_value"],
                "p_adjusted_holm": f_obj["p_adjusted_holm"],
                "step_order": spec["number"] * 2,
                "formula_latex": formula_ltx,
                "reasoning": f"{deep_mech.get('mechanism', '')} | Evidence across {len(exp_runs)} run(s) (min {min_seeds} seeds/group): {analysis['verdict_rationale']}",
            }
        )
        edges.append(
            {
                "source": exp_key,
                "target": finding_id,
                "relation": status,
                "evidence_type": "direct_intervention",
                "supporting_runs": [r["run_id"] for r in exp_runs],
                "adjusted_p_value": top_cmp["p_adjusted_holm"] if top_cmp else None,
                "assumptions": f"Randomized seed control per experimental condition ({tier}).",
                "falsification_test": f"Re-run {spec['key']} with additional independent seeds and inverted control group ordering.",
                "weight": abs(f_obj["effect_size"]) if f_obj["effect_size"] is not None else 0.2,
                "step_order": spec["number"] * 2,
                "explanation": f"Intervention {spec['short_name']} across {len(exp_runs)} run(s) -> {status}: {analysis['verdict_rationale']}",
            }
        )

    # Link cross-experiment statistical bridges (STRICTLY scoped to selected runs!)
    cross = compute_cross_experiment_analyses(
        db,
        allowed_run_ids=allowed_run_ids,
        allowed_experiments=allowed_experiments,
    )
    cx_step = 40
    for cmp in cross["comparisons"]:
        if cmp["status"] == "available" and cmp["stats"] and cmp["stats"]["pearson_r"] is not None:
            r_val = cmp["stats"]["pearson_r"]
            if abs(r_val) >= 0.15 and len(cmp["experiments"]) >= 2:
                cx_step += 1
                edges.append(
                    {
                        "source": cmp["experiments"][0],
                        "target": cmp["experiments"][1],
                        "relation": f"r={r_val:+.2f} (corr)",
                        "evidence_type": "cross_correlation",
                        "supporting_runs": [s["run_id"] for s in cmp.get("scatter", [])],
                        "adjusted_p_value": cmp["stats"].get("p_adjusted_holm"),
                        "assumptions": cmp.get("assumptions", "Linear bivariate association across distinct experiment protocols."),
                        "falsification_test": cmp.get("falsification_test", "Joint factorial intervention holding cross-experiment covariates fixed."),
                        "weight": abs(r_val),
                        "step_order": cx_step,
                        "explanation": (
                            f"Observational Bridge ({cmp['title']}): Pearson r={r_val:+.4f}, R²={cmp['stats']['r_squared']:.4f}, "
                            f"p_raw={cmp['stats']['p_value']:.4f}, p_holm={cmp['stats'].get('p_adjusted_holm', cmp['stats']['p_value']):.4f} "
                            f"(n={cmp['stats']['n']}). {cmp['expected_relation']}"
                        ),
                    }
                )

    return {
        "graph_role": "exploratory_evidence_map",
        "explanatory_disclaimer": (
            "Exploratory Evidence Map: intra-experiment edges summarize protocol comparisons; "
            "cross-experiment bridges indicate observational Pearson correlation only (not causal proof)."
        ),
        "findings": findings,
        "graph": {"nodes": nodes, "edges": edges},
        "summary": {
            "total_findings": len(findings),
            "replicated": sum(1 for f in findings if f["status"] == "Replicated finding"),
            "validated": sum(1 for f in findings if f["status"] == "Validated finding"),
            "exploratory": sum(1 for f in findings if f["status"] == "Exploratory finding"),
            "inconclusive": sum(1 for f in findings if f["status"] == "Inconclusive"),
        },
    }
