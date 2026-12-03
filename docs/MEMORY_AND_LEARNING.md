# Memory and Learning

## Five-Subsystem Memory (`evolia/intelligence/memory.py`)

1. **Working Memory**: Fixed 8-slot sliding ring buffer of recent `(tick, action, biome, reward)` steps.
2. **Episodic Memory**: Bounded priority buffer retaining high-salience events (`importance = |reward| + emotion_boost`). Lowest-importance/oldest entries are pruned when capacity (`memory_capacity` gene) is exceeded.
3. **Semantic Memory**: Online exponential moving average of expected reward per `action@biome` context.
4. **Spatial Memory**: Decaying coordinate map of discovered `food`, `water`, `wood`, `stone`, `minerals`, `shelter`, and `danger` tiles.
5. **Social Memory**: Peer interaction summary (`last_outcome`, `trust_hint`, `interaction_count`).

## Online Reinforcement Learning

When `learning_enabled=True`, organisms accumulate `ExperienceStep` trajectories (`obs`, `action_idx`, `log_prob`, `reward`) and run actor-critic policy gradient updates (`EvoliaBrain.learn_step`) with discounted returns (`gamma = 0.92`), value baseline MSE, and entropy regularization (`0.01`).
