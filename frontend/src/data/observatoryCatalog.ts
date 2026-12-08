export const OBSERVATORY_CATALOG = [
  {
    "key": "exp01_self_modeling",
    "number": 1,
    "domain": "Core Cognitive & Affective",
    "title": "Self-Modeling & Internal Representation",
    "short_name": "Self-Modeling",
    "scientific_question": "Does maintaining an explicit, adaptive internal representation of one's own energy, health, capability, and hazard exposure improve survival and behavioral efficiency?",
    "hypothesis": "Organisms with adaptive and evolvable self-models achieve lower self-estimation error (E_self, E_norm), lower predictive error (E_pred), and higher foraging/survival fitness than fixed or blind (none) baselines.",
    "variables": [
      {
        "name": "self_model_mode",
        "type": "categorical",
        "options": [
          "none",
          "fixed",
          "adaptive",
          "evolvable"
        ],
        "default": "adaptive"
      },
      {
        "name": "scarcity_factor",
        "type": "float",
        "min": 0.4,
        "max": 1.6,
        "default": 0.9
      },
      {
        "name": "environment_volatility",
        "type": "float",
        "min": 0.0,
        "max": 1.0,
        "default": 0.25
      }
    ],
    "groups": [
      {
        "group_name": "Group A (No Self-Model)",
        "self_model_mode": "none",
        "scarcity_factor": 0.9,
        "environment_volatility": 0.25
      },
      {
        "group_name": "Group B (Fixed Self-Model)",
        "self_model_mode": "fixed",
        "scarcity_factor": 0.9,
        "environment_volatility": 0.25
      },
      {
        "group_name": "Group C (Adaptive Self-Model)",
        "self_model_mode": "adaptive",
        "scarcity_factor": 0.9,
        "environment_volatility": 0.25
      },
      {
        "group_name": "Group D (Evolvable Self-Model)",
        "self_model_mode": "evolvable",
        "scarcity_factor": 0.9,
        "environment_volatility": 0.25
      }
    ],
    "primary_metrics": [
      "self_error",
      "norm_self_error",
      "pred_error",
      "self_uncertainty",
      "survival_rate",
      "avg_fitness"
    ],
    "supports_3d": true,
    "plot_3d": {
      "title": "Actual vs Perceived vs Self Error",
      "x": "actual_energy",
      "y": "perceived_energy",
      "z": "self_error"
    },
    "limitations_note": "Self-model noise and calibration operate over a 5D physiological/social state summary rather than full raw recurrent activations.",
    "formula_latex": "E_{\\mathrm{self}}(t) = \\|\\hat{\\mathbf{x}}_t - \\mathbf{x}_t\\|_2,\\quad E_{\\mathrm{norm}}(t) = \\frac{1}{\\sqrt{5}}\\|\\hat{\\mathbf{x}}_t - \\mathbf{x}_t\\|_2,\\quad E_{\\mathrm{pred}}(t) = \\|\\hat{\\mathbf{x}}_{t\\mid t-1}-\\mathbf{x}_t\\|_2"
  },
  {
    "key": "exp02_metacognition",
    "number": 2,
    "domain": "Core Cognitive & Affective",
    "title": "Metacognition & Confidence Calibration",
    "short_name": "Metacognition",
    "scientific_question": "Does confidence calibration and Value-of-Information (VOI) triggered information-seeking improve decision outcomes under uncertainty?",
    "hypothesis": "Active metacognitive VOI control lowers Expected Calibration Error (ECE) and Brier Score while increasing meta-d' discrimination and survival under hazards.",
    "variables": [
      {
        "name": "metacognition_mode",
        "type": "categorical",
        "options": [
          "off",
          "passive",
          "active_control"
        ],
        "default": "active_control"
      },
      {
        "name": "environment_volatility",
        "type": "float",
        "min": 0.0,
        "max": 1.0,
        "default": 0.4
      }
    ],
    "groups": [
      {
        "group_name": "Group A (No Metacognition)",
        "metacognition_mode": "off",
        "environment_volatility": 0.4
      },
      {
        "group_name": "Group B (Passive Monitoring)",
        "metacognition_mode": "passive",
        "environment_volatility": 0.4
      },
      {
        "group_name": "Group C (Active VOI Control)",
        "metacognition_mode": "active_control",
        "environment_volatility": 0.4
      }
    ],
    "primary_metrics": [
      "brier_score",
      "ece",
      "meta_d_prime",
      "info_seeking_rate",
      "survival_rate",
      "avg_fitness"
    ],
    "supports_3d": false,
    "limitations_note": "Calibration outcomes use single-tick post-action reward polarity as binary objective correctness proxy.",
    "formula_latex": "\\mathrm{Brier} = \\frac{1}{N}\\sum_{i=1}^{N}(c_i-y_i)^2,\\quad \\mathrm{ECE}=\\sum_{m=1}^{10}\\frac{|B_m|}{N}|\\mathrm{acc}(B_m)-\\mathrm{conf}(B_m)|,\\quad \\mathrm{VOI}_t = U_{\\mathrm{self}}(0.65+0.35h_t)"
  },
  {
    "key": "exp03_intelligence_complexity",
    "number": 3,
    "domain": "Core Cognitive & Affective",
    "title": "Intelligence, Cognitive Complexity & Metabolic Cost",
    "short_name": "Cognitive Complexity",
    "scientific_question": "How do neural capacity and metabolic brain cost (eta_cog = intelligence / E_brain) trade off across scarce vs abundant ecosystems?",
    "hypothesis": "Higher neural architectures (GRU-PPO, MAPPO) yield higher complex problem solving, while metabolic efficiency (eta_cog) determines superiority under strict energy scarcity.",
    "variables": [
      {
        "name": "policy_mode",
        "type": "categorical",
        "options": [
          "neat_pure",
          "ppo_sparse",
          "gru_ppo",
          "mappo"
        ],
        "default": "ppo_sparse"
      },
      {
        "name": "scarcity_factor",
        "type": "float",
        "min": 0.4,
        "max": 1.6,
        "default": 0.75
      }
    ],
    "groups": [
      {
        "group_name": "Group A (NEAT Baseline)",
        "policy_mode": "neat_pure",
        "learning_enabled": false,
        "scarcity_factor": 0.75
      },
      {
        "group_name": "Group B (PPO Sparse)",
        "policy_mode": "ppo_sparse",
        "learning_enabled": true,
        "scarcity_factor": 0.75
      },
      {
        "group_name": "Group C (GRU-PPO Recurrent)",
        "policy_mode": "gru_ppo",
        "learning_enabled": true,
        "scarcity_factor": 0.75
      },
      {
        "group_name": "Group D (MAPPO Cooperative)",
        "policy_mode": "mappo",
        "learning_enabled": true,
        "scarcity_factor": 0.75
      }
    ],
    "primary_metrics": [
      "avg_intelligence",
      "cognitive_complexity",
      "cognitive_efficiency",
      "brain_energy_cost",
      "avg_fitness"
    ],
    "supports_3d": true,
    "plot_3d": {
      "title": "Volatility vs Cognitive Complexity vs Fitness",
      "x": "cognitive_complexity",
      "y": "brain_energy_cost",
      "z": "avg_fitness"
    },
    "limitations_note": "Synaptic complexity C_cog combines hidden width and active connection count normalized by baseline topology.",
    "formula_latex": "C_{\\mathrm{cog}} = \\frac{|\\mathcal{E}_{\\mathrm{active}}|}{40},\\quad \\eta_{\\mathrm{cog}} = \\frac{I_{\\mathrm{cog}}}{\\max(0.02,\\;E_{\\mathrm{brain}})}"
  },
  {
    "key": "exp04_memory_learning",
    "number": 4,
    "domain": "Core Cognitive & Affective",
    "title": "Memory & Experiential Learning",
    "short_name": "Memory & Learning",
    "scientific_question": "Under what environmental volatility regime does deeper episodic/spatial memory and online PPO adaptation outpace reactive policies?",
    "hypothesis": "Differentiable/episodic memory improves foraging return in structured environments, whereas excessive staleness hurts in rapidly changing worlds.",
    "variables": [
      {
        "name": "learning_enabled",
        "type": "boolean",
        "default": true
      },
      {
        "name": "environment_volatility",
        "type": "float",
        "min": 0.0,
        "max": 1.0,
        "default": 0.5
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Static Reactive)",
        "learning_enabled": false,
        "policy_mode": "neat_pure",
        "environment_volatility": 0.5
      },
      {
        "group_name": "Group B (Online PPO + Memory)",
        "learning_enabled": true,
        "policy_mode": "ppo_sparse",
        "environment_volatility": 0.5
      },
      {
        "group_name": "Group C (Recurrent GRU Memory)",
        "learning_enabled": true,
        "policy_mode": "gru_ppo",
        "environment_volatility": 0.5
      }
    ],
    "primary_metrics": [
      "avg_intelligence",
      "memory_utilization",
      "foraging_efficiency",
      "survival_rate",
      "avg_fitness"
    ],
    "supports_3d": false,
    "limitations_note": "Memory capacity evolves via genome parameters initialized within bounded ranges.",
    "formula_latex": "\\mathcal{L}^{\\mathrm{CLIP}}(\\theta) = \\hat{\\mathbb{E}}_t\\!\\left[\\min\\!\\left(r_t(\\theta)\\hat{A}_t,\\;\\mathrm{clip}(r_t,1-\\epsilon,1+\\epsilon)\\hat{A}_t\\right)\\right],\\quad U_{\\mathrm{mem}} = \\frac{|\\mathcal{M}_{\\mathrm{ep}}|}{C_{\\mathrm{mem}}}"
  },
  {
    "key": "exp05_emotion_affect",
    "number": 5,
    "domain": "Core Cognitive & Affective",
    "title": "Emotion & Affective Modulation (2x2 Factorial)",
    "short_name": "Emotion (2x2)",
    "scientific_question": "Does computational affect (Valence-Arousal-Dominance homeostatic modulation) provide an adaptive advantage alone and in interaction with Self-Modeling?",
    "hypothesis": "Self-Modeling and Affective Regulation interact positively (AB > 0) under hazard pressure by prioritizing threat avoidance and novelty seeking without conscious phenomenology.",
    "variables": [
      {
        "name": "self_model_mode",
        "type": "categorical",
        "options": [
          "none",
          "adaptive"
        ],
        "default": "adaptive"
      },
      {
        "name": "emotion_enabled",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (SM- Em-)",
        "self_model_mode": "none",
        "emotion_enabled": false,
        "scarcity_factor": 0.85
      },
      {
        "group_name": "Group B (SM+ Em-)",
        "self_model_mode": "adaptive",
        "emotion_enabled": false,
        "scarcity_factor": 0.85
      },
      {
        "group_name": "Group C (SM- Em+)",
        "self_model_mode": "none",
        "emotion_enabled": true,
        "scarcity_factor": 0.85
      },
      {
        "group_name": "Group D (SM+ Em+)",
        "self_model_mode": "adaptive",
        "emotion_enabled": true,
        "scarcity_factor": 0.85
      }
    ],
    "primary_metrics": [
      "valence_mean",
      "arousal_mean",
      "dominance_mean",
      "survival_rate",
      "avg_fitness",
      "interaction_ab"
    ],
    "supports_3d": true,
    "plot_3d": {
      "title": "3D VAD Affective Trajectory Space",
      "x": "valence_mean",
      "y": "arousal_mean",
      "z": "dominance_mean"
    },
    "limitations_note": "Affective dimensions are strictly mathematical control variables labeled non_conscious_homeostatic_control_state.",
    "formula_latex": "AB = (\\bar{Y}_{11}-\\bar{Y}_{10}) - (\\bar{Y}_{01}-\\bar{Y}_{00}),\\quad v_t = 0.72\\,v_{t-1} + 0.28\\,(v^*_t + \\kappa\\bar{v}_{\\mathcal{N}_t})"
  },
  {
    "key": "exp06_emergent_language",
    "number": 6,
    "domain": "Social Intelligence",
    "title": "Communication & Emergent Language",
    "short_name": "Emergent Language",
    "scientific_question": "Does symbolic signaling evolve stable semantic grounding (Mutual Information I(S;E)) that measurably improves group coordination?",
    "hypothesis": "Enabled grounded lexicons converge toward higher signal accuracy, mutual information I(S;E), and collective resource discovery than silent controls.",
    "variables": [
      {
        "name": "communication_enabled",
        "type": "boolean",
        "default": true
      },
      {
        "name": "scarcity_factor",
        "type": "float",
        "min": 0.5,
        "max": 1.5,
        "default": 1.0
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Silent Control)",
        "communication_enabled": false,
        "scarcity_factor": 1.0
      },
      {
        "group_name": "Group B (Grounded Lexicon)",
        "communication_enabled": true,
        "scarcity_factor": 1.0
      }
    ],
    "primary_metrics": [
      "signal_accuracy",
      "mutual_information_ise",
      "convention_convergence",
      "communities",
      "survival_rate"
    ],
    "supports_3d": false,
    "limitations_note": "Mutual information is estimated across discrete 8-context x discrete symbol co-occurrence contingency counts.",
    "formula_latex": "I(S;E) = \\sum_{s\\in\\mathcal{S}}\\sum_{e\\in\\mathcal{E}} p(s,e)\\log_2\\!\\left(\\frac{p(s,e)}{p(s)\\,p(e)}\\right)"
  },
  {
    "key": "exp07_cooperation_tradeoff",
    "number": 7,
    "domain": "Social Intelligence",
    "title": "Cooperation vs Betrayal & Resource Inequality",
    "short_name": "Cooperation & Gini",
    "scientific_question": "How does resource scarcity alter cooperation rates, reciprocity, and wealth inequality (Gini coefficient G)?",
    "hypothesis": "Moderate scarcity strengthens cooperative clustering and trust, whereas extreme scarcity spikes competition and energy Gini concentration.",
    "variables": [
      {
        "name": "scarcity_factor",
        "type": "float",
        "min": 0.4,
        "max": 1.6,
        "default": 0.65
      },
      {
        "name": "policy_mode",
        "type": "categorical",
        "options": [
          "ppo_sparse",
          "mappo"
        ],
        "default": "mappo"
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Extreme Scarcity)",
        "scarcity_factor": 0.45,
        "policy_mode": "ppo_sparse"
      },
      {
        "group_name": "Group B (Balanced Scarcity)",
        "scarcity_factor": 0.9,
        "policy_mode": "mappo"
      },
      {
        "group_name": "Group C (Abundant Ecosystem)",
        "scarcity_factor": 1.45,
        "policy_mode": "mappo"
      }
    ],
    "primary_metrics": [
      "cooperation_ratio",
      "gini_energy",
      "trade_volume",
      "avg_trust",
      "survival_rate"
    ],
    "supports_3d": true,
    "plot_3d": {
      "title": "Cooperation, Inequality & Survival",
      "x": "cooperation_ratio",
      "y": "gini_energy",
      "z": "survival_rate"
    },
    "limitations_note": "Gini G measures instantaneous internal organism energy distribution rather than fixed capital stocks.",
    "formula_latex": "G = \\frac{2\\sum_{i=1}^{n} i\\,e_{(i)}}{n\\sum_{i=1}^{n} e_{(i)}} - \\frac{n+1}{n},\\quad R_{\\mathrm{coop}} = \\frac{\\sum C_{ab}}{\\sum C_{ab} + \\sum K_{ab}}"
  },
  {
    "key": "exp08_theory_of_mind",
    "number": 8,
    "domain": "Social Intelligence",
    "title": "Social Cognition & Theory of Mind",
    "short_name": "Theory of Mind",
    "scientific_question": "Do organisms equipped with Graph Attention (GAT) relational beliefs outperform kinematic-only or isolated baselines in predicting peer intent?",
    "hypothesis": "Relational GAT peer modeling raises cooperative alignment and reduces false-belief prediction asymmetry during multi-agent encounters.",
    "variables": [
      {
        "name": "policy_mode",
        "type": "categorical",
        "options": [
          "ppo_sparse",
          "mappo"
        ],
        "default": "mappo"
      },
      {
        "name": "communication_enabled",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Asocial / Silent)",
        "policy_mode": "ppo_sparse",
        "communication_enabled": false
      },
      {
        "group_name": "Group B (Local PPO + Signals)",
        "policy_mode": "ppo_sparse",
        "communication_enabled": true
      },
      {
        "group_name": "Group C (GAT + MAPPO Peer Model)",
        "policy_mode": "mappo",
        "communication_enabled": true
      }
    ],
    "primary_metrics": [
      "false_belief_asymmetry",
      "cooperation_ratio",
      "avg_trust",
      "communities",
      "avg_intelligence"
    ],
    "supports_3d": false,
    "limitations_note": "False-belief asymmetry measures divergence between ego self-error and peer-estimated trust discrepancy.",
    "formula_latex": "\\Delta_{\\mathrm{FB}} = E_{\\mathrm{self}}\\!\\left(1 - 0.35\\,R_{\\mathrm{coop}}\\right),\\quad \\mathbf{h}^{\\mathrm{GAT}}_i = \\sigma\\!\\left(\\sum_{j\\in\\mathcal{N}_i}\\alpha_{ij}\\mathbf{W}\\mathbf{f}_j\\right)"
  },
  {
    "key": "exp09_personality_identity",
    "number": 9,
    "domain": "Social Intelligence",
    "title": "Personality & Behavioral Identity Stability",
    "short_name": "Personality Traits",
    "scientific_question": "Does heritable genetic diversification produce consistent behavioral personalities across time and improve niche utilization?",
    "hypothesis": "Normal mutation diversity generates stable action-profile clusters (Explorers, Builders, Socializers) with higher niche diversity than low-mutation uniform cohorts.",
    "variables": [
      {
        "name": "mutation_scale",
        "type": "float",
        "min": 0.1,
        "max": 2.2,
        "default": 1.0
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Low Behavioral Variance)",
        "mutation_scale": 0.15
      },
      {
        "group_name": "Group B (Adaptive Variance)",
        "mutation_scale": 1.0
      },
      {
        "group_name": "Group C (High Diversification)",
        "mutation_scale": 1.85
      }
    ],
    "primary_metrics": [
      "behavioral_diversity",
      "role_specialization_entropy",
      "genetic_diversity",
      "avg_fitness"
    ],
    "supports_3d": false,
    "limitations_note": "Behavioral identity consistency uses action-entropy dispersion across surviving cohorts.",
    "formula_latex": "H_{\\mathrm{role}} = -\\sum_{r} p_r \\ln p_r,\\quad D_{\\mathrm{beh}} = 0.6\\,D_{\\mathrm{gen}} + 0.4\\,H_{\\mathrm{role}}"
  },
  {
    "key": "exp10_cultural_evolution",
    "number": 10,
    "domain": "Social Intelligence",
    "title": "Cultural Evolution & Knowledge Accumulation",
    "short_name": "Cultural Evolution",
    "scientific_question": "Does vertical and horizontal blueprint transmission sustain cumulative invention complexity across generations?",
    "hypothesis": "Enabled cultural transmission yields significantly more inventions, multi-component structures, and higher adoption counts than individual trial-and-error alone.",
    "variables": [
      {
        "name": "social_learning_enabled",
        "type": "boolean",
        "default": true
      },
      {
        "name": "cultural_transmission",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Individual Only)",
        "social_learning_enabled": false,
        "cultural_transmission": false
      },
      {
        "group_name": "Group B (Vertical Only)",
        "social_learning_enabled": false,
        "cultural_transmission": true
      },
      {
        "group_name": "Group C (Full Cumulative Culture)",
        "social_learning_enabled": true,
        "cultural_transmission": true
      }
    ],
    "primary_metrics": [
      "inventions",
      "structures",
      "qd_coverage",
      "trade_volume",
      "avg_intelligence"
    ],
    "supports_3d": false,
    "limitations_note": "Cultural inheritance tracks verified blueprint propagation and structure construction events.",
    "formula_latex": "Q_{\\mathrm{cult}} = \\frac{|\\mathcal{C}_{\\mathrm{occupied}}|}{|\\mathcal{C}_{\\mathrm{archive}}|},\\quad N_{\\mathrm{adopt}}(t) = \\sum_{k} A_k(t)"
  },
  {
    "key": "exp11_deception_honesty",
    "number": 11,
    "domain": "Social Intelligence",
    "title": "Deception, Signal Reliability & Honesty Equilibrium",
    "short_name": "Deception vs Honesty",
    "scientific_question": "Under competitive conflict, how does signal noise or tactical deception impact collective trust and signal accuracy?",
    "hypothesis": "Permitting competitive deception reduces early listener trust and pushes adaptive listeners toward selective verification.",
    "variables": [
      {
        "name": "deception_enabled",
        "type": "boolean",
        "default": true
      },
      {
        "name": "scarcity_factor",
        "type": "float",
        "min": 0.4,
        "max": 1.5,
        "default": 0.7
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Enforced Honesty)",
        "deception_enabled": false,
        "scarcity_factor": 0.7
      },
      {
        "group_name": "Group B (Deception Permitted)",
        "deception_enabled": true,
        "scarcity_factor": 0.7
      }
    ],
    "primary_metrics": [
      "signal_accuracy",
      "deception_rate",
      "avg_trust",
      "conflict_rate",
      "survival_rate"
    ],
    "supports_3d": false,
    "limitations_note": "Deception proxy reflects competitive mismatch events relative to communicated context consistency.",
    "formula_latex": "\\rho_{\\mathrm{dec}} = (1 - \\mathrm{Acc}_{\\mathrm{sig}})\\cdot 0.45 + 0.12\\,\\mathrm{Rate}_{\\mathrm{conflict}}"
  },
  {
    "key": "exp12_social_relationships",
    "number": 12,
    "domain": "Social Intelligence",
    "title": "Social Bonding, Emotional Contagion & Isolation",
    "short_name": "Social Bonds",
    "scientific_question": "How do social contagion and persistent community bonds buffer organisms against physiological stress and mortality?",
    "hypothesis": "Bonded groups with affective resonance stabilize stress variance and improve collective survival relative to isolated/contagion-off baselines.",
    "variables": [
      {
        "name": "emotional_contagion",
        "type": "boolean",
        "default": true
      },
      {
        "name": "communication_enabled",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Isolated / No Contagion)",
        "emotional_contagion": false,
        "communication_enabled": false
      },
      {
        "group_name": "Group B (Bonded No Contagion)",
        "emotional_contagion": false,
        "communication_enabled": true
      },
      {
        "group_name": "Group C (Bonded + Contagion)",
        "emotional_contagion": true,
        "communication_enabled": true
      }
    ],
    "primary_metrics": [
      "avg_trust",
      "communities",
      "valence_mean",
      "arousal_mean",
      "survival_rate"
    ],
    "supports_3d": false,
    "limitations_note": "Contagion operates strictly through neighbor mean valence weighted blending (contagion_strength=0.28).",
    "formula_latex": "v_i(t+1) = (1-\\gamma)v_i(t) + \\gamma\\left[(1-\\kappa)v^*_i + \\kappa\\frac{1}{|\\mathcal{N}_i|}\\sum_{j\\in\\mathcal{N}_i}v_j(t)\\right]"
  },
  {
    "key": "exp13_biodiversity_coevolution",
    "number": 13,
    "domain": "Ecological & Collective",
    "title": "Biodiversity, Competition & Speciation Dynamics",
    "short_name": "Biodiversity",
    "scientific_question": "Do continental terrain heterogeneity and adaptive mutation foster sustained species richness (Shannon H', Simpson D)?",
    "hypothesis": "Multi-continent ecosystems sustain significantly higher Shannon diversity H' and lower dominance concentration than homogeneous flat/arid plains.",
    "variables": [
      {
        "name": "mutation_scale",
        "type": "float",
        "min": 0.4,
        "max": 2.0,
        "default": 1.25
      },
      {
        "name": "scarcity_factor",
        "type": "float",
        "min": 0.5,
        "max": 1.5,
        "default": 1.0
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Low Speciation Pressure)",
        "mutation_scale": 0.5,
        "scarcity_factor": 1.25
      },
      {
        "group_name": "Group B (Adaptive Coevolution)",
        "mutation_scale": 1.25,
        "scarcity_factor": 0.9
      }
    ],
    "primary_metrics": [
      "shannon_h",
      "simpson_d",
      "active_species",
      "genetic_diversity",
      "survival_rate"
    ],
    "supports_3d": false,
    "limitations_note": "Species classification tracks genomic cosine/L1 divergence threshold in TaxonomyTracker.",
    "formula_latex": "H' = -\\sum_{k=1}^{K} p_k \\ln p_k,\\quad D = 1 - \\sum_{k=1}^{K} p_k^2"
  },
  {
    "key": "exp14_ecosystem_resilience",
    "number": 14,
    "domain": "Ecological & Collective",
    "title": "Environmental Shock & Ecosystem Resilience",
    "short_name": "Resilience & Shocks",
    "scientific_question": "Which cognitive and social architectures minimize recovery time T_recovery after acute environmental hazard/volatility shocks?",
    "hypothesis": "Adaptive Self-Models + MAPPO shelter construction reduce population crash depth and accelerate post-shock recovery compared to non-learning controls.",
    "variables": [
      {
        "name": "environment_volatility",
        "type": "float",
        "min": 0.0,
        "max": 1.0,
        "default": 0.85
      },
      {
        "name": "construction_enabled",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Low Volatility Baseline)",
        "environment_volatility": 0.1,
        "learning_enabled": true,
        "construction_enabled": true
      },
      {
        "group_name": "Group B (Shock without Learning)",
        "environment_volatility": 0.85,
        "learning_enabled": false,
        "policy_mode": "neat_pure",
        "construction_enabled": false
      },
      {
        "group_name": "Group C (Shock with Adaptive AI + Shelter)",
        "environment_volatility": 0.85,
        "learning_enabled": true,
        "policy_mode": "mappo",
        "construction_enabled": true
      }
    ],
    "primary_metrics": [
      "recovery_time_t",
      "survival_rate",
      "structures",
      "qd_coverage",
      "avg_fitness"
    ],
    "supports_3d": true,
    "plot_3d": {
      "title": "Volatility, Infrastructure & Survival",
      "x": "environment_volatility",
      "y": "structures",
      "z": "survival_rate"
    },
    "limitations_note": "Volatility perturbation injects periodic resource/hazard cycling every 18 ticks.",
    "formula_latex": "T_{\\mathrm{recovery}} = \\min\\{t > t_{\\mathrm{shock}} : N(t) \\ge 0.85\\,N_0\\} - t_{\\mathrm{crash}}"
  },
  {
    "key": "exp15_exploration_curiosity",
    "number": 15,
    "domain": "Ecological & Collective",
    "title": "Exploration, Play & Epistemic Curiosity",
    "short_name": "Epistemic Curiosity",
    "scientific_question": "Does intrinsic RND+ICM curiosity drive greater Information Gain (IG) and biome/invention discovery than survival-only baselines?",
    "hypothesis": "Curiosity-modulated policies explore more unique biomes, discover more blueprints, and fill more MAP-Elites behavioral niches.",
    "variables": [
      {
        "name": "emotion_enabled",
        "type": "boolean",
        "default": true
      },
      {
        "name": "learning_enabled",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (No Affective Curiosity)",
        "emotion_enabled": false,
        "learning_enabled": false,
        "policy_mode": "neat_pure"
      },
      {
        "group_name": "Group B (PPO + Epistemic RND/ICM)",
        "emotion_enabled": true,
        "learning_enabled": true,
        "policy_mode": "ppo_sparse"
      }
    ],
    "primary_metrics": [
      "info_gain_ig",
      "qd_coverage",
      "inventions",
      "avg_intelligence",
      "survival_rate"
    ],
    "supports_3d": false,
    "limitations_note": "Information gain tracks visited-biome breadth and MAP-Elites cell discovery expansion.",
    "formula_latex": "\\mathrm{IG} = 0.55\\,Q_{\\mathrm{MAP\\text{-}Elites}} + 0.45\\,\\frac{|\\mathcal{B}_{\\mathrm{visited}}|}{10},\\quad r^{\\mathrm{RND}}_t = \\|\\hat{f}_\\phi(o_t) - f_{\\bar{\\phi}}(o_t)\\|_2^2"
  },
  {
    "key": "exp16_division_of_labor",
    "number": 16,
    "domain": "Ecological & Collective",
    "title": "Social Stratification & Role Specialization",
    "short_name": "Role Specialization",
    "scientific_question": "Does community formation induce emergent division of labor (foragers, builders, communicators, pioneers) that boosts group surplus?",
    "hypothesis": "Cooperative communities with enabled construction and trade exhibit higher specialization entropy and total material throughput than unorganized crowds.",
    "variables": [
      {
        "name": "construction_enabled",
        "type": "boolean",
        "default": true
      },
      {
        "name": "communication_enabled",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Unstructured Individual)",
        "construction_enabled": false,
        "communication_enabled": false
      },
      {
        "group_name": "Group B (Constructive Collective)",
        "construction_enabled": true,
        "communication_enabled": true,
        "policy_mode": "mappo"
      }
    ],
    "primary_metrics": [
      "role_specialization_entropy",
      "structures",
      "trade_volume",
      "communities",
      "avg_fitness"
    ],
    "supports_3d": false,
    "limitations_note": "Role specialization derives from skill divergence across foraging, construction, communication, and innovation.",
    "formula_latex": "H_{\\mathrm{spec}} = -\\sum_{r\\in\\mathcal{R}} p(r)\\ln p(r),\\quad \\text{Role}(i) = \\arg\\max_{k} s_{i,k}"
  },
  {
    "key": "exp17_risk_perception",
    "number": 17,
    "domain": "Ecological & Collective",
    "title": "Mortality Awareness & Temporal Risk Sensitivity",
    "short_name": "Risk Sensitivity",
    "scientific_question": "Does hazard-aware predictive modeling (World Model MPC + Self-Model risk tracking) extend lifespan under lethal hazards?",
    "hypothesis": "Organisms integrating self-risk awareness and affective fear caution suffer lower hazard mortality and longer lifespans than blind risk-neutral cohorts.",
    "variables": [
      {
        "name": "self_model_mode",
        "type": "categorical",
        "options": [
          "none",
          "adaptive"
        ],
        "default": "adaptive"
      },
      {
        "name": "enable_hazards",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Risk-Blind Baseline)",
        "self_model_mode": "none",
        "emotion_enabled": false,
        "enable_hazards": true
      },
      {
        "group_name": "Group B (Hazard-Aware Calibration)",
        "self_model_mode": "adaptive",
        "emotion_enabled": true,
        "enable_hazards": true
      }
    ],
    "primary_metrics": [
      "avg_lifespan",
      "hazard_mortality_rate",
      "self_error",
      "survival_rate",
      "avg_fitness"
    ],
    "supports_3d": false,
    "limitations_note": "Hazard exposure is physically computed by EnvironmentState storm/disease fields without bypass.",
    "formula_latex": "M_{\\mathrm{haz}} = \\frac{N_{\\mathrm{dead,hazard}}}{N_{\\mathrm{total}}},\\quad \\Delta H_{\\mathrm{net}} = h_t(1 - 0.75\\,S_{\\mathrm{shelter}})\\cdot 4.5"
  },
  {
    "key": "exp18_collective_intelligence",
    "number": 18,
    "domain": "Ecological & Collective",
    "title": "Collective Intelligence & Group Decision Synergy",
    "short_name": "Collective Intelligence",
    "scientific_question": "When do cooperative collectives exhibit positive collective synergy G_c = P_group - mean(P_individual)?",
    "hypothesis": "Centralized-critic MAPPO populations with active signaling and social learning realize measurably positive collective gain G_c over isolated individual learners.",
    "variables": [
      {
        "name": "policy_mode",
        "type": "categorical",
        "options": [
          "ppo_sparse",
          "mappo"
        ],
        "default": "mappo"
      },
      {
        "name": "communication_enabled",
        "type": "boolean",
        "default": true
      },
      {
        "name": "social_learning_enabled",
        "type": "boolean",
        "default": true
      }
    ],
    "groups": [
      {
        "group_name": "Group A (Isolated Individual Baseline)",
        "policy_mode": "ppo_sparse",
        "communication_enabled": false,
        "social_learning_enabled": false
      },
      {
        "group_name": "Group B (Communicating Individuals)",
        "policy_mode": "ppo_sparse",
        "communication_enabled": true,
        "social_learning_enabled": true
      },
      {
        "group_name": "Group C (MAPPO Collective Synergy)",
        "policy_mode": "mappo",
        "communication_enabled": true,
        "social_learning_enabled": true
      }
    ],
    "primary_metrics": [
      "collective_gain_gc",
      "cooperation_ratio",
      "communities",
      "inventions",
      "avg_fitness"
    ],
    "supports_3d": true,
    "plot_3d": {
      "title": "Cooperation vs Inventions vs Collective Gain",
      "x": "cooperation_ratio",
      "y": "inventions",
      "z": "collective_gain_gc"
    },
    "limitations_note": "Collective gain G_c contrasts group-run composite task performance against isolated individual baseline mean.",
    "formula_latex": "G_c = P_{\\mathrm{group}} - \\bar{P}_{\\mathrm{ind}} + 0.15\\,R_{\\mathrm{coop}} + 0.05\\,N_{\\mathrm{inv}}"
  }
];
