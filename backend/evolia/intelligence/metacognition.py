"""Metacognition Module: Confidence Calibration (Brier, ECE), Discrimination (meta-d'), and Info-Seeking (VOI)."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional

import numpy as np


@dataclass
class MetacognitionState:
    """
    Tracks decision confidence c_t in [0, 1] against objective decision success y_t in {0, 1},
    computes Brier score, Expected Calibration Error (ECE across 10 bins), meta-d' discrimination proxy,
    and implements Value-of-Information (VOI) active control when uncertainty exceeds threshold.
    Modes: 'off' | 'passive' | 'active_control'
    """

    mode: str = "active_control"
    info_seek_threshold: float = 0.26
    last_confidence: float = 0.55
    info_seeking_count: int = 0
    overconfident_errors: int = 0
    underconfident_misses: int = 0
    records: Deque[tuple[float, float]] = field(default_factory=lambda: deque(maxlen=80))

    def estimate_confidence(self, action_probs: np.ndarray | None, uncertainty: float, energy_ratio: float) -> float:
        if self.mode == "off":
            self.last_confidence = 0.5
            return 0.5
        if action_probs is not None and len(action_probs) > 0:
            p_max = float(np.max(action_probs))
            ent = -float(np.sum(np.clip(action_probs, 1e-6, 1.0) * np.log(np.clip(action_probs, 1e-6, 1.0))))
            max_ent = float(np.log(max(2, len(action_probs))))
            sharpness = max(0.0, 1.0 - ent / max(1e-6, max_ent))
            conf = 0.45 * p_max + 0.40 * sharpness + 0.15 * energy_ratio - 0.35 * uncertainty
        else:
            conf = 0.65 - 0.50 * uncertainty + 0.15 * energy_ratio
        self.last_confidence = float(np.clip(conf, 0.05, 0.98))
        return self.last_confidence

    def should_seek_information(self, uncertainty: float, hazard_risk: float) -> bool:
        """VOI rule: gather more information before committing when self/world uncertainty is high."""
        if self.mode != "active_control":
            return False
        voi = uncertainty * (0.65 + 0.35 * hazard_risk)
        if voi > self.info_seek_threshold:
            self.info_seeking_count += 1
            return True
        return False

    def record_outcome(self, confidence: float, reward_delta: float, hazard_dmg: float) -> None:
        outcome = 1.0 if (reward_delta > 0.02 and hazard_dmg < 0.25) else 0.0
        self.records.append((float(np.clip(confidence, 0.0, 1.0)), outcome))
        if outcome < 0.5 and confidence > 0.72:
            self.overconfident_errors += 1
        elif outcome > 0.5 and confidence < 0.35:
            self.underconfident_misses += 1

    def brier_score(self) -> Optional[float]:
        if not self.records:
            return None
        arr = np.array(self.records, dtype=np.float64)
        return float(np.mean((arr[:, 0] - arr[:, 1]) ** 2))

    def ece_and_bins(self, n_bins: int = 10) -> tuple[Optional[float], List[Dict[str, Any]]]:
        if not self.records:
            return None, []
        confs = np.array([r[0] for r in self.records], dtype=np.float64)
        accs = np.array([r[1] for r in self.records], dtype=np.float64)
        total = len(confs)
        ece = 0.0
        bins: List[Dict[str, Any]] = []
        for b in range(n_bins):
            lo, hi = b / n_bins, (b + 1) / n_bins
            mask = (confs >= lo) & (confs <= hi if b == n_bins - 1 else confs < hi)
            cnt = int(np.sum(mask))
            if cnt > 0:
                avg_c = float(np.mean(confs[mask]))
                avg_a = float(np.mean(accs[mask]))
                ece += (cnt / total) * abs(avg_a - avg_c)
                bins.append(
                    {
                        "bin": f"{lo:.1f}-{hi:.1f}",
                        "midpoint": round((lo + hi) * 0.5, 2),
                        "avg_confidence": round(avg_c, 4),
                        "empirical_accuracy": round(avg_a, 4),
                        "count": cnt,
                    }
                )
        return float(ece), bins

    def meta_d_prime(self) -> Optional[float]:
        """Type-2 sensitivity proxy separating confidence on successful vs failed actions."""
        if len(self.records) < 4:
            return None
        pos = [c for c, y in self.records if y > 0.5]
        neg = [c for c, y in self.records if y <= 0.5]
        if not pos or not neg:
            return None
        mu_pos, mu_neg = float(np.mean(pos)), float(np.mean(neg))
        var_pool = 0.5 * (float(np.var(pos)) + float(np.var(neg))) + 1e-4
        return float(np.clip((mu_pos - mu_neg) / np.sqrt(var_pool), -3.0, 3.0))

    def to_dict(self) -> Dict[str, Any]:
        ece, bins = self.ece_and_bins()
        brier = self.brier_score()
        md = self.meta_d_prime()
        return {
            "mode": self.mode,
            "last_confidence": round(self.last_confidence, 4),
            "brier_score": round(brier, 4) if brier is not None else None,
            "ece": round(ece, 4) if ece is not None else None,
            "meta_d_prime": round(md, 4) if md is not None else None,
            "info_seeking_count": self.info_seeking_count,
            "overconfident_errors": self.overconfident_errors,
            "underconfident_misses": self.underconfident_misses,
            "trials_recorded": len(self.records),
            "reliability_bins": bins,
        }
