"""PRD v1.0 Acceptance Tests: Self-Modeling, Metacognition, VAD Affect, 18 Experiments, Discovery, Papers & Exports."""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evolia.analytics.discovery import compute_cross_experiment_analyses, run_discovery_engine
from evolia.analytics.statistics import analyze_experiment_runs
from evolia.db.database import DatabaseManager
from evolia.emotions.affect import NON_CONSCIOUS_CONTROL_LABEL, AffectiveState
from evolia.experiments import EXPERIMENT_RUNNER, get_experiment_spec, list_experiment_specs
from evolia.intelligence.metacognition import MetacognitionState
from evolia.intelligence.self_model import SelfModelState
from evolia.main import app
from evolia.reporting.export_engine import (
    export_paper_docx,
    export_paper_json,
    export_paper_markdown,
    export_paper_pdf,
    export_runs_csv,
)
from evolia.reporting.paper_generator import generate_research_paper


def test_prd_01_self_modeling_modes_and_errors() -> None:
    rng = np.random.default_rng(7)
    sm_none = SelfModelState(mode="none")
    sm_adap = SelfModelState(mode="adaptive", noise_level=0.04, bias_offset=0.0)
    for t in range(15):
        sm_none.observe_and_update(t, 0.85, 0.90, 0.05, 0.70, 0.65, rng)
        sm_adap.observe_and_update(t, 0.85, 0.90, 0.05, 0.70, 0.65, rng)
    d_none = sm_none.to_dict()
    d_adap = sm_adap.to_dict()
    assert d_none["actual_state"]["energy"] == 0.85
    assert d_none["perceived_state"]["energy"] == 0.5
    assert d_adap["self_error"] < d_none["self_error"]
    assert d_adap["norm_error"] >= 0.0
    assert d_adap["pred_error"] >= 0.0
    assert len(d_adap["error_history"]) > 0


def test_prd_02_metacognition_calibration_and_voi() -> None:
    mc = MetacognitionState(mode="active_control", info_seek_threshold=0.22)
    assert mc.should_seek_information(uncertainty=0.5, hazard_risk=0.4) is True
    for i in range(12):
        mc.record_outcome(0.85 if i % 2 == 0 else 0.25, 0.4 if i % 2 == 0 else -0.2, 0.05)
    summary = mc.to_dict()
    assert 0.0 <= summary["brier_score"] <= 1.0
    assert 0.0 <= summary["ece"] <= 1.0
    assert len(summary["reliability_bins"]) >= 1
    assert summary["info_seeking_count"] >= 1


def test_prd_03_vad_affect_and_ablation() -> None:
    aff_on = AffectiveState(enabled=True)
    aff_on.update(5, 0.8, 0.9, 0.05, 0.5, 2, 0, 0.7, 0.6, discovered_novelty=True)
    vad = aff_on.vad_dict()
    assert -1.0 <= vad["valence"] <= 1.0
    assert 0.0 <= vad["arousal"] <= 1.0
    assert 0.0 <= vad["dominance"] <= 1.0
    assert aff_on.metadata_disclaimer() == NON_CONSCIOUS_CONTROL_LABEL

    aff_off = AffectiveState(enabled=False)
    assert float(np.sum(np.abs(aff_off.action_bias_vector()))) == 0.0


def test_prd_04_all_18_experiments_and_2x2_factorial() -> None:
    specs = list_experiment_specs()
    assert len(specs) == 18
    domains = {s["domain"] for s in specs}
    assert "Core Cognitive & Affective" in domains
    assert "Social Intelligence" in domains
    assert "Ecological & Collective" in domains

    spec5 = get_experiment_spec("exp05_emotion_affect")
    assert spec5 is not None and len(spec5["groups"]) == 4

    synthetic_runs = [
        {"run_id": "r1", "group_name": "Group A (SM- Em-)", "seed": 1, "status": "completed", "metrics": {"avg_fitness": 0.40, "survival_rate": 0.7}},
        {"run_id": "r2", "group_name": "Group A (SM- Em-)", "seed": 2, "status": "completed", "metrics": {"avg_fitness": 0.42, "survival_rate": 0.72}},
        {"run_id": "r3", "group_name": "Group B (SM+ Em-)", "seed": 1, "status": "completed", "metrics": {"avg_fitness": 0.50, "survival_rate": 0.8}},
        {"run_id": "r4", "group_name": "Group B (SM+ Em-)", "seed": 2, "status": "completed", "metrics": {"avg_fitness": 0.52, "survival_rate": 0.82}},
        {"run_id": "r5", "group_name": "Group C (SM- Em+)", "seed": 1, "status": "completed", "metrics": {"avg_fitness": 0.45, "survival_rate": 0.76}},
        {"run_id": "r6", "group_name": "Group C (SM- Em+)", "seed": 2, "status": "completed", "metrics": {"avg_fitness": 0.47, "survival_rate": 0.78}},
        {"run_id": "r7", "group_name": "Group D (SM+ Em+)", "seed": 1, "status": "completed", "metrics": {"avg_fitness": 0.65, "survival_rate": 0.90}},
        {"run_id": "r8", "group_name": "Group D (SM+ Em+)", "seed": 2, "status": "completed", "metrics": {"avg_fitness": 0.67, "survival_rate": 0.92}},
    ]
    an = analyze_experiment_runs(spec5, synthetic_runs)
    assert an["factorial_2x2"] is not None
    assert an["factorial_2x2"]["interaction_ab"] > 0.05


