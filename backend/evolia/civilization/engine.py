"""Emergent Civilization Engine: Settlements, Role Specialization, Economy, and Culture."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..social.interactions import RelationshipManager


@dataclass
class Community:
    community_id: str
    name: str
    center_x: float
    center_y: float
    founded_tick: int
    member_ids: List[str] = field(default_factory=list)
    structure_ids: List[str] = field(default_factory=list)
    shared_blueprints: List[str] = field(default_factory=list)
    trade_volume: float = 0.0
    shared_food_reserve: float = 0.0
    roles_histogram: Dict[str, int] = field(default_factory=dict)
    dominant_signal_conventions: Dict[str, int] = field(default_factory=dict)
    cohesion_score: float = 0.0
    persistence_ticks: int = 0
    is_active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "community_id": self.community_id,
            "name": self.name,
            "center_x": round(self.center_x, 2),
            "center_y": round(self.center_y, 2),
            "founded_tick": self.founded_tick,
            "member_count": len(self.member_ids),
            "member_ids": list(self.member_ids[:30]),
            "structure_count": len(self.structure_ids),
            "shared_blueprints": list(self.shared_blueprints[:12]),
            "trade_volume": round(self.trade_volume, 2),
            "shared_food_reserve": round(self.shared_food_reserve, 2),
            "roles_histogram": dict(self.roles_histogram),
            "cohesion_score": round(self.cohesion_score, 3),
            "persistence_ticks": self.persistence_ticks,
            "is_active": self.is_active,
        }


COMMUNITY_NAMES = (
    "Helios Basin",
    "Vespera Haven",
    "Lithos Ward",
    "Thalassa Fold",
    "Aether Commons",
    "Cinder Reach",
    "Silica Vale",
    "Boreal Spire",
    "Verdant Hold",
    "Quarry Keep",
)


def classify_organism_role(action_counts: Dict[str, int]) -> str:
    """Derive emergent behavioral specialization purely from observed action history."""
    if not action_counts:
        return "generalist"
    total = sum(action_counts.values())
    if total < 5:
        return "juvenile"

    gather_n = action_counts.get("gather", 0) + action_counts.get("move_forage", 0)
    build_n = action_counts.get("construct", 0) + action_counts.get("repair", 0) + action_counts.get("experiment", 0)
    explore_n = action_counts.get("explore", 0) + action_counts.get("search", 0)
    trade_n = action_counts.get("trade", 0) + action_counts.get("cooperate", 0)
    defend_n = action_counts.get("defend", 0) + action_counts.get("compete", 0)
    teach_n = action_counts.get("communicate", 0)

    scores = {
        "gatherer": gather_n,
        "builder": build_n * 2.2,
        "explorer": explore_n * 1.3,
        "distributor": trade_n * 2.0,
        "defender": defend_n * 2.0,
        "teacher": teach_n * 1.8,
    }
    best_role = max(scores, key=scores.get)
    if scores[best_role] <= 0.15 * total:
        return "generalist"
    return best_role


class CivilizationEngine:
    """Detects and tracks emergent communities, settlements, roles, economy, and cultural transmission."""

    def __init__(self) -> None:
        self.communities: Dict[str, Community] = {}
        self.total_trades: int = 0
        self.total_trade_volume: float = 0.0
        self.cultural_transmissions: int = 0
        self._counter = 0

    def detect_and_update(
        self,
        tick: int,
        living_organisms: List[Any],
        relationships: RelationshipManager,
        structures: Dict[str, Any],
    ) -> List[Community]:
        """Cluster organisms by spatial proximity + cooperative ties without forcing settlement formation."""
        n = len(living_organisms)
        if n < 4:
            for c in self.communities.values():
                c.is_active = False
                c.member_ids = []
            return []

        coords = np.array([[o.x, o.y] for o in living_organisms], dtype=np.float32)
        visited = [False] * n
        clusters: List[List[int]] = []

        for i in range(n):
            if visited[i]:
                continue
            comp = [i]
            visited[i] = True
            queue = [i]
            while queue:
                cur = queue.pop(0)
                dx = coords[:, 0] - coords[cur, 0]
                dy = coords[:, 1] - coords[cur, 1]
                d2 = dx * dx + dy * dy
                nbrs = np.where((d2 <= 64.0) & (d2 > 0))[0]
                for nb in nbrs:
                    if not visited[nb]:
                        # Require either tight proximity (<= 4.5 tiles) or positive social trust/kinship
                        dist_ok = d2[nb] <= 20.25
                        trust = relationships.trust_between(living_organisms[cur].organism_id, living_organisms[nb].organism_id)
                        same_species = living_organisms[cur].species_id == living_organisms[nb].species_id
                        if dist_ok or trust >= 0.08 or (same_species and d2[nb] <= 42.0):
                            visited[nb] = True
                            comp.append(int(nb))
                            queue.append(int(nb))
            if len(comp) >= 4:
                clusters.append(comp)

        # Match detected clusters to existing communities by centroid distance
        active_ids = set()
        for c in self.communities.values():
            c.is_active = False

        for comp in clusters:
            c_coords = coords[comp]
            cx = float(c_coords[:, 0].mean())
            cy = float(c_coords[:, 1].mean())
            members = [living_organisms[idx] for idx in comp]
            member_ids = [o.organism_id for o in members]

            matched: Optional[Community] = None
            best_dist = 14.0
            for existing in self.communities.values():
                d = ((existing.center_x - cx) ** 2 + (existing.center_y - cy) ** 2) ** 0.5
                overlap = len(set(existing.member_ids) & set(member_ids))
                if d < best_dist or overlap >= 2:
                    best_dist = d
                    matched = existing

            if matched is None:
                self._counter += 1
                cid = f"com-{self._counter:03d}"
                cname = COMMUNITY_NAMES[(self._counter - 1) % len(COMMUNITY_NAMES)]
                if self._counter > len(COMMUNITY_NAMES):
                    cname = f"{cname} {self._counter}"
                matched = Community(
                    community_id=cid,
                    name=cname,
                    center_x=cx,
                    center_y=cy,
                    founded_tick=tick,
                )
                self.communities[cid] = matched

            matched.is_active = True
            matched.center_x = cx
            matched.center_y = cy
            matched.member_ids = member_ids
            matched.persistence_ticks += 10

            # Aggregate structures near settlement
            near_structs = []
            shared_food = 0.0
            for sid, st in structures.items():
                if ((st.x - cx) ** 2 + (st.y - cy) ** 2) <= 100.0:
                    near_structs.append(sid)
                    st.community_id = matched.community_id
                    shared_food += st.stored_food
            matched.structure_ids = near_structs
            matched.shared_food_reserve = shared_food

            # Aggregate emergent role specialization and cultural blueprints
            roles = Counter(classify_organism_role(o.action_counts) for o in members)
            matched.roles_histogram = dict(roles)

            bp_set = set(matched.shared_blueprints)
            for o in members:
                o.community_id = matched.community_id
                o.role = classify_organism_role(o.action_counts)
                for bp in o.known_blueprints:
                    bp_set.add(bp)
            matched.shared_blueprints = sorted(bp_set)

            # Cohesion from shared structures + positive trust + role diversity
            role_div = min(1.0, len(roles) / 4.0)
            struct_factor = min(1.0, len(near_structs) / 5.0)
            matched.cohesion_score = float(np.clip(0.35 + 0.30 * role_div + 0.35 * struct_factor, 0.0, 1.0))
            active_ids.add(matched.community_id)

        # Clear community_id for lone wanderers
        active_member_set = {mid for cid in active_ids for mid in self.communities[cid].member_ids}
        for o in living_organisms:
            if o.organism_id not in active_member_set:
                o.community_id = None
                o.role = classify_organism_role(o.action_counts)

        return [self.communities[cid] for cid in active_ids]

    def summary(self) -> Dict[str, Any]:
        active = [c for c in self.communities.values() if c.is_active]
        total_members = sum(len(c.member_ids) for c in active)
        avg_cohesion = (sum(c.cohesion_score for c in active) / len(active)) if active else 0.0
        return {
            "active_communities": len(active),
            "total_communities_ever": len(self.communities),
            "settled_population": total_members,
            "total_trades": self.total_trades,
            "total_trade_volume": round(self.total_trade_volume, 2),
            "cultural_transmissions": self.cultural_transmissions,
            "avg_cohesion": round(avg_cohesion, 4),
            "communities": [c.to_dict() for c in sorted(active, key=lambda x: len(x.member_ids), reverse=True)],
        }
