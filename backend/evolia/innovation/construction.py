"""Creativity, Spatial Construction Validation, and Autonomous Invention Museum."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..world.terrain import BIOME_IDS, TerrainMap

COMPONENT_TYPES = (
    "foundation",
    "wall",
    "support",
    "roof",
    "platform",
    "tunnel",
    "storage",
    "temple",
    "vessel",
)

# Material cost per component type
COMPONENT_COSTS: Dict[str, Dict[str, float]] = {
    "foundation": {"stone": 0.9, "wood": 0.4},
    "wall": {"wood": 0.8, "stone": 0.4},
    "support": {"wood": 0.8, "organic": 0.3},
    "roof": {"wood": 0.7, "organic": 0.5},
    "platform": {"wood": 0.9, "organic": 0.4},
    "tunnel": {"stone": 0.8, "minerals": 0.5},
    "storage": {"wood": 0.8, "stone": 0.4, "organic": 0.3},
    "temple": {"stone": 1.1, "minerals": 0.5, "wood": 0.4},
    "vessel": {"wood": 1.0, "organic": 0.35},
}

PROBLEMS = (
    "thermal_exposure",
    "storm_shelter",
    "food_preservation",
    "wetland_crossing",
    "ocean_voyage",
    "perimeter_defense",
    "subterranean_extraction",
    "sacred_sanctuary",
)


@dataclass
class InventionBlueprint:
    invention_id: str
    name: str
    creator_organism_id: str
    creator_species_id: str
    generation_discovered: int
    tick_discovered: int
    components: List[str]
    materials_used: Dict[str, float]
    original_problem: str
    novelty_score: float
    utility_score: float = 0.25
    efficiency_score: float = 0.5
    adoption_count: int = 1
    persistence_ticks: int = 0
    improvements_count: int = 0
    parent_invention_id: Optional[str] = None
    evaluation_samples: int = 0

    def record_utility_feedback(self, benefit: float) -> None:
        self.evaluation_samples += 1
        alpha = 1.0 / min(25, self.evaluation_samples)
        self.utility_score = float(np.clip((1.0 - alpha) * self.utility_score + alpha * benefit, 0.0, 1.0))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "invention_id": self.invention_id,
            "name": self.name,
            "creator_organism_id": self.creator_organism_id,
            "creator_species_id": self.creator_species_id,
            "generation_discovered": self.generation_discovered,
            "tick_discovered": self.tick_discovered,
            "components": list(self.components),
            "materials_used": {k: round(v, 2) for k, v in self.materials_used.items()},
            "original_problem": self.original_problem,
            "novelty_score": round(self.novelty_score, 3),
            "utility_score": round(self.utility_score, 3),
            "efficiency_score": round(self.efficiency_score, 3),
            "adoption_count": self.adoption_count,
            "persistence_ticks": self.persistence_ticks,
            "improvements_count": self.improvements_count,
            "parent_invention_id": self.parent_invention_id,
        }


@dataclass
class StructureInstance:
    structure_id: str
    invention_id: str
    kind: str  # primary component type
    components: List[str]
    x: int
    y: int
    builder_id: str
    community_id: Optional[str]
    materials_used: Dict[str, float]
    durability: float = 1.0
    max_durability: float = 1.0
    shelter_bonus: float = 0.0
    defense_bonus: float = 0.0
    storage_capacity: float = 0.0
    stored_food: float = 0.0
    created_tick: int = 0
    usage_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "structure_id": self.structure_id,
            "invention_id": self.invention_id,
            "kind": self.kind,
            "components": list(self.components),
            "x": self.x,
            "y": self.y,
            "builder_id": self.builder_id,
            "community_id": self.community_id,
            "durability": round(self.durability, 3),
            "max_durability": round(self.max_durability, 3),
            "shelter_bonus": round(self.shelter_bonus, 3),
            "defense_bonus": round(self.defense_bonus, 3),
            "storage_capacity": round(self.storage_capacity, 2),
            "stored_food": round(self.stored_food, 2),
            "created_tick": self.created_tick,
            "usage_count": self.usage_count,
        }


class ConstructionEngine:
    """Enforces physical construction constraints, tracks structures, and runs the Invention Museum."""

    def __init__(self, terrain: TerrainMap) -> None:
        self.terrain = terrain
        self.structures: Dict[str, StructureInstance] = {}
        self.tile_index: Dict[Tuple[int, int], str] = {}
        self.inventions: Dict[str, InventionBlueprint] = {}
        self.blueprint_hashes: Dict[str, str] = {}
        self._struct_counter = 0
        self._inv_counter = 0
        self.attempted_builds = 0
        self.accepted_builds = 0
        self.rejected_builds = 0
        self.rejection_reasons: Dict[str, int] = {}

    def _record_rejection(self, reason: str) -> None:
        self.rejected_builds = getattr(self, "rejected_builds", 0) + 1
        if not hasattr(self, "rejection_reasons"):
            self.rejection_reasons = {}
        self.rejection_reasons[reason] = self.rejection_reasons.get(reason, 0) + 1

    def validation_summary(self) -> Dict[str, Any]:
        att = getattr(self, "attempted_builds", 0)
        acc = getattr(self, "accepted_builds", 0)
        rej = getattr(self, "rejected_builds", 0)
        return {
            "attempted": att,
            "accepted": acc,
            "rejected": rej,
            "pass_rate": round(acc / max(1, att), 4),
            "rejection_reasons": dict(getattr(self, "rejection_reasons", {})),
        }

    def validate_placement(
        self,
        component: str,
        x: int,
        y: int,
        inventory: Dict[str, float],
    ) -> Tuple[bool, str]:
        """Strictly enforce terrain, structural support, and inventory constraints."""
        if component not in COMPONENT_COSTS:
            return False, "unknown_component"
        if not (0 <= x < self.terrain.width and 0 <= y < self.terrain.height):
            return False, "out_of_bounds"

        biome = int(self.terrain.biome[y, x])
        existing_id = self.tile_index.get((x, y))
        existing = self.structures.get(existing_id) if existing_id else None

        # Water rules: only platform, vessel, or foundation can sit directly on water/river
        if biome in (BIOME_IDS["water"], BIOME_IDS["river"]) and component not in ("platform", "foundation", "vessel"):
            if existing is None or ("platform" not in existing.components and "foundation" not in existing.components):
                return False, "requires_platform_over_water"

        # Vessel rules: must be built at coast, river, water, or shoreline tile adjacent to water
        if component == "vessel" and biome not in (BIOME_IDS["water"], BIOME_IDS["river"], BIOME_IDS.get("coast", 8)):
            h, w = self.terrain.height, self.terrain.width
            near_water = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny = max(0, min(h - 1, y + dy))
                    nx = (x + dx) % w
                    if int(self.terrain.biome[ny, nx]) in (BIOME_IDS["water"], BIOME_IDS["river"]):
                        near_water = True
                        break
                if near_water:
                    break
            if not near_water:
                return False, "vessel_requires_coastline"

        # Tunnel rules: only mountain or cave tiles
        if component == "tunnel" and biome not in (BIOME_IDS["mountain"], BIOME_IDS["cave"]):
            return False, "tunnel_requires_rocky_terrain"

        # Roof rules: requires support or wall on tile or adjacent tile
        if component == "roof":
            has_support = existing is not None and any(c in existing.components for c in ("support", "wall"))
            if not has_support:
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nbr_id = self.tile_index.get((x + dx, y + dy))
                    if nbr_id and any(c in self.structures[nbr_id].components for c in ("support", "wall")):
                        has_support = True
                        break
            if not has_support:
                return False, "roof_requires_support_or_wall"

        # Material cost check
        costs = COMPONENT_COSTS[component]
        for mat, req in costs.items():
            if inventory.get(mat, 0.0) < req:
                return False, f"insufficient_{mat}"

        return True, "valid"

    def _blueprint_signature(self, components: List[str], problem: str, primary_mat: str) -> str:
        key = f"{'+'.join(sorted(components))}|{problem}|{primary_mat}"
        return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]

    def _name_invention(self, components: List[str], primary_mat: str, problem: str, idx: int) -> str:
        comp_label = "-".join(c.capitalize() for c in components[:2])
        prob_label = problem.split("_")[0].capitalize()
        return f"{primary_mat.capitalize()} {comp_label} ({prob_label}) #{idx}"

    def attempt_experiment_or_construct(
        self,
        tick: int,
        organism_id: str,
        species_id: str,
        generation: int,
        x: int,
        y: int,
        inventory: Dict[str, float],
        known_blueprints: List[str],
        building_efficiency: float,
        preferred_material: str,
        problem: str,
        rng: np.random.Generator,
        community_id: Optional[str] = None,
        is_experiment: bool = False,
    ) -> Optional[Tuple[StructureInstance, Optional[InventionBlueprint], bool]]:
        """
        Attempt to build or experiment with a new structural combination.
        Returns (structure, invention_blueprint, is_new_discovery) or None if constraints fail.
        """
        # Pick candidate component(s) informed by problem and terrain
        biome = int(self.terrain.biome[y, x])
        existing_id = self.tile_index.get((x, y))
        existing = self.structures.get(existing_id) if existing_id else None

        if problem == "ocean_voyage":
            candidate = "vessel"
        elif biome in (BIOME_IDS["water"], BIOME_IDS["river"]):
            candidate = "vessel" if inventory.get("wood", 0.0) >= 1.0 and inventory.get("organic", 0.0) >= 0.35 else "platform"
        elif biome in (BIOME_IDS["mountain"], BIOME_IDS["cave"]) and problem == "subterranean_extraction":
            candidate = "tunnel"
        elif problem == "food_preservation":
            candidate = "storage"
        elif problem == "sacred_sanctuary":
            candidate = "temple"
        elif problem in ("storm_shelter", "thermal_exposure"):
            if existing and ("wall" in existing.components or "support" in existing.components):
                candidate = "roof"
            else:
                candidate = str(rng.choice(["support", "wall", "foundation"]))
        else:
            candidate = str(rng.choice(["wall", "foundation", "storage", "support"]))

        self.attempted_builds = getattr(self, "attempted_builds", 0) + 1
        ok, reason = self.validate_placement(candidate, x, y, inventory)
        if not ok:
            self._record_rejection(reason)
            # Fallback to any component the organism can actually afford and legally place here
            affordable = []
            for comp in COMPONENT_TYPES:
                v, _ = self.validate_placement(comp, x, y, inventory)
                if v:
                    affordable.append(comp)
            if not affordable:
                return None
            candidate = affordable[int(rng.integers(0, len(affordable)))]
        self.accepted_builds = getattr(self, "accepted_builds", 0) + 1

        # Deduct materials (scaled slightly by building efficiency, minimum 60% cost)
        eff_mult = float(np.clip(1.2 - 0.25 * building_efficiency, 0.6, 1.15))
        used: Dict[str, float] = {}
        for mat, base_req in COMPONENT_COSTS[candidate].items():
            cost = round(base_req * eff_mult, 3)
            actual = min(inventory.get(mat, 0.0), cost)
            inventory[mat] = max(0.0, inventory.get(mat, 0.0) - actual)
            used[mat] = actual

        # Upgrade existing tile structure or create new one
        if existing is not None:
            if candidate not in existing.components:
                existing.components.append(candidate)
            existing.durability = min(existing.max_durability + 0.3, existing.durability + 0.45)
            existing.max_durability = max(existing.max_durability, existing.durability)
            components_list = list(existing.components)
            struct = existing
        else:
            self._struct_counter += 1
            sid = f"str-{self._struct_counter:05d}"
            components_list = [candidate]
            struct = StructureInstance(
                structure_id=sid,
                invention_id="",
                kind=candidate,
                components=components_list,
                x=x,
                y=y,
                builder_id=organism_id,
                community_id=community_id,
                materials_used=used,
                created_tick=tick,
            )
            self.structures[sid] = struct
            self.tile_index[(x, y)] = sid

        # Calculate real physical bonuses from components
        struct.shelter_bonus = min(
            0.95,
            0.15 * ("wall" in components_list)
            + 0.20 * ("support" in components_list)
            + 0.38 * ("roof" in components_list)
            + 0.30 * ("tunnel" in components_list)
            + 0.12 * ("foundation" in components_list),
        )
        struct.defense_bonus = min(
            0.9,
            0.35 * ("wall" in components_list)
            + 0.20 * ("foundation" in components_list)
            + 0.25 * ("tunnel" in components_list),
        )
        struct.storage_capacity = 8.0 * ("storage" in components_list) + 2.0 * ("foundation" in components_list)
        if "temple" in components_list:
            struct.shelter_bonus = max(struct.shelter_bonus, 0.65)
            struct.defense_bonus = max(struct.defense_bonus, 0.55)

        # Evaluate novelty & register/update Invention Museum
        sig = self._blueprint_signature(components_list, problem, preferred_material)
        is_new_discovery = False
        if sig in self.blueprint_hashes:
            inv_id = self.blueprint_hashes[sig]
            inv = self.inventions[inv_id]
            if inv_id not in known_blueprints:
                known_blueprints.append(inv_id)
                inv.adoption_count += 1
            if is_experiment and len(components_list) > 1:
                inv.improvements_count += 1
                inv.efficiency_score = float(np.clip(inv.efficiency_score + 0.04, 0.0, 1.0))
        else:
            self._inv_counter += 1
            inv_id = f"inv-{self._inv_counter:04d}"
            novelty = float(np.clip(0.45 + 0.15 * len(components_list) + (0.2 if is_experiment else 0.0), 0.1, 1.0))
            eff = float(np.clip(0.4 + 0.2 * building_efficiency / max(1.0, sum(used.values())), 0.1, 1.0))
            parent_inv = known_blueprints[-1] if (is_experiment and known_blueprints) else None
            inv = InventionBlueprint(
                invention_id=inv_id,
                name=self._name_invention(components_list, preferred_material, problem, self._inv_counter),
                creator_organism_id=organism_id,
                creator_species_id=species_id,
                generation_discovered=generation,
                tick_discovered=tick,
                components=list(components_list),
                materials_used=used,
                original_problem=problem,
                novelty_score=novelty,
                utility_score=round(float(np.clip(struct.shelter_bonus + 0.05 * struct.storage_capacity, 0.15, 0.95)), 3),
                efficiency_score=eff,
                parent_invention_id=parent_inv,
            )
            self.inventions[inv_id] = inv
            self.blueprint_hashes[sig] = inv_id
            known_blueprints.append(inv_id)
            is_new_discovery = True

        struct.invention_id = inv.invention_id
        return struct, inv, is_new_discovery

    def shelter_and_defense_near(self, x: int, y: int, radius: int = 2) -> Tuple[float, float, Optional[StructureInstance]]:
        best_shelter = 0.0
        best_defense = 0.0
        best_struct: Optional[StructureInstance] = None
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                sid = self.tile_index.get((x + dx, y + dy))
                if sid:
                    st = self.structures[sid]
                    if st.durability > 0.05:
                        if st.shelter_bonus > best_shelter:
                            best_shelter = st.shelter_bonus
                            best_struct = st
                        best_defense = max(best_defense, st.defense_bonus)
        return best_shelter, best_defense, best_struct

    def step_structures(self, hazard_pressure_fn) -> int:
        """Apply gradual weathering / damage; return count of collapsed structures."""
        collapsed = []
        for sid, st in self.structures.items():
            hz, _ = hazard_pressure_fn(st.x, st.y)
            st.durability -= 0.0012 + 0.015 * hz
            if st.invention_id in self.inventions:
                self.inventions[st.invention_id].persistence_ticks += 1
            if st.durability <= 0.0:
                collapsed.append(sid)
        for sid in collapsed:
            st = self.structures.pop(sid)
            self.tile_index.pop((st.x, st.y), None)
        return len(collapsed)
