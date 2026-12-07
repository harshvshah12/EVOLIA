"""Grounded Gemini AI Observation Console with 13 Strict Read-Only Simulation Tools."""
from __future__ import annotations

import json
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

import httpx

from ..config import CONFIG
from ..db.database import DatabaseManager
from ..intelligence.benchmarks import compute_organism_benchmarks, summarize_population_benchmarks
from ..intelligence.governance import build_intelligence_overview
from ..simulation.engine import SimulationWorld


class GeminiRateLimiter:
    def __init__(self, max_per_min: int = 30) -> None:
        self.max_per_min = max_per_min
        self.timestamps: Deque[float] = deque()
        self.total_requests = 0

    def allow(self) -> bool:
        now = time.time()
        while self.timestamps and (now - self.timestamps[0]) > 60.0:
            self.timestamps.popleft()
        if len(self.timestamps) >= self.max_per_min:
            return False
        self.timestamps.append(now)
        self.total_requests += 1
        return True


def build_readonly_tools(world: SimulationWorld, db: DatabaseManager) -> Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]]:
    """Create the 13 strict read-only tool handlers bound to live simulation state and DB."""

    def get_world_state(_args: Dict[str, Any]) -> Dict[str, Any]:
        return world.current_summary()

    def get_population_statistics(_args: Dict[str, Any]) -> Dict[str, Any]:
        living = world.living_organisms()
        top_intel = sorted(living, key=lambda o: o.intelligence_score, reverse=True)[:5]
        top_fit = sorted(living, key=lambda o: o.fitness_score, reverse=True)[:5]
        return {
            "tick": world.tick,
            "living_count": len(living),
            "deceased_count": len(world.organisms) - len(living),
            "total_births": world.total_births,
            "total_deaths": world.total_deaths,
            "metrics_latest": world.metrics_history[-1] if world.metrics_history else {},
            "most_intelligent_organisms": [
                {
                    "organism_id": o.organism_id,
                    "species_id": o.species_id,
                    "intelligence_score": o.intelligence_score,
                    "age": o.age,
                    "generation": o.generation,
                    "learning_updates": o.brain.learning_updates,
                    "inventions_created": o.inventions_created,
                }
                for o in top_intel
            ],
            "highest_fitness_organisms": [
                {"organism_id": o.organism_id, "fitness_score": o.fitness_score, "offspring_count": o.offspring_count}
                for o in top_fit
            ],
        }

    def get_organism_profile(args: Dict[str, Any]) -> Dict[str, Any]:
        oid = str(args.get("organism_id", "")).strip()
        org = world.organisms.get(oid)
        if org is None:
            # Fallback to highest-intelligence living organism if empty
            living = world.living_organisms()
            if not oid and living:
                org = max(living, key=lambda o: o.intelligence_score)
            else:
                return {"error": f"Organism '{oid}' not found."}
        sp = world.taxonomy.species.get(org.species_id)
        return org.to_full_profile(sp.name if sp else org.species_id, sp.color_hex if sp else "#06B6D4")

    def get_organism_memory(args: Dict[str, Any]) -> Dict[str, Any]:
        oid = str(args.get("organism_id", "")).strip()
        org = world.organisms.get(oid)
        if org is None:
            return {"error": f"Organism '{oid}' not found."}
        return {"organism_id": oid, "memory": org.memory.summarize()}

    def get_species_history(args: Dict[str, Any]) -> Dict[str, Any]:
        sid = args.get("species_id")
        living_counts: Dict[str, int] = {}
        for o in world.organisms.values():
            if o.alive:
                living_counts[o.species_id] = living_counts.get(o.species_id, 0) + 1
        if sid and sid in world.taxonomy.species:
            sp = world.taxonomy.species[sid]
            return sp.to_dict(living_counts.get(sid, 0))
        return {
            "species": [sp.to_dict(living_counts.get(k, 0)) for k, sp in world.taxonomy.species.items()]
        }

    def get_evolutionary_tree(_args: Dict[str, Any]) -> Dict[str, Any]:
        living_counts: Dict[str, int] = {}
        for o in world.organisms.values():
            if o.alive:
                living_counts[o.species_id] = living_counts.get(o.species_id, 0) + 1
        nodes = [sp.to_dict(living_counts.get(k, 0)) for k, sp in world.taxonomy.species.items()]
        edges = [
            {"from": sp.parent_species_id, "to": sp.species_id}
            for sp in world.taxonomy.species.values()
            if sp.parent_species_id is not None
        ]
        return {"nodes": nodes, "edges": edges, "history_points": world.metrics_history[-40:]}

    def get_relationship_graph(args: Dict[str, Any]) -> Dict[str, Any]:
        limit = int(args.get("limit", 40))
        edges = sorted(
            world.relationships.edges.values(),
            key=lambda e: e.interaction_count,
            reverse=True,
        )[:limit]
        return {
            "summary": world.relationships.summary_stats(),
            "edges": [e.to_dict() for e in edges],
            "communication_metrics": world.comms.metrics(),
        }

    def get_invention_history(_args: Dict[str, Any]) -> Dict[str, Any]:
        invs = sorted(
            world.construction.inventions.values(),
            key=lambda i: (i.adoption_count, i.utility_score),
            reverse=True,
        )
        return {"total_inventions": len(invs), "inventions": [i.to_dict() for i in invs[:40]]}

    def get_structure_details(args: Dict[str, Any]) -> Dict[str, Any]:
        sid = args.get("structure_id")
        if sid and sid in world.construction.structures:
            return world.construction.structures[sid].to_dict()
        structs = list(world.construction.structures.values())
        return {"total_structures": len(structs), "structures": [s.to_dict() for s in structs[:50]]}

    def get_community_profile(args: Dict[str, Any]) -> Dict[str, Any]:
        cid = args.get("community_id")
        if cid and cid in world.civilization.communities:
            return world.civilization.communities[cid].to_dict()
        return world.civilization.summary()

    def get_environmental_history(_args: Dict[str, Any]) -> Dict[str, Any]:
        env_events = [e for e in world.events_log if e["event_type"] == "environment"]
        return {
            "climate": world.env.climate.to_dict(),
            "active_hazards": [h.to_dict() for h in world.env.active_events],
            "resources_total": world.env.total_resources_summary(),
            "recent_environmental_events": env_events[-25:],
        }

    def compare_experiments(_args: Dict[str, Any]) -> Dict[str, Any]:
        return {"experiments": db.list_experiments()[:10]}

    def retrieve_simulation_events(args: Dict[str, Any]) -> Dict[str, Any]:
        ev_type = args.get("event_type")
        limit = int(args.get("limit", 30))
        evs = world.events_log
        if ev_type:
            evs = [e for e in evs if e["event_type"] == ev_type]
        return {"events": evs[-limit:]}

    def get_intelligence_benchmarks(args: Dict[str, Any]) -> Dict[str, Any]:
        oid = str(args.get("organism_id", "")).strip()
        if oid and oid in world.organisms:
            org = world.organisms[oid]
            return {
                "organism_id": oid,
                "benchmarks": compute_organism_benchmarks(org),
                "brain": org.brain.architecture_summary(),
            }
        return summarize_population_benchmarks(list(world.organisms.values()))

    def get_model_governance_and_algorithms(_args: Dict[str, Any]) -> Dict[str, Any]:
        ov = build_intelligence_overview(world)
        ov["algorithm_registry_summary"] = {
            "total_evaluated": ov["algorithm_registry"]["total_evaluated"],
            "counts": ov["algorithm_registry"]["counts"],
            "included_names": [a["name"] for a in ov["algorithm_registry"]["algorithms"] if a["status"] != "rejected_deferred"],
        }
        del ov["algorithm_registry"]
        return ov

    return {
        "get_world_state": get_world_state,
        "get_population_statistics": get_population_statistics,
        "get_organism_profile": get_organism_profile,
        "get_organism_memory": get_organism_memory,
        "get_species_history": get_species_history,
        "get_evolutionary_tree": get_evolutionary_tree,
        "get_relationship_graph": get_relationship_graph,
        "get_invention_history": get_invention_history,
        "get_structure_details": get_structure_details,
        "get_community_profile": get_community_profile,
        "get_environmental_history": get_environmental_history,
        "compare_experiments": compare_experiments,
        "retrieve_simulation_events": retrieve_simulation_events,
        "get_intelligence_benchmarks": get_intelligence_benchmarks,
        "get_model_governance_and_algorithms": get_model_governance_and_algorithms,
    }


