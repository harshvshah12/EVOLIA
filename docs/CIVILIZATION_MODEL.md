# Civilization Model

## Emergent Collective Organization (`evolia/civilization/engine.py`)

Civilizations are never scripted or forced:
- **Community Detection**: Every 5 ticks, `CivilizationEngine.detect_and_update()` clusters living organisms within spatial radius `<= 8` tiles connected by tight proximity (`<= 4.5` tiles), positive trust (`>= 0.08`), or kinship (`>= 4` members).
- **Persistent Identity**: Clusters match existing communities by centroid distance or member overlap, preserving settlement history across generations.
- **Emergent Specialization**: Roles (`gatherer`, `builder`, `explorer`, `distributor`, `defender`, `teacher`, `generalist`) are computed directly from each organism's recorded `action_counts` histogram.
- **Economy & Culture**: Tracks `trade` exchanges, shared `storage` food reserves, shared blueprints, and evolving communication conventions (`CommunicationSystem`).
