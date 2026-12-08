"""PyTorch Modular Policy & Value Engine: Clipped PPO, Optional GRUCell, MAPPO Support & NEAT Neuroevolution."""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

OBS_DIM = 24
MAX_HIDDEN = 32
POLICY_VERSION = "ppo-clip-v2.0"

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
VALID_POLICY_MODES = ("ppo_sparse", "gru_ppo", "mappo", "neat_pure")


@dataclass
class ExperienceStep:
    obs: np.ndarray
    action_idx: int
    log_prob: float
    reward: float
    value_est: float = 0.0
    hidden_prev: Optional[np.ndarray] = None
    central_value_est: Optional[float] = None
    action_biases: Optional[np.ndarray] = None
    behavior_eps: float = 0.0


class EvoliaBrain(nn.Module):
    """
    Evolvable Compact Neural Policy with Clipped PPO updates, optional GRU recurrence (`gru_ppo`),
    MAPPO centralized-critic support (`mappo`), and NEAT binary connectivity topology masks.
    """

    def __init__(
        self,
        hidden_size: int = 16,
        learning_rate: float = 0.015,
        seed: Optional[int] = None,
        sparsity: float = 0.25,
        policy_mode: str = "ppo_sparse",
    ) -> None:
        super().__init__()
        self.hidden_size = int(max(8, min(MAX_HIDDEN, hidden_size)))
        self.learning_rate = float(learning_rate)
        self.policy_mode = policy_mode if policy_mode in VALID_POLICY_MODES else "ppo_sparse"
        self.policy_version = POLICY_VERSION
        self.clip_eps = 0.2

        gen = torch.Generator().manual_seed(seed) if seed is not None else None

        self.fc_in = nn.Linear(OBS_DIM, self.hidden_size)
        self.fc_hid = nn.Linear(self.hidden_size, self.hidden_size)
        self.gru = nn.GRUCell(OBS_DIM, self.hidden_size) if self.policy_mode == "gru_ppo" else None
        self.fc_policy = nn.Linear(self.hidden_size + OBS_DIM, NUM_ACTIONS)
        self.fc_value = nn.Linear(self.hidden_size, 1)

        mask_in = (torch.rand(self.hidden_size, OBS_DIM, generator=gen) > sparsity * 0.5).float()
        mask_hid = (torch.rand(self.hidden_size, self.hidden_size, generator=gen) > sparsity).float()
        for r in range(self.hidden_size):
            if mask_in[r].sum() == 0:
                mask_in[r, r % OBS_DIM] = 1.0
        self.register_buffer("mask_in", mask_in)
        self.register_buffer("mask_hid", mask_hid)

        with torch.no_grad():
            for layer in (self.fc_in, self.fc_hid, self.fc_policy, self.fc_value):
                nn.init.xavier_uniform_(layer.weight, generator=gen)
                nn.init.zeros_(layer.bias)

        self.optimizer: Optional[torch.optim.Optimizer] = torch.optim.Adam(self.parameters(), lr=self.learning_rate)
        self.experience_buffer: List[ExperienceStep] = []
        self.hidden_state: Optional[np.ndarray] = (
            np.zeros(self.hidden_size, dtype=np.float32) if self.policy_mode == "gru_ppo" else None
        )
        self._last_hidden_prev: Optional[np.ndarray] = None
        self._last_action_biases: Optional[np.ndarray] = None
        self._last_behavior_eps: float = 0.0
        self._last_action_probs: Optional[np.ndarray] = None
        self.learning_updates: int = 0
        self.cumulative_reward: float = 0.0
        self.last_loss: float = 0.0
        self.last_kl_approx: float = 0.0
        self.last_clip_fraction: float = 0.0
        self.avg_reward: float = 0.0
        self.initial_avg_reward: Optional[float] = None
        self.reward_window_history: List[float] = []
        self.topology_mutations: int = 0

    def __getstate__(self) -> Dict[str, Any]:
        state = self.__dict__.copy()
        state["optimizer"] = None
        return state

    def ensure_action_dim(self) -> None:
        """Upgrade policy head & metadata seamlessly when loading older pickled snapshots."""
        if not hasattr(self, "policy_mode"):
            self.policy_mode = "ppo_sparse"
        if not hasattr(self, "policy_version"):
            self.policy_version = POLICY_VERSION
        if not hasattr(self, "clip_eps"):
            self.clip_eps = 0.2
        if not hasattr(self, "gru"):
            self.gru = None
        if not hasattr(self, "hidden_state"):
            self.hidden_state = None
        if not hasattr(self, "last_kl_approx"):
            self.last_kl_approx = 0.0
        if not hasattr(self, "last_clip_fraction"):
            self.last_clip_fraction = 0.0
        if not hasattr(self, "initial_avg_reward"):
            self.initial_avg_reward = None
        if not hasattr(self, "reward_window_history"):
            self.reward_window_history = []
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

    def forward_with_state(
        self, x: torch.Tensor, h_prev: Optional[torch.Tensor] = None
    ) -> Tuple[torch.Tensor, torch.Tensor, Optional[torch.Tensor]]:
        self.ensure_action_dim()
        if self.policy_mode == "gru_ppo" and self.gru is not None:
            if h_prev is None:
                h_prev = torch.zeros((x.shape[0], self.hidden_size), dtype=x.dtype)
            h_next = self.gru(x, h_prev)
            w_hid = self.fc_hid.weight * self.mask_hid
            h2 = torch.tanh(F.linear(h_next, w_hid, self.fc_hid.bias) + h_next * 0.4)
            cat = torch.cat([h2, x], dim=-1)
            return self.fc_policy(cat), self.fc_value(h2).squeeze(-1), h_next

        w_in = self.fc_in.weight * self.mask_in
        h1 = torch.tanh(F.linear(x, w_in, self.fc_in.bias))
        w_hid = self.fc_hid.weight * self.mask_hid
        h2 = torch.tanh(F.linear(h1, w_hid, self.fc_hid.bias) + h1 * 0.5)
        cat = torch.cat([h2, x], dim=-1)
        return self.fc_policy(cat), self.fc_value(h2).squeeze(-1), None

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        logits, val, _ = self.forward_with_state(x, None)
        return logits, val

    def select_action(
        self,
        obs: np.ndarray,
        action_biases: Optional[np.ndarray] = None,
        exploration_rate: float = 0.08,
        rng: Optional[np.random.Generator] = None,
        deterministic: bool = False,
    ) -> Tuple[int, float, float]:
        """Select action index, behavior log_prob matching PPO update distribution, and estimated state value."""
        self.ensure_action_dim()
        with torch.no_grad():
            x = torch.from_numpy(obs).float().unsqueeze(0)
            h_prev_np = (
                self.hidden_state.copy()
                if (self.policy_mode == "gru_ppo" and getattr(self, "hidden_state", None) is not None)
                else None
            )
            self._last_hidden_prev = h_prev_np
            h_t = torch.from_numpy(h_prev_np).float().unsqueeze(0) if h_prev_np is not None else None
            logits, value, h_next = self.forward_with_state(x, h_t)
            if h_next is not None:
                self.hidden_state = h_next.squeeze(0).numpy().astype(np.float32)

            logits_np = logits.squeeze(0).numpy()
            bias_vec = np.zeros(NUM_ACTIONS, dtype=np.float32)
            if action_biases is not None:
                n = min(len(action_biases), NUM_ACTIONS)
                bias_vec[:n] = action_biases[:n]
                logits_np = logits_np + bias_vec
            self._last_action_biases = bias_vec

            probs = torch.softmax(torch.from_numpy(logits_np), dim=-1).numpy()
            probs = probs / max(1e-8, float(probs.sum()))
            self._last_action_probs = probs.astype(np.float32)

            eff_eps = 0.0
            if deterministic:
                idx = int(np.argmax(probs))
            elif rng is not None:
                eff_eps = float(np.clip(exploration_rate, 0.0, 0.5))
                if rng.random() < eff_eps:
                    idx = int(rng.integers(0, NUM_ACTIONS))
                else:
                    idx = int(rng.choice(NUM_ACTIONS, p=probs))
            else:
                idx = int(np.argmax(probs))

            self._last_behavior_eps = eff_eps
            behav_p = (1.0 - eff_eps) * float(probs[idx]) + eff_eps / float(NUM_ACTIONS)
            log_prob = float(math.log(max(behav_p, 1e-8)))
            return idx, log_prob, float(value.item())

    def record_outcome(
        self,
        obs: np.ndarray,
        action_idx: int,
        log_prob: float,
        reward: float,
        value_est: float = 0.0,
        central_value_est: Optional[float] = None,
    ) -> None:
        self.cumulative_reward += float(reward)
        self.avg_reward = 0.92 * self.avg_reward + 0.08 * float(reward)
        if getattr(self, "initial_avg_reward", None) is None and len(self.experience_buffer) >= 4:
            self.initial_avg_reward = float(self.avg_reward)
        h_prev = getattr(self, "_last_hidden_prev", None)
        b_vec = getattr(self, "_last_action_biases", None)
        self.experience_buffer.append(
            ExperienceStep(
                obs=obs.copy(),
                action_idx=action_idx,
                log_prob=log_prob,
                reward=float(reward),
                value_est=float(value_est),
                hidden_prev=h_prev.copy() if h_prev is not None else None,
                central_value_est=central_value_est,
                action_biases=b_vec.copy() if b_vec is not None else None,
                behavior_eps=float(getattr(self, "_last_behavior_eps", 0.0)),
            )
        )
        if len(self.experience_buffer) > 32:
            self.experience_buffer.pop(0)

    def learn_step(self, gamma: float = 0.92, gae_lambda: float = 0.94, learning_enabled: bool = True) -> float:
        """
        Clipped Proximal Policy Optimization (PPO-Clip) with GAE advantage estimation.
        Skipped cleanly when `learning_enabled=False` or `policy_mode='neat_pure'`.
        """
        self.ensure_action_dim()
        if not learning_enabled or self.policy_mode == "neat_pure" or len(self.experience_buffer) < 8:
            return 0.0
        if self.optimizer is None:
            self.optimizer = torch.optim.Adam(self.parameters(), lr=self.learning_rate * 1.25)

        batch = self.experience_buffer
        obs_t = torch.from_numpy(np.stack([s.obs for s in batch], axis=0)).float()
        actions_t = torch.tensor([s.action_idx for s in batch], dtype=torch.long)
        old_lp_t = torch.tensor([s.log_prob for s in batch], dtype=torch.float32)

        # GAE (Generalized Advantage Estimation) using centralized MAPPO critic when available
        rewards = [s.reward for s in batch]
        vals = [
            float(s.central_value_est)
            if (self.policy_mode == "mappo" and s.central_value_est is not None)
            else float(getattr(s, "value_est", 0.0))
            for s in batch
        ]
        advs = [0.0] * len(batch)
        gae = 0.0
        next_val = 0.0
        for i in range(len(batch) - 1, -1, -1):
            delta = rewards[i] + gamma * next_val - vals[i]
            gae = delta + gamma * gae_lambda * gae
            advs[i] = gae
            next_val = vals[i]

        adv_t = torch.tensor(advs, dtype=torch.float32)
        returns_t = adv_t + torch.tensor(vals, dtype=torch.float32)
        if adv_t.std() > 1e-5:
            adv_t = (adv_t - adv_t.mean()) / (adv_t.std() + 1e-6)

        biases_t = torch.from_numpy(
            np.stack(
                [
                    s.action_biases if getattr(s, "action_biases", None) is not None else np.zeros(NUM_ACTIONS, dtype=np.float32)
                    for s in batch
                ],
                axis=0,
            )
        ).float()
        eps_t = torch.tensor([float(getattr(s, "behavior_eps", 0.0)) for s in batch], dtype=torch.float32).unsqueeze(-1)

        if self.policy_mode == "gru_ppo" and self.gru is not None:
            # Contiguous sequence unrolling (truncated BPTT across trajectory steps)
            h0 = batch[0].hidden_prev if batch[0].hidden_prev is not None else np.zeros(self.hidden_size, dtype=np.float32)
            h_cur = torch.from_numpy(h0).float().unsqueeze(0)
            step_logits = []
            step_vals = []
            for t_idx in range(len(batch)):
                lt, vt, h_cur = self.forward_with_state(obs_t[t_idx : t_idx + 1], h_cur)
                step_logits.append(lt)
                step_vals.append(vt)
            logits = torch.cat(step_logits, dim=0)
            values = torch.cat(step_vals, dim=0)
        else:
            logits, values, _ = self.forward_with_state(obs_t, None)

        effective_logits = logits + biases_t
        probs_all = F.softmax(effective_logits, dim=-1)
        behav_probs = (1.0 - eps_t) * probs_all + eps_t / float(NUM_ACTIONS)
        log_probs = torch.log(torch.clamp(behav_probs, min=1e-8))
        new_lp = log_probs.gather(1, actions_t.unsqueeze(1)).squeeze(1)

        ratio = torch.exp(torch.clamp(new_lp - old_lp_t, -4.0, 4.0))
        surr1 = ratio * adv_t
        surr2 = torch.clamp(ratio, 1.0 - self.clip_eps, 1.0 + self.clip_eps) * adv_t
        policy_loss = -torch.min(surr1, surr2).mean()
        value_loss = F.mse_loss(values, returns_t) * 0.5
        pure_log_probs = F.log_softmax(effective_logits, dim=-1)
        entropy = -(torch.exp(pure_log_probs) * pure_log_probs).sum(dim=-1).mean()
        loss = policy_loss + value_loss - 0.015 * entropy

        self.optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.parameters(), 1.0)
        self.optimizer.step()

        with torch.no_grad():
            approx_kl = float((old_lp_t - new_lp).mean().item())
            clip_frac = float(((ratio - 1.0).abs() > self.clip_eps).float().mean().item())
        last_loss_val = float(loss.item())

        self.learning_updates += 1
        self.last_loss = last_loss_val
        self.last_kl_approx = round(approx_kl, 5)
        self.last_clip_fraction = round(clip_frac, 4)
        self.reward_window_history.append(round(float(np.mean(rewards)), 4))
        if len(self.reward_window_history) > 20:
            self.reward_window_history.pop(0)
        self.experience_buffer.clear()
        return self.last_loss

    def learning_speed_slope(self) -> float:
        hist = getattr(self, "reward_window_history", [])
        if len(hist) < 2:
            return 0.0
        early = float(np.mean(hist[: max(1, len(hist) // 2)]))
        late = float(np.mean(hist[len(hist) // 2 :]))
        return round(late - early, 4)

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
        child = EvoliaBrain(
            hidden_size=new_hidden_size,
            learning_rate=new_lr,
            policy_mode=getattr(self, "policy_mode", "ppo_sparse"),
        )
        with torch.no_grad():
            copy_h = min(self.hidden_size, child.hidden_size)
            child.fc_in.weight[:copy_h, :].copy_(self.fc_in.weight[:copy_h, :])
            child.fc_in.bias[:copy_h].copy_(self.fc_in.bias[:copy_h])
            child.fc_hid.weight[:copy_h, :copy_h].copy_(self.fc_hid.weight[:copy_h, :copy_h])
            child.fc_hid.bias[:copy_h].copy_(self.fc_hid.bias[:copy_h])
            child.fc_policy.weight[:, :copy_h].copy_(self.fc_policy.weight[:, :copy_h])
            child.fc_policy.weight[:, child.hidden_size :].copy_(self.fc_policy.weight[:, self.hidden_size :])
            child.fc_policy.bias.copy_(self.fc_policy.bias)
            child.fc_value.weight[:, :copy_h].copy_(self.fc_value.weight[:, :copy_h])

            if child.gru is not None and getattr(self, "gru", None) is not None and child.hidden_size == self.hidden_size:
                child.gru.load_state_dict(copy.deepcopy(self.gru.state_dict()))

            child.mask_in[:copy_h, :].copy_(self.mask_in[:copy_h, :])
            child.mask_hid[:copy_h, :copy_h].copy_(self.mask_hid[:copy_h, :copy_h])

            if partner is not None:
                p_h = min(partner.hidden_size, child.hidden_size)
                alpha = 0.5
                child.fc_in.weight[:p_h, :].mul_(1 - alpha).add_(partner.fc_in.weight[:p_h, :] * alpha)
                child.fc_policy.weight[:, :p_h].mul_(1 - alpha).add_(partner.fc_policy.weight[:, :p_h] * alpha)

            for param in child.parameters():
                if rng.random() < mutation_rate * 2.5:
                    noise = torch.from_numpy(rng.normal(0.0, 0.08, size=param.shape).astype(np.float32))
                    mask = torch.from_numpy((rng.random(size=param.shape) < mutation_rate).astype(np.float32))
                    param.add_(noise * mask)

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
        base = 0.015 + 0.00004 * self.connection_count()
        if getattr(self, "policy_mode", "ppo_sparse") == "gru_ppo":
            base += 0.004
        return base

    def architecture_summary(self) -> Dict[str, Any]:
        return {
            "policy_mode": getattr(self, "policy_mode", "ppo_sparse"),
            "policy_version": getattr(self, "policy_version", POLICY_VERSION),
            "input_dim": OBS_DIM,
            "hidden_neurons": self.hidden_size,
            "output_actions": NUM_ACTIONS,
            "active_connections": self.connection_count(),
            "total_neurons": self.neuron_count(),
            "learning_rate": round(self.learning_rate, 5),
            "learning_updates": self.learning_updates,
            "last_loss": round(self.last_loss, 4),
            "last_kl_approx": round(getattr(self, "last_kl_approx", 0.0), 5),
            "last_clip_fraction": round(getattr(self, "last_clip_fraction", 0.0), 4),
            "learning_speed_slope": self.learning_speed_slope(),
            "avg_reward": round(self.avg_reward, 4),
            "cumulative_reward": round(self.cumulative_reward, 3),
            "topology_mutations": self.topology_mutations,
            "metabolic_cost": round(self.metabolic_cost(), 5),
            "mask_in_density": round(float(self.mask_in.mean().item()), 3),
            "mask_hid_density": round(float(self.mask_hid.mean().item()), 3),
        }

    def export_weights_preview(self) -> Dict[str, Any]:
        with torch.no_grad():
            return {
                "hidden_size": self.hidden_size,
                "fc_in_sample": np.round((self.fc_in.weight * self.mask_in)[: min(8, self.hidden_size), :12].numpy(), 3).tolist(),
                "fc_policy_sample": np.round(self.fc_policy.weight[:, : min(8, self.hidden_size)].numpy(), 3).tolist(),
                "mask_hid": self.mask_hid[: min(16, self.hidden_size), : min(16, self.hidden_size)].int().tolist(),
            }
