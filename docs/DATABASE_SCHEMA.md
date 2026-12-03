# Database Schema (`evolia/db/models.py`)

EVOLIA uses SQLAlchemy 2.0 with versioned schema tracking (`schema_migrations` = `001_initial_16_tables`), supporting SQLite locally and PostgreSQL via `DATABASE_URL`.

## Tables
1. `worlds`: World configuration, seed, dimensions, and terrain preset.
2. `world_snapshots`: Periodic metrics plus compressed `state_blob` for deterministic replay/resume.
3. `species`: Ancestry (`parent_species_id`), origin/extinction ticks, peak population, morphology.
4. `organisms`: Living and deceased organism records, energy, health, fitness, intelligence, role.
5. `genomes`: 26-gene JSON payloads, signature hash, mutation count.
6. `brain_configs`: PyTorch topology (`input_dim`, `hidden_neurons`, `active_connections`, `learning_updates`).
7. `memories`: Periodic composite summaries of organism 5-tier memories.
8. `relationships`: Pairwise `familiarity`, `trust`, `cooperation`, `conflict`, `attachment`.
9. `structures`: Spatial coordinates, components, durability, community link.
10. `inventions`: Blueprint records, creator, problem solved, novelty/utility/efficiency/adoption.
11. `communities`: Emergent settlement centroids, cohesion, trade volume.
12. `community_members`: Organism-to-community membership records.
13. `events`: Chronological genesis, speciation, extinction, invention, and environmental events.
14. `experiments`: Controlled experiment definitions and hypotheses.
15. `experiment_results`: Per-seed, per-variant quantitative outcomes.
16. `simulation_sessions`: Active daemon session metadata and last tick.
