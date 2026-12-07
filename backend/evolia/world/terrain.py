"""Procedural 3D Spherical Continent, Hydrology & Biome Generator."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict

import numpy as np

BIOME_IDS: Dict[str, int] = {
    "water": 0,      # Deep ocean & seas
    "river": 1,      # Flowing continental rivers
    "grassland": 2,  # Temperate plains & savanna
    "forest": 3,     # Dense timber & organic matter
    "valley": 4,     # Fertile sheltered lowlands
    "mountain": 5,   # High altitude stone/minerals
    "cave": 6,       # Sheltered rocky caverns
    "arid": 7,       # Dry desert / high temp
    "coast": 8,      # Sandy beaches & coastal harbors
    "ice": 9,        # Polar glaciers & tundra
}
ID_TO_BIOME = {v: k for k, v in BIOME_IDS.items()}


def _smooth_noise_2d(rng: np.random.Generator, width: int, height: int, grid_size: int) -> np.ndarray:
    """Periodic-longitude 2D smooth value noise using deterministic NumPy RNG."""
    gx = max(2, grid_size)
    gy = max(2, int(grid_size * (height / max(1, width))))
    coarse = rng.random((gy + 1, gx), dtype=np.float32)

    y_coords = np.linspace(0, gy - 1e-5, height, dtype=np.float32)
    x_coords = np.linspace(0, gx - 1e-5, width, endpoint=False, dtype=np.float32)
    y0 = np.floor(y_coords).astype(np.int32)
    x0 = np.floor(x_coords).astype(np.int32) % gx
    y1 = np.minimum(gy, y0 + 1)
    x1 = (x0 + 1) % gx

    ty = y_coords - y0
    tx = x_coords - np.floor(x_coords)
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


def _spherical_smooth_noise_3d(
    rng: np.random.Generator,
    sx: np.ndarray,
    sy: np.ndarray,
    sz: np.ndarray,
    grid_freq: float,
) -> np.ndarray:
    """Trilinear smoothstep value noise sampled directly on 3D unit-sphere coordinates (seam-free!)."""
    n = max(4, int(round(grid_freq)) + 2)
    lattice = rng.random((n, n, n), dtype=np.float32)

    px = np.clip((sx + 1.0) * 0.5 * (n - 2.0), 0.0, n - 2.001)
    py = np.clip((sy + 1.0) * 0.5 * (n - 2.0), 0.0, n - 2.001)
    pz = np.clip((sz + 1.0) * 0.5 * (n - 2.0), 0.0, n - 2.001)

    x0 = np.floor(px).astype(np.int32)
    y0 = np.floor(py).astype(np.int32)
    z0 = np.floor(pz).astype(np.int32)
    fx = px - x0
    fy = py - y0
    fz = pz - z0

    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)

    c000 = lattice[z0, y0, x0]
    c100 = lattice[z0, y0, x0 + 1]
    c010 = lattice[z0, y0 + 1, x0]
    c110 = lattice[z0, y0 + 1, x0 + 1]
    c001 = lattice[z0 + 1, y0, x0]
    c101 = lattice[z0 + 1, y0, x0 + 1]
    c011 = lattice[z0 + 1, y0 + 1, x0]
    c111 = lattice[z0 + 1, y0 + 1, x0 + 1]

    nx00 = c000 * (1.0 - ux) + c100 * ux
    nx10 = c010 * (1.0 - ux) + c110 * ux
    nx01 = c001 * (1.0 - ux) + c101 * ux
    nx11 = c011 * (1.0 - ux) + c111 * ux

    nxy0 = nx00 * (1.0 - uy) + nx10 * uy
    nxy1 = nx01 * (1.0 - uy) + nx11 * uy
    return (nxy0 * (1.0 - uz) + nxy1 * uz).astype(np.float32)


def spherical_fractal_noise(
    rng: np.random.Generator,
    width: int,
    height: int,
    octaves: int = 5,
    base_freq: float = 2.6,
    ridged: bool = False,
) -> np.ndarray:
    """Seam-free 3D unit-sphere fBm / ridged noise normalized to [0, 1]."""
    lon = np.linspace(0.0, 2.0 * math.pi, width, endpoint=False, dtype=np.float32)[None, :]
    lat = np.linspace(-0.5 * math.pi + 0.03, 0.5 * math.pi - 0.03, height, dtype=np.float32)[:, None]
    cos_lat = np.cos(lat)
    sx = cos_lat * np.cos(lon)
    sy = np.sin(lat) * np.ones_like(lon)
    sz = cos_lat * np.sin(lon)

    total = np.zeros((height, width), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    freq = base_freq
    for _ in range(octaves):
        val = _spherical_smooth_noise_3d(rng, sx, sy, sz, freq)
        if ridged:
            val = 1.0 - np.abs(val * 2.0 - 1.0)
        total += val * amp
        norm += amp
        amp *= 0.5
        freq *= 1.95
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
    sea_level: float = 0.44
    is_spherical: bool = True

    def to_compact_payload(self) -> Dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "seed": self.seed,
            "preset": self.preset,
            "sea_level": round(float(getattr(self, "sea_level", 0.44)), 3),
            "is_spherical": bool(getattr(self, "is_spherical", True)),
            "elevation": np.round(self.elevation, 3).tolist(),
            "biome": self.biome.tolist(),
            "moisture": np.round(self.moisture, 3).tolist(),
            "temperature": np.round(self.temperature, 3).tolist(),
        }


def generate_terrain(
    width: int = 64,
    height: int = 64,
    seed: int = 42,
    preset: str = "planetary_continents",
) -> TerrainMap:
    """
    Generate a deterministic, seam-free 3D spherical planetary world with distinct continents,
    ocean basins, coastal shelves, polar glaciers, tectonic mountain chains, rivers, and caves.
    """
    rng = np.random.default_rng(seed)

    # Multi-scale spherical continents + ridged mountain tectonics + atmospheric moisture
    continent_macro = spherical_fractal_noise(rng, width, height, octaves=4, base_freq=2.3, ridged=False)
    coast_detail = spherical_fractal_noise(rng, width, height, octaves=5, base_freq=4.8, ridged=False)
    mountain_ridges = spherical_fractal_noise(rng, width, height, octaves=4, base_freq=4.5, ridged=True)
    moist = spherical_fractal_noise(rng, width, height, octaves=4, base_freq=3.4, ridged=False)
    temp_noise = spherical_fractal_noise(rng, width, height, octaves=3, base_freq=2.8, ridged=False)

    # Contrast-stretch macro continental plates so distinct landmasses sit cleanly separated by deep oceans
    plate_contrast = np.clip((continent_macro - 0.48) * 2.4 + 0.48, 0.0, 1.0)
    land_mask_soft = np.clip((plate_contrast - 0.45) / 0.45, 0.0, 1.0)
    raw_elev = (0.60 * plate_contrast + 0.24 * coast_detail + 0.22 * mountain_ridges * land_mask_soft).astype(np.float32)

    target_ocean_frac = 0.54
    if preset == "temperate_archipelago":
        raw_elev = (0.46 * plate_contrast + 0.38 * coast_detail + 0.18 * mountain_ridges * land_mask_soft).astype(np.float32)
        target_ocean_frac = 0.60
    elif preset == "arid_canyon":
        moist = np.clip(moist * 0.55, 0.0, 1.0)
        temp_noise = np.clip(temp_noise * 0.7 + 0.32, 0.0, 1.0)
        target_ocean_frac = 0.36
    elif preset == "alpine_valleys":
        raw_elev = (0.52 * plate_contrast + 0.20 * coast_detail + 0.34 * mountain_ridges * land_mask_soft).astype(np.float32)
        moist = np.clip(moist * 0.88 + 0.10, 0.0, 1.0)
        temp_noise = np.clip(temp_noise * 0.65 - 0.12, 0.0, 1.0)
        target_ocean_frac = 0.42
    elif preset == "lush_basin":
        moist = np.clip(moist * 0.8 + 0.24, 0.0, 1.0)
        target_ocean_frac = 0.38

    # Normalize & stretch ocean bathymetry [0.04, 0.44) vs continental heights [0.44, 0.98] cleanly
    sea_level = 0.44
    q_sea = float(np.quantile(raw_elev, target_ocean_frac))
    r_min = float(raw_elev.min())
    r_max = float(raw_elev.max())
    elev = np.empty_like(raw_elev, dtype=np.float32)
    below = raw_elev < q_sea
    elev[below] = 0.04 + (raw_elev[below] - r_min) / max(1e-5, q_sea - r_min) * (sea_level - 0.045)
    elev[~below] = sea_level + (raw_elev[~below] - q_sea) / max(1e-5, r_max - q_sea) * (0.98 - sea_level)

    # Polar latitude gradient (equator warm, North/South poles frigid) + altitude lapse cooling
    lat_vals = np.abs(np.linspace(-1.0, 1.0, height, dtype=np.float32))[:, None]
    altitude_above_sea = np.maximum(0.0, elev - sea_level)
    temperature = np.clip(
        0.74 * (1.0 - 0.78 * (lat_vals ** 1.35)) + 0.26 * temp_noise - 0.45 * altitude_above_sea,
        0.02,
        0.98,
    ).astype(np.float32)

    biome = np.full((height, width), BIOME_IDS["grassland"], dtype=np.uint8)

    # Deep oceans & continental shelves below sea_level
    water_mask = elev < sea_level
    biome[water_mask] = BIOME_IDS["water"]

    # Carve continental rivers flowing from alpine peaks down to ocean coastlines (with longitude wrap!)
    num_rivers = 4 if width >= 48 else 2
    high_points = np.argwhere((elev > sea_level + 0.24) & (elev < 0.90) & (lat_vals < 0.75))
    if len(high_points) > 0:
        for _ in range(num_rivers):
            idx = int(rng.integers(0, len(high_points)))
            ry, rx = int(high_points[idx][0]), int(high_points[idx][1])
            for _step in range(width + height):
                if biome[ry, rx] == BIOME_IDS["water"]:
                    break
                biome[ry, rx] = BIOME_IDS["river"]
                elev[ry, rx] = min(float(elev[ry, rx]), sea_level + 0.04)
                best_y, best_x = ry, rx
                best_val = float(elev[ry, rx]) + 0.04
                for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    ny = ry + dy
                    nx = (rx + dx) % width
                    if 0 <= ny < height:
                        jitter = float(rng.uniform(-0.015, 0.015))
                        if elev[ny, nx] + jitter < best_val:
                            best_val = float(elev[ny, nx]) + jitter
                            best_y, best_x = ny, nx
                if best_y == ry and best_x == rx:
                    break
                ry, rx = best_y, best_x

    # Periodic moisture propagation inward from oceans and rivers
    for _ in range(3):
        water_or_river = (biome == BIOME_IDS["water"]) | (biome == BIOME_IDS["river"])
        padded_y = np.pad(water_or_river.astype(np.float32), ((1, 1), (0, 0)), mode="edge")
        nbr = (
            padded_y[:-2, :]
            + padded_y[2:, :]
            + np.roll(water_or_river.astype(np.float32), -1, axis=1)
            + np.roll(water_or_river.astype(np.float32), 1, axis=1)
        ) * 0.25
        moist = np.clip(moist + nbr * 0.16, 0.0, 1.0)

    # Detect coastal tiles bordering ocean water (beaches / harbors!)
    water_only = (biome == BIOME_IDS["water"]).astype(np.float32)
    padded_w = np.pad(water_only, ((1, 1), (0, 0)), mode="edge")
    ocean_adj = (
        padded_w[:-2, :]
        + padded_w[2:, :]
        + np.roll(water_only, -1, axis=1)
        + np.roll(water_only, 1, axis=1)
    ) > 0.0

    land = (biome != BIOME_IDS["water"]) & (biome != BIOME_IDS["river"])
    biome[land & ocean_adj & (elev < sea_level + 0.065) & (lat_vals < 0.78)] = BIOME_IDS["coast"]
    biome[land & (elev >= max(0.74, sea_level + 0.28))] = BIOME_IDS["mountain"]
    biome[land & (elev >= sea_level + 0.04) & (elev < sea_level + 0.14) & (moist > 0.44)] = BIOME_IDS["valley"]
    biome[land & (elev >= sea_level + 0.06) & (elev < sea_level + 0.28) & (moist >= 0.52)] = BIOME_IDS["forest"]
    biome[land & (elev >= sea_level + 0.05) & (elev < sea_level + 0.28) & (moist < 0.30) & (temperature > 0.48)] = BIOME_IDS["arid"]
    # Polar ice caps & frozen glaciers on polar landmasses
    biome[land & ((lat_vals >= 0.80) | ((lat_vals >= 0.70) & (temperature < 0.24)))] = BIOME_IDS["ice"]

    # Carve caves in rocky mountain foothills
    cave_candidates = np.argwhere(land & (elev >= sea_level + 0.18) & (elev <= 0.82) & (lat_vals < 0.82))
    if len(cave_candidates) > 0:
        n_caves = max(3, (width * height) // 420)
        chosen = rng.choice(len(cave_candidates), size=min(n_caves, len(cave_candidates)), replace=False)
        for ci in chosen:
            cy, cx = int(cave_candidates[ci][0]), int(cave_candidates[ci][1])
            biome[cy, cx] = BIOME_IDS["cave"]

    # Shelter & fertility maps
    shelter = np.zeros((height, width), dtype=np.float32)
    shelter[biome == BIOME_IDS["cave"]] = 0.85
    shelter[biome == BIOME_IDS["forest"]] = 0.48
    shelter[biome == BIOME_IDS["valley"]] = 0.32
    shelter[biome == BIOME_IDS["coast"]] = 0.18

    fertility = np.clip(moist * 0.65 + (1.0 - np.abs(temperature - 0.55)) * 0.35, 0.05, 1.0)
    fertility[(biome == BIOME_IDS["water"]) | (biome == BIOME_IDS["river"])] = 0.15
    fertility[biome == BIOME_IDS["coast"]] *= 0.65
    fertility[biome == BIOME_IDS["ice"]] *= 0.20
    fertility[biome == BIOME_IDS["mountain"]] *= 0.35
    fertility[biome == BIOME_IDS["valley"]] = np.clip(fertility[biome == BIOME_IDS["valley"]] * 1.28, 0.0, 1.0)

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
        sea_level=float(sea_level),
        is_spherical=True,
    )