TOOL_DECLARATIONS = [
    {
        "name": "get_world_state",
        "description": "Retrieve current world metadata, tick, climate, active hazards, resource totals, and aggregate metrics.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_population_statistics",
        "description": "Retrieve living/deceased counts, births/deaths, most intelligent organisms, and highest-fitness organisms.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_organism_profile",
        "description": "Retrieve detailed profile of a specific organism (genome, brain, emotions, inventory, lifecycle).",
        "parameters": {
            "type": "object",
            "properties": {"organism_id": {"type": "string", "description": "Organism ID like org-00001"}},
        },
    },
    {
        "name": "get_organism_memory",
        "description": "Retrieve working, episodic, semantic, spatial, and social memories for an organism.",
        "parameters": {
            "type": "object",
            "properties": {"organism_id": {"type": "string", "description": "Organism ID"}},
            "required": ["organism_id"],
        },
    },
    {
        "name": "get_species_history",
        "description": "Retrieve species ancestry, population peaks, origin ticks, and extinction ticks.",
        "parameters": {
            "type": "object",
            "properties": {"species_id": {"type": "string", "description": "Optional species ID filter"}},
        },
    },
    {
        "name": "get_evolutionary_tree",
        "description": "Retrieve evolutionary lineage tree nodes, edges, and historical diversity/population points.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_relationship_graph",
        "description": "Retrieve social relationship edges (trust, cooperation, conflict) and communication convention metrics.",
        "parameters": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "description": "Max edges to return"}},
        },
    },
    {
        "name": "get_invention_history",
        "description": "Retrieve all structural inventions discovered by organisms, including creators, blueprints, novelty, utility, and adoption counts.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_structure_details",
        "description": "Retrieve constructed structures in the world, positions, builders, durability, and bonuses.",
        "parameters": {
            "type": "object",
            "properties": {"structure_id": {"type": "string", "description": "Optional structure ID"}},
        },
    },
    {
        "name": "get_community_profile",
        "description": "Retrieve emergent settlements/communities, members, roles, trade volume, and cohesion.",
        "parameters": {
            "type": "object",
            "properties": {"community_id": {"type": "string", "description": "Optional community ID"}},
        },
    },
    {
        "name": "get_environmental_history",
        "description": "Retrieve climate conditions, active environmental hazards, and historical environmental events.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "compare_experiments",
        "description": "Retrieve saved controlled experiments comparing variants across seeds.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "retrieve_simulation_events",
        "description": "Retrieve chronological simulation events (genesis, speciation, extinction, invention, environment).",
        "parameters": {
            "type": "object",
            "properties": {
                "event_type": {"type": "string", "description": "Optional filter: speciation, extinction, invention, environment"},
                "limit": {"type": "integer", "description": "Number of recent events"},
            },
        },
    },
    {
        "name": "get_intelligence_benchmarks",
        "description": "Retrieve the 12-axis independent intelligence benchmarks (raw scores, trials, difficulty, uncertainty) and inherited vs learned vs reward vs reproduction breakdown.",
        "parameters": {
            "type": "object",
            "properties": {"organism_id": {"type": "string", "description": "Optional organism ID; omit for population aggregates"}},
        },
    },
    {
        "name": "get_model_governance_and_algorithms",
        "description": "Retrieve active neural architecture registry counts, model versions, world-model ECE calibration, MAP-Elites QD coverage, accounting invariants, and reward-hacking audit.",
        "parameters": {"type": "object", "properties": {}},
    },
]

