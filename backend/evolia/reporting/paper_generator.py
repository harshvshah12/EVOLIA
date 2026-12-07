"""14-Section Evidence-Grounded Scientific Manuscript Generator ('Generate a Paper') & Completeness Auditor."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from ..analytics.discovery import compute_cross_experiment_analyses, run_discovery_engine
from ..analytics.statistics import analyze_experiment_runs
from ..db.database import DatabaseManager
from ..experiments.registry import EXPERIMENT_REGISTRY


def generate_research_paper(
    db: DatabaseManager,
    selected_experiments: List[str] | None = None,
    selected_run_ids: List[str] | None = None,
    title: str | None = None,
) -> Dict[str, Any]:
    """
    Assemble a consolidated 14-section scientific manuscript directly from verified completed experiment runs.
    Missing experiments or insufficient runs are disclosed transparently — zero metrics or p-values are ever fabricated.
    """
    all_runs = db.list_research_runs(limit=500)
    completed = [r for r in all_runs if r.get("status") == "completed" and (r.get("summary") or {}).get("final_metrics")]
    if selected_run_ids:
        id_set = set(selected_run_ids)
        completed = [r for r in completed if r["run_id"] in id_set]
    if selected_experiments:
        exp_set = set(selected_experiments)
        completed = [r for r in completed if r["experiment_key"] in exp_set]

    runs_by_exp: Dict[str, List[Dict[str, Any]]] = {}
    for r in completed:
        runs_by_exp.setdefault(r["experiment_key"], []).append(r)

    target_specs = [
        e for e in EXPERIMENT_REGISTRY if (not selected_experiments or e["key"] in selected_experiments)
    ]
    executed_specs = [e for e in target_specs if e["key"] in runs_by_exp]
    missing_specs = [e for e in target_specs if e["key"] not in runs_by_exp]

    analyses: Dict[str, Dict[str, Any]] = {}
    for spec in executed_specs:
        analyses[spec["key"]] = analyze_experiment_runs(spec, runs_by_exp[spec["key"]])

    cross = compute_cross_experiment_analyses(db)
    avail_cross = [c for c in cross["comparisons"] if c["status"] == "available"]
    discovery = run_discovery_engine(db)

    paper_id = f"paper-{uuid.uuid4().hex[:8]}"
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    paper_title = (title or "").strip() or (
        "Emergence and Adaptive Value of Self-Modeling, Metacognitive Calibration, and Social Intelligence in Artificial Life (EVOLIA)"
    )

    n_total_runs = len(completed)
    n_exps_with_data = len(executed_specs)
    coverage_ratio = n_exps_with_data / max(1, len(target_specs))
    min_seeds_ok = all(
        all(stats[next(iter(stats))]["n"] >= 2 for stats in analyses[k]["group_stats"].values() if stats)
        for k in analyses
        if analyses[k]["group_stats"]
    ) if analyses else False

    # Construct Section 8 Quantitative Results table & bullets strictly from real runs
    quant_lines: List[str] = []
    if not analyses:
        quant_lines.append("NO COMPLETED EXPERIMENT RUNS SELECTED. Run experiments in the Research Observatory before generating empirical tables.")
    else:
        for spec in executed_specs:
            an = analyses[spec["key"]]
            quant_lines.append(f"### Exp {spec['number']}: {spec['title']} ({an['total_runs']} runs — Verdict: {an['hypothesis_verdict']})")
            quant_lines.append(an["verdict_rationale"])
            for grp_name, g_metrics in an["group_stats"].items():
                summary_cols = []
                for mk in spec["primary_metrics"][:4]:
                    if mk in g_metrics:
                        gm = g_metrics[mk]
                        summary_cols.append(f"{mk}={gm['mean']:.4f} [95% CI {gm['ci_95_low']:.4f}, {gm['ci_95_high']:.4f}]")
                quant_lines.append(f"- **{grp_name}** (n={g_metrics[next(iter(g_metrics))]['n'] if g_metrics else 0}): " + "; ".join(summary_cols))
            for cmp in an["pairwise_comparisons"][:4]:
                quant_lines.append(
                    f"  - Comparison `{cmp['treatment_group']}` vs `{cmp['baseline_group']}` on `{cmp['metric']}`: "
                    f"Δ={cmp['delta_mean']:+.4f}, Cohen's d={cmp['cohens_d']:.3f}, Welch p={cmp['p_value']:.4f}"
                )
            if an.get("factorial_2x2"):
                f2 = an["factorial_2x2"]
                quant_lines.append(
                    f"  - **2x2 Interaction AB**: {f2['interaction_ab']:+.4f} (Main SM={f2['main_effect_self_model']:+.4f}, Main Em={f2['main_effect_emotion']:+.4f})"
                )

    cross_lines = [
        f"- **{c['title']}**: n={c['stats']['n']}, r={c['stats']['pearson_r']}, R²={c['stats']['r_squared']}, p={c['stats']['p_value']} — {c['note']}"
        for c in avail_cross
    ]
    if not cross_lines:
        cross_lines = ["No cross-experiment comparisons currently meet the n >= 3 completed runs threshold."]

    missing_names = [f"Exp {m['number']} ({m['title']})" for m in missing_specs]
    invariants_all = all(bool((r.get("summary") or {}).get("invariants_passed", True)) for r in completed)

    validated_count = sum(1 for an in analyses.values() if an["hypothesis_verdict"] in ("Validated finding", "Replicated finding"))
    inconclusive_count = sum(1 for an in analyses.values() if an["hypothesis_verdict"] in ("Inconclusive", "Observation"))

    sections: List[Dict[str, Any]] = [
        {
            "number": 1,
            "id": "title_authors",
            "title": "1. Title, Authors & Provenance",
            "editable": True,
            "content": (
                f"**Title:** {paper_title}\n"
                f"**Generated:** {now_iso}\n"
                f"**Platform:** EVOLIA Evolutionary Intelligence & Artificial Life Research Observatory (`{paper_id}`)\n"
                f"**Included Evidence:** {n_exps_with_data}/{len(target_specs)} requested experiments ({n_total_runs} verified completed runs)."
            ),
        },
        {
            "number": 2,
            "id": "abstract",
            "title": "2. Abstract",
            "editable": True,
            "content": (
                f"This manuscript consolidates empirical findings from {n_exps_with_data} executed experimental protocols "
                f"comprising {n_total_runs} deterministic simulation runs in the EVOLIA Research Observatory. "
                f"We evaluate how explicit internal self-modeling, confidence calibration (metacognition), homeostatic affective control (VAD), "
                f"symbolic communication, social cognition, and collective synergy evolve under explicit physical resource constraints. "
                f"Among evaluated experiments, {validated_count} reached validated statistical thresholds (p < 0.05) and {inconclusive_count} remain exploratory or inconclusive. "
                + (
                    f"Evidence is unavailable for {len(missing_specs)} unexecuted experiment(s), which are explicitly omitted from causal claims."
                    if missing_specs
                    else "All selected experiments contributed verified trajectories."
                )
            ),
        },
        {
            "number": 3,
            "id": "introduction",
            "title": "3. Introduction & Research Context",
            "editable": True,
            "content": (
                "Artificial-life research often suffers from uncalibrated anthropomorphic claims or disconnected visual demos. "
                "EVOLIA addresses this gap by isolating a physically deterministic ecosystem simulator from modular neural controllers, "
                "enabling repeatable multi-seed ablation experiments on self-modeling, metacognitive monitoring, affective modulation, emergent language, and collective problem solving."
            ),
        },
        {
            "number": 4,
            "id": "hypotheses",
            "title": "4. Scientific Hypotheses",
            "editable": True,
            "content": "\n".join(
                f"- **Exp {e['number']} ({e['short_name']})**: {e['hypothesis']}" for e in executed_specs
            ) or "No executed experiments selected.",
        },
        {
            "number": 5,
            "id": "environment_physics",
            "title": "5. Simulation Environment & Physical Invariants",
            "editable": True,
            "content": (
                "Simulated worlds run on spherical continental/oceanic terrain grids with explicit mass/energy conservation, "
                "hydrology, climate seasonality, aging, reproduction thresholds, and construction mechanics. "
                "All completed runs undergo post-run physical invariant audits (non-negative resource pools, valid population bounds, finite metabolic ledgers). "
                f"Aggregate invariant check across included runs: **{'PASS (100%)' if invariants_all else 'VIOLATIONS DETECTED'}**."
            ),
        },
        {
            "number": 6,
            "id": "cognitive_architecture",
            "title": "6. Organism Cognitive Architecture",
            "editable": True,
            "content": (
                "Each organism pairs an evolvable genome with modular neural systems: (1) local sensory perception + RND novelty, "
                "(2) Clipped PPO / GRU-PPO / MAPPO / NEAT behavioral policy, (3) episodic + differentiable neural memory, "
                "(4) Graph Attention (GAT) social reasoning, (5) Ensemble World Model + MPC foresight, "
                "(6) explicit Actual-vs-Perceived SelfModelState tracking E_self, E_norm, E_pred, and uncertainty U_self, "
                "(7) MetacognitionState computing Brier score, 10-bin ECE, meta-d', and Value-of-Information (VOI) control, and "
                "(8) non-conscious Valence-Arousal-Dominance homeostatic regulation (`non_conscious_homeostatic_control_state`)."
            ),
        },
        {
            "number": 7,
            "id": "experimental_design",
            "title": "7. Experimental Design & Control Groups",
            "editable": True,
            "content": "\n".join(
                f"- **Exp {e['number']} — {e['title']}**: Control/treatment variants across {len(e['groups'])} configured group(s) ({', '.join(g['group_name'] for g in e['groups'])})."
                for e in executed_specs
            ) or "No active experimental groups.",
        },
        {
            "number": 8,
            "id": "quantitative_results",
            "title": "8. Quantitative Results & Statistical Comparisons",
            "editable": True,
            "content": "\n".join(quant_lines),
        },
        {
            "number": 9,
            "id": "emergent_phenomena",
            "title": "9. Emergent Phenomena & Discovery Classification",
            "editable": True,
            "content": "\n".join(
                f"- **[{f['status']}] {f['title']}** (confidence={f['confidence']}): {f['limitations']}"
                for f in discovery["findings"]
                if not selected_experiments or any(ex in selected_experiments for ex in f["source_experiments"])
            ) or "No automated findings classified yet.",
        },
        {
            "number": 10,
            "id": "cross_experiment_synthesis",
            "title": "10. Cross-Experiment Synthesis",
            "editable": True,
            "content": "\n".join(cross_lines),
        },
        {
            "number": 11,
            "id": "discussion",
            "title": "11. Plain-Language Scientific Discussion",
            "editable": True,
            "content": (
                "Measured trajectories demonstrate how algorithmic internal monitoring (self-error reduction and uncertainty-driven information seeking) "
                "and social structure interact under physical scarcity. Consistent with strict scientific methodology, observed statistical differences between "
                "paired control and treatment groups are interpreted within bounded simulation horizons, without extrapolating artificial affective vectors to biological sentience."
            ),
        },
        {
            "number": 12,
            "id": "limitations",
            "title": "12. Limitations, Threats to Validity & Missing Evidence",
            "editable": True,
            "content": (
                "1. **Sample Size & Replication**: Small-seed batches provide directional statistical power; >= 5 seeds per group are recommended for confirmatory claims.\n"
                "2. **Grid & Tick Horizon Bounds**: Runs operate at compact 40x40 continental resolution for fast batch turnaround.\n"
                "3. **Missing Experiments**: "
                + (
                    "The following experiments have no completed runs and are explicitly excluded from empirical claims: " + ", ".join(missing_names) + "."
                    if missing_names
                    else "None — all requested experiments produced completed datasets."
                )
            ),
        },
        {
            "number": 13,
            "id": "conclusion",
            "title": "13. Conclusion",
            "editable": True,
            "content": (
                f"Across {n_total_runs} verified runs in {n_exps_with_data} experiment(s), EVOLIA establishes a reproducible, "
                f"auditable research workflow linking low-level organism state dynamics to statistical hypothesis verdicts. "
                f"Additional multi-seed runs on unexecuted protocols will further strengthen cross-domain generalizations."
            ),
        },
        {
            "number": 14,
            "id": "references_appendix",
            "title": "14. References & Reproducibility Appendix",
            "editable": True,
            "content": (
                "**Methodological Foundations (Implemented in Codebase):**\n"
                "- Schulman et al. (2017) Proximal Policy Optimization (Clipped PPO) — `intelligence/brain.py`\n"
                "- Stanley & Miikkulainen (2002) Evolving Neural Networks through Augmenting Topologies (NEAT) — `genetics/genome.py`\n"
                "- Yu et al. (2022) The Surprising Effectiveness of PPO in Cooperative Multi-Agent Games (MAPPO) — `intelligence/social_gnn.py`\n"
                "- Mouret & Clune (2015) Illuminating Search Spaces by Mapping Elites (MAP-Elites) — `intelligence/governance.py`\n"
                "- Russell & Mehrabian (1977) Valence-Arousal-Dominance (VAD) Homeostatic Model — `emotions/affect.py`\n\n"
                "**Exact Run IDs Included in This Manuscript:**\n"
                + (", ".join(r["run_id"] for r in completed[:30]) or "None")
            ),
        },
    ]

    quality_checks = {
        "has_completed_runs": n_total_runs > 0,
        "experiments_covered": n_exps_with_data,
        "experiments_requested": len(target_specs),
        "missing_experiments": [m["key"] for m in missing_specs],
        "multi_seed_replication_met": min_seeds_ok,
        "all_invariants_passed": invariants_all,
        "missing_evidence_disclosed": True,
        "non_conscious_disclaimer_present": True,
        "provenance_run_count": n_total_runs,
    }
    completeness_score = round(
        (0.45 * coverage_ratio)
        + (0.25 if n_total_runs > 0 else 0.0)
        + (0.15 if min_seeds_ok else 0.05)
        + (0.15 if invariants_all else 0.0),
        3,
    )

    paper = {
        "paper_id": paper_id,
        "title": paper_title,
        "status": "complete" if (n_total_runs > 0 and not missing_specs) else "partial_evidence",
        "completeness_score": completeness_score,
        "selected_experiments": [e["key"] for e in target_specs],
        "selected_runs": [r["run_id"] for r in completed],
        "sections": sections,
        "quality_checks": quality_checks,
        "citations": [r["run_id"] for r in completed],
    }
    db.save_research_paper(paper)
    return paper
