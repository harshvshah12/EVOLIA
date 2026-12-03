"""Procedural 2.5D Terrain & Hydrology Generator."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np

BIOME_IDS: Dict[str, int] = {
    "water": 0,      # Lakes / deep water
    "river": 1,      # Flowing rivers
    "grassland": 2,  # Temperate plains
    "forest": 3,     # Dense timber & organic matter
    "valley": 4,     # Fertile sheltered lowlands
    "mountain": 5,   # High altitude stone/minerals
    "cave": 6,       # Sheltered rocky caverns
    "arid": 7,       # Dry scrub / high temp
}
ID_TO_BIOME = {v: k for k, v in BIOME_IDS.items()}


def _smooth_noise_2d(rng: np.random.Generator, width: int, height: int, grid_size: int) -> np.ndarray:
    """Bilinearly interpolated smooth value noise using deterministic NumPy RNG."""
    gx = max(2, grid_size)
    gy = max(2, int(grid_size * (height / max(1, width))))
    coarse = rng.random((gy + 1, gx + 1), dtype=np.float32)

    y_coords = np.linspace(0, gy - 1e-5, height, dtype=np.float32)
    x_coords = np.linspace(0, gx - 1e-5, width, dtype=np.float32)
    y0 = np.floor(y_coords).astype(np.int32)
    x0 = np.floor(x_coords).astype(np.int32)
    y1 = y0 + 1
    x1 = x0 + 1

    # Smoothstep interpolation weights
    ty = y_coords - y0
    tx = x_coords - x0
    sy = (ty * ty * (3.0 - 2.0 * ty))[:, None]
    sx = (tx * tx * (3.0 - 2.0 * tx))[None, :]

    c00 = coarse[y0[:, None], x0[None, :]]
    c10 = coarse[y0[:, None], x1[None, :]]
    c01 = coarse[y1[:, None], x0[None, :]]
    c11 = coarse[y1[:, None], x1[None, :]]

    top = c00 * (1.0 - sx) + c10 * sx
    bottom = c01 * (1.0 - sx) + c11 * sx
    return top * (1.0 - sy) + bottom * sy


def fractal_noise(
    rng: np.random.Generator,
    width: int,
    height: int,
    octaves: int = 4,
    base_scale: int = 6,
) -> np.ndarray:
    """Multi-octave fractal Brownian motion noise normalized to [0, 1]."""
    total = np.zeros((height, width), dtype=np.float32)
    amplitude = 1.0
    norm = 0.0
    freq = base_scale
    for _ in range(octaves):
        total += _smooth_noise_2d(rng, width, height, freq) * amplitude
        norm += amplitude
        amplitude *= 0.5
        freq *= 2
    total /= max(norm, 1e-6)
    mn, mx = float(total.min()), float(total.max())
    if mx - mn > 1e-6:
        total = (total - mn) / (mx - mn)
    return total


@dataclass
class TerrainMap:
    width: int
    height: int
    seed: int
    preset: str
    elevation: np.ndarray    # (H, W) float32 [0, 1]
    moisture: np.ndarray     # (H, W) float32 [0, 1]
    temperature: np.ndarray  # (H, W) float32 [0, 1]
    biome: np.ndarray        # (H, W) uint8 biome id
    shelter: np.ndarray      # (H, W) float32 natural shelter [0, 1]
    fertility: np.ndarray    # (H, W) float32 [0, 1]

    def to_compact_payload(self) -> Dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "seed": self.seed,
            "preset": self.preset,
            "elevation": np.round(self.elevation, 3).tolist(),
            "biome": self.biome.tolist(),
            "moisture": np.round(self.moisture, 3).tolist(),
            "temperature": np.round(self.temperature, 3).tolist(),
        }


def generate_terrain(
    width: int = 64,
    height: int = 64,
    seed: int = 42,
    preset: str = "temperate_archipelago",
) -> TerrainMap:
    """Generate a deterministic, varied 2.5D terrain with rivers, lakes, valleys, mountains, and caves."""
    rng = np.random.default_rng(seed)

    elev = fractal_noise(rng, width, height, octaves=4, base_scale=5)
    moist = fractal_noise(rng, width, height, octaves=3, base_scale=4)
    temp_noise = fractal_noise(rng, width, height, octaves=3, base_scale=3)

    # Apply preset modifiers
    if preset == "arid_canyon":
        elev = np.clip(elev * 1.15 - 0.05, 0.0, 1.0)
        moist = np.clip(moist * 0.55, 0.0, 1.0)
        temp_noise = np.clip(temp_noise * 0.7 + 0.35, 0.0, 1.0)
    elif preset == "alpine_valleys":
        elev = np.clip(elev * 1.25 + 0.05, 0.0, 1.0)
        moist = np.clip(moist * 0.9 + 0.1, 0.0, 1.0)
        temp_noise = np.clip(temp_noise * 0.7 - 0.15, 0.0, 1.0)
    elif preset == "lush_basin":
        elev = np.clip(elev * 0.85 + 0.12, 0.0, 1.0)
        moist = np.clip(moist * 0.8 + 0.25, 0.0, 1.0)

    # Latitude gradient + altitude cooling
    lat = np.abs(np.linspace(-1.0, 1.0, height, dtype=np.float32))[:, None]
    temperature = np.clip(0.65 * (1.0 - 0.45 * lat) + 0.35 * temp_noise - 0.35 * elev, 0.0, 1.0)

    biome = np.full((height, width), BIOME_IDS["grassland"], dtype=np.uint8)

    # Lakes (low elevation basins)
    water_mask = elev < 0.22
    biome[water_mask] = BIOME_IDS["water"]

    # Carve 1-3 meandering rivers from mountain peaks down to lakes/edges
    num_rivers = 2 if width >= 48 else 1
    high_points = np.argwhere((elev > 0.65) & (elev < 0.88))
    if len(high_points) > 0:
        for _ in range(num_rivers):
            idx = int(rng.integers(0, len(high_points)))
            ry, rx = int(high_points[idx][0]), int(high_points[idx][1])
            for _step in range(width + height):
                if biome[ry, rx] == BIOME_IDS["water"]:
                    break
                biome[ry, rx] = BIOME_IDS["river"]
                elev[ry, rx] = min(float(elev[ry, rx]), 0.27)
                # Pick lowest neighbor with slight random meander
                best_y, best_x = ry, rx
                best_val = float(elev[ry, rx]) + 0.05
                for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    ny, nx = ry + dy, rx + dx
                    if 0 <= ny < height and 0 <= nx < width:
                        jitter = float(rng.uniform(-0.02, 0.02))
                        if elev[ny, nx] + jitter < best_val:
                            best_val = float(elev[ny, nx]) + jitter
                            best_y, best_x = ny, nx
                if best_y == ry and best_x == rx:
                    break
                ry, rx = best_y, best_x

    # Boost moisture near water & rivers
    for _ in range(3):
        water_or_river = (biome == BIOME_IDS["water"]) | (biome == BIOME_IDS["river"])
        padded = np.pad(water_or_river.astype(np.float32), 1, mode="edge")
        nbr = (
            padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]
        ) * 0.25
        moist = np.clip(moist + nbr * 0.18, 0.0, 1.0)

    # Assign terrestrial biomes
    land = (biome != BIOME_IDS["water"]) & (biome != BIOME_IDS["river"])
    biome[land & (elev >= 0.72)] = BIOME_IDS["mountain"]
    biome[land & (elev >= 0.22) & (elev < 0.34) & (moist > 0.42)] = BIOME_IDS["valley"]
    biome[land & (elev >= 0.32) & (elev < 0.72) & (moist >= 0.54)] = BIOME_IDS["forest"]
    biome[land & (elev >= 0.22) & (elev < 0.72) & (moist < 0.26) & (temperature > 0.52)] = BIOME_IDS["arid"]

    # Carve caves in rocky mountain foothills (elev 0.62 - 0.78)
    cave_candidates = np.argwhere(land & (elev >= 0.60) & (elev <= 0.80))
    if len(cave_candidates) > 0:
        n_caves = max(2, (width * height) // 450)
        chosen = rng.choice(len(cave_candidates), size=min(n_caves, len(cave_candidates)), replace=False)
        for ci in chosen:
            cy, cx = int(cave_candidates[ci][0]), int(cave_candidates[ci][1])
            biome[cy, cx] = BIOME_IDS["cave"]

    # Shelter & fertility maps
    shelter = np.zeros((height, width), dtype=np.float32)
    shelter[biome == BIOME_IDS["cave"]] = 0.85
    shelter[biome == BIOME_IDS["forest"]] = 0.45
    shelter[biome == BIOME_IDS["valley"]] = 0.30

    fertility = np.clip(moist * 0.65 + (1.0 - np.abs(temperature - 0.55)) * 0.35, 0.05, 1.0)
    fertility[(biome == BIOME_IDS["water"]) | (biome == BIOME_IDS["river"])] = 0.15
    fertility[biome == BIOME_IDS["mountain"]] *= 0.35
    fertility[biome == BIOME_IDS["valley"]] = np.clip(fertility[biome == BIOME_IDS["valley"]] * 1.25, 0.0, 1.0)

    return TerrainMap(
        width=width,
        height=height,
        seed=seed,
        preset=preset,
        elevation=elev.astype(np.float32),
        moisture=moist.astype(np.float32),
        temperature=temperature.astype(np.float32),
        biome=biome,
        shelter=shelter,
        fertility=fertility.astype(np.float32),
    )
