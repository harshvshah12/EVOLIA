"""Module 9: Shared Species Deep-Ensemble Predictive World Model, MPC Planner & Calibration."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .brain import NUM_ACTIONS, OBS_DIM

OUTCOME_DIM = 4  # [delta_energy_norm, delta_health_norm, hazard_pressure, actual_reward]


@dataclass
class WorldTransition:
    obs: np.ndarray
    action_idx: int
    target: np.ndarray  # shape (4,)


class EnsembleWorldModel(nn.Module):
    """
    Two-head Deep Ensemble predicting immediate environmental consequences (energy, health, hazard, reward).
    Supports 1-step batched MPC planning, ICM prediction surprise, and Expected Calibration Error (ECE).
    """

    def __init__(self, obs_dim: int = OBS_DIM, num_actions: int = NUM_ACTIONS, seed: int = 42) -> None:
        super().__init__()
        self.obs_dim = obs_dim
        self.num_actions = num_actions
        in_dim = obs_dim + num_actions

        gen_a = torch.Generator().manual_seed(seed + 11)
        gen_b = torch.Generator().manual_seed(seed + 29)

        self.head_a_1 = nn.Linear(in_dim, 32)
        self.head_a_2 = nn.Linear(32, OUTCOME_DIM)
        self.head_b_1 = nn.Linear(in_dim, 32)
        self.head_b_2 = nn.Linear(32, OUTCOME_DIM)

        with torch.no_grad():
            for lyr in (self.head_a_1, self.head_a_2):
                nn.init.xavier_uniform_(lyr.weight, generator=gen_a)
                nn.init.zeros_(lyr.bias)
            for lyr in (self.head_b_1, self.head_b_2):
                nn.init.xavier_uniform_(lyr.weight, generator=gen_b)
                nn.init.zeros_(lyr.bias)

        self.optimizer: Optional[torch.optim.Optimizer] = None
        self.buffer: Deque[WorldTransition] = deque(maxlen=128)
        self.calibration_records: Deque[Tuple[float, float]] = deque(maxlen=160)  # (predicted_conf, actual_hit)
        self.updates: int = 0
        self.last_mse: float = 0.0
        self.last_epistemic_std: float = 0.15

    def __getstate__(self) -> Dict[str, Any]:
        state = self.__dict__.copy()
        state["optimizer"] = None
        return state

    def forward_heads(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        pa = self.head_a_2(torch.tanh(self.head_a_1(x)))
        pb = self.head_b_2(torch.tanh(self.head_b_1(x)))
        return pa, pb

    def mpc_action_biases(self, obs_np: np.ndarray, risk_aversion: float = 0.35) -> Tuple[np.ndarray, float, float]:
        """
        Evaluate all candidate actions simultaneously via `[NUM_ACTIONS, obs + act]` batched forward pass.
        Returns `(planning_bias[NUM_ACTIONS], best_pred_reward, mean_epistemic_std)`.
        """
        with torch.no_grad():
            obs_t = torch.from_numpy(obs_np).float().unsqueeze(0).expand(self.num_actions, -1)
            acts_t = torch.eye(self.num_actions, dtype=torch.float32)
            x = torch.cat([obs_t, acts_t], dim=-1)
            pa, pb = self.forward_heads(x)
            mean_pred = 0.5 * (pa + pb)
            std_pred = 0.5 * torch.abs(pa - pb)

            # [delta_energy, delta_health, hazard_pressure, expected_reward]
            score = (
                0.70 * mean_pred[:, 3]
                + 0.45 * mean_pred[:, 0]
                + 0.35 * mean_pred[:, 1]
                - 0.40 * torch.clamp(mean_pred[:, 2], 0.0, 1.0)
                - risk_aversion * std_pred.mean(dim=-1)
            )
            bias = torch.clamp(score, -0.45, 0.55).numpy()
            best_reward = float(mean_pred[:, 3].max().item())
            mean_unc = float(std_pred.mean().item())
            return bias.astype(np.float32), best_reward, mean_unc

    def evaluate_transition_and_record(
        self,
        obs_np: np.ndarray,
        action_idx: int,
        delta_energy_norm: float,
        delta_health_norm: float,
        hazard_pressure: float,
        actual_reward: float,
    ) -> Tuple[float, float, float]:
        """
        Compare actual experienced outcome against ensemble prediction for ICM curiosity
        and probabilistic calibration tracking. Returns `(prediction_error, epistemic_std, icm_surprise)`.
        """
        target = np.array(
            [
                float(np.clip(delta_energy_norm, -1.0, 1.0)),
                float(np.clip(delta_health_norm, -1.0, 1.0)),
                float(np.clip(hazard_pressure, 0.0, 1.0)),
                float(np.clip(actual_reward, -2.0, 2.0)),
            ],
            dtype=np.float32,
        )
        with torch.no_grad():
            obs_t = torch.from_numpy(obs_np).float().unsqueeze(0)
            act_t = torch.zeros((1, self.num_actions), dtype=torch.float32)
            act_t[0, max(0, min(self.num_actions - 1, action_idx))] = 1.0
            x = torch.cat([obs_t, act_t], dim=-1)
            pa, pb = self.forward_heads(x)
            mean_p = (0.5 * (pa + pb)).squeeze(0).numpy()
            epi_std = float((0.5 * torch.abs(pa - pb)).mean().item())
            err = float(np.mean((mean_p - target) ** 2))

            # Calibration: confidence = exp(-epi_std * 3.0), hit = 1 if outcome sign/magnitude aligns within tolerance
            conf = float(np.clip(np.exp(-epi_std * 2.8), 0.05, 0.99))
            hit = 1.0 if abs(float(mean_p[3]) - float(target[3])) < 0.45 else 0.0
            self.calibration_records.append((conf, hit))

        self.buffer.append(WorldTransition(obs=obs_np.copy(), action_idx=action_idx, target=target))
        icm_surprise = float(min(0.25, err * 0.35))
        return err, epi_std, icm_surprise

    def train_step(self) -> Dict[str, float]:
        """Train both ensemble heads on separate bootstrap sub-samples for uncertainty diversity."""
        if len(self.buffer) < 12:
            return self.calibration_summary()
        if self.optimizer is None:
            self.optimizer = torch.optim.Adam(self.parameters(), lr=0.004)

        items = list(self.buffer)[-48:]
        obs_t = torch.from_numpy(np.stack([t.obs for t in items], axis=0)).float()
        acts_t = torch.zeros((len(items), self.num_actions), dtype=torch.float32)
        for i, t in enumerate(items):
            acts_t[i, max(0, min(self.num_actions - 1, t.action_idx))] = 1.0
        tgt_t = torch.from_numpy(np.stack([t.target for t in items], axis=0)).float()
        x = torch.cat([obs_t, acts_t], dim=-1)

        # Split half/offset masks so heads retain independent bootstrap diversity
        pa, pb = self.forward_heads(x)
        n = len(items)
        loss_a = F.mse_loss(pa[: max(4, n - 4)], tgt_t[: max(4, n - 4)])
        loss_b = F.mse_loss(pb[min(4, n // 2) :], tgt_t[min(4, n // 2) :])
        loss = loss_a + loss_b

        self.optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.parameters(), 1.0)
        self.optimizer.step()

        with torch.no_grad():
            self.last_epistemic_std = round(float((0.5 * torch.abs(pa - pb)).mean().item()), 4)
        self.last_mse = round(float(0.5 * loss.item()), 5)
        self.updates += 1
        return self.calibration_summary()

    def expected_calibration_error(self, num_bins: int = 5) -> float:
        if len(self.calibration_records) < 8:
            return 0.0
        recs = list(self.calibration_records)
        confs = np.array([r[0] for r in recs], dtype=np.float64)
        hits = np.array([r[1] for r in recs], dtype=np.float64)
        ece = 0.0
        bins = np.linspace(0.0, 1.0, num_bins + 1)
        n = len(recs)
        for b in range(num_bins):
            lo, hi = bins[b], bins[b + 1]
            mask = (confs >= lo) & (confs <= hi if b == num_bins - 1 else confs < hi)
            cnt = int(mask.sum())
            if cnt > 0:
                ece += (cnt / n) * abs(float(hits[mask].mean()) - float(confs[mask].mean()))
        return round(float(ece), 4)

    def calibration_summary(self) -> Dict[str, Any]:
        hits = [r[1] for r in self.calibration_records]
        confs = [r[0] for r in self.calibration_records]
        return {
            "architecture": "2-Head Deep Ensemble (43 -> 32 -> 4) + 1-Step MPC",
            "updates": self.updates,
            "prediction_mse": self.last_mse,
            "epistemic_std": self.last_epistemic_std,
            "ece": self.expected_calibration_error(),
            "mean_confidence": round(float(np.mean(confs)), 4) if confs else 0.0,
            "empirical_accuracy": round(float(np.mean(hits)), 4) if hits else 0.0,
            "calibration_samples": len(self.calibration_records),
        }
