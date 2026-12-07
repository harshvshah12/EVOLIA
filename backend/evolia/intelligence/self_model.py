"""Self-Modeling Module: Explicit Actual vs Perceived Internal State Estimation & Predictive Self-Monitoring."""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List

import numpy as np

SELF_STATE_DIMS = ("energy", "health", "hazard_risk", "capability", "social_standing")


@dataclass
class SelfModelState:
    """
    Maintains an explicit internal self-representation (perceived state x_hat) separate from
    the ground-truth simulation state (actual state x) so self-model accuracy, predictive error,
    bias (overestimation vs underestimation), and uncertainty calibration can be rigorously measured.
    Modes: 'none' | 'fixed' | 'adaptive' | 'evolvable'
    """

    mode: str = "adaptive"
    noise_level: float = 0.08
    bias_offset: float = 0.0
    adaptation_rate: float = 0.25
    capacity: float = 1.0

    # Ground truth vs perceived state vectors (dim = 5)
    actual_state: Dict[str, float] = field(
        default_factory=lambda: {"energy": 0.7, "health": 1.0, "hazard_risk": 0.05, "capability": 0.5, "social_standing": 0.5}
    )
    perceived_state: Dict[str, float] = field(
        default_factory=lambda: {"energy": 0.7, "health": 1.0, "hazard_risk": 0.05, "capability": 0.5, "social_standing": 0.5}
    )
    predicted_next_state: Dict[str, float] = field(
        default_factory=lambda: {"energy": 0.7, "health": 1.0, "hazard_risk": 0.05, "capability": 0.5, "social_standing": 0.5}
    )

    last_self_error: float = 0.0
    last_norm_error: float = 0.0
    last_pred_error: float = 0.0
    uncertainty: float = 0.12
    bias_direction: float = 0.0  # >0 overestimation, <0 underestimation
    error_history: Deque[Dict[str, float]] = field(default_factory=lambda: deque(maxlen=40))

    def observe_and_update(
        self,
        tick: int,
        actual_energy: float,
        actual_health: float,
        actual_hazard: float,
        actual_capability: float,
        actual_social: float,
        rng: np.random.Generator,
    ) -> None:
        x = np.array(
            [
                float(np.clip(actual_energy, 0.0, 1.0)),
                float(np.clip(actual_health, 0.0, 1.0)),
                float(np.clip(actual_hazard, 0.0, 1.0)),
                float(np.clip(actual_capability, 0.0, 1.0)),
                float(np.clip(actual_social, 0.0, 1.0)),
            ],
            dtype=np.float64,
        )
        self.actual_state = {k: round(float(v), 4) for k, v in zip(SELF_STATE_DIMS, x)}

        # Prediction error against previous predicted_next_state
        x_pred_prev = np.array([self.predicted_next_state[k] for k in SELF_STATE_DIMS], dtype=np.float64)
        self.last_pred_error = float(np.linalg.norm(x_pred_prev - x))

        if self.mode == "none":
            # Blind baseline: static prior around 0.5 with zero internal self-tracking
            x_hat = np.full(len(SELF_STATE_DIMS), 0.5, dtype=np.float64)
            self.uncertainty = 0.45
        else:
            effective_noise = max(0.01, self.noise_level * (1.15 - 0.35 * min(1.5, self.capacity)))
            noisy_obs = x + rng.normal(self.bias_offset, effective_noise, size=len(SELF_STATE_DIMS))
            noisy_obs = np.clip(noisy_obs, 0.0, 1.0)
            prev_hat = np.array([self.perceived_state[k] for k in SELF_STATE_DIMS], dtype=np.float64)
            if self.mode == "fixed":
                # Fixed estimator blends sluggishly with fixed prior gain
                alpha = 0.18
                x_hat = np.clip((1.0 - alpha) * prev_hat + alpha * noisy_obs, 0.0, 1.0)
            else:
                # Adaptive / Evolvable Bayesian-style Kalman update reducing error with capacity & adaptation_rate
                lr = float(np.clip(self.adaptation_rate * (0.8 + 0.4 * self.capacity), 0.20, 0.92))
                x_hat = np.clip((1.0 - lr) * prev_hat + lr * noisy_obs, 0.0, 1.0)
                # Slowly calibrate systemic bias via prediction residuals
                signed_residual = float(np.mean(x_hat - x))
                self.bias_offset = float(np.clip(self.bias_offset * 0.90 - 0.10 * signed_residual, -0.25, 0.25))

            self.uncertainty = float(np.clip(0.5 * self.uncertainty + 0.5 * (self.last_pred_error / math.sqrt(len(SELF_STATE_DIMS))), 0.02, 0.65))

        self.perceived_state = {k: round(float(v), 4) for k, v in zip(SELF_STATE_DIMS, x_hat)}

        # Compute E_self = ||x_hat - x||_2 and E_norm = E_self / sqrt(d)
        diff = x_hat - x
        self.last_self_error = float(np.linalg.norm(diff))
        self.last_norm_error = float(self.last_self_error / math.sqrt(len(SELF_STATE_DIMS)))
        # Positive capability/energy delta means overestimation
        self.bias_direction = float((diff[0] + diff[1] + diff[3]) / 3.0)

        # Next-step forward prediction (simple damped momentum toward perceived)
        pred_next = np.clip(x_hat - 0.12 * (x_hat - x_pred_prev), 0.0, 1.0)
        self.predicted_next_state = {k: round(float(v), 4) for k, v in zip(SELF_STATE_DIMS, pred_next)}

        if tick % 2 == 0 or len(self.error_history) < 10:
            self.error_history.append(
                {
                    "tick": int(tick),
                    "self_error": round(self.last_self_error, 4),
                    "norm_error": round(self.last_norm_error, 4),
                    "pred_error": round(self.last_pred_error, 4),
                    "uncertainty": round(self.uncertainty, 4),
                    "actual_energy": self.actual_state["energy"],
                    "perceived_energy": self.perceived_state["energy"],
                    "actual_capability": self.actual_state["capability"],
                    "perceived_capability": self.perceived_state["capability"],
                }
            )

    def inherit(self, rng: np.random.Generator, mutation_scale: float = 1.0) -> "SelfModelState":
        if self.mode != "evolvable":
            return SelfModelState(
                mode=self.mode,
                noise_level=self.noise_level,
                bias_offset=self.bias_offset,
                adaptation_rate=self.adaptation_rate,
                capacity=self.capacity,
            )
        return SelfModelState(
            mode="evolvable",
            noise_level=float(np.clip(self.noise_level + rng.normal(0.0, 0.015 * mutation_scale), 0.015, 0.30)),
            bias_offset=float(np.clip(self.bias_offset + rng.normal(0.0, 0.02 * mutation_scale), -0.25, 0.25)),
            adaptation_rate=float(np.clip(self.adaptation_rate + rng.normal(0.0, 0.04 * mutation_scale), 0.10, 0.85)),
            capacity=float(np.clip(self.capacity + rng.normal(0.0, 0.08 * mutation_scale), 0.4, 1.8)),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "actual_state": dict(self.actual_state),
            "perceived_state": dict(self.perceived_state),
            "predicted_next_state": dict(self.predicted_next_state),
            "self_error": round(self.last_self_error, 4),
            "norm_error": round(self.last_norm_error, 4),
            "pred_error": round(self.last_pred_error, 4),
            "uncertainty": round(self.uncertainty, 4),
            "bias_direction": round(self.bias_direction, 4),
            "bias_label": (
                "overconfident" if self.bias_direction > 0.04 else "underconfident" if self.bias_direction < -0.04 else "calibrated"
            ),
            "capacity": round(self.capacity, 3),
            "error_history": list(self.error_history),
        }
