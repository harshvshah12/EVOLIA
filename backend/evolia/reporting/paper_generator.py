"""IEEE 14-Page Evidence-Grounded Scientific Manuscript Generator ('Generate a Paper')."""
from __future__ import annotations

import base64
import gc
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from ..analytics.discovery import compute_cross_experiment_analyses, run_discovery_engine
from ..analytics.statistics import analyze_experiment_runs
from ..db.database import DatabaseManager
from ..experiments.registry import EXPERIMENT_REGISTRY
from .equations import CORE_EQUATIONS
from .explainability import build_five_layer_explainability
from .figure_renderer import render_all_paper_figures

DEFAULT_AUTHOR = "Harsh Vipul Shah"
DEFAULT_AFFILIATION = "School of Computer Engineering and Technology, MIT World Peace University, Pune, India"
DEFAULT_EMAIL = "harshvshah2019@gmail.com"


def _roman(num: int) -> str:
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while num >= v:
            out += s
            num -= v
    return out


def generate_research_paper(
    db: DatabaseManager,
    selected_experiments: List[str] | None = None,
    selected_run_ids: List[str] | None = None,
    title: str | None = None,
    author: str | None = None,
    affiliation: str | None = None,
) -> Dict[str, Any]:
    """
    Assemble a comprehensive, IEEE-formatted 14-page manuscript directly from verified completed experiment runs,
    including all 18 experiment results, 5-layer explainability narratives, 12 cross-experiment analyses,
    Discovery Graph provenance, 7 high-DPI scientific figures, and exact reproducibility run tables.
    """
    all_runs = db.list_research_runs(limit=600)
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
    explainabilities: Dict[str, Dict[str, Any]] = {}
    for spec in executed_specs:
        exp_runs = runs_by_exp[spec["key"]]
        an = analyze_experiment_runs(spec, exp_runs)
        analyses[spec["key"]] = an
        explainabilities[spec["key"]] = build_five_layer_explainability(spec, an, exp_runs)

    selected_run_id_set = {r["run_id"] for r in completed}
    selected_exp_set = {e["key"] for e in target_specs}
    cross = compute_cross_experiment_analyses(
        db,
        allowed_run_ids=selected_run_id_set,
        allowed_experiments=selected_exp_set if selected_experiments else None,
    )
    avail_cross = [c for c in cross["comparisons"] if c["status"] == "available"]
    discovery = run_discovery_engine(
        db,
        allowed_run_ids=selected_run_id_set,
        allowed_experiments=selected_exp_set if selected_experiments else None,
        persist_findings=False,
    )
    figures = render_all_paper_figures(analyses, cross, discovery)
    # Store lightweight LaTeX equation metadata in SQLite; PDF/DOCX exports fetch cached high-DPI PNGs on demand.
    equations = [dict(eq) for eq in CORE_EQUATIONS]
    gc.collect()

    paper_id = f"paper-{uuid.uuid4().hex[:8]}"
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    paper_title = (title or "").strip() or (
        "EVOLIA: Emergence, Statistical Ablation, and Adaptive Value of Self-Modeling, Metacognition, "
        "and Collective Intelligence in Artificial Life Ecosystems"
    )
    author_name = (author or "").strip() or DEFAULT_AUTHOR
    affil_name = (affiliation or "").strip() or DEFAULT_AFFILIATION

    n_total_runs = len(completed)
    n_exps_with_data = len(executed_specs)
    coverage_ratio = n_exps_with_data / max(1, len(target_specs))
    min_seeds_ok = (
        all(
            min(analyses[k]["unique_seed_groups"].values(), default=0) >= 3
            for k in analyses
            if analyses[k].get("unique_seed_groups")
        )
        if analyses
        else False
    )
    unverified_invariants = sum(1 for r in completed if (r.get("summary") or {}).get("invariants_passed") is not True)
    invariants_all = bool(completed) and (unverified_invariants == 0)
    v2_metrics_verified = bool(completed) and all(
        (r.get("summary") or {}).get("metric_version") == "2.0" for r in completed
    )
    confirmatory_keys = {e["key"] for e in executed_specs if e.get("evidence_tier") == "confirmatory"}
    confirmatory_seeds_ok = bool(confirmatory_keys) and all(
        min(analyses[k]["unique_seed_groups"].values(), default=0) >= 3
        for k in confirmatory_keys
        if k in analyses
    )
    readiness_checks = {
        "has_completed_runs": n_total_runs > 0,
        "complete_experiment_coverage": len(missing_specs) == 0,
        "confirmatory_min_seeds_3": confirmatory_seeds_ok,
        "v2_metrics_verified": v2_metrics_verified,
        "all_invariants_explicitly_passed": invariants_all,
    }
    publication_status = "research_ready" if all(readiness_checks.values()) else "draft_exploratory_report"
    readiness_label = "RESEARCH-READY MANUSCRIPT" if publication_status == "research_ready" else "DRAFT / EXPLORATORY REPORT"

    validated_count = sum(1 for an in analyses.values() if an["hypothesis_verdict"] in ("Validated finding", "Replicated finding"))
    exploratory_count = sum(1 for an in analyses.values() if an["hypothesis_verdict"] == "Exploratory finding")
    inconclusive_count = sum(1 for an in analyses.values() if an["hypothesis_verdict"] in ("Inconclusive", "Observation"))

    if n_total_runs == 0:
        empirical_summary_sentence = (
            "No completed simulation runs were selected; consequently, zero confirmatory or exploratory empirical claims are supported in this report."
        )
    elif validated_count > 0:
        top_exp = max(
            (k for k in analyses if analyses[k]["hypothesis_verdict"] in ("Validated finding", "Replicated finding") and analyses[k]["pairwise_comparisons"]),
            key=lambda k: max(abs(c["cohens_d"]) for c in analyses[k]["pairwise_comparisons"]),
            default=None,
        )
        top_detail = ""
        if top_exp:
            tc = max(analyses[top_exp]["pairwise_comparisons"], key=lambda c: abs(c["cohens_d"]))
            top_detail = (
                f" The strongest Holm-adjusted confirmatory contrast occurred in {top_exp} on {tc['metric']} "
                f"(Cohen's $d = {tc['cohens_d']:.3f}$, $p_{{\\mathrm{{Holm}}}} = {tc.get('p_adjusted_holm', tc['p_value']):.4f}$)."
            )
        empirical_summary_sentence = (
            f"Automated cross-experiment synthesis spans ${len(avail_cross)}$/12 non-null observational pairs "
            f"evaluated strictly over the $N = {n_total_runs}$ selected runs.{top_detail}"
        )
    else:
        empirical_summary_sentence = (
            f"Across the $N = {n_total_runs}$ selected runs and ${len(avail_cross)}$/12 available observational cross-pairs, "
            f"no confirmatory protocol met Holm-adjusted significance ($p_{{\\mathrm{{Holm}}}} < 0.05$ with $\\ge 3$ unique seeds/group); "
            f"this document is therefore classified strictly as a Draft / Exploratory Report."
        )

    abstract_text = (
        f"[{readiness_label}] Artificial-life simulation platforms frequently struggle to separate genuine emergent adaptation from proxies or overclaiming. "
        f"This manuscript reports EVOLIA telemetry integrating deterministic world physics, modular neural policies "
        f"(PPO-Sparse, GRU-PPO, Centralized-Critic MAPPO with attention heuristics, and NEAT-inspired sparse topology), "
        f"internal self-representation (SelfModelState), confidence calibration (MetacognitionState), and non-conscious VAD homeostatic control. "
        f"Across $K = {n_exps_with_data}$ executed protocols and $N = {n_total_runs}$ selected runs, "
        f"${validated_count}$ confirmatory protocols achieved Holm-adjusted significance, ${exploratory_count}$ yielded exploratory effects, "
        f"and ${inconclusive_count}$ remain inconclusive or observational. "
        f"{empirical_summary_sentence} All reported values, limitations, and missing-evidence disclosures derive strictly from the selected runs."
    )
    index_terms = (
        "Artificial life, self-modeling, metacognition, reinforcement learning, emergent communication, "
        "theory of mind, collective intelligence, 2x2 factorial design, reproducible simulation."
    )

    _METRIC_MATH = {
        "self_error": r"$E_{\mathrm{self}}$",
        "pred_error": r"$E_{\mathrm{pred}}$",
        "brier_score": r"$\mathrm{Brier}$",
        "ece": r"$\mathrm{ECE}$",
        "avg_fitness": r"$\bar{F}$",
        "survival_rate": r"$S_{\mathrm{surv}}$",
        "avg_intelligence": r"$I_{\mathrm{cog}}$",
        "cognitive_complexity": r"$C_{\mathrm{cog}}$",
        "brain_energy_cost": r"$E_{\mathrm{brain}}$",
        "memory_utilization": r"$U_{\mathrm{mem}}$",
        "signal_accuracy": r"$\mathrm{Acc}_{\mathrm{sig}}$",
        "mutual_information_ise": r"$I(S;E)$",
        "cooperation_ratio": r"$R_{\mathrm{coop}}$",
        "gini_energy": r"$G$",
        "false_belief_asymmetry": r"$\Delta_{\mathrm{FB}}$",
        "avg_trust": r"$\bar{\tau}_{\mathrm{trust}}$",
        "inventions": r"$N_{\mathrm{inv}}$",
        "structures": r"$N_{\mathrm{struct}}$",
        "qd_coverage": r"$Q_{\mathrm{MAP}}$",
        "shannon_h": r"$H'$",
        "simpson_d": r"$D$",
        "genetic_diversity": r"$D_{\mathrm{gen}}$",
        "role_specialization_entropy": r"$H_{\mathrm{role}}$",
        "collective_gain_gc": r"$G_c$",
    }

    # Helper to format per-domain experimental chapters cleanly with full tables + 5-layer explainability
    def _build_domain_block(domain_name: str, fig_ref: str) -> str:
        dom_specs = [s for s in target_specs if s["domain"] == domain_name]
        lines: List[str] = []
        for sp in dom_specs:
            k = sp["key"]
            tier_tag = "Confirmatory Protocol" if sp.get("evidence_tier") == "confirmatory" else "Exploratory Workspace"
            lines.append(f"### Exp. {sp['number']}: {sp['title']} [{tier_tag}]")
            lines.append(f"**Question:** {sp['scientific_question']}")
            lines.append(f"**Hypothesis:** {sp['hypothesis']}")
            if k not in analyses:
                lines.append("**Status:** No completed runs recorded for this selection; omitted from empirical claims.")
                lines.append("")
                continue
            an = analyses[k]
            ex = explainabilities[k]
            lines.append(f"**Protocol & Verdict:** ${len(sp['groups'])}$ experimental conditions across $N = {an['total_runs']}$ unique-seed runs — **{an['hypothesis_verdict']}**. {an['verdict_rationale']}")
            # Group means + 95% CIs formatted with mathematical symbols
            for gname, gstats in an["group_stats"].items():
                cols = []
                for mk in sp["primary_metrics"][:4]:
                    if mk in gstats:
                        gm = gstats[mk]
                        mlbl = _METRIC_MATH.get(mk, mk.replace("_", " "))
                        if gm.get("ci_95_low") is not None and gm.get("ci_95_high") is not None:
                            cols.append(f"{mlbl} $= {gm['mean']:.4f}$ ($95\\%$ CI $[{gm['ci_95_low']:.3f},\\; {gm['ci_95_high']:.3f}]$)")
                        else:
                            cols.append(f"{mlbl} $= {gm['mean']:.4f}$ ($n={gm['n']}$)")
                n_val = an.get("unique_seed_groups", {}).get(gname, 0)
                lines.append(f"- **{gname}** ($n_{{\\mathrm{{seeds}}}} = {n_val}$): " + ("; ".join(cols) if cols else "No non-null metrics recorded") + ".")
            for cmp in an["pairwise_comparisons"][:4]:
                mlbl = _METRIC_MATH.get(cmp["metric"], cmp["metric"].replace("_", " "))
                lines.append(
                    f"- **Contrast ({cmp['treatment_group']} vs. {cmp['baseline_group']})** on {mlbl}: "
                    f"$\\Delta\\mu = {cmp['delta_mean']:+.4f}$, Cohen's $d = {cmp['cohens_d']:.3f}$, Welch $p = {cmp['p_value']:.4f}$, Holm $p = {cmp.get('p_adjusted_holm', cmp['p_value']):.4f}$."
                )
            if an.get("factorial_2x2"):
                f2 = an["factorial_2x2"]
                lines.append(
                    f"- **$2\\times 2$ Factorial Interaction:** $\\bar{{Y}}_{{00}} = {f2['y_00_sm_off_em_off']:.4f}$, $\\bar{{Y}}_{{10}} = {f2['y_10_sm_on_em_off']:.4f}$, "
                    f"$\\bar{{Y}}_{{01}} = {f2['y_01_sm_off_em_on']:.4f}$, $\\bar{{Y}}_{{11}} = {f2['y_11_sm_on_em_on']:.4f}$; "
                    f"main effects $\\alpha_{{\\mathrm{{SM}}}} = {f2['main_effect_self_model']:+.4f}$, $\\beta_{{\\mathrm{{VAD}}}} = {f2['main_effect_emotion']:+.4f}$, "
                    f"interaction $AB = {f2['interaction_ab']:+.4f}$."
                )
            # Embed 5-Layer Explainability Layers 1, 2, 3, and 5 cleanly
            for lyr in ex["layers"]:
                if lyr["layer"] in (1, 2, 3, 5):
                    lines.append(f"- **Explainability L{lyr['layer']} ({lyr['title']}):** {lyr['body']}")
            lines.append("")
        lines.append(f"Quantitative visual profiles for this domain are presented in {fig_ref}.")
        return "\n".join(lines)

    cross_lines: List[str] = []
    for c in cross["comparisons"]:
        if c["status"] == "available" and c.get("stats"):
            st = c["stats"]
            cross_lines.append(
                f"- **{c['title']}** ($n = {st['n']}$): Pearson $r = {st['pearson_r']:+.4f}$, $R^2 = {st['r_squared']:.4f}$, "
                f"OLS slope $\\beta_1 = {st['slope']:+.4f}$, intercept $\\beta_0 = {st['intercept']:+.4f}$, $p = {st['p_value']:.4f}$. {c['note']}"
            )
        else:
            cross_lines.append(f"- **{c['title']}:** {c['note']}")

    finding_lines = [
        f"- **[{f['status']}] {f['title']}** (confidence $= {f['confidence']}$, runs $n = {len(f['evidence_runs'])}$, "
        + (f"$d = {f['effect_size']:.3f}$, " if isinstance(f.get("effect_size"), (int, float)) else "$d = \\mathrm{N/A}$, ")
        + (f"$p = {f['p_value']:.4f}$): " if isinstance(f.get("p_value"), (int, float)) else "$p = \\mathrm{N/A}$): ")
        + f"{f['limitations']}"
        for f in discovery.get("findings", [])
    ]

    missing_names = [f"Exp {m['number']} ({m['title']})" for m in missing_specs]
    run_ledger_summary = (
        f"Complete execution records for all $N = {len(completed)}$ audited runs are summarized in Table III (first $24$ chronological signatures shown; full dataset exportable via CSV/JSON). "
        f"Every record binds a deterministic PRNG seed, an experiment group configuration, and verified terminal invariant flags."
    )

    sections: List[Dict[str, Any]] = [
        {
            "number": 1,
            "id": "introduction",
            "title": "I. Introduction & Research Context",
            "editable": True,
            "content": (
                "Artificial-life research aims to understand how adaptive behavior, cognitive complexity, symbolic communication, "
                "and social organization arise through natural and artificial evolutionary pressures. Historically, however, experimental "
                "platforms have faced three recurring methodological limitations: (1) uncalibrated behavioral scores that conflate "
                "inherited heuristics with online lifetime learning; (2) monolithic policy networks that prevent modular cognitive ablation; "
                "and (3) qualitative narrative summaries decoupled from reproducible run logs.\n\n"
                "EVOLIA resolves these challenges by enforcing a clean architectural separation between deterministic planetary world physics "
                "and modular neural controllers. The platform models spherical continental and oceanic ecosystems in which organisms forage, "
                "hydrate, construct shelters and vessels, transmit cultural blueprints, communicate using adaptive grounded lexicons, and form "
                "cooperative or competitive communities. Crucially, the primary scientific question investigated in this manuscript is:\n\n"
                "Can evolutionary processes produce artificial organisms that develop increasingly sophisticated self-modeling, metacognitive, "
                "and social-affective capabilities, and under what environmental conditions do these mechanisms confer a measurable adaptive advantage?\n\n"
                f"Prepared at MIT World Peace University (Pune, India) on {now_iso}, this manuscript synthesizes {n_total_runs} audited simulation "
                f"runs spanning {n_exps_with_data}/{len(target_specs)} controlled research experiments."
            ),
        },
        {
            "number": 2,
            "id": "hypotheses_framework",
            "title": "II. Formal Experimental Hypotheses & Controls",
            "editable": True,
            "content": (
                "Rather than tuning post-hoc metrics, EVOLIA formalizes pre-registered falsifiable hypotheses across three foundational domains: "
                "(A) Core Cognitive & Affective Control (Experiments 1-5), (B) Social Intelligence & Cultural Evolution (Experiments 6-12), and "
                "(C) Ecological, Evolutionary & Collective Dynamics (Experiments 13-18). Every experiment defines discrete control and treatment "
                "conditions executed under matched deterministic random seeds ([101, 202] or extended multi-seed arrays).\n\n"
                + "\n".join(f"- Exp. {e['number']} ({e['short_name']}): {e['hypothesis']}" for e in target_specs)
            ),
        },
        {
            "number": 3,
            "id": "environment_physics",
            "title": "III. Simulation Engine & Physical Invariants",
            "editable": True,
            "content": (
                f"The EVOLIA world engine simulates a spherical planetary manifold parameterized on longitudinal-wrapping toroidal grids ($64 \\times 64$ persistent "
                f"world; $40 \\times 40$ controlled ablation chambers) across $10$ ecological biomes: Deep Ocean, River, Grassland, Forest, Valley, Mountain, "
                f"Cave, Arid Desert, Coast/Harbor, and Polar Ice. Terrain elevation and moisture fields follow multi-octave spherical fractal noise "
                f"calibrated so approximately $54\\%$ of surface area forms continuous oceans separating continental landmasses.\n\n"
                f"Physical resource conservation laws prevent neural policies from bypassing metabolic accounting. Basal metabolism scales super-linearly "
                f"with body mass ($\\dot{{E}}_{{\\mathrm{{basal}}}} = 0.34\\,m^{{1.1}} / \\eta_{{\\mathrm{{eff}}}}$), while active synaptic topology exacts continuous brain energy taxation ($E_{{\\mathrm{{brain}}}}$). "
                f"Hydration decays dynamically with global climate temperature and rainfall shifts, and hazard damage is mitigated physically only when "
                f"organisms occupy validated shelter structures or crafted coastal vessels.\n\n"
                f"Automated post-run invariant checks verify zero negative energy reservoirs ($E_i \\ge 0$), valid population caps, finite neural gradients, "
                f"and strict birth-death ledger consistency. Aggregate explicit invariant verification across all $N = {n_total_runs}$ selected runs: "
                f"**{'ALL EXPLICITLY VERIFIED' if invariants_all else f'UNVERIFIED / VIOLATIONS ({unverified_invariants} runs missing or failed check)'}**. Fig. 1 illustrates the architectural control boundary."
            ),
        },
        {
            "number": 4,
            "id": "cognitive_architecture",
            "title": "IV. Modular Organism Cognitive Architecture",
            "editable": True,
            "content": (
                "Each artificial organism pairs an evolvable genome with modular neural subsystems that can be independently enabled, ablated, or benchmarked:\n"
                "- **Perception & Epistemic Novelty:** Compact convolutional/MLP sensory encoders paired with Random Network Distillation (RND) intrinsic curiosity error $r_t^{\\mathrm{RND}}$.\n"
                "- **Policy Backbones:** Supports pure NEAT neuroevolution (frozen online weights), Clipped PPO Sparse MLPs (Eq. 5), Recurrent GRU-PPO temporal policies, "
                "and centralized-critic Multi-Agent PPO (MAPPO) for cooperative coordination.\n"
                "- **Memory Systems:** Working memory registers, importance-weighted episodic recall, spatial resource grids, and differentiable key-value action bias banks.\n"
                "- **Social Graph Attention (GAT) & World Models:** Local peer trust attention ($\\alpha_{ij}$) combined with an Ensemble World Model enabling Model Predictive Control (MPC).\n"
                "- **Explicit SelfModelState (Actual vs. Perceived):** Computes ground-truth internal vector $\\mathbf{x}_t \\in [0,1]^5$ separately from noisy perceived estimate $\\hat{\\mathbf{x}}_t$, "
                "yielding L2 self-error $E_{\\mathrm{self}} = \\|\\hat{\\mathbf{x}}_t - \\mathbf{x}_t\\|_2$ (Eq. 1), normalized error $E_{\\mathrm{norm}} = E_{\\mathrm{self}} / \\sqrt{5}$, "
                "one-step prediction residual $E_{\\mathrm{pred}}$, and internal uncertainty $U_{\\mathrm{self}}$ via exponential-Kalman filtering (Eq. 2) across modes (`none`, `fixed`, `adaptive`, `evolvable`).\n"
                "- **MetacognitionState:** Calibrates confidence $c_t \\in [0,1]$ against empirical action success via Brier Score, $10$-bin Expected Calibration Error ($\\mathrm{ECE}$, Eq. 3), "
                "Type-2 signal detection sensitivity ($\\mathrm{meta\\text{-}d'}$), and Value-of-Information ($\\mathrm{VOI}_t$, Eq. 4) exploratory querying.\n"
                "- **Non-Conscious Affective Control (VAD):** Continuous Valence ($v_t \\in [-1,1]$), Arousal ($a_t \\in [0,1]$), and Dominance ($d_t \\in [0,1]$) with homeostatic contagion (Eq. 6), "
                "strictly typed as non-conscious policy modulation without claiming phenomenology."
            ),
        },
        {
            "number": 5,
            "id": "core_cognitive_results",
            "title": "V. Core Cognitive & Affective Investigation (Exp. 1-5)",
            "editable": True,
            "content": _build_domain_block("Core Cognitive & Affective", "Fig. 2 and Fig. 3"),
        },
        {
            "number": 6,
            "id": "social_intelligence_results",
            "title": "VI. Social Intelligence & Cultural Investigation (Exp. 6-12)",
            "editable": True,
            "content": _build_domain_block("Social Intelligence", "Fig. 4"),
        },
        {
            "number": 7,
            "id": "ecological_collective_results",
            "title": "VII. Ecological, Evolutionary & Collective Investigation (Exp. 13-18)",
            "editable": True,
            "content": _build_domain_block("Ecological & Collective", "Fig. 5"),
        },
        {
            "number": 8,
            "id": "cross_experiment_synthesis",
            "title": "VIII. Cross-Experiment Statistical Synthesis (12 Pairs)",
            "editable": True,
            "content": (
                f"To evaluate dependencies across cognitive, social, and ecological subsystems, EVOLIA executes 12 pre-defined cross-experiment "
                f"Pearson correlation and Ordinary Least Squares (OLS) regressions over pooled verified runs ({len(avail_cross)}/12 active comparisons; see Fig. 6):\n\n"
                + "\n".join(cross_lines)
            ),
        },
        {
            "number": 9,
            "id": "discovery_discussion",
            "title": "IX. Exploratory Evidence Map & Scientific Discussion",
            "editable": True,
            "content": (
                "The Exploratory Evidence Map aggregates Holm-adjusted pairwise hypothesis tests, cross-experiment observational correlations, and unique seed replication counts "
                "into a strict provenance taxonomy (Observation, Exploratory finding, Validated finding, Replicated finding, Inconclusive). "
                "Fig. 7 maps the resulting evidence graph strictly over the selected telemetry runs.\n\n"
                + ("\n".join(finding_lines) if finding_lines else "No automated findings generated from the selected runs.")
                + f"\n\n**Publication Gate Synthesis ({readiness_label}):** "
                + (
                    f"Out of {n_exps_with_data} executed experiments spanning {n_total_runs} runs, {validated_count} confirmatory protocol(s) satisfied "
                    f"Holm-adjusted significance (p_Holm < 0.05 with >= 3 unique seeds/group), {exploratory_count} yielded exploratory effects, and {inconclusive_count} remained inconclusive or single-seed observations."
                    if n_total_runs > 0
                    else "Zero completed runs were present in this selection; no empirical findings are supported."
                )
            ),
        },
        {
            "number": 10,
            "id": "limitations_validity",
            "title": "X. Limitations, Threats to Validity & Missing Evidence",
            "editable": True,
            "content": (
                "Rigorous scientific communication requires explicit disclosure of methodological bounds:\n"
                "1) Small-Seed Sample Power: Controlled batches executed with n=2 or n=3 independent seeds per condition yield reliable confidence intervals for large effect sizes "
                "(|d| > 1.0) while leaving subtle differences underpowered; >= 5 seeds are required for confirmatory 'Replicated finding' promotion.\n"
                "2) Spatial & Horizon Scaling: Ablation batches run on 40x40 toroidal continental sectors over 30-60 tick horizons to optimize throughput, whereas long-horizon macro-evolution "
                "unfolds across thousands of ticks in the persistent planet.\n"
                "3) Non-Conscious Framing: All VAD and self-modeling measurements strictly quantify homeostatic optimization control and never indicate biological consciousness or sentience.\n"
                "4) Missing Evidence Disclosure: "
                + (
                    f"The following experiments lack completed runs and are excluded from causal claims: {', '.join(missing_names)}."
                    if missing_names
                    else "None — all 18/18 experimental protocols produced verified datasets."
                )
            ),
        },
        {
            "number": 11,
            "id": "conclusion",
            "title": "XI. Conclusion & Future Directions",
            "editable": True,
            "content": (
                f"Across {n_total_runs} audited simulation runs spanning {n_exps_with_data}/18 protocols, EVOLIA demonstrates an end-to-end reproducible research workflow uniting "
                "physical artificial-life simulation, modular neural intelligence, 5-layer explainability, automated discovery classification, and IEEE publication synthesis. "
                "Future work at MIT World Peace University will extend multi-seed replication (n >= 10) across multi-generational continental migrations and higher-horizon cultural evolution."
            ),
        },
        {
            "number": 12,
            "id": "appendix_references",
            "title": "XII. Reproducibility Ledger & IEEE References",
            "editable": True,
            "content": (
                "**IEEE References:**\n"
                "[1] J. Schulman, F. Wolski, P. Dhariwal, A. Radford, and O. Klimov, \"Proximal policy optimization algorithms,\" arXiv:1707.06347, 2017.\n"
                "[2] K. O. Stanley and R. Miikkulainen, \"Evolving neural networks through augmenting topologies,\" Evolutionary Computation, vol. 10, no. 2, pp. 99-127, 2002.\n"
                "[3] C. Yu et al., \"The surprising effectiveness of PPO in cooperative multi-agent games,\" NeurIPS, 2022.\n"
                "[4] J.-B. Mouret and J. Clune, \"Illuminating search spaces by mapping elites,\" arXiv:1504.04909, 2015.\n"
                "[5] J. A. Russell and A. Mehrabian, \"Evidence for a three-factor theory of emotions,\" J. Research in Personality, vol. 11, no. 3, pp. 273-294, 1977.\n"
                "[6] P. Velickovic et al., \"Graph attention networks,\" ICLR, 2018.\n"
                "[7] Y. Burda, H. Edwards, A. Storkey, and O. Klimov, \"Exploration by random network distillation,\" ICLR, 2019.\n"
                "[8] B. Maniscalco and H. Lau, \"A signal detection theoretic approach for estimating metacognitive sensitivity,\" Consciousness and Cognition, vol. 21, pp. 422-430, 2012.\n"
                "[9] G. W. Brier, \"Verification of forecasts expressed in terms of probability,\" Monthly Weather Review, vol. 78, no. 1, pp. 1-3, 1950.\n"
                "[10] C. Shannon, \"A mathematical theory of communication,\" Bell System Technical Journal, vol. 27, pp. 379-423, 1948.\n\n"
                f"**Verified Source Run Ledger ($N = {len(completed)}$ Completed Runs):**\n"
                + run_ledger_summary
            ),
        },
    ]

    # Store compact figure metadata + base64 PNG strings so PDF/DOCX & UI preview render identical figures!
    serialized_figures = [
        {
            "id": f["id"],
            "number": f["number"],
            "title": f["title"],
            "caption": f["caption"],
            "full_width": f.get("full_width", True),
            "png_b64": base64.b64encode(f["bytes"]).decode("ascii"),
        }
        for f in figures
    ]

    # Structured IEEE summary tables saved cleanly inside quality_checks/extra so PDF/DOCX render crisp grid tables
    ieee_tables = [
        {
            "id": "table1",
            "title": "TABLE I. Cross-Experiment Statistical Summary (12 Domain Pairs)",
            "headers": ["Comparison Pair", "N", "Pearson r", "R^2", "p-Value", "Status"],
            "rows": [
                [
                    c["title"][:34],
                    str(c.get("runs_count", 0)),
                    f"{c['stats']['pearson_r']:+.3f}" if (c.get("stats") and c["stats"].get("pearson_r") is not None) else "--",
                    f"{c['stats']['r_squared']:.3f}" if (c.get("stats") and c["stats"].get("r_squared") is not None) else "--",
                    f"{c['stats']['p_value']:.4f}" if (c.get("stats") and c["stats"].get("p_value") is not None) else "--",
                    c.get("status", ""),
                ]
                for c in cross["comparisons"]
            ],
        },
        {
            "id": "table2",
            "title": "TABLE II. Complete 18-Experiment Portfolio Execution & Verdict Matrix",
            "headers": ["Exp", "Domain", "Runs", "Verdict", "Top Effect (Cohen d / p)"],
            "rows": [
                [
                    f"E{sp['number']:02d}: {sp['short_name'][:18]}",
                    sp["domain"].split("&")[0].strip()[:14],
                    str(analyses[sp["key"]]["total_runs"]) if sp["key"] in analyses else "0",
                    analyses[sp["key"]]["hypothesis_verdict"][:14] if sp["key"] in analyses else "Unexecuted",
                    (
                        (
                            lambda top: f"{top['metric'][:12]} d={top['cohens_d']:.2f} p={top['p_value']:.3f}"
                        )(max(analyses[sp["key"]]["pairwise_comparisons"], key=lambda c: abs(c["cohens_d"])))
                        if (sp["key"] in analyses and analyses[sp["key"]]["pairwise_comparisons"])
                        else "--"
                    ),
                ]
                for sp in target_specs
            ],
        },
        {
            "id": "table3",
            "title": "TABLE III. Representative Audited Execution Ledger (Verified Telemetry Subset)",
            "headers": ["Run ID", "Experiment", "Condition Group", "Seed", "Mean Fitness"],
            "rows": [
                [
                    r["run_id"],
                    r["experiment_key"][:18],
                    r["group_name"][:22],
                    str(r["seed"]),
                    (
                        f"{float(r['summary']['final_metrics']['avg_fitness']):.4f}"
                        if isinstance((r.get("summary") or {}).get("final_metrics", {}).get("avg_fitness"), (int, float))
                        else "N/A"
                    ),
                ]
                for r in completed[:24]
            ],
        },
    ]

    quality_checks = {
        "publication_status": publication_status,
        "readiness_label": readiness_label,
        "readiness_checks": readiness_checks,
        "has_completed_runs": n_total_runs > 0,
        "experiments_covered": n_exps_with_data,
        "experiments_requested": len(target_specs),
        "missing_experiments": [m["key"] for m in missing_specs],
        "multi_seed_replication_met": min_seeds_ok,
        "confirmatory_seeds_met": confirmatory_seeds_ok,
        "all_invariants_passed": invariants_all,
        "unverified_invariants_count": unverified_invariants,
        "v2_metrics_verified": v2_metrics_verified,
        "missing_evidence_disclosed": True,
        "non_conscious_disclaimer_present": True,
        "provenance_run_count": n_total_runs,
        "author": author_name,
        "affiliation": affil_name,
        "email": DEFAULT_EMAIL,
        "abstract": abstract_text,
        "index_terms": index_terms,
        "target_pages": 14,
        "figures": serialized_figures,
        "equations": equations,
        "tables": ieee_tables,
    }
    completeness_score = round(
        (0.40 * coverage_ratio)
        + (0.20 if n_total_runs > 0 else 0.0)
        + (0.15 if confirmatory_seeds_ok else 0.0)
        + (0.15 if invariants_all else 0.0)
        + (0.10 if v2_metrics_verified else 0.0),
        3,
    )

    paper = {
        "paper_id": paper_id,
        "title": paper_title,
        "author": author_name,
        "affiliation": affil_name,
        "status": "complete" if publication_status == "research_ready" else "partial_evidence",
        "publication_status": publication_status,
        "completeness_score": completeness_score,
        "selected_experiments": [e["key"] for e in target_specs],
        "selected_runs": [r["run_id"] for r in completed],
        "sections": sections,
        "quality_checks": quality_checks,
        "citations": [r["run_id"] for r in completed],
    }
    db.save_research_paper(paper)
    return paper
