"""Grounded Gemini AI Observation Console with 13 Strict Read-Only Simulation Tools."""
from __future__ import annotations

import json
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional

import httpx

from ..config import CONFIG
from ..db.database import DatabaseManager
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
]

SYSTEM_INSTRUCTION = """You are the EVOLIA Scientific Observation Assistant.
You operate strictly in READ-ONLY Observer Mode over a live artificial-life simulation.
RULES:
1. ALWAYS use the provided read-only tools to inspect actual simulation data before answering factual questions.
2. NEVER invent organism IDs, species names, population numbers, inventions, relationships, or evolutionary histories.
3. Cite exact observed IDs, ticks, generations, and numbers returned by your tool calls.
4. If a requested entity, invention, or event does not exist yet in the simulation records, explicitly state that it has not occurred yet.
5. Any forward-looking forecast or hypothesis about what might happen next MUST be explicitly labeled as a **Prediction (Uncertain)** and explain uncertainty.
6. Keep answers crisp, structured, and scientifically honest."""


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
        if not CONFIG.gemini_api_key:
            return {
                "answer": "GEMINI_API_KEY is not configured on the backend server. Add it to backend/.env to enable live Gemini observation.",
                "model": CONFIG.gemini_model,
                "tool_calls": [],
                "grounded": False,
                "error": "missing_api_key",
            }

        handlers = build_readonly_tools(world, self.db)
        tool_trace: List[Dict[str, Any]] = []
        contents: List[Dict[str, Any]] = [{"role": "user", "parts": [{"text": question.strip()}]}]

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{CONFIG.gemini_model}:generateContent"
        t0 = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                for _round in range(4):
                    payload = {
                        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                        "contents": contents,
                        "tools": [{"functionDeclarations": TOOL_DECLARATIONS}],
                        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1200},
                    }
                    resp = await client.post(url, params={"key": CONFIG.gemini_api_key}, json=payload)
                    if resp.status_code != 200:
                        return {
                            "answer": f"Gemini API returned HTTP {resp.status_code}. Check backend configuration or quota.",
                            "model": CONFIG.gemini_model,
                            "tool_calls": tool_trace,
                            "grounded": False,
                            "error": f"http_{resp.status_code}",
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
                            "model": CONFIG.gemini_model,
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
            ws = handlers["get_world_state"]({})
            ps = handlers["get_population_statistics"]({})
            return {
                "answer": (
                    f"Gemini Cloud is temporarily unreachable ({type(exc).__name__}). "
                    f"Direct simulation telemetry at Tick {ws['tick']}: "
                    f"{ps['living_count']} living organisms across {ws['metrics'].get('active_species', 0)} active species, "
                    f"{ws['civilization']['active_communities']} communities, and {len(world.construction.inventions)} inventions."
                ),
                "model": CONFIG.gemini_model,
                "tool_calls": [{"tool": "get_world_state", "args": {}, "preview": json.dumps(ws)[:220]}],
                "grounded": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "tick_observed": world.tick,
            }

        return {
            "answer": "Observation trace completed without final synthesis. Inspect tool outputs directly.",
            "model": CONFIG.gemini_model,
            "tool_calls": tool_trace,
            "grounded": len(tool_trace) > 0,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "tick_observed": world.tick,
        }
