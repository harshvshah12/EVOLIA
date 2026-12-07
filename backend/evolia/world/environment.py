"""Environmental Climate, Resource Grid, and Active Hazards."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .terrain import BIOME_IDS, TerrainMap

RESOURCE_NAMES = ("food", "water", "wood", "stone", "organic", "minerals")


@dataclass
class EnvironmentalEvent:
    event_id: str
    kind: str  # drought, flood, storm, fire, scarcity, contamination, disease
    x: int
    y: int
    radius: float
    severity: float  # 0.1 to 1.0
    start_tick: int
    duration: int
    remaining: int
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "kind": self.kind,
            "x": self.x,
            "y": self.y,
            "radius": round(self.radius, 2),
            "severity": round(self.severity, 3),
            "start_tick": self.start_tick,
            "duration": self.duration,
            "remaining": self.remaining,
            "description": self.description,
        }


@dataclass
class ClimateState:
    season_phase: float = 0.0       # [0, 1) where 0=Spring, 0.25=Summer, 0.5=Autumn, 0.75=Winter
    global_temp: float = 0.55       # [0, 1]
    rainfall: float = 0.45          # [0, 1]
    humidity: float = 0.50          # [0, 1]
    wind_x: float = 0.2
    wind_y: float = 0.1
    season_name: str = "Spring"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "season_phase": round(self.season_phase, 4),
            "season_name": self.season_name,
            "global_temp": round(self.global_temp, 3),
            "rainfall": round(self.rainfall, 3),
            "humidity": round(self.humidity, 3),
            "wind": [round(self.wind_x, 3), round(self.wind_y, 3)],
        }


class EnvironmentState:
    """Manages resource grids, climate ticks, atomic per-tick consumption, and environmental hazards."""

    def __init__(
        self,
        terrain: TerrainMap,
        rng: np.random.Generator,
        scarcity_factor: float = 1.0,
        enable_hazards: bool = True,
    ) -> None:
        self.terrain = terrain
        self.rng = rng
        self.scarcity_factor = float(scarcity_factor)
        self.enable_hazards = enable_hazards

        h, w = terrain.height, terrain.width
        self.resources: Dict[str, np.ndarray] = {
            name: np.zeros((h, w), dtype=np.float32) for name in RESOURCE_NAMES
        }
        self.contamination = np.zeros((h, w), dtype=np.float32)
        self.disease_load = np.zeros((h, w), dtype=np.float32)
        self.climate = ClimateState()
        self.active_events: List[EnvironmentalEvent] = []
        self._event_counter = 0

        # Track per-tick resource locks to prevent double consumption in the same tick
        self._consumed_mask: Dict[str, np.ndarray] = {
            name: np.zeros((h, w), dtype=bool) for name in RESOURCE_NAMES
        }

        self._initialize_resources()

    def _initialize_resources(self) -> None:
        b = self.terrain.biome
        fert = self.terrain.fertility
        sf = self.scarcity_factor

        # Food grows on grassland, forest, valley
        food = np.zeros_like(fert)
        food[b == BIOME_IDS["grassland"]] = 3.5 * fert[b == BIOME_IDS["grassland"]]
        food[b == BIOME_IDS["valley"]] = 5.5 * fert[b == BIOME_IDS["valley"]]
        food[b == BIOME_IDS["forest"]] = 4.2 * fert[b == BIOME_IDS["forest"]]
        food[b == BIOME_IDS["arid"]] = 0.9 * fert[b == BIOME_IDS["arid"]]
        food[b == BIOME_IDS["coast"]] = 1.6 * fert[b == BIOME_IDS["coast"]]
        food[b == BIOME_IDS["ice"]] = 0.35 * fert[b == BIOME_IDS["ice"]]
        self.resources["food"] = np.clip(food * sf, 0.0, 12.0)

        # Water at water/river and moist tiles
        water = np.zeros_like(fert)
        water[b == BIOME_IDS["water"]] = 15.0
        water[b == BIOME_IDS["river"]] = 12.0
        water[b == BIOME_IDS["valley"]] = 2.8 * self.terrain.moisture[b == BIOME_IDS["valley"]]
        water[b == BIOME_IDS["forest"]] = 1.8 * self.terrain.moisture[b == BIOME_IDS["forest"]]
        water[b == BIOME_IDS["coast"]] = 1.4 * self.terrain.moisture[b == BIOME_IDS["coast"]]
        water[b == BIOME_IDS["ice"]] = 5.0
        self.resources["water"] = np.clip(water * sf, 0.0, 15.0)

        # Wood in forests, valleys, and coasts
        wood = np.zeros_like(fert)
        wood[b == BIOME_IDS["forest"]] = 8.0
        wood[b == BIOME_IDS["valley"]] = 2.0
        wood[b == BIOME_IDS["grassland"]] = 0.6
        wood[b == BIOME_IDS["coast"]] = 0.5
        self.resources["wood"] = np.clip(wood * sf, 0.0, 12.0)

        # Stone in mountains, caves, and glacial moraines
        stone = np.zeros_like(fert)
        stone[b == BIOME_IDS["mountain"]] = 10.0
        stone[b == BIOME_IDS["cave"]] = 8.0
        stone[b == BIOME_IDS["valley"]] = 1.2
        stone[b == BIOME_IDS["ice"]] = 1.6
        self.resources["stone"] = np.clip(stone * sf, 0.0, 14.0)

        # Organic material (fibres, hides, biomass)
        organic = np.zeros_like(fert)
        organic[b == BIOME_IDS["forest"]] = 4.5
        organic[b == BIOME_IDS["grassland"]] = 3.0
        organic[b == BIOME_IDS["valley"]] = 4.0
        organic[b == BIOME_IDS["coast"]] = 1.8
        self.resources["organic"] = np.clip(organic * sf, 0.0, 10.0)

        # Minerals in caves, mountains, and polar ridges
        minerals = np.zeros_like(fert)
        minerals[b == BIOME_IDS["cave"]] = 7.0
        minerals[b == BIOME_IDS["mountain"]] = 4.5
        minerals[b == BIOME_IDS["ice"]] = 1.2
        self.resources["minerals"] = np.clip(minerals * sf, 0.0, 10.0)

    def reset_tick_locks(self) -> None:
        for mask in self._consumed_mask.values():
            mask.fill(False)

    def consume_resource(self, kind: str, x: int, y: int, amount: float) -> float:
        """Atomically consume up to `amount` from tile (x, y). Cannot consume the same resource twice in one tick."""
        if kind not in self.resources:
            return 0.0
        if not (0 <= x < self.terrain.width and 0 <= y < self.terrain.height):
            return 0.0
        if self._consumed_mask[kind][y, x]:
            return 0.0
        avail = float(self.resources[kind][y, x])
        if avail <= 1e-5:
            return 0.0
        taken = min(avail, max(0.0, amount))
        self.resources[kind][y, x] = avail - taken
        self._consumed_mask[kind][y, x] = True
        return taken

    def step_climate_and_resources(self, tick: int, season_length: int = 400) -> List[EnvironmentalEvent]:
        """Advance seasonal cycle, regenerate resources, decay hazards, and optionally spawn new events."""
        phase = (tick % season_length) / float(season_length)
        self.climate.season_phase = phase
        if phase < 0.25:
            self.climate.season_name = "Spring"
        elif phase < 0.50:
            self.climate.season_name = "Summer"
        elif phase < 0.75:
            self.climate.season_name = "Autumn"
        else:
            self.climate.season_name = "Winter"

        # Smooth seasonal wave
        angle = 2.0 * math.pi * phase
        self.climate.global_temp = float(np.clip(0.55 + 0.24 * math.sin(angle - 0.3), 0.1, 0.95))
        self.climate.rainfall = float(np.clip(0.45 + 0.22 * math.cos(angle), 0.05, 0.95))
        self.climate.humidity = float(np.clip(0.48 + 0.20 * self.climate.rainfall, 0.1, 0.95))
        self.climate.wind_x = float(0.35 * math.cos(tick * 0.03))
        self.climate.wind_y = float(0.35 * math.sin(tick * 0.023))

        # Vectorized resource regeneration modulated by temperature, rainfall, and contamination
        b = self.terrain.biome
        fert = self.terrain.fertility
        sf = self.scarcity_factor
        growth_mod = max(0.25, self.climate.rainfall * 0.7 + (1.0 - abs(self.climate.global_temp - 0.55)) * 0.4)
        contam_penalty = np.clip(1.0 - self.contamination * 0.85, 0.1, 1.0)

        land_food_mask = (b == BIOME_IDS["grassland"]) | (b == BIOME_IDS["valley"]) | (b == BIOME_IDS["forest"]) | (b == BIOME_IDS["coast"])
        food_regen = np.where(land_food_mask, 0.045 * fert * growth_mod * sf * contam_penalty, 0.005 * sf)
        self.resources["food"] = np.clip(self.resources["food"] + food_regen, 0.0, 12.0 * sf)

        water_regen = np.where((b == BIOME_IDS["water"]) | (b == BIOME_IDS["river"]), 0.45, 0.02 * self.climate.rainfall)
        self.resources["water"] = np.clip(self.resources["water"] + water_regen * sf, 0.0, 15.0 * max(sf, 0.5))

        wood_regen = np.where(b == BIOME_IDS["forest"], 0.025 * growth_mod * sf, 0.002 * sf)
        self.resources["wood"] = np.clip(self.resources["wood"] + wood_regen, 0.0, 12.0 * sf)

        organic_regen = np.where(land_food_mask, 0.02 * fert * sf, 0.002 * sf)
        self.resources["organic"] = np.clip(self.resources["organic"] + organic_regen, 0.0, 10.0 * sf)

        # Decay contamination & disease load gradually
        self.contamination = np.clip(self.contamination * 0.985, 0.0, 1.0)
        self.disease_load = np.clip(self.disease_load * 0.98, 0.0, 1.0)

        # Update active events & apply spatial effects
        still_active: List[EnvironmentalEvent] = []
        for ev in self.active_events:
            ev.remaining -= 1
            if ev.remaining > 0:
                self._apply_event_effect(ev)
                still_active.append(ev)
        self.active_events = still_active

        # Spawn natural environmental events occasionally based on climate state
        newly_spawned: List[EnvironmentalEvent] = []
        if self.enable_hazards and tick > 25 and tick % 60 == 0 and len(self.active_events) < 3:
            if self.rng.random() < 0.38:
                ev = self._spawn_random_event(tick)
                if ev is not None:
                    self.active_events.append(ev)
                    newly_spawned.append(ev)

        return newly_spawned

    def _spawn_random_event(self, tick: int) -> Optional[EnvironmentalEvent]:
        self._event_counter += 1
        h, w = self.terrain.height, self.terrain.width
        x = int(self.rng.integers(4, max(5, w - 4)))
        y = int(self.rng.integers(4, max(5, h - 4)))

        if self.climate.global_temp > 0.68 and self.climate.rainfall < 0.35:
            kind = str(self.rng.choice(["drought", "fire"]))
        elif self.climate.rainfall > 0.62:
            kind = str(self.rng.choice(["flood", "storm"]))
        else:
            kind = str(self.rng.choice(["storm", "scarcity", "disease", "contamination"]))

        radius = float(self.rng.uniform(5.0, 11.0))
        severity = float(self.rng.uniform(0.35, 0.85))
        duration = int(self.rng.integers(25, 65))
        desc_map = {
            "drought": f"Regional drought depleting surface water and forage around ({x}, {y})",
            "flood": f"Seasonal flooding surging around ({x}, {y})",
            "storm": f"High-wind electrical storm across sector ({x}, {y})",
            "fire": f"Brushfire burning timber and organic matter near ({x}, {y})",
            "scarcity": f"Soil nutrient depletion reducing yields near ({x}, {y})",
            "contamination": f"Mineral/organic runoff contaminating zone ({x}, {y})",
            "disease": f"Pathogen outbreak spreading through dense cluster near ({x}, {y})",
        }
        return EnvironmentalEvent(
            event_id=f"env-{tick}-{self._event_counter}",
            kind=kind,
            x=x,
            y=y,
            radius=radius,
            severity=severity,
            start_tick=tick,
            duration=duration,
            remaining=duration,
            description=desc_map[kind],
        )

    def _apply_event_effect(self, ev: EnvironmentalEvent) -> None:
        h, w = self.terrain.height, self.terrain.width
        y0 = max(0, int(ev.y - ev.radius))
        y1 = min(h, int(ev.y + ev.radius + 1))
        yy = np.arange(y0, y1)[:, None]
        xx = np.arange(w)[None, :]
        dx = np.minimum(np.abs(xx - ev.x), w - np.abs(xx - ev.x))
        mask = (dx ** 2 + (yy - ev.y) ** 2) <= (ev.radius ** 2)

        if ev.kind == "drought":
            self.resources["water"][y0:y1][mask] *= (1.0 - 0.08 * ev.severity)
            self.resources["food"][y0:y1][mask] *= (1.0 - 0.04 * ev.severity)
        elif ev.kind == "fire":
            self.resources["wood"][y0:y1][mask] *= (1.0 - 0.12 * ev.severity)
            self.resources["food"][y0:y1][mask] *= (1.0 - 0.10 * ev.severity)
        elif ev.kind == "flood":
            self.resources["water"][y0:y1][mask] = np.clip(
                self.resources["water"][y0:y1][mask] + 0.3 * ev.severity, 0.0, 15.0
            )
        elif ev.kind == "scarcity":
            self.resources["food"][y0:y1][mask] *= (1.0 - 0.06 * ev.severity)
        elif ev.kind == "contamination":
            self.contamination[y0:y1][mask] = np.clip(
                self.contamination[y0:y1][mask] + 0.08 * ev.severity, 0.0, 1.0
            )
        elif ev.kind == "disease":
            self.disease_load[y0:y1][mask] = np.clip(
                self.disease_load[y0:y1][mask] + 0.08 * ev.severity, 0.0, 1.0
            )

    def hazard_at(self, x: int, y: int) -> Tuple[float, float]:
        """Return (environmental_damage_pressure, storm_shelter_need) at (x, y)."""
        w = self.terrain.width
        if not (0 <= x < w and 0 <= y < self.terrain.height):
            return 0.0, 0.0
        dmg = float(self.contamination[y, x] * 0.4 + self.disease_load[y, x] * 0.45)
        shelter_need = 0.0
        for ev in self.active_events:
            dx = min(abs(x - ev.x), w - abs(x - ev.x))
            d2 = dx ** 2 + (y - ev.y) ** 2
            if d2 <= ev.radius ** 2:
                if ev.kind in ("storm", "fire", "flood"):
                    dmg += 0.35 * ev.severity
                    shelter_need += 0.75 * ev.severity
                elif ev.kind == "drought":
                    shelter_need += 0.3 * ev.severity
        return min(1.5, dmg), min(1.5, shelter_need)

    def total_resources_summary(self) -> Dict[str, float]:
        return {name: round(float(arr.sum()), 2) for name, arr in self.resources.items()}

    def visual_resource_items(self) -> List[Dict[str, Any]]:
        """
        Return live spatial prop items (trees, food bushes, stone boulders, mineral crystals, organic tufts)
        directly reflecting the current resource grid values.
        """
        items: List[Dict[str, Any]] = []
        b = self.terrain.biome
        h, w = self.terrain.height, self.terrain.width

        # Deterministic spatial sub-sampling so dense forests stay crisp and readable in 3D
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                biome_id = int(b[y, x])
                if biome_id in (BIOME_IDS["water"], BIOME_IDS["river"]):
                    continue
                wood_v = float(self.resources["wood"][y, x])
                food_v = float(self.resources["food"][y, x])
                stone_v = float(self.resources["stone"][y, x])
                min_v = float(self.resources["minerals"][y, x])
                org_v = float(self.resources["organic"][y, x])

                if wood_v >= 2.2 and (x + y) % 4 == 0:
                    items.append({"kind": "tree", "x": x, "y": y, "amount": round(wood_v, 2)})
                elif min_v >= 2.4 and biome_id in (BIOME_IDS["cave"], BIOME_IDS["mountain"]):
                    items.append({"kind": "crystal", "x": x, "y": y, "amount": round(min_v, 2)})
                elif stone_v >= 3.2 and biome_id in (BIOME_IDS["mountain"], BIOME_IDS["cave"], BIOME_IDS["valley"]):
                    items.append({"kind": "rock", "x": x, "y": y, "amount": round(stone_v, 2)})
                elif food_v >= 1.8 and (x * 3 + y) % 4 != 1:
                    items.append({"kind": "food_bush", "x": x, "y": y, "amount": round(food_v, 2)})
                elif org_v >= 2.6 and (x + y * 3) % 6 == 0:
                    items.append({"kind": "organic", "x": x, "y": y, "amount": round(org_v, 2)})
        return items[:550]
