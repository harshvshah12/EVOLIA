"""Modular Genetics, Inheritance, Mutation, Recombination, and Speciation Engine."""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

# 26 structured genes grouped into Physical, Cognitive, Social, Construction, Reproductive
GENE_SPECS: Dict[str, Tuple[float, float, str]] = {
    # Physical
    "body_size": (0.5, 2.2, "physical"),
    "movement_speed": (0.5, 2.5, "physical"),
    "strength": (0.4, 2.5, "physical"),
    "sensory_range": (2.5, 11.0, "physical"),
    "energy_efficiency": (0.5, 1.8, "physical"),
    # Cognitive
    "learning_rate": (0.001, 0.08, "cognitive"),
    "memory_capacity": (8.0, 64.0, "cognitive"),
    "exploration_tendency": (0.05, 0.95, "cognitive"),
    "curiosity_drive": (0.05, 0.95, "cognitive"),
    "hidden_neurons": (8.0, 32.0, "cognitive"),
    "neural_plasticity": (0.05, 0.95, "cognitive"),
    # Social
    "cooperation_tendency": (0.0, 1.0, "social"),
    "aggression_tendency": (0.0, 1.0, "social"),
    "communication_skill": (0.0, 1.0, "social"),
    "attachment_tendency": (0.0, 1.0, "social"),
    "imitation_tendency": (0.0, 1.0, "social"),
    # Construction
    "building_efficiency": (0.2, 2.0, "construction"),
    "wood_preference": (0.0, 1.0, "construction"),
    "stone_preference": (0.0, 1.0, "construction"),
    "mineral_preference": (0.0, 1.0, "construction"),
    "experimentation_drive": (0.0, 1.0, "construction"),
    # Reproductive
    "fertility": (0.2, 1.0, "reproductive"),
    "reproduction_threshold": (45.0, 95.0, "reproductive"),
    "mutation_rate": (0.01, 0.25, "reproductive"),
    "offspring_count": (1.0, 3.0, "reproductive"),
    "sexual_tendency": (0.0, 1.0, "reproductive"),
}

GENE_KEYS: Tuple[str, ...] = tuple(GENE_SPECS.keys())


@dataclass
class Genome:
    genes: Dict[str, float]
    generation: int = 0
    mutation_count: int = 0

    @classmethod
    def random(cls, rng: np.random.Generator, generation: int = 0) -> "Genome":
        genes: Dict[str, float] = {}
        for k, (lo, hi, _) in GENE_SPECS.items():
            # Sample slightly toward balanced middle so starting organisms are viable
            val = float(rng.uniform(lo + 0.15 * (hi - lo), hi - 0.15 * (hi - lo)))
            genes[k] = round(val, 5)
        return cls(genes=genes, generation=generation, mutation_count=0)

    def to_normalized_vector(self) -> np.ndarray:
        vec = np.empty(len(GENE_KEYS), dtype=np.float32)
        for i, k in enumerate(GENE_KEYS):
            lo, hi, _ = GENE_SPECS[k]
            vec[i] = (self.genes[k] - lo) / max(hi - lo, 1e-6)
        return vec

    def genetic_distance(self, other: "Genome") -> float:
        v1 = self.to_normalized_vector()
        v2 = other.to_normalized_vector()
        return float(np.linalg.norm(v1 - v2) / math.sqrt(len(GENE_KEYS)))

    def signature_hash(self) -> str:
        rounded = ",".join(f"{self.genes[k]:.3f}" for k in GENE_KEYS)
        return hashlib.sha1(rounded.encode("utf-8")).hexdigest()[:10]

    def reproduce(
        self,
        rng: np.random.Generator,
        partner: Optional["Genome"] = None,
        mutation_scale: float = 1.0,
    ) -> "Genome":
        """Create an offspring genome via asexual inheritance or sexual recombination + bounded mutation."""
        child_genes: Dict[str, float] = {}
        mutations = 0
        base_rate = self.genes["mutation_rate"] * mutation_scale
        if partner is not None:
            base_rate = 0.5 * (base_rate + partner.genes["mutation_rate"] * mutation_scale)

        for k, (lo, hi, _) in GENE_SPECS.items():
            if partner is not None:
                # Uniform crossover + slight blending
                if rng.random() < 0.5:
                    val = self.genes[k]
                else:
                    val = partner.genes[k]
                if rng.random() < 0.25:
                    val = 0.5 * (self.genes[k] + partner.genes[k])
            else:
                val = self.genes[k]

            if rng.random() < base_rate:
                span = hi - lo
                delta = float(rng.normal(0.0, 0.10 * span))
                val = float(np.clip(val + delta, lo, hi))
                mutations += 1

            child_genes[k] = round(float(np.clip(val, lo, hi)), 5)

        next_gen = max(self.generation, partner.generation if partner else 0) + 1
        return Genome(genes=child_genes, generation=next_gen, mutation_count=mutations)

    def grouped(self) -> Dict[str, Dict[str, float]]:
        out: Dict[str, Dict[str, float]] = {
            "physical": {},
            "cognitive": {},
            "social": {},
            "construction": {},
            "reproductive": {},
        }
        for k, (_, _, grp) in GENE_SPECS.items():
            out[grp][k] = self.genes[k]
        return out


