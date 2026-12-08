"""Cross-Experiment Analysis (12 Specified Pairs) & Emergence Discovery Engine (7-Status Knowledge Graph)."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

from ..db.database import DatabaseManager
from ..experiments.registry import EXPERIMENT_REGISTRY
from ..reporting.equations import EXPERIMENT_FORMULAS
from ..reporting.explainability import DOMAIN_MECHANISM_DEEP_DIVE
from .statistics import analyze_experiment_runs, pearson_and_ols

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


def compute_cross_experiment_analyses(db: DatabaseManager) -> Dict[str, Any]:
    all_runs = db.list_research_runs(limit=400)
    completed = [r for r in all_runs if r.get("status") == "completed" and (r.get("summary") or {}).get("final_metrics")]
    runs_by_exp: Dict[str, List[Dict[str, Any]]] = {}
    for r in completed:
        runs_by_exp.setdefault(r["experiment_key"], []).append(r)

    comparisons: List[Dict[str, Any]] = []
    for spec in CROSS_COMPARISON_SPECS:
        needed = spec["experiments"]
        missing = [e for e in needed if e not in runs_by_exp]
        matched_runs: List[Dict[str, Any]] = []
        for e in needed:
            matched_runs.extend(runs_by_exp.get(e, []))

        if len(matched_runs) < 3:
            comparisons.append(
                {
                    **spec,
                    "status": "insufficient_data",
                    "missing_experiments": missing,
                    "runs_count": len(matched_runs),
                    "stats": None,
                    "scatter": [],
                    "note": (
                        f"Insufficient completed runs ({len(matched_runs)}/3 minimum). "
                        f"Run experiments {', '.join(missing or needed)} in Research Observatory to compute empirical fit."
                    ),
                }
            )
            continue

        xs = [float((r["summary"]["final_metrics"]).get(spec["x_metric"], 0.0)) for r in matched_runs]
        ys = [float((r["summary"]["final_metrics"]).get(spec["y_metric"], 0.0)) for r in matched_runs]
        reg = pearson_and_ols(xs, ys)
        scatter = [
            {
                "run_id": r["run_id"],
                "experiment_key": r["experiment_key"],
                "group_name": r["group_name"],
                "x": round(x, 4),
                "y": round(y, 4),
            }
            for r, x, y in zip(matched_runs, xs, ys)
        ]
        r_val = reg.get("pearson_r")
        p_val = reg.get("p_value")
        interpretation = (
            f"Across n={reg['n']} completed runs, empirical Pearson r={r_val}, R²={reg['r_squared']} (p={p_val}). "
            f"This statistical association does not prove direct causation outside randomized intervention."
        )
        comparisons.append(
            {
                **spec,
                "status": "available",
                "missing_experiments": missing,
                "runs_count": len(matched_runs),
                "stats": reg,
                "scatter": scatter,
                "note": interpretation,
            }
        )

    return {
        "total_completed_runs": len(completed),
        "experiments_with_data": sorted(list(runs_by_exp.keys())),
        "comparisons": comparisons,
    }


def run_discovery_engine(db: DatabaseManager) -> Dict[str, Any]:
    """Synthesize verified findings across all completed experiments & build the interactive Discovery Graph."""
    all_runs = db.list_research_runs(limit=400)
    completed = [r for r in all_runs if r.get("status") == "completed" and (r.get("summary") or {}).get("final_metrics")]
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

        # Promote finding status strictly according to evidence strength & replication seeds
        min_seeds = min((len({r["seed"] for r in exp_runs if r["group_name"] == g}) for g in analysis["group_stats"]), default=0)
        if verdict == "Validated finding" and min_seeds >= 5:
            status = "Replicated finding"
            conf = "high"
        elif verdict == "Validated finding":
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
            "domain": spec["domain"],
            "hypothesis": spec["hypothesis"],
            "effect_size": top_cmp["cohens_d"] if top_cmp else None,
            "p_value": top_cmp["p_value"] if top_cmp else None,
            "confidence": conf,
            "evidence_runs": [r["run_id"] for r in exp_runs],
            "source_experiments": [exp_key],
            "limitations": f"{analysis['verdict_rationale']} {spec['limitations_note']}",
        }
        findings.append(f_obj)
        db.save_research_finding(f_obj)

        deep_mech = DOMAIN_MECHANISM_DEEP_DIVE.get(exp_key, {})
        formula_ltx = EXPERIMENT_FORMULAS.get(exp_key, "")
        nodes.append(
            {
                "id": exp_key,
                "label": f"Exp {spec['number']}: {spec['short_name']}",
                "kind": "experiment",
                "domain": spec["domain"],
                "runs": len(exp_runs),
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
                "domain": spec["domain"],
                "effect_size": f_obj["effect_size"],
                "p_value": f_obj["p_value"],
                "step_order": spec["number"] * 2,
                "formula_latex": formula_ltx,
                "reasoning": f"{deep_mech.get('mechanism', '')} | Evidence across {len(exp_runs)} run(s): {analysis['verdict_rationale']}",
            }
        )
        edges.append(
            {
                "source": exp_key,
                "target": finding_id,
                "relation": status,
                "weight": abs(f_obj["effect_size"]) if f_obj["effect_size"] is not None else 0.2,
                "step_order": spec["number"] * 2,
                "explanation": f"Ablation {spec['short_name']} evaluated {len(exp_runs)} seeded runs -> {status}: {analysis['verdict_rationale']}",
            }
        )

    # Link cross-experiment statistical bridges
    cross = compute_cross_experiment_analyses(db)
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
                        "relation": f"r={r_val:+.2f}",
                        "weight": abs(r_val),
                        "step_order": cx_step,
                        "explanation": f"Cross-Experiment Bridge ({cmp['title']}): Pearson r={r_val:+.4f}, R²={cmp['stats']['r_squared']:.4f}, p={cmp['stats']['p_value']:.4f} (n={cmp['stats']['n']}). {cmp['expected_relation']}",
                    }
                )

    return {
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
