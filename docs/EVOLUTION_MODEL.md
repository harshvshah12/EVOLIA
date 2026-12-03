# Evolution Model

## Modular Genome (`evolia/genetics/genome.py`)

Each organism carries **26 bounded continuous genes** organized into five functional groups:
- **Physical**: `body_size`, `movement_speed`, `strength`, `sensory_range`, `energy_efficiency`
- **Cognitive**: `learning_rate`, `memory_capacity`, `exploration_tendency`, `curiosity_drive`, `hidden_neurons`, `neural_plasticity`
- **Social**: `cooperation_tendency`, `aggression_tendency`, `communication_skill`, `attachment_tendency`, `imitation_tendency`
- **Construction**: `building_efficiency`, `wood_preference`, `stone_preference`, `mineral_preference`, `experimentation_drive`
- **Reproductive**: `fertility`, `reproduction_threshold`, `mutation_rate`, `offspring_count`, `sexual_tendency`

## Inheritance, Mutation & Speciation

- **Asexual & Sexual Reproduction**: Depending on `sexual_tendency` and nearby same-species partners, offspring inherit either single-parent genes or uniform crossover + blending from two parents, followed by Gaussian perturbations bounded within `GENE_SPECS`.
- **Speciation**: `TaxonomyTracker.classify_offspring()` computes normalized Euclidean genetic distance from the parent species centroid. When distance reaches `divergence_threshold` (`0.22`), a new `SpeciesRecord` branches off with its own `parent_species_id`, color, and morphology.
- **Fitness Separation**: `fitness_score` (survival, gathering efficiency, energy, sociality) is tracked separately from actual reproductive success (`offspring_count`).
