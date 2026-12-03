# AI Integration — Grounded Gemini Observation Console

## Architecture (`evolia/ai/gemini_console.py`)

- **Model & Endpoint**: Google Gemini (`gemini-3-flash-preview` default) called server-side via `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`.
- **Security**: `GEMINI_API_KEY` stays strictly in `backend/.env` (never exposed to frontend bundles, git, or public logs). Enforces `GeminiRateLimiter` (`EVOLIA_AI_RATE_LIMIT_PER_MIN`) and input length caps.
- **13 Read-Only Function Declarations**:
  `get_world_state`, `get_population_statistics`, `get_organism_profile`, `get_organism_memory`, `get_species_history`, `get_evolutionary_tree`, `get_relationship_graph`, `get_invention_history`, `get_structure_details`, `get_community_profile`, `get_environmental_history`, `compare_experiments`, `retrieve_simulation_events`.
- **Grounding Guarantee**: System instructions prohibit inventing IDs, counts, or discoveries, and require explicit **Prediction (Uncertain)** labeling for forecasts.