SYSTEM_INSTRUCTION = """You are the EVOLIA Scientific Observation Assistant.
You operate strictly in READ-ONLY Observer Mode over a live artificial-life simulation.
RULES:
1. ALWAYS use the provided read-only tools to inspect actual simulation data before answering factual questions.
2. NEVER invent organism IDs, species names, population numbers, inventions, relationships, benchmarks, or evolutionary histories.
3. Cite exact observed IDs, ticks, generations, benchmark axes/trials/versions, and numbers returned by your tool calls.
4. Distinguish inherited genetic capability, lifetime learning, calculated RL reward, and reproductive success.
5. NEVER label simulated affective states (fear, curiosity, attachment, stress, etc.) as consciousness, sentience, or subjective feelings — treat them as numerical control variables.
6. Any forward-looking forecast or hypothesis about what might happen next MUST be explicitly labeled as a **Prediction (Uncertain)** and explain uncertainty.
7. Keep answers crisp, structured, and scientifically honest."""


DEFAULT_MODEL_FALLBACKS = (
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite-preview",
    "gemini-flash-latest",
)
RETRYABLE_STATUS_CODES = {404, 429, 500, 502, 503, 504}


def gemini_model_candidates(primary: str) -> List[str]:
    """Ordered, deduplicated Gemini models starting with the configured model."""
    ordered: List[str] = []
    for m in (primary, *DEFAULT_MODEL_FALLBACKS):
        name = (m or "").strip()
        if name and name not in ordered:
            ordered.append(name)
    return ordered


