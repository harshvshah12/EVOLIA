"""Social Relationships and Emergent Symbolic Communication System."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

SIGNAL_VOCAB_SIZE = 8
CONTEXT_NAMES = (
    "danger",
    "food_found",
    "water_found",
    "assist_request",
    "shelter_ready",
    "trade_offer",
    "rally",
    "greeting",
)


@dataclass
class RelationshipEdge:
    org_a: str
    org_b: str
    familiarity: float = 0.05
    trust: float = 0.0
    cooperation: float = 0.0
    conflict: float = 0.0
    attachment: float = 0.0
    interaction_count: int = 0
    last_tick: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "org_a": self.org_a,
            "org_b": self.org_b,
            "familiarity": round(self.familiarity, 3),
            "trust": round(self.trust, 3),
            "cooperation": round(self.cooperation, 3),
            "conflict": round(self.conflict, 3),
            "attachment": round(self.attachment, 3),
            "interaction_count": self.interaction_count,
            "last_tick": self.last_tick,
        }


class RelationshipManager:
    """Symmetric & directed relationship graph between organisms."""

    def __init__(self) -> None:
        self.edges: Dict[Tuple[str, str], RelationshipEdge] = {}

    @staticmethod
    def _key(a: str, b: str) -> Tuple[str, str]:
        return (a, b) if a <= b else (b, a)

    def get_edge(self, a: str, b: str) -> Optional[RelationshipEdge]:
        if a == b:
            return None
        return self.edges.get(self._key(a, b))

    def record_interaction(
        self,
        a: str,
        b: str,
        kind: str,  # cooperate, trade, assist, communicate, compete, attack
        tick: int,
        intensity: float = 1.0,
    ) -> RelationshipEdge:
        key = self._key(a, b)
        edge = self.edges.get(key)
        if edge is None:
            edge = RelationshipEdge(org_a=key[0], org_b=key[1], last_tick=tick)
            self.edges[key] = edge

        edge.familiarity = min(1.0, edge.familiarity + 0.08 * intensity)
        edge.interaction_count += 1
        edge.last_tick = tick

        if kind in ("cooperate", "trade", "assist"):
            edge.cooperation = min(1.0, edge.cooperation + 0.14 * intensity)
            edge.trust = min(1.0, edge.trust + 0.12 * intensity)
            edge.attachment = min(1.0, edge.attachment + 0.08 * intensity)
            edge.conflict = max(0.0, edge.conflict - 0.04)
        elif kind == "communicate":
            edge.trust = min(1.0, edge.trust + 0.03 * intensity)
            edge.attachment = min(1.0, edge.attachment + 0.02 * intensity)
        elif kind in ("compete", "attack"):
            edge.conflict = min(1.0, edge.conflict + 0.18 * intensity)
            edge.trust = max(-1.0, edge.trust - 0.16 * intensity)
            edge.attachment = max(0.0, edge.attachment - 0.08 * intensity)

        return edge

    def trust_between(self, a: str, b: str) -> float:
        e = self.get_edge(a, b)
        return e.trust if e else 0.0

    def neighbors_for(self, org_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        res = []
        for (a, b), edge in self.edges.items():
            if a == org_id or b == org_id:
                peer = b if a == org_id else a
                d = edge.to_dict()
                d["peer_id"] = peer
                res.append(d)
        res.sort(key=lambda r: (r["familiarity"] + abs(r["trust"])), reverse=True)
        return res[:limit]

    def summary_stats(self) -> Dict[str, Any]:
        if not self.edges:
            return {"edge_count": 0, "avg_trust": 0.0, "total_cooperation": 0.0, "total_conflict": 0.0}
        vals = list(self.edges.values())
        return {
            "edge_count": len(vals),
            "avg_trust": round(sum(e.trust for e in vals) / len(vals), 4),
            "avg_familiarity": round(sum(e.familiarity for e in vals) / len(vals), 4),
            "total_cooperation": round(sum(e.cooperation for e in vals), 2),
            "total_conflict": round(sum(e.conflict for e in vals), 2),
        }


class CommunicationSystem:
    """Tracks emergent signal conventions (context -> symbol -> listener interpretation) across generations."""

    def __init__(self) -> None:
        self.total_signals: int = 0
        self.successful_transfers: int = 0
        self.deceptive_signals: int = 0
        self.detected_deceptions: int = 0
        self.active_symbols_used: set[int] = set()
        # Aggregated convention matrix: context -> symbol counts
        self.convention_counts = np.zeros((len(CONTEXT_NAMES), SIGNAL_VOCAB_SIZE), dtype=np.int64)
        self.recent_transmissions: List[Dict[str, Any]] = []

    @staticmethod
    def create_lexicon(rng: np.random.Generator) -> np.ndarray:
        """Per-organism 8x8 signal association logits (context x symbol)."""
        return rng.normal(0.0, 0.4, size=(len(CONTEXT_NAMES), SIGNAL_VOCAB_SIZE)).astype(np.float32)

    @staticmethod
    def inherit_lexicon(
        parent_lexicon: np.ndarray,
        rng: np.random.Generator,
        mutation_rate: float = 0.05,
    ) -> np.ndarray:
        lex = parent_lexicon.copy()
        if rng.random() < mutation_rate * 2.0:
            lex += rng.normal(0.0, 0.12, size=lex.shape).astype(np.float32)
        return np.clip(lex, -4.0, 4.0)

    def emit_and_receive(
        self,
        tick: int,
        speaker_id: str,
        speaker_lexicon: np.ndarray,
        context_idx: int,
        listeners: List[Tuple[str, np.ndarray, float]],  # (peer_id, peer_lexicon, imitation_gene)
        rng: np.random.Generator,
        deception_enabled: bool = False,
        competitive_intent: bool = False,
        listener_intel: Optional[Dict[str, float]] = None,
    ) -> Tuple[int, float]:
        """Emit a symbol for `context_idx` (or misleading symbol when deceptive), reinforce conventions, return (symbol, accuracy)."""
        is_deceptive = bool(deception_enabled and competitive_intent and rng.random() < 0.42)
        emit_ctx = int((context_idx + 1 + int(rng.integers(0, len(CONTEXT_NAMES) - 1))) % len(CONTEXT_NAMES)) if is_deceptive else context_idx

        logits = speaker_lexicon[emit_ctx]
        probs = np.exp(logits - np.max(logits))
        probs /= probs.sum()
        symbol = int(rng.choice(SIGNAL_VOCAB_SIZE, p=probs))

        if not hasattr(self, "deceptive_signals"):
            self.deceptive_signals = 0
        if not hasattr(self, "detected_deceptions"):
            self.detected_deceptions = 0
        self.total_signals += 1
        if is_deceptive:
            self.deceptive_signals += 1
        self.active_symbols_used.add(symbol)
        # Joint empirical count of true context vs emitted symbol captures real ambiguity/noise
        self.convention_counts[context_idx, symbol] += 1

        matches = 0
        for pid, peer_lex, imit in listeners:
            inferred_ctx = int(np.argmax(peer_lex[:, symbol]))
            intel_score = (listener_intel or {}).get(pid, 0.3)
            if is_deceptive and intel_score > 0.45 and rng.random() < (0.35 + 0.4 * intel_score):
                # Listener verifies context discrepancy and penalizes speaker symbol link
                self.detected_deceptions += 1
                peer_lex[emit_ctx, symbol] = float(np.clip(peer_lex[emit_ctx, symbol] - 0.18, -4.0, 4.0))
                continue
            if inferred_ctx == context_idx:
                matches += 1
                # Positive mutual reinforcement
                speaker_lexicon[context_idx, symbol] = float(np.clip(speaker_lexicon[context_idx, symbol] + 0.15, -4.0, 4.0))
                peer_lex[context_idx, symbol] = float(np.clip(peer_lex[context_idx, symbol] + 0.22 * (0.4 + imit), -4.0, 4.0))
            elif not is_deceptive:
                # Social learning alignment toward honest speaker's signal
                peer_lex[context_idx, symbol] = float(np.clip(peer_lex[context_idx, symbol] + 0.14 * (0.3 + imit), -4.0, 4.0))

        acc = (matches / len(listeners)) if listeners else 0.0
        if matches > 0:
            self.successful_transfers += 1

        if len(self.recent_transmissions) > 40:
            self.recent_transmissions.pop(0)
        self.recent_transmissions.append(
            {
                "tick": tick,
                "speaker_id": speaker_id,
                "context": CONTEXT_NAMES[context_idx],
                "emitted_context": CONTEXT_NAMES[emit_ctx],
                "deceptive": is_deceptive,
                "symbol": symbol,
                "listeners": len(listeners),
                "accuracy": round(acc, 2),
            }
        )
        return symbol, acc

    def mutual_information_bits(self) -> float:
        """Exact empirical Shannon mutual information I(S; E) in bits from context-symbol contingency table."""
        counts = self.convention_counts.astype(np.float64)
        total = float(counts.sum())
        if total <= 1.0:
            return 0.0
        p_joint = counts / total
        p_ctx = p_joint.sum(axis=1, keepdims=True)
        p_sym = p_joint.sum(axis=0, keepdims=True)
        mi = 0.0
        for i in range(p_joint.shape[0]):
            for j in range(p_joint.shape[1]):
                pxy = float(p_joint[i, j])
                denom = float(p_ctx[i, 0] * p_sym[0, j])
                if pxy > 1e-12 and denom > 1e-12:
                    mi += pxy * math.log2(pxy / denom)
        return float(max(0.0, mi))

    def metrics(self) -> Dict[str, Any]:
        total = max(1, self.total_signals)
        # Measure convention convergence: average max-probability of symbol per context
        row_sums = self.convention_counts.sum(axis=1, keepdims=True)
        convergence = 0.0
        valid_rows = 0
        for i in range(len(CONTEXT_NAMES)):
            if row_sums[i, 0] > 0:
                convergence += float(self.convention_counts[i].max() / row_sums[i, 0])
                valid_rows += 1
        conv_score = (convergence / valid_rows) if valid_rows > 0 else 0.0
        mi_bits = self.mutual_information_bits()
        dec_sig = getattr(self, "deceptive_signals", 0)
        det_sig = getattr(self, "detected_deceptions", 0)
        dec_rate = (dec_sig / total) if self.total_signals > 0 else 0.0
        return {
            "total_signals": self.total_signals,
            "vocabulary_active": len(self.active_symbols_used),
            "vocabulary_capacity": SIGNAL_VOCAB_SIZE,
            "signal_accuracy": round(self.successful_transfers / total, 4) if self.total_signals > 0 else 0.0,
            "information_transfer": self.successful_transfers,
            "mutual_information_ise": round(mi_bits, 4),
            "deceptive_signals": dec_sig,
            "detected_deceptions": det_sig,
            "deception_rate": round(dec_rate, 4),
            "convention_convergence": round(conv_score, 4),
            "convention_matrix": self.convention_counts.tolist(),
            "contexts": list(CONTEXT_NAMES),
            "recent_transmissions": self.recent_transmissions[-12:],
        }
