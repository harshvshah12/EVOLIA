# Testing & Scientific Validation (`backend/tests/test_simulation.py`)

Run the automated validation suite:

```powershell
cd e:\EVOLIA\backend
python -m pytest tests/test_simulation.py -v
```

## Verified Scientific & System Properties

1. Starvation prevents indefinite survival when food and energy are depleted.
2. Reproduction generates valid offspring linked to living parents and registered species.
3. Mutations remain strictly within `GENE_SPECS` bounds.
4. Zero-mutation inheritance copies genomes identically.
5. Deceased organisms cannot take actions or move.
6. Single-cycle resource locks prevent consuming the same tile resource twice in one tick.
7. Enabled RL learning updates PyTorch policy parameters.
8. Disabled learning freezes neural network weights.
9. Structural construction enforces terrain, support, and material inventory constraints.
10. Relationship edges maintain symmetric consistency across lookups.
11. Communication emits valid symbols and records knowledge transfer metrics.
12. Identical random seeds and configs reproduce identical simulation metrics.
13. Snapshot serialization and database persistence restore exact tick and population state.
14. Read-only AI tools and analytics match live simulation records.
15. FastAPI observer endpoints operate and God Mode returns HTTP 403 when disabled.
