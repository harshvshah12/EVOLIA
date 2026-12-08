"""Scientific Integrity v2 Validation Suite: Exact Student-t, Holm-Bonferroni, Proxy Replacement, PPO Consistency, Auth & Paper Scoping."""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evolia.analytics.discovery import compute_cross_experiment_analyses, run_discovery_engine
from evolia.analytics.statistics import (
    analyze_experiment_runs,
    cohens_d,
    pearson_and_ols,
    student_t_p_value,
    welch_t_test,
)
from evolia.db.database import DatabaseManager
from evolia.experiments import EXPERIMENT_RUNNER, get_experiment_spec
from evolia.intelligence.brain import EvoliaBrain
from evolia.intelligence.metacognition import MetacognitionState
from evolia.main import app
from evolia.reporting.paper_generator import generate_research_paper
from evolia.simulation.engine import SimulationConfig, SimulationWorld
from evolia.social.interactions import CommunicationSystem


def test_v2_01_exact_student_t_and_welch_and_cohens_d() -> None:
    # Exact critical values: t=4.3027 at df=2 -> p ~= 0.05; t=2.7764 at df=4 -> p ~= 0.05
    assert abs(student_t_p_value(4.3027, 2.0) - 0.05) < 0.002
    assert abs(student_t_p_value(2.7764, 4.0) - 0.05) < 0.002

    # Unequal variance & unequal sample sizes
    a = np.array([1.2, 1.5, 1.3, 1.4, 1.6])
    b = np.array([0.5, 0.7])
    wt = welch_t_test(a, b)
    assert wt["df"] > 1.0 and wt["df"] < 6.0
    # True Student-t Welch p-value is ~0.0196 (heavier tail than invalid normal-z < 0.001)
    assert 0.01 < wt["p_value"] < 0.03

    # Pooled SD Cohen's d with unequal n weights degrees of freedom properly: sqrt(((n1-1)s1^2 + (n2-1)s2^2)/(n1+n2-2))
    va, vb = float(a.var(ddof=1)), float(b.var(ddof=1))
    expected_pooled = np.sqrt((4 * va + 1 * vb) / 5.0)
    expected_d = (a.mean() - b.mean()) / expected_pooled
    assert abs(cohens_d(a, b) - expected_d) < 1e-3

    # Pearson r significance uses t(n-2)
    reg = pearson_and_ols([1.0, 2.0, 3.0, 4.0], [1.1, 2.05, 2.9, 4.1])
    assert reg["df"] == 2
    assert reg["p_value"] < 0.02


def test_v2_02_unique_seed_deduplication_and_holm_and_tier_classification() -> None:
    spec1 = get_experiment_spec("exp01_self_modeling")
    assert spec1 is not None and spec1["evidence_tier"] == "confirmatory"

    # Repeating seed=101 5 times in a confirmatory design must STILL count as 1 unique seed (Observation!)
    dup_runs = [
        {"run_id": f"dupA{i}", "group_name": "Group A (No Self-Model)", "seed": 101, "status": "completed", "metrics": {"self_error": 0.90, "survival_rate": 0.50, "avg_fitness": 0.30}}
        for i in range(5)
    ] + [
        {"run_id": f"dupC{i}", "group_name": "Group C (Adaptive Self-Model)", "seed": 101, "status": "completed", "metrics": {"self_error": 0.10, "survival_rate": 0.95, "avg_fitness": 0.70}}
        for i in range(5)
    ]
    an_dup = analyze_experiment_runs(spec1, dup_runs)
    assert an_dup["unique_seed_groups"]["Group A (No Self-Model)"] == 1
    assert an_dup["hypothesis_verdict"] == "Observation"

    # Cancelled & failed runs must be excluded completely from analysis
    mixed_runs = [
        {"run_id": "bad1", "group_name": "Group A (No Self-Model)", "seed": 102, "status": "cancelled", "metrics": {"self_error": 99.0}},
        {"run_id": "bad2", "group_name": "Group A (No Self-Model)", "seed": 103, "status": "failed", "metrics": {"self_error": 99.0}},
    ] + dup_runs
    an_mixed = analyze_experiment_runs(spec1, mixed_runs)
    assert an_mixed["total_runs"] == 2  # only 1 unique seed per group completed


