"""Module 1: Species-Shared 2D Spatial Perception CNN Autoencoder & RND Curiosity Novelty."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

PATCH_CHANNELS = 4  # food, water, hazard, shelter/structure
PATCH_SIZE = 5
PERCEPT_DIM = 8
OBS_DIM = 24


class PerceptionEncoder(nn.Module):
    """Compact 2D CNN Autoencoder for 5x5 local terrain patches + RND novelty predictor."""

    def __init__(self, obs_dim: int = OBS_DIM, learning_rate: float = 0.005, seed: int = 42) -> None:
        super().__init__()
        gen = torch.Generator().manual_seed(seed)
        self.obs_dim = obs_dim
        self.learning_rate = learning_rate

        # 2D Spatial Patch CNN Encoder + Decoder (shared per species for computational efficiency)
        self.conv_enc = nn.Conv2d(PATCH_CHANNELS, 8, kernel_size=3, padding=1)
        self.fc_latent = nn.Linear(8 * PATCH_SIZE * PATCH_SIZE, PERCEPT_DIM)
        self.fc_decode = nn.Linear(PERCEPT_DIM, PATCH_CHANNELS * PATCH_SIZE * PATCH_SIZE)

        # RND: Fixed random target network vs trainable distillation predictor
        self.rnd_target_1 = nn.Linear(obs_dim, 16)
        self.rnd_target_2 = nn.Linear(16, 8)
        self.rnd_pred_1 = nn.Linear(obs_dim, 16)
        self.rnd_pred_2 = nn.Linear(16, 8)

        with torch.no_grad():
            for layer in (
                self.conv_enc,
                self.fc_latent,
                self.fc_decode,
                self.rnd_target_1,
                self.rnd_target_2,
                self.rnd_pred_1,
                self.rnd_pred_2,
            ):
                nn.init.xavier_uniform_(layer.weight, generator=gen)
                nn.init.zeros_(layer.bias)

        # Freeze RND target network strictly
        for p in (*self.rnd_target_1.parameters(), *self.rnd_target_2.parameters()):
            p.requires_grad_(False)

        self.optimizer: Optional[torch.optim.Optimizer] = None
        self.patch_buffer: List[np.ndarray] = []
        self.obs_buffer: List[np.ndarray] = []
        self.last_recon_loss: float = 0.0
        self.last_rnd_loss: float = 0.0
        self.updates: int = 0

    def __getstate__(self) -> Dict[str, Any]:
        state = self.__dict__.copy()
        state["optimizer"] = None
        return state

    def encode_patch(self, patches_t: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        h = F.relu(self.conv_enc(patches_t))
        flat = h.flatten(start_dim=1)
        z = torch.tanh(self.fc_latent(flat))
        recon = self.fc_decode(z).view(-1, PATCH_CHANNELS, PATCH_SIZE, PATCH_SIZE)
        return z, recon

    def rnd_novelty(self, obs_np: np.ndarray) -> Tuple[float, np.ndarray]:
        """Compute RND novelty surprise signal (bounded to prevent exploration reward hacking)."""
        with torch.no_grad():
            x = torch.from_numpy(obs_np).float().unsqueeze(0)
            t_feat = self.rnd_target_2(torch.tanh(self.rnd_target_1(x)))
            p_feat = self.rnd_pred_2(torch.tanh(self.rnd_pred_1(x)))
            err = float(F.mse_loss(p_feat, t_feat).item())
            # Bounded novelty in [0, 0.25]
            novelty = float(min(0.25, err * 0.5))
            return novelty, t_feat.squeeze(0).numpy()

    def encode_single_patch(self, patch_np: np.ndarray) -> Tuple[np.ndarray, float]:
        with torch.no_grad():
            p_t = torch.from_numpy(patch_np).float().unsqueeze(0)
            z, recon = self.encode_patch(p_t)
            recon_err = float(F.mse_loss(recon, p_t).item())
            return z.squeeze(0).numpy(), min(1.0, recon_err)

    def record_sample(self, patch_np: np.ndarray, obs_np: np.ndarray) -> None:
        self.patch_buffer.append(patch_np.astype(np.float32, copy=False))
        self.obs_buffer.append(obs_np.astype(np.float32, copy=False))
        if len(self.patch_buffer) > 64:
            self.patch_buffer.pop(0)
            self.obs_buffer.pop(0)

    def train_step(self) -> Dict[str, float]:
        """Run one compact mini-batch update of species CNN autoencoder and RND predictor."""
        if len(self.patch_buffer) < 8:
            return {"recon_loss": self.last_recon_loss, "rnd_loss": self.last_rnd_loss}
        if self.optimizer is None:
            trainable = [p for p in self.parameters() if p.requires_grad]
            self.optimizer = torch.optim.Adam(trainable, lr=self.learning_rate)

        batch_p = torch.from_numpy(np.stack(self.patch_buffer[-32:], axis=0)).float()
        batch_o = torch.from_numpy(np.stack(self.obs_buffer[-32:], axis=0)).float()

        _, recon = self.encode_patch(batch_p)
        recon_loss = F.mse_loss(recon, batch_p)

        with torch.no_grad():
            t_feat = self.rnd_target_2(torch.tanh(self.rnd_target_1(batch_o)))
        p_feat = self.rnd_pred_2(torch.tanh(self.rnd_pred_1(batch_o)))
        rnd_loss = F.mse_loss(p_feat, t_feat)

        total_loss = recon_loss + rnd_loss
        self.optimizer.zero_grad()
        total_loss.backward()
        torch.nn.utils.clip_grad_norm_([p for p in self.parameters() if p.requires_grad], 1.0)
        self.optimizer.step()

        self.last_recon_loss = round(float(recon_loss.item()), 5)
        self.last_rnd_loss = round(float(rnd_loss.item()), 5)
        self.updates += 1
        self.patch_buffer.clear()
        self.obs_buffer.clear()
        return {"recon_loss": self.last_recon_loss, "rnd_loss": self.last_rnd_loss}

    def summary(self) -> Dict[str, Any]:
        return {
            "architecture": "2D-CNN Autoencoder (4x5x5 -> 8) + Frozen/Predictor RND",
            "updates": self.updates,
            "last_recon_loss": self.last_recon_loss,
            "last_rnd_loss": self.last_rnd_loss,
        }
