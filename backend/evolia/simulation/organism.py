"""Autonomous Artificial Organism Agent Model."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from ..emotions.affect import AffectiveState
from ..genetics.genome import Genome
from ..intelligence.benchmarks import compute_organism_benchmarks
from ..intelligence.brain import EvoliaBrain
from ..intelligence.memory import OrganismMemory
from ..intelligence.metacognition import MetacognitionState
from ..intelligence.self_model import SelfModelState
from ..social.interactions import CommunicationSystem


@dataclass
class Organism:
    organism_id: str
    species_id: str
    parent_a_id: Optional[str]
    parent_b_id: Optional[str]
    generation: int
    birth_tick: int
    x: float
    y: float
    genome: Genome
    brain: EvoliaBrain
    memory: OrganismMemory
    emotions: AffectiveState
    lexicon: np.ndarray
    self_model: SelfModelState = field(default_factory=SelfModelState)
    metacognition: MetacognitionState = field(default_factory=MetacognitionState)

    energy: float = 65.0
    max_energy: float = 100.0
    health: float = 100.0
    max_health: float = 100.0
    hydration: float = 80.0
    age: int = 0
    alive: bool = True
    death_tick: Optional[int] = None
    death_cause: Optional[str] = None
    offspring_count: int = 0
    descendant_ids: List[str] = field(default_factory=list)
    known_blueprints: List[str] = field(default_factory=list)
    community_id: Optional[str] = None
    role: str = "juvenile"
    last_action: str = "explore"
    heading: float = 0.0
    last_signal: Optional[int] = None
    last_signal_tick: int = -100
    repro_cooldown: int = 0

    inventory: Dict[str, float] = field(
        default_factory=lambda: {
            "food": 1.0,
            "water": 1.0,
            "wood": 0.0,
            "stone": 0.0,
            "organic": 0.0,
            "minerals": 0.0,
        }
    )
    skills: Dict[str, float] = field(
        default_factory=lambda: {
            "foraging": 0.1,
            "construction": 0.1,
            "communication": 0.1,
            "defense": 0.1,
            "innovation": 0.1,
            "arcane": 0.05,
        }
    )
    action_counts: Dict[str, int] = field(default_factory=dict)
    total_resources_gathered: float = 0.0
    structures_built: int = 0
    inventions_created: int = 0
    social_transmissions: int = 0
    magic_discoveries: int = 0
    arcane_energy: float = 0.0
    thought: str = "Sensing the new world..."
    intelligence_score: float = 0.0
    fitness_score: float = 0.0
    evo_stage: int = 0
    evo_stage_label: str = "Basal Quadruped"
    evo_stage_override: Optional[int] = None
    bone_pose_override: Optional[Dict[str, float]] = None  # spine_pitch, head_tilt, arm_raise, leg_spread
    forced_action: Optional[str] = None
    has_vessel: bool = False
    is_sailing: bool = False
    lifecycle_stage: str = "birth"
    lifetime_events: List[Dict[str, Any]] = field(default_factory=list)
    visited_biomes: set = field(default_factory=set)
    mpc_steps: int = 0
    mean_world_model_error: float = 0.35
    last_hazard_pressure: float = 0.0
    rnd_novelty_last: float = 0.0
    is_founder: bool = False
    predicted_peer_id: Optional[str] = None
    predicted_peer_coop: Optional[float] = None
    peer_prediction_errors: List[float] = field(default_factory=list)
    benchmarks: Dict[str, Any] = field(default_factory=dict)

    def update_lifecycle_stage(self) -> None:
        if not self.alive:
            self.lifecycle_stage = "deceased"
        elif self.age < 8:
            self.lifecycle_stage = "birth"
        elif self.age < 25:
            self.lifecycle_stage = "development"
        elif self.age < 55:
            self.lifecycle_stage = "learning"
        elif self.age < 220:
            self.lifecycle_stage = "reproduction" if self.offspring_count > 0 else "adulthood"
        else:
            self.lifecycle_stage = "aging"

    def compute_metrics(self) -> None:
        """
        Compute the 12-axis independent benchmark suite and calculated fitness strictly from
        measured behavioral outcomes, preserving separation between inheritance, learning, reward, and reproduction.
        """
        if not hasattr(self, "visited_biomes") or self.visited_biomes is None:
            self.visited_biomes = set()
        bench = compute_organism_benchmarks(self)
        self.benchmarks = bench
        self.intelligence_score = bench["composite_index"]

        # Calculated fitness (kept distinct from actual offspring_count!)
        survival_term = min(1.0, self.age / 250.0)
        eff_term = min(1.0, self.total_resources_gathered / max(1.0, self.age * 0.4 + 4.0))
        energy_term = self.energy / max(1.0, self.max_energy)
        social_term = min(1.0, self.skills["communication"] * 0.5 + self.social_transmissions * 0.15)
        self.fitness_score = round(
            float(0.35 * survival_term + 0.25 * eff_term + 0.20 * energy_term + 0.20 * social_term),
            4,
        )

        # Evolutionary posture stage (0..4) derived from generation, cognitive capacity, and tool/social mastery
        evo_progress = (
            0.42 * min(1.0, self.generation / 8.0)
            + 0.33 * min(1.0, self.intelligence_score / 0.65)
            + 0.25 * min(1.0, (self.skills["construction"] + self.skills["communication"] + self.skills["innovation"] - 0.3) / 1.5)
        )
        stage_idx = int(max(0, min(4, round(evo_progress * 4.0))))
        stage_names = (
            "Basal Quadruped",
            "Hunched Climber",
            "Rising Hominid",
            "Upright Walker",
            "Sapient Builder",
        )
        if getattr(self, "evo_stage_override", None) is not None:
            stage_idx = int(max(0, min(4, self.evo_stage_override)))
        self.evo_stage = stage_idx
        self.evo_stage_label = stage_names[stage_idx]

    def update_thought(self, action: str, biome: str, hazard_dmg: float, near_temple: bool) -> None:
        """Synthesize the organism's actual internal monologue from real neural/affective/memory state."""
        dom = self.emotions.dominant_emotion()
        if action == "worship":
            if self.energy < 40 or self.health < 55:
                self.thought = "Kneeling in prayer — asking the Creator for a Boon of Vitality."
            elif near_temple:
                self.thought = "At the Sacred Shrine — seeking Harmony and Ascension for my kin."
            else:
                self.thought = "Looking skyward in awe — hoping for wisdom and protection."
        elif action == "channel_magic":
            self.thought = f"Sensing arcane currents in {biome} — bending energy beyond physical rules!"
        elif action == "transcend":
            self.thought = "Rewiring my own neural pathways to evolve past my limits."
        elif action in ("construct", "experiment"):
            self.thought = f"Designing and building in {biome} ({self.structures_built} built, {self.inventions_created} invented)."
        elif action == "reproduce":
            self.thought = "Energy abundant — passing evolved genome and learned neural weights onward."
        elif hazard_dmg > 0.25:
            self.thought = f"Danger! Hazard pressure ({hazard_dmg:.2f}) spiking fear ({self.emotions.fear:.2f}) — seeking cover."
        elif self.energy < 28.0:
            self.thought = f"Weak from hunger (E:{self.energy:.0f}) — searching urgently for food."
        elif action in ("cooperate", "trade", "communicate"):
            self.thought = f"Reaching out to nearby kin (attachment {self.emotions.attachment:.2f}, {action})."
        elif action == "compete":
            self.thought = f"Territory contested (frustration {self.emotions.frustration:.2f}) — asserting strength."
        else:
            self.thought = f"Feeling {dom} in {biome}; deciding to {action.replace('_', ' ')}."

    def add_lifetime_event(self, tick: int, kind: str, detail: str) -> None:
        self.lifetime_events.append({"tick": tick, "kind": kind, "detail": detail})
        if len(self.lifetime_events) > 50:
            self.lifetime_events.pop(0)

    def to_compact_state(self, species_color: str = "#06B6D4", species_shape: str = "hex") -> Dict[str, Any]:
        # Identify primary carried resource item for 3D visual display
        carried_item: Optional[str] = None
        carried_qty = 0.0
        for item_k in ("food", "wood", "stone", "minerals", "organic"):
            val = float(self.inventory.get(item_k, 0.0))
            if val > 0.35 and val > carried_qty:
                carried_item = item_k
                carried_qty = val

        return {
            "id": self.organism_id,
            "species_id": self.species_id,
            "color": species_color,
            "shape": species_shape,
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "heading": round(getattr(self, "heading", 0.0), 3),
            "energy": round(self.energy, 1),
            "health": round(self.health, 1),
            "age": self.age,
            "gen": self.generation,
            "size": round(self.genome.genes["body_size"], 2),
            "alive": self.alive,
            "stage": self.lifecycle_stage,
            "role": self.role,
            "action": self.last_action,
            "emotion": self.emotions.dominant_emotion(),
            "community_id": self.community_id,
            "intel": round(self.intelligence_score, 3),
            "evo_stage": getattr(self, "evo_stage", 0),
            "evo_stage_label": getattr(self, "evo_stage_label", "Basal Quadruped"),
            "bone_pose": getattr(self, "bone_pose_override", None),
            "thought": getattr(self, "thought", ""),
            "arcane": round(getattr(self, "arcane_energy", 0.0), 2),
            "signal": self.last_signal if (self.age - self.last_signal_tick) <= 3 else None,
            "carried_item": carried_item,
            "carried_qty": round(carried_qty, 2),
            "has_vessel": bool(getattr(self, "has_vessel", False)),
            "sailing": bool(getattr(self, "is_sailing", False)),
            "self_error": round(self.self_model.last_self_error, 3) if hasattr(self, "self_model") else 0.0,
            "confidence": round(self.metacognition.last_confidence, 3) if hasattr(self, "metacognition") else 0.5,
            "valence": round(getattr(self.emotions, "valence", 0.0), 3),
        }

    def to_full_profile(self, species_name: str, species_color: str) -> Dict[str, Any]:
        return {
            "organism_id": self.organism_id,
            "species_id": self.species_id,
            "species_name": species_name,
            "species_color": species_color,
            "parent_a_id": self.parent_a_id,
            "parent_b_id": self.parent_b_id,
            "generation": self.generation,
            "birth_tick": self.birth_tick,
            "death_tick": self.death_tick,
            "death_cause": self.death_cause,
            "alive": self.alive,
            "lifecycle_stage": self.lifecycle_stage,
            "position": {"x": round(self.x, 2), "y": round(self.y, 2)},
            "energy": round(self.energy, 2),
            "max_energy": self.max_energy,
            "health": round(self.health, 2),
            "max_health": self.max_health,
            "hydration": round(self.hydration, 2),
            "age": self.age,
            "offspring_count": self.offspring_count,
            "descendant_ids": list(self.descendant_ids[:30]),
            "known_blueprints": list(self.known_blueprints),
            "community_id": self.community_id,
            "role": self.role,
            "last_action": self.last_action,
            "intelligence_score": self.intelligence_score,
            "fitness_score": self.fitness_score,
            "evo_stage": getattr(self, "evo_stage", 0),
            "evo_stage_label": getattr(self, "evo_stage_label", "Basal Quadruped"),
            "bone_pose": getattr(self, "bone_pose_override", None),
            "forced_action": getattr(self, "forced_action", None),
            "thought": getattr(self, "thought", ""),
            "arcane_energy": round(getattr(self, "arcane_energy", 0.0), 2),
            "magic_discoveries": getattr(self, "magic_discoveries", 0),
            "total_resources_gathered": round(self.total_resources_gathered, 2),
            "structures_built": self.structures_built,
            "inventions_created": self.inventions_created,
            "social_transmissions": self.social_transmissions,
            "genome": {
                "generation": self.genome.generation,
                "mutation_count": self.genome.mutation_count,
                "signature_hash": self.genome.signature_hash(),
                "grouped": self.genome.grouped(),
            },
            "brain": self.brain.architecture_summary(),
            "brain_weights_preview": self.brain.export_weights_preview(),
            "benchmarks": getattr(self, "benchmarks", None) or compute_organism_benchmarks(self),
            "emotions": self.emotions.to_dict(),
            "vad": self.emotions.vad_dict() if hasattr(self.emotions, "vad_dict") else {"valence": 0.0, "arousal": 0.3, "dominance": 0.5},
            "self_model": self.self_model.to_dict() if hasattr(self, "self_model") else None,
            "metacognition": self.metacognition.to_dict() if hasattr(self, "metacognition") else None,
            "affective_framing": self.emotions.metadata_disclaimer(),
            "emotions_history": list(self.emotions.history),
            "memory": self.memory.summarize(),
            "inventory": {k: round(v, 2) for k, v in self.inventory.items()},
            "skills": {k: round(v, 3) for k, v in self.skills.items()},
            "action_counts": dict(self.action_counts),
            "lifetime_events": list(self.lifetime_events),
        }