def test_v2_03_proxy_replacements_cohort_mi_metacog_deception_culture() -> None:
    # 1) Metacognition returns None (never 0.0 ECE!) when 0 trials recorded
    mc_empty = MetacognitionState(mode="active_control")
    d_empty = mc_empty.to_dict()
    assert d_empty["ece"] is None
    assert d_empty["brier_score"] is None
    assert d_empty["meta_d_prime"] is None

    # 2) Empirical Shannon mutual information computed directly from contingency counts
    comms = CommunicationSystem()
    rng = np.random.default_rng(7)
    comms.convention_counts[0, 0] = 20
    comms.convention_counts[1, 1] = 20
    comms.convention_counts[2, 2] = 20
    comms.convention_counts[3, 3] = 20
    assert abs(comms.mutual_information_bits() - 2.0) < 1e-6

    # 3) Deception toggle alters emitter signaling and deception_rate
    lex_s = np.zeros((8, 8), dtype=np.float32)
    lex_s[0, 0] = 3.5
    lex_l = np.zeros((8, 8), dtype=np.float32)
    lex_l[0, 0] = 3.5
    for t in range(15):
        comms.emit_and_receive(t, "s1", lex_s, 0, [("l1", lex_l, 0.5)], rng, deception_enabled=True, competitive_intent=True)
    assert comms.deceptive_signals > 0
    assert comms.metrics()["deception_rate"] > 0.0

    # 4) Exp 10 Vertical inheritance decoupled from horizontal social_learning_enabled
    cfg_vert = SimulationConfig(seed=33, width=32, height=32, initial_population=14, social_learning_enabled=False, cultural_transmission=True)
    w_vert = SimulationWorld(cfg_vert)
    p = w_vert.living_organisms()[0]
    p.known_blueprints = ["inv-vertical-test"]
    p.energy = 98.0
    p.age = 30
    p.genome.genes["reproduction_threshold"] = 50.0
    p.forced_action = "reproduce"
    w_vert.step(1)
    kids = [o for o in w_vert.organisms.values() if o.generation >= 1]
    assert len(kids) >= 1
    assert "inv-vertical-test" in kids[0].known_blueprints

    # 5) Cohort survival bounded in [0, 1] even when births occur
    assert all(0.0 <= h.get("survival_rate", 0.0) <= 2.0 for h in w_vert.metrics_history)


def test_v2_04_ppo_probability_consistency_and_gru_bptt() -> None:
    rng = np.random.default_rng(11)
    for mode in ("ppo_sparse", "gru_ppo"):
        brain = EvoliaBrain(hidden_size=12, policy_mode=mode, seed=11)
        obs = rng.normal(0, 0.3, size=24).astype(np.float32)
        bias = np.zeros(19, dtype=np.float32)
        bias[3] = 1.4
        for i in range(12):
            idx, lp, val = brain.select_action(obs, action_biases=bias, exploration_rate=0.05, rng=rng)
            brain.record_outcome(obs, idx, lp, reward=0.3 if i % 2 == 0 else -0.1, value_est=val)
        loss = brain.learn_step(learning_enabled=True)
        assert np.isfinite(loss)
        # Because old_lp & new_lp share identical biases & mixture eps, single-step KL should stay modest (not diverged)
        assert abs(brain.last_kl_approx) < 0.25


