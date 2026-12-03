# Research Methodology

## Core Principle
**Create the rules of the universe, not the answers to its evolution.**

- **No Fabricated Scores**: Intelligence, fitness, utility, novelty, and community cohesion are computed directly from observed state transitions and outcomes.
- **Controlled Multi-Seed Experiments**: `evolia/simulation/experiments.py` pairs identical seeds across toggled rules (`learning_ablation`, `resource_scarcity`, `communication_ablation`, `social_learning_ablation`) and reports means and standard deviations with explicit methodological caveats against inferring causation from small sample runs.
- **Observer Grounding**: Gemini receives only live read-only tool outputs and must mark forecasts as uncertain predictions.
