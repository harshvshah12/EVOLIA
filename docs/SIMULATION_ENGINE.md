# Simulation Engine Specification

## Tick Lifecycle (`SimulationWorld._step_once`)

Each simulation tick executes deterministically in the following order:

1. **Tick Reset & Climate Step**: `env.reset_tick_locks()` clears single-cycle resource consumption masks; `env.step_climate_and_resources(tick)` updates seasonal temperature, rainfall, humidity, wind, resource regeneration, hazard decay, and stochastic hazard spawning.
2. **Structural Weathering**: `construction.step_structures()` applies environmental wear and records persistence ticks on active invention blueprints.
3. **Spatial Index Rebuild**: All living organisms are inserted into `SpatialGrid`.
4. **Fair-Order Organism Evaluation**: Living organisms are shuffled using the world's `np.random.Generator` and evaluated individually:
   - Metabolic energy cost (`body_size`, `energy_efficiency`) + `brain.metabolic_cost()`.
   - Build 24-dim observation vector from local resources, hazards, shelter, nearest food/memory, nearest peer, trust, and affective state.
   - Sample one of 16 discrete actions via `EvoliaBrain.select_action` modulated by `AffectiveState.action_bias_vector()`.
   - Execute action under physical, inventory, and single-cycle resource lock constraints.
   - Update affective state, multi-tier memory, and online RL experience buffer (`brain.learn_step()` when `learning_enabled=True`).
   - Evaluate death (`health <= 0`), preserving full organism record and ancestry.
5. **Speciation, Extinction & Civilization Detection**: Update species peak populations, mark extinctions (`extinct_tick`), and every 5 ticks run `CivilizationEngine.detect_and_update()` and record a telemetry sample.
