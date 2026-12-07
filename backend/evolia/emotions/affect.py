"""Computational Affective States (Simulated Emotion-Like Dynamics)."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List

import numpy as np

NON_CONSCIOUS_CONTROL_LABEL = "non_conscious_homeostatic_control_state"

EMOTION_KEYS = (
    "fear",
    "curiosity",
    "satisfaction",
    "frustration",
    "attachment",
    "loneliness",
    "stress",
    "excitement",
)


@dataclass
class AffectiveState:
    """8 discrete + 3 continuous VAD affective dimensions modulating exploration, risk, sociality, and memory."""

    fear: float = 0.12
    curiosity: float = 0.50
    satisfaction: float = 0.50
    frustration: float = 0.10
    attachment: float = 0.25
    loneliness: float = 0.20
    stress: float = 0.15
    excitement: float = 0.30
    valence: float = 0.15       # [-1, +1] affective valence
    arousal: float = 0.32       # [0, 1] activation level
    dominance: float = 0.55     # [0, 1] perceived environmental control
    enabled: bool = True
    history: Deque[Dict[str, float]] = field(default_factory=lambda: deque(maxlen=40))

    def update(
        self,
        tick: int,
        energy_ratio: float,
        health_ratio: float,
        hazard_pressure: float,
        reward_delta: float,
        nearby_allies: int,
        nearby_threats: int,
        curiosity_gene: float,
        attachment_gene: float,
        discovered_novelty: bool = False,
        curiosity_surprise: float = 0.0,
        neighbor_valence: float = 0.0,
        contagion_strength: float = 0.0,
    ) -> None:
        if not self.enabled:
            self.valence = 0.0
            self.arousal = 0.25
            self.dominance = 0.50
            return
        # Homeostatic decay toward baseline + event impulses
        self.fear = float(
            np.clip(
                self.fear * 0.86 + 0.35 * hazard_pressure + 0.22 * min(1.0, nearby_threats * 0.5) + (0.2 if health_ratio < 0.35 else 0.0),
                0.0,
                1.0,
            )
        )
        self.stress = float(
            np.clip(
                self.stress * 0.88 + 0.25 * max(0.0, 0.5 - energy_ratio) + 0.28 * hazard_pressure + 0.15 * self.frustration,
                0.0,
                1.0,
            )
        )
        self.satisfaction = float(
            np.clip(
                self.satisfaction * 0.85 + (0.25 * max(0.0, reward_delta)) + 0.12 * energy_ratio - 0.15 * hazard_pressure,
                0.0,
                1.0,
            )
        )
        self.frustration = float(
            np.clip(
                self.frustration * 0.86 + (0.28 * max(0.0, -reward_delta)) + (0.12 if energy_ratio < 0.3 else 0.0),
                0.0,
                1.0,
            )
        )
        self.curiosity = float(
            np.clip(
                self.curiosity * 0.88 + 0.14 * curiosity_gene + (0.25 if discovered_novelty else 0.0) + 0.35 * min(0.4, curiosity_surprise) - 0.18 * self.fear,
                0.0,
                1.0,
            )
        )
        if nearby_allies > 0:
            self.attachment = float(np.clip(self.attachment * 0.90 + 0.12 * attachment_gene + 0.06 * min(3, nearby_allies), 0.0, 1.0))
            self.loneliness = float(np.clip(self.loneliness * 0.78, 0.0, 1.0))
        else:
            self.attachment = float(np.clip(self.attachment * 0.97, 0.0, 1.0))
            self.loneliness = float(np.clip(self.loneliness * 0.92 + 0.09 * (0.3 + attachment_gene), 0.0, 1.0))

        self.excitement = float(
            np.clip(
                self.excitement * 0.82 + (0.45 if discovered_novelty else 0.0) + 0.20 * max(0.0, reward_delta) + 0.10 * self.curiosity,
                0.0,
                1.0,
            )
        )

        # Continuous VAD trajectories (Valence [-1, 1], Arousal [0, 1], Dominance [0, 1])
        target_valence = (
            0.55 * self.satisfaction
            + 0.30 * self.attachment
            + 0.25 * self.curiosity
            - 0.65 * self.fear
            - 0.55 * self.stress
            - 0.50 * self.frustration
        )
        if contagion_strength > 0.0:
            target_valence = (1.0 - contagion_strength) * target_valence + contagion_strength * neighbor_valence
        self.valence = float(np.clip(self.valence * 0.72 + 0.28 * target_valence, -1.0, 1.0))

        target_arousal = 0.38 * self.fear + 0.34 * self.excitement + 0.28 * self.stress + 0.20 * hazard_pressure
        self.arousal = float(np.clip(self.arousal * 0.75 + 0.25 * target_arousal, 0.0, 1.0))

        target_dominance = (
            0.35 * energy_ratio
            + 0.30 * health_ratio
            + 0.15 * min(1.0, nearby_allies * 0.33)
            - 0.40 * hazard_pressure
            - 0.25 * self.fear
        )
        self.dominance = float(np.clip(self.dominance * 0.78 + 0.22 * target_dominance, 0.0, 1.0))

        if tick % 5 == 0:
            snap = self.to_dict()
            snap["valence"] = round(self.valence, 3)
            snap["arousal"] = round(self.arousal, 3)
            snap["dominance"] = round(self.dominance, 3)
            snap["tick"] = tick
            self.history.append(snap)

    def exploration_modifier(self) -> float:
        """Curiosity and excitement lift exploration; fear and stress suppress risk-taking."""
        if not self.enabled:
            return 0.08
        return float(np.clip(0.04 + 0.18 * self.curiosity + 0.08 * self.excitement - 0.10 * self.fear, 0.02, 0.35))

    def memory_importance_boost(self) -> float:
        if not self.enabled:
            return 0.20
        return float(0.15 + 0.35 * max(self.fear, self.excitement, self.frustration, self.satisfaction))

    def action_bias_vector(self) -> np.ndarray:
        """Affective bias added to neural policy logits (matches ACTIONS indices 0..18)."""
        bias = np.zeros(19, dtype=np.float32)
        if not self.enabled:
            return bias
        bias[0] += 0.35 * self.stress         # move_forage
        bias[1] += 0.55 * self.curiosity      # explore
        bias[6] += 0.85 * self.fear           # hide
        bias[7] += 0.50 * self.fear + 0.25 * self.frustration  # defend
        bias[8] += 0.45 * self.loneliness + 0.25 * self.excitement  # communicate
        bias[9] += 0.60 * self.attachment + 0.35 * self.loneliness  # cooperate
        bias[10] += 0.45 * self.frustration   # compete
        bias[11] += 0.40 * self.attachment + 0.25 * self.satisfaction  # trade
        bias[12] += 0.35 * self.satisfaction + 0.20 * self.stress  # construct
        bias[14] += 0.65 * self.curiosity + 0.35 * self.excitement  # experiment
        bias[15] += 0.55 * self.satisfaction - 0.50 * self.fear  # reproduce
        bias[16] += 0.50 * self.attachment + 0.35 * self.fear + 0.25 * self.satisfaction  # worship
        bias[17] += 0.55 * self.curiosity + 0.45 * self.excitement  # channel_magic
        bias[18] += 0.45 * self.excitement + 0.30 * self.curiosity  # transcend
        return bias

    def dominant_emotion(self) -> str:
        vals = {k: getattr(self, k) for k in EMOTION_KEYS}
        return max(vals, key=vals.get)

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {k: round(float(getattr(self, k)), 3) for k in EMOTION_KEYS}
        return out

    def vad_dict(self) -> Dict[str, float]:
        return {
            "valence": round(float(self.valence), 4),
            "arousal": round(float(self.arousal), 4),
            "dominance": round(float(self.dominance), 4),
            "enabled": bool(self.enabled),
        }

    def metadata_disclaimer(self) -> str:
        return NON_CONSCIOUS_CONTROL_LABEL
