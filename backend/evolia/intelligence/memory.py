"""Multi-Tier Organism Memory System: Working, Episodic, Semantic, Spatial, Social."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional, Tuple


@dataclass
class EpisodicEntry:
    tick: int
    kind: str
    action: str
    x: int
    y: int
    outcome_delta: float
    importance: float
    summary: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tick": self.tick,
            "kind": self.kind,
            "action": self.action,
            "x": self.x,
            "y": self.y,
            "outcome_delta": round(self.outcome_delta, 3),
            "importance": round(self.importance, 3),
            "summary": self.summary,
        }


@dataclass
class SpatialEntry:
    kind: str  # food, water, wood, stone, minerals, shelter, danger
    x: int
    y: int
    strength: float
    last_tick: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "x": self.x,
            "y": self.y,
            "strength": round(self.strength, 3),
            "last_tick": self.last_tick,
        }


class OrganismMemory:
    """Bounded 5-subsystem memory with importance-weighted selective retention."""

    def __init__(self, capacity: int = 24) -> None:
        self.capacity = max(8, int(capacity))
        # 1. Working memory (short-term sliding window)
        self.working: Deque[Dict[str, Any]] = deque(maxlen=8)
        # 2. Episodic memory (salient events sorted/retained by importance)
        self.episodic: List[EpisodicEntry] = []
        # 3. Semantic memory: (action_name, biome_name) -> running expected value
        self.semantic: Dict[str, float] = {}
        # 4. Spatial memory: key = f"{kind}:{x}:{y}" -> SpatialEntry
        self.spatial: Dict[str, SpatialEntry] = {}
        # 5. Social memory: peer_id -> {"last_outcome": float, "trust_hint": float, "last_tick": int, "count": int}
        self.social: Dict[str, Dict[str, Any]] = {}

    def record_working(self, tick: int, action: str, biome: str, reward: float) -> None:
        self.working.append(
            {"tick": tick, "action": action, "biome": biome, "reward": round(reward, 3)}
        )
        # Update semantic association
        sem_key = f"{action}@{biome}"
        prev = self.semantic.get(sem_key, 0.0)
        self.semantic[sem_key] = round(0.85 * prev + 0.15 * reward, 4)

    def record_episodic(
        self,
        tick: int,
        kind: str,
        action: str,
        x: int,
        y: int,
        outcome_delta: float,
        importance: float,
        summary: str,
    ) -> None:
        if importance < 0.12 and len(self.episodic) >= self.capacity // 2:
            return
        entry = EpisodicEntry(
            tick=tick,
            kind=kind,
            action=action,
            x=x,
            y=y,
            outcome_delta=outcome_delta,
            importance=importance,
            summary=summary,
        )
        self.episodic.append(entry)
        if len(self.episodic) > self.capacity:
            # Selective retention: keep highest importance + most recent entries
            self.episodic.sort(key=lambda e: (e.importance + 0.002 * e.tick), reverse=True)
            self.episodic = self.episodic[: self.capacity]

    def record_spatial(self, kind: str, x: int, y: int, strength: float, tick: int) -> None:
        key = f"{kind}:{x}:{y}"
        self.spatial[key] = SpatialEntry(kind=kind, x=x, y=y, strength=float(strength), last_tick=tick)
        if len(self.spatial) > self.capacity:
            # Prune oldest/weakest spatial memories
            oldest_key = min(
                self.spatial.keys(),
                key=lambda k: self.spatial[k].strength * 10.0 + self.spatial[k].last_tick * 0.01,
            )
            del self.spatial[oldest_key]

    def recall_nearest_spatial(self, kind: str, cur_x: float, cur_y: float, current_tick: int) -> Optional[SpatialEntry]:
        best: Optional[SpatialEntry] = None
        best_score = -1e9
        for entry in self.spatial.values():
            if entry.kind != kind:
                continue
            age = max(1, current_tick - entry.last_tick)
            dist = ((entry.x - cur_x) ** 2 + (entry.y - cur_y) ** 2) ** 0.5 + 0.5
            score = (entry.strength / dist) * (0.995 ** age)
            if score > best_score:
                best_score = score
                best = entry
        return best

    def record_social(self, peer_id: str, outcome: float, tick: int) -> None:
        rec = self.social.get(peer_id)
        if rec is None:
            self.social[peer_id] = {
                "last_outcome": round(outcome, 3),
                "trust_hint": round(max(-1.0, min(1.0, outcome)), 3),
                "last_tick": tick,
                "count": 1,
            }
        else:
            rec["last_outcome"] = round(outcome, 3)
            rec["trust_hint"] = round(max(-1.0, min(1.0, 0.7 * rec["trust_hint"] + 0.3 * outcome)), 3)
            rec["last_tick"] = tick
            rec["count"] += 1
        if len(self.social) > self.capacity:
            oldest_peer = min(self.social.keys(), key=lambda p: self.social[p]["last_tick"])
            del self.social[oldest_peer]

    def semantic_preference(self, action: str, biome: str) -> float:
        return self.semantic.get(f"{action}@{biome}", 0.0)

    def summarize(self) -> Dict[str, Any]:
        top_sem = sorted(self.semantic.items(), key=lambda kv: abs(kv[1]), reverse=True)[:12]
        return {
            "capacity": self.capacity,
            "working": list(self.working),
            "episodic": [e.to_dict() for e in sorted(self.episodic, key=lambda x: x.tick, reverse=True)[:15]],
            "semantic": {k: v for k, v in top_sem},
            "spatial": [s.to_dict() for s in sorted(self.spatial.values(), key=lambda x: x.last_tick, reverse=True)[:12]],
            "social": dict(list(self.social.items())[:12]),
            "counts": {
                "working": len(self.working),
                "episodic": len(self.episodic),
                "semantic": len(self.semantic),
                "spatial": len(self.spatial),
                "social": len(self.social),
            },
        }
