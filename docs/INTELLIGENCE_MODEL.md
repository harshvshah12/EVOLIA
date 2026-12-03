# Intelligence Model

## PyTorch Neural Decision Architecture (`evolia/intelligence/brain.py`)

Each organism runs an individual `EvoliaBrain(nn.Module)`:
- **Input Observation (`OBS_DIM = 24`)**: energy ratio, health ratio, hydration, normalized age, biome, local food/water/wood/stone+minerals, hazard pressure, shelter factor, nearest food vector `(fdx, fdy)`, nearest peer vector `(ndx, ndy)`, peer trust, local density, affective states (`fear`, `curiosity`, `stress`, `attachment`), inventory levels, and heard communication signal.
- **Evolvable Sparse Topology**: `fc_in` (`24 -> hidden_size`), `fc_hid` (`hidden_size -> hidden_size`) with residual connection and NEAT-style binary connectivity masks (`mask_in`, `mask_hid`), plus `fc_policy` (`hidden_size + 24 -> 16 actions`) and `fc_value` (`hidden_size -> 1`).
- **Neuroevolution**: On reproduction, `clone_and_mutate()` copies overlapping weights, applies Gaussian mutations, and toggles structural connections (`topology_mutations`).
- **Metabolic Cost**: Brain energy consumption scales directly with active connection count (`0.015 + 0.00004 * connections`).
- **Behavioral Intelligence Benchmark**: `Organism.compute_metrics()` derives `intelligence_score` strictly from measured RL `avg_reward`, memory utilization, acquired skills, learning update count, and creative output.
