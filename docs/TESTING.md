# Testing & Scientific Validation (`backend/tests/test_simulation.py`)

Run the automated validation suite:

```powershell
cd e:\EVOLIA\backend
python -m pytest tests/test_simulation.py -v
```

## Verified Scientific & System Properties

1. **Starvation Physics**: Organisms cannot survive indefinitely when energy and food remain zero.
2. **Reproduction & Ancestry**: Reproduction obeys energy/age thresholds and registers valid parent links & species.
3. **Mutation Constraints**: Offspring genes always stay bounded within `GENE_SPECS`.
4. **Genetic Consistency**: Zero mutation scale produces exact gene inheritance across reproduction.
5. **Deceased Immutability**: Dead organisms never move, act, or update learning buffers.
6. **Atomic Resource Consumption**: Per-tile cycle locks forbid double-consuming tile resources in one tick.
7. **Clipped PPO Updates vs Disabled Learning**: Online learning modifies PPO parameters (`learning_updates > 0`) while disabled learning freezes weights bit-for-bit.
8. **Physical Construction Validation**: Invalid terrain/support/material builds fail deterministically and record audited `rejection_reasons`.
9. **Social Relationship & Lexicon Telemetry**: Undirected relationship symmetry and communication signals match metrics.
10. **Seeded Determinism & Snapshot Replay**: Identical random seeds produce identical trajectories, and compressed snapshots restore exact state.
11. **God Mode Gate & Multi-Clause Interventions**: Observer Mode enforces HTTP 403 until unlocked; zone-targeted Boons, Banes, Wrath, Temple worship, and compound commands apply cleanly.
12. **Differentiable Memory Impact**: Content-addressable key-value memory directly alters future action probabilities.
13. **12-Axis Benchmarks & Decomposition**: Independent raw benchmarks, uncertainties, and inheritance vs learning vs reward vs reproduction checks.
14. **Multi-Architecture & Calibration Validation**: `ppo_sparse`, `gru_ppo`, `mappo`, and `neat_pure` pass conservation invariants, Species Hub calibration (`ECE`), and MAP-Elites QD tracking.
15. **Social Learning Ablation, Statistical CIs, Checkpointing & 15 AI Tools**: Verified CI/Cohen's *d*/*p*-value computation, weight checkpoint rollback, and non-conscious framing.