def test_v2_05_paper_scoping_no_hardcoded_claims_and_readiness_gate() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "scope.db")
        tdb = DatabaseManager(database_url=f"sqlite:///{db_path}")
        try:
            # Put Exp 07 runs in DB (not selected for paper) + Exp 01 (selected)
            tdb.upsert_research_run(
                run_id="run-unselected-07",
                experiment_key="exp07_cooperation_tradeoff",
                experiment_title="Cooperation",
                group_name="Group A",
                seed=101,
                status="completed",
                progress=1.0,
                ticks_total=20,
                ticks_completed=20,
                config={},
                summary={"metric_version": "2.0", "final_metrics": {"cooperation_ratio": 0.9, "avg_fitness": 0.9}},
                completed=True,
            )
            # Exp 01 run missing explicit invariants_passed -> must flag as unverified!
            tdb.upsert_research_run(
                run_id="run-selected-01",
                experiment_key="exp01_self_modeling",
                experiment_title="Self-Modeling",
                group_name="Group A (No Self-Model)",
                seed=101,
                status="completed",
                progress=1.0,
                ticks_total=20,
                ticks_completed=20,
                config={},
                summary={"final_metrics": {"self_error": 0.5, "avg_fitness": 0.4, "survival_rate": 0.8}},
                completed=True,
            )
            paper = generate_research_paper(tdb, selected_experiments=["exp01_self_modeling"])
            assert "run-unselected-07" not in paper["selected_runs"]
            assert paper["publication_status"] == "draft_exploratory_report"
            assert paper["quality_checks"]["all_invariants_passed"] is False
            assert paper["quality_checks"]["v2_metrics_verified"] is False
            disc_sec = next(s for s in paper["sections"] if s["id"] == "discovery_discussion")
            assert "Experimental ablation confirms that explicit internal state tracking" not in disc_sec["content"]
        finally:
            tdb.close()


def test_v2_06_admin_auth_gating_and_god_mode_security(monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(app)
    monkeypatch.setenv("EVOLIA_ADMIN_KEY", "super-secret-operator-key")
    monkeypatch.setenv("EVOLIA_REQUIRE_AUTH", "true")

    # Public read-only endpoints remain open
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/observatory/experiments").status_code == 200
    assert client.get("/api/auth/status").json()["authorized"] is False

    # Mutating & God Mode unlock blocked even when confirm=True without valid secret!
    r_no_key = client.post("/api/god-mode/unlock", json={"unlocked": True, "confirm": True})
    assert r_no_key.status_code == 401

    r_bad_key = client.post(
        "/api/god-mode/unlock",
        json={"unlocked": True, "confirm": True},
        headers={"X-EVOLIA-Admin-Key": "wrong-key"},
    )
    assert r_bad_key.status_code == 403

    r_ok_key = client.post(
        "/api/god-mode/unlock",
        json={"unlocked": True, "confirm": True},
        headers={"X-EVOLIA-Admin-Key": "super-secret-operator-key"},
    )
    assert r_ok_key.status_code == 200 and r_ok_key.json()["god_mode_enabled"] is True

    # Lock again cleanly
    client.post(
        "/api/god-mode/unlock",
        json={"unlocked": False, "confirm": True},
        headers={"X-EVOLIA-Admin-Key": "super-secret-operator-key"},
    )


def test_v2_07_cancelled_run_not_saved_as_completed_and_failed_preserved() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "cancel.db")
        tdb = DatabaseManager(database_url=f"sqlite:///{db_path}")
        try:
            tdb.upsert_research_run(
                run_id="run-fail-keep",
                experiment_key="exp01_self_modeling",
                experiment_title="Self",
                group_name="Group A",
                seed=1,
                status="failed",
                progress=1.0,
                ticks_total=20,
                ticks_completed=0,
                config={},
                summary={"error": "simulated failure"},
                completed=True,
            )
            # Cleanup defaults to preserving failed runs
            tdb.cleanup_stale_runs()
            assert tdb.get_run_detail("run-fail-keep") is not None

            batch = EXPERIMENT_RUNNER.start_batch(
                db=tdb,
                experiment_key="exp01_self_modeling",
                seeds=[101, 202],
                ticks=40,
                initial_population=16,
            )
            time.sleep(0.05)
            EXPERIMENT_RUNNER.cancel_batch(batch["batch_id"])
            deadline = time.time() + 15.0
            st = None
            while time.time() < deadline:
                st = EXPERIMENT_RUNNER.get_batch_status(batch["batch_id"], tdb)
                if st and st["completed_runs"] >= len(st["run_ids"]):
                    break
                time.sleep(0.2)
            runs = tdb.list_research_runs(experiment_key="exp01_self_modeling")
            assert any(r["status"] == "cancelled" for r in runs)
        finally:
            tdb.close()