async def post_gemini_with_fallback(
    client: httpx.AsyncClient,
    active_model: str,
    candidates: List[str],
    api_key: str,
    payload: Dict[str, Any],
) -> Tuple[Optional[httpx.Response], str, Optional[int], Optional[str]]:
    """POST to Gemini generateContent, cascading across fallback models on quota/transient errors."""
    try_order = [active_model] + [m for m in candidates if m != active_model]
    last_status: Optional[int] = None
    last_exc: Optional[str] = None
    for model_name in try_order:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        try:
            r = await client.post(url, params={"key": api_key}, json=payload)
            if r.status_code == 200:
                return r, model_name, None, None
            last_status = r.status_code
            if r.status_code not in RETRYABLE_STATUS_CODES:
                break
        except Exception as net_exc:
            last_exc = type(net_exc).__name__
            continue
    return None, active_model, last_status, last_exc


def _local_grounded_answer(
    question: str,
    handlers: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]],
    world: SimulationWorld,
    status_note: str,
) -> Dict[str, Any]:
    """Synthesize a crisp, strictly factual answer directly from EVOLIA's read-only simulation tools."""
    q = question.lower()
    trace: List[Dict[str, Any]] = []

    def call_ro(name: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload_args = args or {}
        res = handlers[name](payload_args)
        trace.append({"tool": name, "args": payload_args, "preview": json.dumps(res)[:260]})
        return res

    ws = call_ro("get_world_state")
    ps = call_ro("get_population_statistics")
    m = ws.get("metrics", {}) or {}
    lines: List[str] = [
        f"{status_note} Answering from live read-only simulation tools at Tick {ws['tick']} (World '{ws['name']}', Gen max {m.get('generation_max', 0)}, {ps['living_count']} living organisms):"
    ]

    if any(w in q for w in ("intelligent", "smart", "brain", "learn", "organism", "thought", "arcane")):
        top_list = ps.get("most_intelligent_organisms", [])
        if top_list:
            top = top_list[0]
            prof = call_ro("get_organism_profile", {"organism_id": top["organism_id"]})
            mem = call_ro("get_organism_memory", {"organism_id": top["organism_id"]})
            brain = prof.get("brain", {})
            lines.append(
                f"- **Top Organism**: `{top['organism_id']}` (Species `{prof.get('species_name', top['species_id'])}`, Stage {prof.get('evo_stage', 0)} `{prof.get('evo_stage_label', '')}`, Gen {top['generation']}, Age {top['age']}): Intelligence **{top['intelligence_score']}**, Learning updates **{brain.get('learning_updates', 0)}**, Topology `{brain.get('input_dim', 24)}->{brain.get('hidden_neurons', 16)}->{brain.get('output_actions', 19)}` ({brain.get('active_connections', 0)} connections), Arcane energy **{prof.get('arcane_energy', 0)}**."
            )
            lines.append(
                f"- **Learned Memory & Thought**: `{prof.get('thought', 'Exploring environment')}` | Episodic memories: {len(mem.get('memory', {}).get('episodic', []))}, Semantic nodes: {len(mem.get('memory', {}).get('semantic', []))}."
            )
    elif any(w in q for w in ("species", "lineage", "extinct", "speciat", "evolution")):
        sp_data = call_ro("get_species_history")
        species = sp_data.get("species", [])
        active = [s for s in species if s.get("extinct_tick") is None]
        extinct = [s for s in species if s.get("extinct_tick") is not None]
        lines.append(f"- **Species Lineages**: {len(active)} active, {len(extinct)} extinct across {len(species)} total species.")
        for s in active[:4]:
            lines.append(f"  - Active `{s['species_id']}` ({s.get('name')}): {s.get('living_count', 0)} living, peak {s.get('peak_population', 0)}, origin T{s.get('origin_tick', 0)}.")
        for s in extinct[:3]:
            lines.append(f"  - Extinct `{s['species_id']}` ({s.get('name')}): peak {s.get('peak_population', 0)}, extinct at T{s.get('extinct_tick')}.")
    elif any(w in q for w in ("invent", "blueprint", "construct", "struct", "build", "temple", "shrine")):
        invs = call_ro("get_invention_history")
        structs = call_ro("get_structure_details")
        lines.append(f"- **Inventions & Structures**: {invs.get('total_inventions', 0)} discovered blueprints, {structs.get('total_structures', 0)} active structures.")
        for inv in invs.get("inventions", [])[:5]:
            lines.append(
                f"  - `{inv['invention_id']}` `{inv.get('name')}` (by `{inv.get('creator_id')}`): adoption **{inv.get('adoption_count', 0)}**, utility {inv.get('utility_score', 0)}, novelty {inv.get('novelty_score', 0)}."
            )
    elif any(w in q for w in ("commun", "relat", "cooperat", "trust", "trade", "signal", "convention", "language")):
        comms = call_ro("get_relationship_graph", {"limit": 20})
        civ = call_ro("get_community_profile")
        cm = comms.get("communication_metrics", {})
        rs = comms.get("summary", {})
        lines.append(
            f"- **Communities & Relationships**: {civ.get('active_communities', 0)} active settlements (`{civ.get('settled_population', 0)}` settled organisms), total cooperation **{rs.get('total_cooperation', 0)}**, conflict {rs.get('total_conflict', 0)}, avg trust {rs.get('avg_trust', 0)}."
        )
        lines.append(
            f"- **Communication Convergence**: {cm.get('total_signals', 0)} signals sent, accuracy **{cm.get('signal_accuracy', 0)}**, convention convergence **{cm.get('convention_convergence', 0)}** across {cm.get('vocabulary_active', 0)}/{cm.get('vocabulary_capacity', 8)} symbols."
        )
    elif any(w in q for w in ("benchmark", "algorithm", "govern", "calibrat", "invariant", "hacking", "ppo", "mappo", "gru", "map-elites")):
        bench = call_ro("get_intelligence_benchmarks")
        gov = call_ro("get_model_governance_and_algorithms")
        sep = bench.get("capability_separation_means", {})
        lines.append(
            f"- **Intelligence Suite (`{bench.get('benchmark_version')}`)**: Inherited prior `{sep.get('inherited_genetic_prior')}`, Lifetime learning `{sep.get('lifetime_learning_score')}`, RL reward `{sep.get('calculated_rl_avg_reward')}`, Mean offspring `{sep.get('actual_reproductive_success')}`."
        )
        g = gov.get("governance", {})
        inv = gov.get("invariants", {})
        qd = gov.get("map_elites", {})
        lines.append(
            f"- **Governance & Safety**: Policy `{g.get('policy_mode')}`, Hash `{g.get('hyperparams_hash')}`, Invariants `{inv.get('all_passed')}`, QD coverage `{qd.get('coverage_ratio')}` ({qd.get('occupied_niches')}/{qd.get('total_niches')} niches), Algorithms `{gov.get('algorithm_registry_summary', {}).get('counts')}`."
        )
    elif any(w in q for w in ("predict", "happen", "next", "future", "forecast")):
        env = call_ro("get_environmental_history")
        lines.append(
            f"- **Prediction (Uncertain)**: At current birth rate ({ps['total_births']} births vs {ps['total_deaths']} deaths), population cap pressure (currently {ps['living_count']}/350) and Season `{env['climate'].get('season_name')}` (Temp {env['climate'].get('global_temp')}, {len(env.get('active_hazards', []))} active hazards) suggest selection pressure on energy conservation and hazard avoidance; exact divergence depends on random mutation and climate phase."
        )
    else:
        evs = call_ro("retrieve_simulation_events", {"limit": 8})
        lines.append(
            f"- **World Metrics**: Population {ps['living_count']}, Active Species {m.get('active_species', 0)}, Mean Intelligence {m.get('avg_intelligence', 0)}, Structures {m.get('structures', 0)}, Inventions {m.get('inventions', 0)}."
        )
        for ev in evs.get("events", [])[-4:]:
            lines.append(f"  - T{ev.get('tick')}: {ev.get('summary')}")

    return {
        "answer": "\n".join(lines),
        "tool_calls": trace,
    }


class GeminiObservationService:
    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.limiter = GeminiRateLimiter(max_per_min=CONFIG.ai_rate_limit_per_min)

    async def ask(self, question: str, world: SimulationWorld) -> Dict[str, Any]:
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")
        if len(question) > 1500:
            raise ValueError("Question exceeds 1500 character limit.")
        if not self.limiter.allow():
            raise RuntimeError("AI Observation Console rate limit exceeded. Please wait a moment.")

        handlers = build_readonly_tools(world, self.db)
        t0 = time.perf_counter()

        if not CONFIG.gemini_api_key:
            local_res = _local_grounded_answer(
                question.strip(),
                handlers,
                world,
                "GEMINI_API_KEY is not configured.",
            )
            return {
                "answer": local_res["answer"],
                "model": CONFIG.gemini_model,
                "tool_calls": local_res["tool_calls"],
                "grounded": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "tick_observed": world.tick,
                "error": "missing_api_key",
            }

        tool_trace: List[Dict[str, Any]] = []
        contents: List[Dict[str, Any]] = [{"role": "user", "parts": [{"text": question.strip()}]}]
        candidates_models = gemini_model_candidates(CONFIG.gemini_model)
        active_model = candidates_models[0]
        last_status: Optional[int] = None
        last_exc: Optional[str] = None

        try:
            async with httpx.AsyncClient(timeout=24.0) as client:
                for _round in range(4):
                    payload = {
                        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                        "contents": contents,
                        "tools": [{"functionDeclarations": TOOL_DECLARATIONS}],
                        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1200},
                    }
                    resp, active_model, last_status, last_exc = await post_gemini_with_fallback(
                        client, active_model, candidates_models, CONFIG.gemini_api_key, payload
                    )

                    if resp is None:
                        note = (
                            f"Gemini API returned HTTP {last_status} across configured/fallback models."
                            if last_status is not None
                            else f"Gemini Cloud temporarily unreachable ({last_exc or 'network'})."
                        )
                        local_res = _local_grounded_answer(question.strip(), handlers, world, note)
                        return {
                            "answer": local_res["answer"],
                            "model": active_model,
                            "tool_calls": tool_trace + local_res["tool_calls"],
                            "grounded": True,
                            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                            "tick_observed": world.tick,
                        }

                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if not candidates:
                        break
                    content = candidates[0].get("content", {})
                    parts = content.get("parts", [])
                    contents.append({"role": "model", "parts": parts})

                    fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
                    if not fn_calls:
                        text_parts = [p.get("text", "") for p in parts if "text" in p]
                        answer_text = "\n".join(t for t in text_parts if t).strip()
                        return {
                            "answer": answer_text or "No narrative response generated.",
                            "model": active_model,
                            "tool_calls": tool_trace,
                            "grounded": len(tool_trace) > 0,
                            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                            "tick_observed": world.tick,
                        }

                    # Execute read-only tools and return results to Gemini
                    fn_responses = []
                    for fc in fn_calls:
                        name = fc.get("name", "")
                        args = fc.get("args", {}) or {}
                        handler = handlers.get(name)
                        if handler is None:
                            result_obj = {"error": f"Tool '{name}' is not permitted in Observer Mode."}
                        else:
                            result_obj = handler(args)
                        tool_trace.append(
                            {
                                "tool": name,
                                "args": args,
                                "preview": json.dumps(result_obj)[:260],
                            }
                        )
                        fn_responses.append(
                            {
                                "functionResponse": {
                                    "name": name,
                                    "response": {"result": result_obj},
                                }
                            }
                        )
                    contents.append({"role": "user", "parts": fn_responses})
        except Exception as exc:
            local_res = _local_grounded_answer(
                question.strip(),
                handlers,
                world,
                f"Gemini Cloud is temporarily unreachable ({type(exc).__name__}).",
            )
            return {
                "answer": local_res["answer"],
                "model": active_model,
                "tool_calls": tool_trace + local_res["tool_calls"],
                "grounded": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "tick_observed": world.tick,
            }

        local_res = _local_grounded_answer(
            question.strip(),
            handlers,
            world,
            "Completed multi-tool observation trace:",
        )
        return {
            "answer": local_res["answer"],
            "model": active_model,
            "tool_calls": tool_trace + local_res["tool_calls"],
            "grounded": True,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "tick_observed": world.tick,
        }
