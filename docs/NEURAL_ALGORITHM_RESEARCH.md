# EVOLIA Neural Algorithm Research & Justification Matrix

This document systematically evaluates **77 candidate neural architectures, learning algorithms, multi-agent methods, neuroevolution/QD approaches, generative models, world models, and uncertainty estimators** for EVOLIA's artificial-life platform.

**Design Mandate**: Prioritise scientific validity, observable emergent behaviour, deterministic reproducibility, real-time CPU/serverless throughput (`<90 ms/tick` for hundreds of organisms), and measurable contribution over indiscriminate algorithm stacking.

---

## Summary Breakdown

| Category | Evaluated | Included (Core) | Included (Experimental) | Rejected / Deferred |
| :--- | :---: | :---: | :---: | :---: |
| Core Network Topologies | 12 | 3 (`MLP`, `2D CNN`, `GAT`) | 1 (`GRU`) | 8 (`DNN`, `3D CNN`, `RNN`, `LSTM`, `Transformer`, `ViT`, `GNN`, `SNN`) |
| Representation & Memory | 7 | 4 (`Autoencoder`, `SSL`, `Memory Networks`, `Diff. Memory`) | 0 | 3 (`VAE`, `VQ-VAE`, `Contrastive`) |
| Single-Agent RL | 16 | 3 (`PPO`, `Actor-Critic`, `Model-Based RL`) | 0 | 13 (`Tabular Q`, `DQN`, `Double`, `Dueling`, `Rainbow`, `REINFORCE`, `A2C`, `A3C`, `TRPO`, `DDPG`, `TD3`, `SAC`, `HER`) |
| Multi-Agent RL | 9 | 3 (`IPPO`, `Hierarchical MARL`, `Learned Comm`) | 1 (`MAPPO`) | 5 (`MADDPG`, `QMIX`, `VDN`, `COMA`, `Mean-Field RL`) |
| Neuroevolution & QD | 10 | 5 (`NEAT`, `GA`, `Novelty Search`, `MAP-Elites`, `QD`) | 0 | 5 (`HyperNEAT`, `CoDeepNEAT`, `ES`, `CMA-ES`, `POET`) |
| Generative & Synthesis | 7 | 1 (`Constrained Neural Synthesis`) | 0 | 6 (`GAN`, `cGAN`, `Diffusion`, `Autoregressive`, `Flows`, `EBM`) |
| World Models & Uncertainty | 10 | 3 (`World Models`, `MPC`, `Deep Ensembles`) | 0 | 7 (`RSSM`, `Dreamer`, `Neural ODE`, `Neural SDE`, `PINN`, `Neural Operators`, `BNN`) |
| Imitation & Curiosity | 6 | 4 (`Imitation Learning`, `ICM`, `RND`, `Multi-Objective RL`) | 0 | 2 (`Behaviour Cloning`, `IRL`) |
| **Total** | **77** | **26** | **2** | **49** |

---

## Live Architecture Selection Rationale

### 1. Perception (`evolia/intelligence/perception.py`)
- **Selected**: Shared species-level **2D Spatial Patch CNN + Autoencoder** (`Conv2d(4->8, k=3)` over local `5x5` food/water/hazard/structure tiles) + **RND (Random Network Distillation)** novelty predictor.
- **Why**: Spatial patches exhibit local translation structure well-suited to compact convolutions, while species-level sharing & batched inference prevent assigning heavyweight CNNs to every single organism. RND distinguishes genuinely unfamiliar biomes from random noise.
- **Rejected**: `ViT` (needs pixel resolution & MFLOPs), `3D CNN` (redundant compute overhead when combined with `GRU` / memory), `VAE`/`VQ-VAE` (posterior/codebook collapse on non-stationary lifetime buffers).

### 2. Decision Policy, Memory & Learning (`evolia/intelligence/brain.py`, `memory.py`)
- **Selected**: **Clipped PPO (`PPO-Clip`)** actor-critic with GAE advantages + optional **`GRU` recurrent mode** (`gru_ppo`) + **Key-Value Differentiable Memory Attention**.
- **Why**: Clipped PPO prevents policy collapse when environmental hazards spike and maintains strict seed reproducibility (unlike `A3C`). Cosine attention over bounded episodic keys allows historical outcomes to directly shift present action logits.
- **Rejected**: `DQN` variants (greedy max-Q and double-network bloat), `TRPO` (O(Hessian) conjugate gradients per organism), `A3C` (non-deterministic race updates break seeded reproducibility), `Transformer` (`O(L^2)` per agent per tick violates CPU constraints).

### 3. Multi-Agent Social Intelligence (`evolia/intelligence/social_gnn.py`, `civilization/`, `social/`)
- **Selected**: **Graph Attention Network (`GAT`)** over dynamic local peers (`K<=8`) paired with **Centralized Cooperative Critic (`MAPPO` experimental preset)** + **Learned Emergent Lexicon Protocol** + **Hierarchical Community Roles**.
- **Why**: Unlike `MADDPG` (fixed N) or `QMIX`/`VDN` (enforces pure global cooperation), `GAT + MAPPO` is permutation-invariant across dynamic births/deaths and preserves selective ally/threat attention in mixed-motive worlds.

### 4. Neuroevolution, Quality-Diversity & Innovation (`genetics/genome.py`, `innovation/construction.py`, `intelligence/governance.py`)
- **Selected**: **26-Gene GA + NEAT Sparse Topology Evolution** + **MAP-Elites Behavioral QD Archive** + **Constrained Neural Blueprint Synthesis**.
- **Why**: NEAT evolves hidden width and structural connection density under explicit metabolic brain cost (`cost = 0.015 + 0.00004 * connections`). MAP-Elites prevents premature collapse onto a single niche strategy. Construction obeys strict inventory/physics validation with explicit rejection auditing.

### 5. World Model, MPC Lookahead & Uncertainty (`intelligence/world_model.py`)
- **Selected**: Shared species-level **2-Head Deep Ensemble World Model** (`[obs(24), act(19)] -> delta_energy, delta_health, hazard, reward`) + **1-step MPC Lookahead** + **ICM Prediction Residual** + **Expected Calibration Error (`ECE`)**.
- **Why**: Deep Ensembles capture epistemic uncertainty cleanly and improve 1-step planning without 15-step `Dreamer` rollout latency or violating explicit simulator physics (`PINNs`/`Neural ODEs` rejected because deterministic explicit conservation rules are ground truth).

---

*Note: Complete per-algorithm machine-readable evaluation schemas (including exact I/O shapes, complexity, benchmarks, and limitations for all 77 algorithms) live in [`evolia/intelligence/algorithm_registry.py`](../backend/evolia/intelligence/algorithm_registry.py) and are served live at `GET /api/intelligence/overview`.*
