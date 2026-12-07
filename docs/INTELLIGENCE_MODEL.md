# Intelligence Model & Multi-Algorithm Architecture

EVOLIA separates simulation physics (`simulation/engine.py`, `world/`) from modular neural intelligence (`intelligence/`), backed by explicit efficiency via shared species-level representation hubs (`SpeciesCognitiveHub`) paired with lightweight per-organism policies (`EvoliaBrain`).

## 9-Module Neural Intelligence Stack

1. **Perception & Novelty (`intelligence/perception.py`)**: Shared species **2D Spatial Patch CNN Autoencoder** (`4x5x5 -> 8`) + **RND (Random Network Distillation)** novelty predictor.
2. **Decision-Making (`intelligence/brain.py`)**: Primary **Clipped PPO (`ppo_sparse`, `clip_eps=0.2`, GAE)** actor-critic, plus selectable **`gru_ppo`** (PyTorch `GRUCell`), **`mappo`**, and **`neat_pure`** variants.
3. **Memory (`intelligence/memory.py`)**: 5-tier symbolic/spatial/episodic/semantic/social memory + **Differentiable Key-Value Cosine Attention Memory (`DifferentiableMemoryBank`)** directly modulating action logits.
4. **Learning & Adaptation (`intelligence/brain.py`, `world_model.py`)**: Online Clipped PPO actor-critic updates, differentiable memory recall, and batched self-supervised world-model updates.
5. **Genetic Inheritance & Neuroevolution (`genetics/genome.py`, `brain.py`, `governance.py`)**: 26-gene genome + NEAT structural connection masks under explicit brain metabolic cost (`0.015 + 0.00004 * connections`) + **MAP-Elites Behavioral Quality-Diversity Archive**.
6. **Social Intelligence (`intelligence/social_gnn.py`, `social/interactions.py`)**: Permutation-invariant **Graph Attention Network (`SocialGAT`)**, **MAPPO Centralized Critic**, and emergent 8x8 symbolic communication lexicons.
7. **Motivational & Affective Control (`emotions/affect.py`)**: 8 bounded homeostatic control modulators driven by deficits, hazard pressure, RND novelty, and ICM prediction error—explicitly framed as **`non_conscious_homeostatic_control_state`**.
8. **Creativity & Constrained Construction (`innovation/construction.py`)**: Compositional blueprint synthesis strictly gated by physical terrain/support/material conservation with explicit rejection auditing.
9. **Predictive World Modelling & Governance (`intelligence/world_model.py`, `governance.py`, `benchmarks.py`)**: 2-head **Deep Ensemble World Model** with 1-step batched MPC planning, Expected Calibration Error (`ECE`), 12 independent raw intelligence benchmarks (`bench-v2.0`), weight checkpointing/rollback, and reward-hacking audits.

See [NEURAL_ALGORITHM_RESEARCH.md](NEURAL_ALGORITHM_RESEARCH.md) for the complete evaluation matrix of 77 candidate algorithms.
