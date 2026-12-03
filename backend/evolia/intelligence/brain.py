"""PyTorch Neural-Network Decision Engine, Neuroevolution, and Online Reinforcement Learning."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

OBS_DIM = 24
MAX_HIDDEN = 32

ACTIONS: Tuple[str, ...] = (
    "move_forage",   # 0: move toward remembered/sensed food or water
    "explore",       # 1: move toward unexplored / high-novelty direction
    "search",        # 2: scan & move toward construction materials
    "gather",        # 3: harvest food/water/wood/stone/organic/minerals
    "consume",       # 4: eat stored food / drink to restore energy & health
    "rest",          # 5: conserve energy & recover health
    "hide",          # 6: seek shelter / reduce visibility under hazard
    "defend",        # 7: brace / repel aggressive peers
    "communicate",   # 8: emit learned acoustic/visual signal
    "cooperate",     # 9: assist / share energy or task with nearby peer
    "compete",       # 10: contest local resource or territory
    "trade",         # 11: exchange surplus inventory with nearby peer
    "construct",     # 12: build structural component on tile
    "repair",        # 13: repair nearby damaged structure
    "experiment",    # 14: test new blueprint / material combination
    "reproduce",     # 15: spawn offspring when energy & fertility allow
    "worship",       # 16: gather at temple/shrine & pray for divine boon
    "channel_magic", # 17: manifest unscripted arcane energy resonance
    "transcend",     # 18: break limits, reshape environment or self-evolve
)
NUM_ACTIONS = len(ACTIONS)
ACTION_TO_IDX = {a: i for i, a in enumerate(ACTIONS)}


@dataclass
class ExperienceStep:
    obs: np.ndarray
    action_idx: int
    log_prob: float
    reward: float


class EvoliaBrain(nn.Module):
    """Evolvable sparse MLP with skip connections and actor-baseline heads for RL & neuroevolution."""

    def __init__(
        self,
        hidden_size: int = 16,
        learning_rate: float = 0.015,
        seed: Optional[int] = None,
        sparsity: float = 0.25,
    ) -> None:
        super().__init__()
        self.hidden_size = int(max(8, min(MAX_HIDDEN, hidden_size)))
        self.learning_rate = float(learning_rate)

        if seed is not None:
            gen = torch.Generator().manual_seed(seed)
        else:
            gen = None

        self.fc_in = nn.Linear(OBS_DIM, self.hidden_size)
        self.fc_hid = nn.Linear(self.hidden_size, self.hidden_size)
        self.fc_policy = nn.Linear(self.hidden_size + OBS_DIM, NUM_ACTIONS)
        self.fc_value = nn.Linear(self.hidden_size, 1)

        # NEAT-inspired binary structural masks (register as buffers so they serialize/evolve cleanly)
        mask_in = (torch.rand(self.hidden_size, OBS_DIM, generator=gen) > sparsity * 0.5).float()
        mask_hid = (torch.rand(self.hidden_size, self.hidden_size, generator=gen) > sparsity).float()
        # Ensure every hidden unit has at least one active input
        for r in range(self.hidden_size):
            if mask_in[r].sum() == 0:
                mask_in[r, r % OBS_DIM] = 1.0
        self.register_buffer("mask_in", mask_in)
        self.register_buffer("mask_hid", mask_hid)

        # Weight initialization
        with torch.no_grad():
            for layer in (self.fc_in, self.fc_hid, self.fc_policy, self.fc_value):
                nn.init.xavier_uniform_(layer.weight)
                nn.init.zeros_(layer.bias)

        self.optimizer = torch.optim.Adam(self.parameters(), lr=self.learning_rate)
        self.experience_buffer: List[ExperienceStep] = []
        self.learning_updates: int = 0
        self.cumulative_reward: float = 0.0
        self.last_loss: float = 0.0
        self.avg_reward: float = 0.0
        self.topology_mutations: int = 0

    def __getstate__(self) -> Dict[str, Any]:
        # Exclude heavy Adam optimizer momentum buffers from snapshots; recreated lazily
        state = self.__dict__.copy()
        state["optimizer"] = None
        return state

    def ensure_action_dim(self) -> None:
        """Upgrade policy head seamlessly when loading older snapshots with fewer actions."""
        if not hasattr(self, "fc_policy") or self.fc_policy.out_features == NUM_ACTIONS:
            return
        in_features = self.fc_policy.in_features
        old_out = self.fc_policy.out_features
        new_policy = nn.Linear(in_features, NUM_ACTIONS)
        with torch.no_grad():
            nn.init.xavier_uniform_(new_policy.weight)
            nn.init.zeros_(new_policy.bias)
            copy_out = min(old_out, NUM_ACTIONS)
            new_policy.weight[:copy_out].copy_(self.fc_policy.weight[:copy_out])
            new_policy.bias[:copy_out].copy_(self.fc_policy.bias[:copy_out])
        self.fc_policy = new_policy
        self.optimizer = None

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        self.ensure_action_dim()
        w_in = self.fc_in.weight * self.mask_in
        h1 = torch.tanh(F.linear(x, w_in, self.fc_in.bias))
        w_hid = self.fc_hid.weight * self.mask_hid
        h2 = torch.tanh(F.linear(h1, w_hid, self.fc_hid.bias) + h1 * 0.5)
        cat = torch.cat([h2, x], dim=-1)
        logits = self.fc_policy(cat)
        value = self.fc_value(h2).squeeze(-1)
        return logits, value

    def select_action(
        self,
        obs: np.ndarray,
        action_biases: Optional[np.ndarray] = None,
        exploration_rate: float = 0.08,
        rng: Optional[np.random.Generator] = None,
        deterministic: bool = False,
    ) -> Tuple[int, float, float]:
        """Select action index, log_prob, and estimated state value."""
        self.ensure_action_dim()
        with torch.no_grad():
            x = torch.from_numpy(obs).float().unsqueeze(0)
            logits, value = self.forward(x)
            logits_np = logits.squeeze(0).numpy()
            if action_biases is not None:
                if len(action_biases) == len(logits_np):
                    logits_np = logits_np + action_biases
                else:
                    n = min(len(action_biases), len(logits_np))
                    logits_np[:n] = logits_np[:n] + action_biases[:n]

            probs = torch.softmax(torch.from_numpy(logits_np), dim=-1).numpy()
            if deterministic:
                idx = int(np.argmax(probs))
            else:
                if rng is not None and rng.random() < exploration_rate:
                    idx = int(rng.integers(0, NUM_ACTIONS))
                elif rng is not None:
                    probs = probs / probs.sum()
                    idx = int(rng.choice(NUM_ACTIONS, p=probs))
                else:
                    idx = int(np.argmax(probs))

            log_prob = float(math.log(max(float(probs[idx]), 1e-8)))
            return idx, log_prob, float(value.item())

    def record_outcome(self, obs: np.ndarray, action_idx: int, log_prob: float, reward: float) -> None:
        self.cumulative_reward += float(reward)
        self.avg_reward = 0.92 * self.avg_reward + 0.08 * float(reward)
        self.experience_buffer.append(
            ExperienceStep(obs=obs.copy(), action_idx=action_idx, log_prob=log_prob, reward=float(reward))
        )
        if len(self.experience_buffer) > 32:
            self.experience_buffer.pop(0)

    def learn_step(self, gamma: float = 0.92, learning_enabled: bool = True) -> float:
        """Perform an actor-critic policy gradient update on accumulated experience."""
        if not learning_enabled or len(self.experience_buffer) < 6:
            return 0.0
        if self.optimizer is None:
            self.optimizer = torch.optim.Adam(self.parameters(), lr=self.learning_rate)

        batch = self.experience_buffer
        obs_t = torch.from_numpy(np.stack([s.obs for s in batch], axis=0)).float()
        actions_t = torch.tensor([s.action_idx for s in batch], dtype=torch.long)

        # Compute discounted returns
        returns = []
        R = 0.0
        for s in reversed(batch):
            R = s.reward + gamma * R
            returns.insert(0, R)
        returns_t = torch.tensor(returns, dtype=torch.float32)
        if returns_t.std() > 1e-5:
            returns_t = (returns_t - returns_t.mean()) / (returns_t.std() + 1e-6)

        logits, values = self.forward(obs_t)
        log_probs = F.log_softmax(logits, dim=-1)
        selected_lp = log_probs.gather(1, actions_t.unsqueeze(1)).squeeze(1)

        advantages = returns_t - values.detach()
        policy_loss = -(selected_lp * advantages).mean()
        value_loss = F.mse_loss(values, returns_t) * 0.5
        entropy = -(torch.exp(log_probs) * log_probs).sum(dim=-1).mean()
        loss = policy_loss + value_loss - 0.01 * entropy

        self.optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.parameters(), 1.0)
        self.optimizer.step()

        self.learning_updates += 1
        self.last_loss = float(loss.item())
        self.experience_buffer.clear()
        return self.last_loss

    def clone_and_mutate(
        self,
        new_hidden_size: int,
        new_lr: float,
        mutation_rate: float,
        rng: np.random.Generator,
        partner: Optional["EvoliaBrain"] = None,
    ) -> "EvoliaBrain":
        """NEAT-style weight & topology inheritance with structural connection mutations."""
        self.ensure_action_dim()
        if partner is not None:
            partner.ensure_action_dim()
        child = EvoliaBrain(hidden_size=new_hidden_size, learning_rate=new_lr)
        with torch.no_grad():
            copy_h = min(self.hidden_size, child.hidden_size)
            # Inherit overlapping weights
            child.fc_in.weight[:copy_h, :].copy_(self.fc_in.weight[:copy_h, :])
            child.fc_in.bias[:copy_h].copy_(self.fc_in.bias[:copy_h])
            child.fc_hid.weight[:copy_h, :copy_h].copy_(self.fc_hid.weight[:copy_h, :copy_h])
            child.fc_hid.bias[:copy_h].copy_(self.fc_hid.bias[:copy_h])
            child.fc_policy.weight[:, :copy_h].copy_(self.fc_policy.weight[:, :copy_h])
            child.fc_policy.weight[:, child.hidden_size :].copy_(self.fc_policy.weight[:, self.hidden_size :])
            child.fc_policy.bias.copy_(self.fc_policy.bias)
            child.fc_value.weight[:, :copy_h].copy_(self.fc_value.weight[:, :copy_h])

            child.mask_in[:copy_h, :].copy_(self.mask_in[:copy_h, :])
            child.mask_hid[:copy_h, :copy_h].copy_(self.mask_hid[:copy_h, :copy_h])

            # Sexual recombination of weights if partner provided
            if partner is not None:
                p_h = min(partner.hidden_size, child.hidden_size)
                alpha = 0.5
                child.fc_in.weight[:p_h, :].mul_(1 - alpha).add_(partner.fc_in.weight[:p_h, :] * alpha)
                child.fc_policy.weight[:, :p_h].mul_(1 - alpha).add_(partner.fc_policy.weight[:, :p_h] * alpha)

            # Weight Gaussian mutations
            for param in child.parameters():
                if rng.random() < mutation_rate * 2.5:
                    noise = torch.from_numpy(
                        rng.normal(0.0, 0.08, size=param.shape).astype(np.float32)
                    )
                    mask = torch.from_numpy((rng.random(size=param.shape) < mutation_rate).astype(np.float32))
                    param.add_(noise * mask)

            # Structural topology mutation (toggle connections)
            if rng.random() < mutation_rate * 1.5:
                r = int(rng.integers(0, child.hidden_size))
                c = int(rng.integers(0, child.hidden_size))
                child.mask_hid[r, c] = 1.0 - child.mask_hid[r, c]
                child.topology_mutations = self.topology_mutations + 1
            else:
                child.topology_mutations = self.topology_mutations

        return child

    def connection_count(self) -> int:
        c_in = int(self.mask_in.sum().item())
        c_hid = int(self.mask_hid.sum().item())
        c_out = (self.hidden_size + OBS_DIM) * NUM_ACTIONS + self.hidden_size
        return c_in + c_hid + c_out

    def neuron_count(self) -> int:
        return OBS_DIM + self.hidden_size + NUM_ACTIONS + 1

    def metabolic_cost(self) -> float:
        """Larger, denser brains demand higher baseline metabolic energy."""
        return 0.015 + 0.00004 * self.connection_count()

    def architecture_summary(self) -> Dict[str, Any]:
        return {
            "input_dim": OBS_DIM,
            "hidden_neurons": self.hidden_size,
            "output_actions": NUM_ACTIONS,
            "active_connections": self.connection_count(),
            "total_neurons": self.neuron_count(),
            "learning_rate": round(self.learning_rate, 5),
            "learning_updates": self.learning_updates,
            "last_loss": round(self.last_loss, 4),
            "avg_reward": round(self.avg_reward, 4),
            "cumulative_reward": round(self.cumulative_reward, 3),
            "topology_mutations": self.topology_mutations,
            "metabolic_cost": round(self.metabolic_cost(), 5),
            "mask_in_density": round(float(self.mask_in.mean().item()), 3),
            "mask_hid_density": round(float(self.mask_hid.mean().item()), 3),
        }

    def export_weights_preview(self) -> Dict[str, Any]:
        """Compact snapshot of layer weights for the Digital Brain Laboratory UI."""
        with torch.no_grad():
            return {
                "hidden_size": self.hidden_size,
                "fc_in_sample": np.round((self.fc_in.weight * self.mask_in)[: min(8, self.hidden_size), :12].numpy(), 3).tolist(),
                "fc_policy_sample": np.round(self.fc_policy.weight[:, : min(8, self.hidden_size)].numpy(), 3).tolist(),
                "mask_hid": self.mask_hid[: min(16, self.hidden_size), : min(16, self.hidden_size)].int().tolist(),
            }
