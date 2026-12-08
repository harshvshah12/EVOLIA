"""Deep Mechanistic 5-Layer Explainability Engine Grounded Strictly in Experiment Telemetry & Formal Equations."""
from __future__ import annotations

from typing import Any, Dict, List

from .equations import EXPERIMENT_FORMULAS

DOMAIN_MECHANISM_DEEP_DIVE: Dict[str, Dict[str, str]] = {
    "exp01_self_modeling": {
        "analogy": (
            "In biological homeostatic organisms, proprioception and internal interoceptive predictors estimate actual energy reserves, "
            "health integrity, and environmental hazard exposure despite noisy sensory receptors. EVOLIA models this strictly computationally "
            "via an internal estimator x_hat_t filtering noisy observations around true simulation state x_t across blind ('none'), fixed-gain, "
            "adaptive bias-correcting, and genetically evolvable filters."
        ),
        "mechanism": (
            "Under 'none', organisms act on a flat 0.50 prior and accumulate high L2 mismatch E_self. Adaptive and evolvable modes apply "
            "residual-calibrated blending (Eq. 2) that progressively eliminates systemic bias offsets and drives prediction residual E_pred downward."
        ),
    },
    "exp02_metacognition": {
        "analogy": (
            "Metacognitive monitoring evaluates the reliability of an organism's own policy action before committing metabolic effort. "
            "When Value-of-Information VOI = U_self*(0.65 + 0.35*hazard) crosses the calibrated uncertainty threshold, active control biases "
            "the agent toward exploration and resource search prior to high-risk action."
        ),
        "mechanism": (
            "Calibrated confidence lowers Brier quadratic scoring loss and Expected Calibration Error (ECE) across 10 reliability bins, "
            "widening Type-2 discrimination (meta-d') between successful foraging decisions and error trajectories."
        ),
    },
    "exp03_intelligence_complexity": {
        "analogy": (
            "Just as vertebrate brains face steep metabolic taxation (~20% basal energy expenditure), larger hidden layers and recurrent GRU "
            "gates in EVOLIA consume continuous metabolic cost E_brain every tick."
        ),
        "mechanism": (
            "NEAT maintains frozen minimal topologies with low brain cost; Clipped PPO updates feedforward policy weights online; "
            "GRU-PPO adds recurrent state persistence at higher C_cog; MAPPO coordinates a centralized critic. Metabolic efficiency eta_cog "
            "reveals whether added neural parameters translate into fitness gains."
        ),
    },
    "exp04_memory_learning": {
        "analogy": (
            "Spatial foraging memory maps renewable resource hotspots across continental biomes while episodic buffers weight salient outcomes."
        ),
        "mechanism": (
            "Online PPO combined with episodic and differentiable key-value bias banks recalls profitable biomes and shelter coordinates, "
            "whereas volatile environments test how quickly stale spatial entries decay without degrading foraging efficiency."
        ),
    },
    "exp05_emotion_affect": {
        "analogy": (
            "Affective state vectors (Valence, Arousal, Dominance + 8 drives) act strictly as non-conscious homeostatic policy and salience "
            "modulators ('non_conscious_homeostatic_control_state'), analogous to neurochemical urgency cues."
        ),
        "mechanism": (
            "By testing a 2x2 factorial grid toggling Self-Modeling (SM-/SM+) against Affective Regulation (Em-/Em+), interaction AB "
            "isolates whether internal state estimation amplifies or merely runs parallel to affective risk caution."
        ),
    },
    "exp06_emergent_language": {
        "analogy": (
            "Alarm calls and resource-sharing signals evolve stable acoustic-to-context mappings only when listeners benefit physically from decoding sender context."
        ),
        "mechanism": (
            "Grounded lexicons adapt token-context associations via co-occurrence feedback, raising mutual information I(S;E) bits above silent controls."
        ),
    },
    "exp07_cooperation_tradeoff": {
        "analogy": (
            "Resource scarcity shifts evolutionary equilibrium between reciprocal energy sharing, trade, and territorial hoarding."
        ),
        "mechanism": (
            "Tracking relationship edge cooperation vs. conflict ratios alongside energy Gini coefficient G exposes how moderate vs. severe scarcity concentrates metabolic wealth."
        ),
    },
    "exp08_theory_of_mind": {
        "analogy": (
            "Inferring whether a nearby neighbor is trustworthy or stressed requires relational attention across neighbor states rather than solo ego kinematics."
        ),
        "mechanism": (
            "Graph Attention (GAT) + MAPPO aggregate multi-neighbor trust, cooperation, and species alignment into social context vectors, lowering false-belief asymmetry."
        ),
    },
    "exp09_personality_identity": {
        "analogy": (
            "Stable behavioral syndromes (bold explorers vs. cautious builders) allow mixed cohorts to partition ecological niches rather than competing on identical actions."
        ),
        "mechanism": (
            "Higher mutation variance diversifies curiosity, building, and cooperation genes, elevating behavioral diversity and role entropy."
        ),
    },
    "exp10_cultural_evolution": {
        "analogy": (
            "Cumulative material culture requires horizontal and vertical blueprint transmission so inventions survive individual mortality."
        ),
        "mechanism": (
            "Comparing individual trial-and-error against vertical offspring inheritance and horizontal cooperative blueprint sharing isolates social learning's lift on structures and QD coverage."
        ),
    },
    "exp11_deception_honesty": {
        "analogy": (
            "Tactical misdirection can yield short-term competitive advantage until adaptive listeners discount unreliable signalers."
        ),
        "mechanism": (
            "Deception rate tracks mismatch between transmitted context and competitive conflict events relative to enforced-honesty controls."
        ),
    },
    "exp12_social_relationships": {
        "analogy": (
            "Persistent social clusters buffer individuals against isolation stress while emotional valence contagion couples group arousal."
        ),
        "mechanism": (
            "Neighbor mean-valence blending (contagion=0.28) synchronizes affective responses and community cohesion relative to isolated cohorts."
        ),
    },
    "exp13_biodiversity_coevolution": {
        "analogy": (
            "Heterogeneous continental climates and mountains drive allopatric divergence and niche partitioning across distinct lineages."
        ),
        "mechanism": (
            "Shannon diversity H' and Simpson evenness D measure active species richness across evolutionary divergence pressures."
        ),
    },
    "exp14_ecosystem_resilience": {
        "analogy": (
            "Sudden resource crashes and rainfall/temperature shocks test whether adaptive cognition and infrastructure shorten population recovery time T_recovery."
        ),
        "mechanism": (
            "Shelters mitigate 75% of environmental hazard damage while online PPO shifts foraging trajectories away from depleted biomes."
        ),
    },
    "exp15_exploration_curiosity": {
        "analogy": (
            "Epistemic play driven by Random Network Distillation (RND) intrinsic surprise discovers remote continents and harbors before starvation occurs."
        ),
        "mechanism": (
            "Information gain IG combines MAP-Elites behavioral archive coverage with unique biome exploration breadth."
        ),
    },
    "exp16_division_of_labor": {
        "analogy": (
            "Eusocial and human settlements achieve higher material throughput when individuals specialize into foraging, building, communication, and innovation."
        ),
        "mechanism": (
            "Constructive collectives amplify skill specialization entropy H_spec and trade volume compared to unstructured solo populations."
        ),
    },
    "exp17_risk_perception": {
        "analogy": (
            "Hazard-aware organisms anticipate physical environmental danger using World Model MPC and Self-Model risk exposure rather than reacting after injury."
        ),
        "mechanism": (
            "Comparing risk-blind vs. calibrated controls tests reductions in hazard-induced mortality and gains in mean lifespan."
        ),
    },
    "exp18_collective_intelligence": {
        "analogy": (
            "Super-additive group performance G_c emerges when communication, shared blueprints, and centralized multi-agent critics coordinate collective effort."
        ),
        "mechanism": (
            "Contrasting isolated PPO, communicating PPO, and cooperative MAPPO reveals when collective gains exceed isolated baseline fitness."
        ),
    },
}


