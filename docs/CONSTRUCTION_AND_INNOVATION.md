# Construction and Innovation

## Physical Constraints (`evolia/innovation/construction.py`)

Seven structural components (`foundation`, `wall`, `support`, `roof`, `platform`, `tunnel`, `storage`) enforce real spatial and resource checks:
- **Water**: Only `platform` or `foundation` can be built directly on water/river tiles.
- **Tunnels**: Restricted to `mountain` or `cave` biomes.
- **Roofs**: Require an existing or adjacent `support` or `wall`.
- **Materials**: Deducts `wood`, `stone`, `organic`, and `minerals` from the builder's inventory.

## Innovation Pipeline & Museum

`attempt_experiment_or_construct()` follows: **Problem Identification -> Resource Gathering -> Experimentation -> Structural Validation -> Blueprint Registration -> Utility Evaluation -> Social Transmission**. Novel blueprints enter the Invention Museum (`inventions` table) with actual creator ID, discovery tick/generation, novelty, efficiency, dynamic utility feedback, and adoption count.
