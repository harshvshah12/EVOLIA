"""Multi-Tier Organism Memory System + Differentiable Key-Value Neural Attention Recall."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, List, Optional, Tuple

import numpy as np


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


@dataclass
class NeuralMemorySlot:
    key: np.ndarray  # 8-dim normalized observation context key
    action_idx: int
    outcome: float
    tick: int


class DifferentiableMemoryBank:
    """
    Content-addressable Key-Value Neural Attention Memory (softmax cosine attention).
    Enables prior experiences to directly bias present policy logits & quantifies memory decision impact.
    """

    def __init__(self, capacity: int = 24, num_actions: int = 19) -> None:
        self.capacity = max(8, capacity)
        self.num_actions = num_actions
        self.slots: Deque[NeuralMemorySlot] = deque(maxlen=self.capacity)
        self.queries_count: int = 0
        self.decisions_influenced: int = 0
        self.last_top_attention: float = 0.0

    def write(self, obs_vec: np.ndarray, action_idx: int, outcome: float, tick: int) -> None:
        # Project first 8 normalized features cleanly into unit-norm attention key
        k = np.asarray(obs_vec[:8], dtype=np.float32)
        norm = float(np.linalg.norm(k))
        if norm > 1e-6:
            k = k / norm
        self.slots.append(
            NeuralMemorySlot(key=k.copy(), action_idx=int(action_idx), outcome=float(outcome), tick=int(tick))
        )

    def query_action_bias(self, obs_vec: np.ndarray, tau: float = 0.25) -> np.ndarray:
        """Compute attention-weighted action preference vector over recalled episodic context slots."""
        bias = np.zeros(self.num_actions, dtype=np.float32)
        if not self.slots:
            return bias

        self.queries_count += 1
        q = np.asarray(obs_vec[:8], dtype=np.float32)
        norm = float(np.linalg.norm(q))
        if norm > 1e-6:
            q = q / norm

        keys = np.stack([s.key for s in self.slots], axis=0)  # [M, 8]
        sims = (keys @ q) / max(0.05, tau)
        sims = sims - np.max(sims)
        attn = np.exp(sims)
        attn = attn / max(1e-8, float(np.sum(attn)))
        self.last_top_attention = float(np.max(attn))

        for w, slot in zip(attn, self.slots):
            if 0 <= slot.action_idx < self.num_actions:
                bias[slot.action_idx] += float(w) * float(np.clip(slot.outcome, -1.0, 1.0)) * 0.9

        if float(np.max(np.abs(bias))) > 0.04:
            self.decisions_influenced += 1
        return np.clip(bias, -0.65, 0.75).astype(np.float32)


class OrganismMemory:
    """Bounded 5-subsystem memory + Differentiable Key-Value Neural Attention Bank."""

    def __init__(self, capacity: int = 24) -> None:
        self.capacity = max(8, int(capacity))
        self.working: Deque[Dict[str, Any]] = deque(maxlen=8)
        self.episodic: List[EpisodicEntry] = []
        self.semantic: Dict[str, float] = {}
        self.spatial: Dict[str, SpatialEntry] = {}
        self.social: Dict[str, Dict[str, Any]] = {}
        self.diff_bank: DifferentiableMemoryBank = DifferentiableMemoryBank(capacity=self.capacity)
        self.spatial_recall_hits: int = 0

    def ensure_diff_bank(self) -> DifferentiableMemoryBank:
        if not hasattr(self, "diff_bank") or self.diff_bank is None:
            self.diff_bank = DifferentiableMemoryBank(capacity=getattr(self, "capacity", 24))
        if not hasattr(self, "spatial_recall_hits"):
            self.spatial_recall_hits = 0
        return self.diff_bank

    def record_working(self, tick: int, action: str, biome: str, reward: float) -> None:
        self.working.append(
            {"tick": tick, "action": action, "biome": biome, "reward": round(reward, 3)}
        )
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
            self.episodic.sort(key=lambda e: (e.importance + 0.002 * e.tick), reverse=True)
            self.episodic = self.episodic[: self.capacity]

    def record_spatial(self, kind: str, x: int, y: int, strength: float, tick: int) -> None:
        key = f"{kind}:{x}:{y}"
        self.spatial[key] = SpatialEntry(kind=kind, x=x, y=y, strength=float(strength), last_tick=tick)
        if len(self.spatial) > self.capacity:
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
        if best is not None:
            self.spatial_recall_hits = getattr(self, "spatial_recall_hits", 0) + 1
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
        bank = self.ensure_diff_bank()
        return {
            "capacity": self.capacity,
            "working": list(self.working),
            "episodic": [e.to_dict() for e in sorted(self.episodic, key=lambda x: x.tick, reverse=True)[:15]],
            "semantic": {k: v for k, v in top_sem},
            "spatial": [s.to_dict() for s in sorted(self.spatial.values(), key=lambda x: x.last_tick, reverse=True)[:12]],
            "social": dict(list(self.social.items())[:12]),
            "differentiable_memory": {
                "slots_used": len(bank.slots),
                "queries_count": bank.queries_count,
                "decisions_influenced": bank.decisions_influenced,
                "last_top_attention": round(bank.last_top_attention, 4),
                "spatial_recall_hits": getattr(self, "spatial_recall_hits", 0),
            },
            "counts": {
                "working": len(self.working),
                "episodic": len(self.episodic),
                "semantic": len(self.semantic),
                "spatial": len(self.spatial),
                "social": len(self.social),
            },
        }