def test_prd_05_async_runner_discovery_paper_and_exports() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_obs.db")
        tdb = DatabaseManager(database_url=f"sqlite:///{db_path}")
        try:
            batch = EXPERIMENT_RUNNER.start_batch(
                db=tdb,
                experiment_key="exp01_self_modeling",
                seeds=[101, 202],
                ticks=24,
                initial_population=20,
                custom_groups=[
                    {"group_name": "Group A (No Self-Model)", "self_model_mode": "none"},
                    {"group_name": "Group C (Adaptive Self-Model)", "self_model_mode": "adaptive"},
                ],
            )
            deadline = time.time() + 45.0
            status = None
            while time.time() < deadline:
                status = EXPERIMENT_RUNNER.get_batch_status(batch["batch_id"], tdb)
                if status and status["status"] == "completed":
                    break
                time.sleep(0.25)

            assert status is not None and status["status"] == "completed"
            assert len(status["runs"]) == 4
            assert all(r["status"] == "completed" for r in status["runs"])

            cross = compute_cross_experiment_analyses(tdb)
            assert len(cross["comparisons"]) == 12
            # Cross comparisons needing unrun experiments must report insufficient_data honestly
            insufficient = [c for c in cross["comparisons"] if c["status"] == "insufficient_data"]
            assert len(insufficient) >= 1

            disc = run_discovery_engine(tdb)
            assert len(disc["findings"]) >= 1
            assert len(disc["graph"]["nodes"]) >= 2
            assert "step_order" in disc["graph"]["nodes"][0]
            assert "formula_latex" in disc["graph"]["nodes"][0]
            assert "reasoning" in disc["graph"]["nodes"][0]

            paper = generate_research_paper(tdb, selected_experiments=["exp01_self_modeling", "exp02_metacognition"])
            assert len(paper["sections"]) == 12
            assert paper["author"] == "Harsh Vipul Shah"
            assert "MIT World Peace University" in paper["affiliation"]
            assert paper["quality_checks"]["missing_evidence_disclosed"] is True
            assert "exp02_metacognition" in paper["quality_checks"]["missing_experiments"]
            assert len(paper["quality_checks"]["figures"]) == 7
            assert len(paper["quality_checks"]["equations"]) == 10

            pdf_bytes = export_paper_pdf(paper)
            docx_bytes = export_paper_docx(paper)
            md_bytes = export_paper_markdown(paper)
            csv_bytes = export_runs_csv(tdb.list_research_runs())
            json_bytes = export_paper_json(paper, tdb.list_research_runs())

            import re
            assert pdf_bytes.startswith(b"%PDF")
            assert len(re.findall(rb"/Type\s*/Page\b", pdf_bytes)) == 14
            assert docx_bytes.startswith(b"PK")
            assert b"Harsh Vipul Shah" in md_bytes
            assert b"MIT World Peace University" in md_bytes
            assert b"run_id,experiment_key" in csv_bytes
            assert b"verified_runs" in json_bytes
        finally:
            tdb.close()


def test_prd_06_observatory_api_endpoints() -> None:
    client = TestClient(app)
    res_exps = client.get("/api/observatory/experiments")
    assert res_exps.status_code == 200
    assert len(res_exps.json()["experiments"]) == 18

    res_det = client.get("/api/observatory/experiments/exp05_emotion_affect")
    assert res_det.status_code == 200
    assert len(res_det.json()["explainability"]["layers"]) == 5

    res_cx = client.get("/api/observatory/cross-analysis")
    assert res_cx.status_code == 200
    assert len(res_cx.json()["comparisons"]) == 12

    res_disc = client.get("/api/observatory/discoveries")
    assert res_disc.status_code == 200
    assert "graph" in res_disc.json()

    res_paper = client.post("/api/observatory/papers/generate", json={"title": "Test Truthful Paper"})
    assert res_paper.status_code == 200
    pid = res_paper.json()["paper_id"]

    res_pdf = client.get(f"/api/observatory/papers/{pid}/export/pdf")
    assert res_pdf.status_code == 200 and res_pdf.content.startswith(b"%PDF")

    res_docx = client.get(f"/api/observatory/papers/{pid}/export/docx")
    assert res_docx.status_code == 200 and res_docx.content.startswith(b"PK")


def test_prd_07_volatility_metacognition_run_succeeds() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_vol.db")
        tdb = DatabaseManager(database_url=f"sqlite:///{db_path}")
        try:
            batch = EXPERIMENT_RUNNER.start_batch(
                db=tdb,
                experiment_key="exp02_metacognition",
                seeds=[101],
                ticks=30,
                initial_population=16,
                custom_groups=[
                    {"group_name": "Group C (Active VOI Control)", "metacognition_mode": "active_control", "environment_volatility": 0.4},
                ],
            )
            deadline = time.time() + 30.0
            status = None
            while time.time() < deadline:
                status = EXPERIMENT_RUNNER.get_batch_status(batch["batch_id"], tdb)
                if status and status["status"] == "completed":
                    break
                time.sleep(0.25)
            assert status is not None and status["status"] == "completed"
            assert status["runs"][0]["status"] == "completed"
        finally:
            tdb.close()