def build_five_layer_explainability(spec: Dict[str, Any], analysis: Dict[str, Any], runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Generate the deep, mechanism-specific 5-layer explainability structure grounded in actual telemetry + formal LaTeX equation:
      1. Plain-Language Findings Summary
      2. Biological & Computational Mechanism Analogy
      3. Observable Behavioral Mechanics & Equation Basis
      4. Quantitative Statistical Evidence (95% CIs, Cohen's d, Welch p)
      5. Scientific Limitations, Causality Bounds & Next Controls
    """
    key = spec["key"]
    deep = DOMAIN_MECHANISM_DEEP_DIVE.get(key, {"analogy": spec["scientific_question"], "mechanism": spec["hypothesis"]})
    latex_eq = EXPERIMENT_FORMULAS.get(key, "")

    n_runs = len(runs)
    groups = list(analysis.get("group_stats", {}).keys())
    verdict = analysis.get("hypothesis_verdict", "Inconclusive")
    rationale = analysis.get("verdict_rationale", "")
    pairwise = analysis.get("pairwise_comparisons", [])

    if n_runs == 0:
        return {
            "experiment_key": key,
            "formula_latex": latex_eq,
            "status": "no_data",
            "layers": [
                {"layer": 1, "title": "Plain-Language Findings Summary", "body": f"Experiment '{spec['title']}' evaluates: {spec['scientific_question']} Zero completed runs recorded yet; execute a batch to inspect empirical evidence."},
                {"layer": 2, "title": "Biological & Computational Analogy", "body": deep["analogy"]},
                {"layer": 3, "title": "Behavioral & Algorithmic Mechanics", "body": deep["mechanism"]},
                {"layer": 4, "title": "Quantitative Statistical Evidence", "body": "Unavailable — 0 completed runs."},
                {"layer": 5, "title": "Limitations & Validity Bounds", "body": spec.get("limitations_note", "")},
            ],
        }

    top_cmp = max(pairwise, key=lambda c: abs(c["cohens_d"])) if pairwise else None
    stat_lines: List[str] = []
    for c in pairwise[:6]:
        stat_lines.append(
            f"- {c['metric']} ({c['treatment_group']} vs {c['baseline_group']}): "
            f"{c['treatment_mean']:.4f} vs {c['baseline_mean']:.4f} "
            f"(Delta={c['delta_mean']:+.4f}, d={c['cohens_d']:.3f}, p_raw={c['p_value']:.4f}, p_holm={c.get('p_adjusted_holm', c['p_value']):.4f})"
        )
    if analysis.get("factorial_2x2"):
        f2 = analysis["factorial_2x2"]
        stat_lines.append(
            f"- 2x2 Factorial Interaction: Main SM={f2['main_effect_self_model']:+.4f} (p={f2.get('main_effect_self_model_p', 1.0):.4f}), "
            f"Main Em={f2['main_effect_emotion']:+.4f} (p={f2.get('main_effect_emotion_p', 1.0):.4f}), "
            f"Interaction AB={f2['interaction_ab']:+.4f} (p={f2.get('interaction_p', 1.0):.4f})"
        )

    l1 = (
        f"Across {n_runs} verified run(s) spanning {len(groups)} experimental condition(s), "
        f"statistical evaluation classifies '{spec['title']}' as {verdict}. {rationale}"
    )
    l2 = deep["analogy"]
    l3_obs = (
        f"{deep['mechanism']} Empirically, '{top_cmp['treatment_group']}' shifted '{top_cmp['metric']}' by "
        f"{top_cmp['delta_mean']:+.4f} relative to '{top_cmp['baseline_group']}' (effect size d={top_cmp['cohens_d']:.3f})."
        if top_cmp
        else deep["mechanism"]
    )
    l4 = "\n".join(stat_lines) if stat_lines else "Execute >= 2 comparison groups for inferential contrasts."
    l5 = (
        f"{spec.get('limitations_note', '')} Multi-seed runs control stochastic drift over finite simulation horizons; "
        f"observed statistical differences do not automatically generalize beyond the tested scarcity and grid parameters without replication."
    )

    return {
        "experiment_key": key,
        "formula_latex": latex_eq,
        "status": "grounded",
        "layers": [
            {"layer": 1, "title": "Plain-Language Findings Summary", "body": l1},
            {"layer": 2, "title": "Biological & Computational Analogy", "body": l2},
            {"layer": 3, "title": "Behavioral & Algorithmic Mechanics", "body": l3_obs},
            {"layer": 4, "title": "Quantitative Statistical Evidence", "body": l4},
            {"layer": 5, "title": "Limitations & Validity Bounds", "body": l5},
        ],
    }
