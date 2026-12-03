# Emotion Model

## Computational Affective Architecture (`evolia/emotions/affect.py`)

EVOLIA models eight numerical affective variables in `[0, 1]`:
- `fear`, `curiosity`, `satisfaction`, `frustration`, `attachment`, `loneliness`, `stress`, `excitement`.

### Scientific Disclaimer
These states are **simulated computational control variables**, not subjective consciousness or biological feelings.

### Behavioral Coupling
- **Action Logit Biasing**: `action_bias_vector()` shifts policy preferences (e.g., high `fear` amplifies `hide` and `defend` while suppressing `reproduce`; high `curiosity` amplifies `explore` and `experiment`).
- **Exploration Rate**: `curiosity` and `excitement` raise RL exploration epsilon; `fear` reduces risk-taking.
- **Memory Retention**: `memory_importance_boost()` increases episodic retention weight during emotionally salient events.
