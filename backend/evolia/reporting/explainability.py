"""5-Layer Human-Readable Explainability Generator Strictly Grounded in Experiment Data."""
from __future__ import annotations

from typing import Any, Dict, List


def build_five_layer_explainability(spec: Dict[str, Any], analysis: Dict[str, Any], runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Generate the PRD 5-layer explainability structure from real run metrics:
      1. Plain-language summary
      2. Biological / cognitive analogy (with explicit non-conscious computational framing)
      3. Observed behavioral mechanisms & evidence
      4. Quantitative statistical evidence (95% CIs, Cohen's d, p-values)
      5. Limitations, assumptions & reproducibility notes
    """
    n_runs = len(runs)
    groups = list(analysis.get("group_stats", {}).keys())
    verdict = analysis.get("hypothesis_verdict", "Inconclusive")
    rationale = analysis.get("verdict_rationale", "")
    pairwise = analysis.get("pairwise_comparisons", [])

    if n_runs == 0:
        return {
            "experiment_key": spec["key"],
            "status": "no_data",
            "layers": [
                {
                    "layer": 1,
                    "title": "Plain-Language Summary",
                    "body": f"Experiment '{spec['title']}' is configured to test: {spec['scientific_question']} No simulation runs have been completed yet, so no empirical outcome can be reported.",
                },
                {
                    "layer": 2,
                    "title": "Computational & Biological Context",
                    "body": f"Hypothesis: {spec['hypothesis']} Note: All affective, self-modeling, and metacognitive signals in EVOLIA are mathematical control variables and do not imply human consciousness.",
                },
                {
                    "layer": 3,
                    "title": "Observable Behavioral Mechanisms",
                    "body": "Run at least 2 seeds across control and treatment groups in the Live Experiment tab to collect behavioral trajectories.",
                },
                {
                    "layer": 4,
                    "title": "Statistical Evidence",
                    "body": "Unavailable — 0 completed runs.",
                },
                {
                    "layer": 5,
                    "title": "Limitations & Assumptions",
                    "body": spec.get("limitations_note", "Bounded grid resolution and finite tick horizon."),
                },
            ],
        }

    top_cmp = max(pairwise, key=lambda c: abs(c["cohens_d"])) if pairwise else None
    stat_lines: List[str] = []
    for c in pairwise[:6]:
        stat_lines.append(
            f"- **{c['metric']}** ({c['treatment_group']} vs {c['baseline_group']}): "
            f"{c['treatment_mean']:.4f} vs {c['baseline_mean']:.4f} (Δ={c['delta_mean']:+.4f}, Cohen's d={c['cohens_d']:.3f}, p={c['p_value']:.4f})"
        )
    if analysis.get("factorial_2x2"):
        f2 = analysis["factorial_2x2"]
        stat_lines.append(
            f"- **2x2 Factorial Interaction**: Main SM={f2['main_effect_self_model']:+.4f}, "
            f"Main Emotion={f2['main_effect_emotion']:+.4f}, Interaction AB={f2['interaction_ab']:+.4f}"
        )

    l1 = (
        f"Across {n_runs} executed run(s) spanning {len(groups)} experimental group(s), "
        f"evidence for '{spec['title']}' is currently classified as **{verdict}**. {rationale}"
    )
    l2 = (
        f"In natural ecosystems, organisms adapt under energy budgets and environmental uncertainty. "
        f"EVOLIA tests {spec['short_name']} purely as measurable algorithmic feedback loops within the simulation engine, "
        f"preserving the non-conscious control boundary (`non_conscious_homeostatic_control_state`)."
    )
    l3_details = (
        f"The treatment condition '{top_cmp['treatment_group']}' shifted '{top_cmp['metric']}' by {top_cmp['delta_mean']:+.4f} "
        f"relative to '{top_cmp['baseline_group']}'."
        if top_cmp
        else f"Single condition '{groups[0] if groups else 'default'}' recorded baseline trajectories across {n_runs} run(s)."
    )
    l4 = "\n".join(stat_lines) if stat_lines else "Run at least 2 distinct comparison groups to obtain effect sizes and p-values."
    l5 = (
        f"{spec.get('limitations_note', '')} Multi-seed runs control stochastic drift, yet finite tick horizons "
        f"and single-world presets constrain broad generalization without cross-experiment replication."
    )

    return {
        "experiment_key": spec["key"],
        "status": "grounded",
        "layers": [
            {"layer": 1, "title": "Plain-Language Summary", "body": l1},
            {"layer": 2, "title": "Biological & Computational Context", "body": l2},
            {"layer": 3, "title": "Observable Behavioral Evidence", "body": l3_details},
            {"layer": 4, "title": "Statistical Evidence", "body": l4},
            {"layer": 5, "title": "Limitations & Assumptions", "body": l5},
        ],
    }