@dataclass
class SpeciesRecord:
    species_id: str
    name: str
    color_hex: str
    parent_species_id: Optional[str]
    origin_tick: int
    centroid: np.ndarray
    founder_organism_id: str
    extinct_tick: Optional[int] = None
    peak_population: int = 1
    total_births: int = 1
    total_deaths: int = 0
    morphology_shape: str = "hex"  # hex, diamond, tri, orb, star

    def to_dict(self, living_count: int = 0) -> Dict[str, object]:
        return {
            "species_id": self.species_id,
            "name": self.name,
            "color_hex": self.color_hex,
            "parent_species_id": self.parent_species_id,
            "origin_tick": self.origin_tick,
            "extinct_tick": self.extinct_tick,
            "founder_organism_id": self.founder_organism_id,
            "peak_population": self.peak_population,
            "living_population": living_count,
            "total_births": self.total_births,
            "total_deaths": self.total_deaths,
            "morphology_shape": self.morphology_shape,
        }


SPECIES_PALETTE = [
    "#06B6D4",  # Cyan
    "#14B8A6",  # Teal
    "#34D399",  # Emerald
    "#F59E0B",  # Amber
    "#38BDF8",  # Sky
    "#FB7185",  # Rose
    "#A3E635",  # Lime
    "#FBBF24",  # Gold
    "#2DD4BF",  # Seafoam
    "#F97316",  # Coral Orange
]
SPECIES_SHAPES = ("hex", "diamond", "tri", "orb", "star")
SPECIES_PREFIXES = ("Aether", "Benth", "Chroma", "Dendro", "Ecto", "Ferro", "Geo", "Helio", "Kineto", "Litho", "Myco", "Necto", "Ortho", "Proto", "Quanta", "Rhizo", "Strato", "Thalasso", "Velo", "Xeno")
SPECIES_SUFFIXES = ("morph", "zoa", "vora", "tect", "node", "spire", "phile", "clad", "soma", "form")


class TaxonomyTracker:
    """Tracks species lineages, speciation divergence by genetic distance, and extinction."""

    def __init__(self, divergence_threshold: float = 0.22) -> None:
        self.divergence_threshold = divergence_threshold
        self.species: Dict[str, SpeciesRecord] = {}
        self._counter = 0

    def register_founder_species(
        self,
        genome: Genome,
        founder_org_id: str,
        tick: int,
        rng: np.random.Generator,
        parent_species_id: Optional[str] = None,
    ) -> SpeciesRecord:
        self._counter += 1
        sid = f"sp-{self._counter:03d}"
        p = SPECIES_PREFIXES[(self._counter - 1) % len(SPECIES_PREFIXES)]
        s = SPECIES_SUFFIXES[((self._counter - 1) * 3) % len(SPECIES_SUFFIXES)]
        name = f"{p}{s}-{self._counter}"
        color = SPECIES_PALETTE[(self._counter - 1) % len(SPECIES_PALETTE)]
        shape = SPECIES_SHAPES[(self._counter - 1) % len(SPECIES_SHAPES)]
        rec = SpeciesRecord(
            species_id=sid,
            name=name,
            color_hex=color,
            parent_species_id=parent_species_id,
            origin_tick=tick,
            centroid=genome.to_normalized_vector(),
            founder_organism_id=founder_org_id,
            morphology_shape=shape,
        )
        self.species[sid] = rec
        return rec

    def classify_offspring(
        self,
        offspring_genome: Genome,
        parent_species_id: str,
        offspring_id: str,
        tick: int,
        rng: np.random.Generator,
    ) -> Tuple[str, bool]:
        """Return (species_id, did_speciate) based on distance from parent species centroid."""
        parent_sp = self.species.get(parent_species_id)
        if parent_sp is None:
            sp = self.register_founder_species(offspring_genome, offspring_id, tick, rng)
            return sp.species_id, True

        vec = offspring_genome.to_normalized_vector()
        dist = float(np.linalg.norm(vec - parent_sp.centroid) / math.sqrt(len(GENE_KEYS)))
        if dist >= self.divergence_threshold:
            new_sp = self.register_founder_species(
                offspring_genome, offspring_id, tick, rng, parent_species_id=parent_species_id
            )
            return new_sp.species_id, True

        parent_sp.total_births += 1
        # Gently update species centroid (online moving average)
        parent_sp.centroid = (parent_sp.centroid * 0.96 + vec * 0.04).astype(np.float32)
        return parent_species_id, False

    def compute_genetic_diversity(self, genomes: List[Genome]) -> float:
        """Mean pairwise genetic distance across a sampled subset of living organisms."""
        if len(genomes) < 2:
            return 0.0
        sample = genomes[:60]
        mat = np.stack([g.to_normalized_vector() for g in sample], axis=0)
        diffs = mat[:, None, :] - mat[None, :, :]
        dists = np.sqrt(np.mean(diffs * diffs, axis=-1))
        n = len(sample)
        upper = dists[np.triu_indices(n, k=1)]
        return round(float(upper.mean()), 4) if len(upper) > 0 else 0.0
