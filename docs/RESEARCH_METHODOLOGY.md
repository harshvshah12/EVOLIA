# Research Methodology & Scientific Validation

## Core Principle
**Create the rules of the universe, not the answers to its evolution.**

- **No Arbitrary Single Intelligence Metric**: `intelligence/benchmarks.py` (`bench-v2.0`) computes **12 independent benchmarks** (`navigation_spatial`, `memory_retention`, `learning_speed`, `generalization`, `problem_solving`, `planning`, `environmental_adaptation`, `social_learning`, `cooperation`, `communication`, `construction`, `novelty_innovation`) with raw scores, trial counts, task difficulty, and binomial standard-error uncertainty.
- **Explicit Capability Separation**: Reports keep **inherited genetic priors**, **lifetime learning scores**, **calculated RL reward**, and **actual reproductive offspring** strictly distinct.
- **Controlled Multi-Seed Statistical Analysis**: `evolia/simulation/experiments.py` supports architecture comparisons (`ppo_sparse`, `gru_ppo`, `mappo`, `neat_pure`) and rule ablations (`learning_ablation`, `resource_scarcity`, `communication_ablation`, `social_learning_ablation`), computing means, standard deviations, **95% confidence intervals**, **Cohen's *d* effect sizes**, **$p$-values**, World-Model **Calibration ECE**, MAP-Elites **QD coverage**, and full **physical invariant verification**.
- **Model Governance & Anti-Wireheading**: Every run hashes hyperparameters/schemas, supports neural checkpointing & rollback, and runs a correlation audit between internal RL reward and real survival/energy/offspring outcomes.
- **Observer Grounding**: Gemini operates exclusively via 15 read-only tools, must label predictions as uncertain, and must never describe numerical affective states as sentience.
