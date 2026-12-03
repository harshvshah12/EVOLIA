"""Scientific Validation & Regression Test Suite (PRD Section 17)."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from evolia.ai.gemini_console import build_readonly_tools
from evolia.db.database import DatabaseManager
from evolia.genetics.genome import GENE_SPECS, Genome
from evolia.intelligence.brain import OBS_DIM
from evolia.simulation.engine import SimulationConfig, SimulationWorld


def _make_world(seed: int = 77, pop: int = 40, learning: bool = True, scarcity: float = 1.0) -> SimulationWorld:
    cfg = SimulationConfig(
        world_id=f"test-{seed}",
        name="Validation World",
        seed=seed,
        width=36,
        height=36,
        initial_population=pop,
        learning_enabled=learning,
        scarcity_factor=scarcity,
    )
    return SimulationWorld(cfg)


def test_01_starvation_prevents_indefinite_survival():
    """1. Organisms cannot survive indefinitely without energy."""
    w = _make_world(seed=11, pop=12)
    # Remove all food, halt regeneration, and empty inventories
    w.env.scarcity_factor = 0.0
    w.env.resources["food"].fill(0.0)
    for o in w.living_organisms():
        o.inventory["food"] = 0.0
        o.energy = 8.0
    w.step(80)
    # All deprived organisms should die when energy stays at 0
    assert len(w.living_organisms()) == 0
    assert w.total_deaths >= 12


def test_02_reproduction_produces_valid_offspring():
    """2. Reproduction produces valid offspring with valid parent references and positive energy."""
    w = _make_world(seed=12, pop=30)
    for o in w.living_organisms():
        o.energy = 98.0
        o.age = 30
        o.genome.genes["reproduction_threshold"] = 50.0
    w.step(25)
    offspring = [o for o in w.organisms.values() if o.generation >= 1]
    assert len(offspring) > 0
    for kid in offspring:
        assert kid.parent_a_id in w.organisms
        assert kid.energy > 0.0
        assert kid.species_id in w.taxonomy.species


def test_03_mutations_stay_within_valid_gene_constraints():
    """3. Mutations modify inherited traits strictly within GENE_SPECS bounds."""
    rng = np.random.default_rng(123)
    parent = Genome.random(rng)
    parent.genes["mutation_rate"] = 0.25
    mutated_any = False
    for _ in range(30):
        child = parent.reproduce(rng, mutation_scale=2.0)
        for k, (lo, hi, _) in GENE_SPECS.items():
            assert lo <= child.genes[k] <= hi
            if child.genes[k] != parent.genes[k]:
                mutated_any = True
    assert mutated_any


def test_04_genetic_inheritance_is_consistent():
    """4. With mutation disabled (scale=0), asexual child inherits identical genes."""
    rng = np.random.default_rng(45)
    parent = Genome.random(rng)
    parent.genes["mutation_rate"] = 0.01
    child = parent.reproduce(rng, mutation_scale=0.0)
    assert child.genes == parent.genes
    assert child.generation == parent.generation + 1


def test_05_dead_organisms_do_not_take_actions():
    """5. Dead organisms cannot continue taking actions or gathering resources."""
    w = _make_world(seed=15, pop=15)
    target = w.living_organisms()[0]
    target.alive = False
    target.health = 0.0
    target.death_tick = 0
    prev_actions = dict(target.action_counts)
    prev_x, prev_y = target.x, target.y
    w.step(20)
    assert target.action_counts == prev_actions
    assert (target.x, target.y) == (prev_x, prev_y)


def test_06_single_cycle_resource_consumption_lock():
    """6. Resources cannot be consumed more than once on the same tile in the same tick."""
    w = _make_world(seed=16, pop=10)
    w.env.reset_tick_locks()
    w.env.resources["food"][10, 10] = 8.0
    first = w.env.consume_resource("food", 10, 10, 2.0)
    second = w.env.consume_resource("food", 10, 10, 2.0)
    assert first == pytest.approx(2.0)
    assert second == 0.0


def test_07_and_08_learning_updates_vs_disabled_learning():
    """7 & 8. Enabled learning updates neural parameters; disabled learning leaves weights frozen."""
    w_learn = _make_world(seed=18, pop=16, learning=True)
    org_l = w_learn.living_organisms()[0]
    w_before = org_l.brain.fc_policy.weight.detach().clone()
    w_learn.step(30)
    # Trigger enough steps for learning updates
    assert any(o.brain.learning_updates > 0 for o in w_learn.organisms.values())

    w_frozen = _make_world(seed=18, pop=16, learning=False)
    org_f = w_frozen.living_organisms()[0]
    f_before = org_f.brain.fc_policy.weight.detach().clone()
    w_frozen.step(30)
    f_after = org_f.brain.fc_policy.weight.detach().clone()
    assert org_f.brain.learning_updates == 0
    assert np.allclose(f_before.numpy(), f_after.numpy())


def test_09_structures_obey_construction_constraints():
    """9. Structures obey terrain, support, and material inventory constraints."""
    w = _make_world(seed=19, pop=10)
    # Empty inventory must fail
    ok, reason = w.construction.validate_placement("wall", 5, 5, {"wood": 0.0, "stone": 0.0})
    assert not ok
    assert reason.startswith("insufficient_")

    # Roof without support or wall must fail even with resources
    ok_roof, reason_roof = w.construction.validate_placement("roof", 10, 10, {"wood": 10.0, "organic": 10.0})
    if w.terrain.biome[10, 10] not in (0, 1):
        assert not ok_roof
        assert reason_roof == "roof_requires_support_or_wall"


def test_10_and_11_relationships_and_knowledge_transmission():
    """10 & 11. Relationships remain consistent and social knowledge transmission is recorded."""
    w = _make_world(seed=20, pop=20)
    orgs = w.living_organisms()
    a, b = orgs[0], orgs[1]
    edge = w.relationships.record_interaction(a.organism_id, b.organism_id, "cooperate", tick=1)
    assert edge.interaction_count == 1
    assert edge.trust > 0.0
    # Same edge retrieved regardless of order
    assert w.relationships.get_edge(b.organism_id, a.organism_id) is edge

    # Communication transmission records vocabulary & transfer counts
    listeners = [(b.organism_id, b.lexicon, 0.8)]
    sym, _acc = w.comms.emit_and_receive(1, a.organism_id, a.lexicon, 1, listeners, w.rng)
    assert 0 <= sym < 8
    assert w.comms.total_signals == 1


def test_12_deterministic_reproducibility():
    """12. Same seed and configuration produce identical simulation states."""
    w1 = _make_world(seed=999, pop=25)
    w2 = _make_world(seed=999, pop=25)
    w1.step(20)
    w2.step(20)
    assert w1.tick == w2.tick == 20
    assert len(w1.living_organisms()) == len(w2.living_organisms())
    assert w1.total_births == w2.total_births
    assert w1.total_deaths == w2.total_deaths
    assert w1.metrics_history[-1]["avg_intelligence"] == w2.metrics_history[-1]["avg_intelligence"]


def test_13_snapshot_recovery_restores_exact_state():
    """13. Snapshot serialization & DB persistence restore exact simulation state."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_evolia.db"
        db = DatabaseManager(f"sqlite:///{db_path.as_posix()}")
        try:
            w = _make_world(seed=55, pop=24)
            w.step(15)
            blob = w.to_snapshot_blob()
            db.upsert_world(w.world_id, w.config.name, w.config.seed, w.config.width, w.config.height, w.config.preset, {})
            db.save_snapshot(
                snapshot_id="snap-test-15",
                world_id=w.world_id,
                tick=w.tick,
                generation_max=1,
                population=len(w.living_organisms()),
                species_count=len(w.taxonomy.species),
                genetic_diversity=0.1,
                avg_intelligence=0.2,
                metrics=w.metrics_history[-1],
                state_blob=blob,
            )
            loaded_blob = db.get_snapshot_blob("snap-test-15")
            assert loaded_blob is not None
            restored = SimulationWorld.from_snapshot_blob(loaded_blob)
            assert restored.tick == w.tick
            assert len(restored.organisms) == len(w.organisms)
            assert restored.total_births == w.total_births
        finally:
            db.close()


def test_14_and_15_ai_tools_and_analytics_match_underlying_state():
    """14 & 15. Read-only AI tools and analytics reflect exact simulation records without mutation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db = DatabaseManager(f"sqlite:///{(Path(tmpdir) / 'ai_test.db').as_posix()}")
        try:
            w = _make_world(seed=33, pop=30)
            w.step(25)
            tools = build_readonly_tools(w, db)

            pop_stats = tools["get_population_statistics"]({})
            assert pop_stats["living_count"] == len(w.living_organisms())
            assert pop_stats["total_births"] == w.total_births

            ws = tools["get_world_state"]({})
            assert ws["tick"] == 25
            assert ws["world_id"] == w.world_id

            # Analytics consistency with species & events
            ev_tree = tools["get_evolutionary_tree"]({})
            assert len(ev_tree["nodes"]) == len(w.taxonomy.species)
            evs = tools["retrieve_simulation_events"]({"limit": 500})
            assert len(evs["events"]) == len(w.events_log)
        finally:
            db.close()


def test_16_fastapi_observer_endpoints_and_god_mode_gate(tmp_path):
    """Verify FastAPI routes, observer mode enforcement, and God Mode 403 gate."""
    import evolia.main as m
    from evolia.simulation.manager import SimulationManager
    from evolia.ai.gemini_console import GeminiObservationService
    from evolia.simulation.god_mode import GeminiGodCommandService

    test_db = DatabaseManager(f"sqlite:///{(tmp_path / 'api_test.db').as_posix()}")
    orig_db, orig_mgr, orig_ai, orig_god, orig_unlock = m.db, m.sim_manager, m.ai_console, m.god_console, m.god_mode_unlocked
    m.db = test_db
    m.sim_manager = SimulationManager(test_db)
    m.ai_console = GeminiObservationService(test_db)
    m.god_console = GeminiGodCommandService(test_db)
    m.god_mode_unlocked = False
    try:
        with TestClient(m.app) as client:
            h = client.get("/api/health")
            assert h.status_code == 200
            assert h.json()["mode"] == "observer_mode"
            assert h.json()["god_mode_enabled"] is False

            gm = client.post("/api/god-mode/intervene", json={"action": "spawn_disaster"})
            assert gm.status_code == 403

            cur = client.get("/api/world/current")
            assert cur.status_code == 200
            data = cur.json()
            assert "terrain" in data and "frame" in data
            assert len(data["frame"]["organisms"]) > 0
            assert len(data["frame"].get("resource_items", [])) > 0
    finally:
        m.sim_manager.shutdown()
        test_db.close()
        m.db, m.sim_manager, m.ai_console, m.god_console, m.god_mode_unlocked = orig_db, orig_mgr, orig_ai, orig_god, orig_unlock


def test_17_god_mode_boon_bane_and_evolutionary_stages(tmp_path):
    """Verify explicit God Mode unlock, Boon/Bane actions, posture/brain overrides, and re-locking."""
    import evolia.main as m
    from evolia.simulation.manager import SimulationManager
    from evolia.ai.gemini_console import GeminiObservationService
    from evolia.simulation.god_mode import GeminiGodCommandService

    test_db = DatabaseManager(f"sqlite:///{(tmp_path / 'god_test.db').as_posix()}")
    orig_db, orig_mgr, orig_ai, orig_god, orig_unlock = m.db, m.sim_manager, m.ai_console, m.god_console, m.god_mode_unlocked
    m.db = test_db
    m.sim_manager = SimulationManager(test_db)
    m.ai_console = GeminiObservationService(test_db)
    m.god_console = GeminiGodCommandService(test_db)
    m.god_mode_unlocked = False
    try:
        with TestClient(m.app) as client:
            # Must unlock with confirm=True
            u = client.post("/api/god-mode/unlock", json={"unlocked": True, "confirm": True})
            assert u.status_code == 200
            assert u.json()["god_mode_enabled"] is True

            cur = client.get("/api/world/current").json()
            oid = cur["frame"]["organisms"][0]["id"]

            # Boon of Ascension -> advances evolutionary stage
            b = client.post("/api/god-mode/intervene", json={"action": "cast_boon", "payload": {"boon": "ascension", "organism_id": oid}})
            assert b.status_code == 200
            assert b.json()["result"]["affected_organisms"] == 1

            # Bane of Discord -> affects organism
            bn = client.post("/api/god-mode/intervene", json={"action": "cast_bane", "payload": {"bane": "discord", "organism_id": oid}})
            assert bn.status_code == 200

            # Direct posture / bone & brain control
            p = client.post("/api/god-mode/intervene", json={"action": "control_bones_and_posture", "payload": {"organism_id": oid, "evo_stage": 4, "bone_pose": {"arm_raise": 0.6}}})
            assert p.status_code == 200
            br = client.post("/api/god-mode/intervene", json={"action": "control_brain_and_mind", "payload": {"organism_id": oid, "forced_action": "construct"}})
            assert br.status_code == 200

            prof = client.get(f"/api/organisms/{oid}").json()
            assert prof["evo_stage"] == 4
            assert prof["evo_stage_label"] == "Sapient Builder"
            assert prof["forced_action"] == "construct"

            # God's Wrath abilities (meteor_strike & lightning_bolt) emit VFX and cause real impact
            wr = client.post("/api/god-mode/intervene", json={"action": "invoke_wrath", "payload": {"kind": "meteor_strike", "x": 20, "y": 20, "radius": 6}})
            assert wr.status_code == 200
            assert wr.json()["result"]["vfx"]["kind"] == "meteor_strike"
            assert len(wr.json()["frame"]["vfx"]) >= 1

            # Natural-language God text command works reliably with active zone context
            cmd = client.post(
                "/api/god-mode/command",
                json={
                    "command": "Plant a forest and uplift everyone in this zone to stage 4 upright humans",
                    "zone_x": 24,
                    "zone_y": 24,
                    "zone_radius": 9,
                },
            )
            assert cmd.status_code == 200
            cdata = cmd.json()
            assert len(cdata["actions_executed"]) >= 1
            assert cdata["frame"]["terrain_version"] >= 2

            # Compound multi-clause command: destroy land + people act out harmony simultaneously
            combo = client.post(
                "/api/god-mode/command",
                json={
                    "command": "Destroy the land in entirety blow, and the people must act out harmony at the same time",
                    "zone_x": 24,
                    "zone_y": 24,
                    "zone_radius": 9,
                },
            )
            assert combo.status_code == 200
            tools_used = {a["tool"] for a in combo.json()["actions_executed"]}
            assert "invoke_wrath" in tools_used
            assert "cast_boon" in tools_used

            # Build Sacred Temple Shrine, trigger worship prayer, and answer prayer
            tp = client.post("/api/god-mode/intervene", json={"action": "spawn_temple", "payload": {"x": 24, "y": 24}})
            assert tp.status_code == 200
            client.post("/api/god-mode/intervene", json={"action": "control_brain_and_mind", "payload": {"organism_id": oid, "forced_action": "worship"}})
            st = client.post("/api/simulation/step", json={"steps": 2}).json()
            prayers = st["frame"].get("prayers", [])
            assert len(prayers) >= 1
            ans = client.post(f"/api/prayers/{prayers[-1]['prayer_id']}/answer", json={"decision": "grant"})
            assert ans.status_code == 200

            # Lock back to Observer Mode
            lk = client.post("/api/god-mode/unlock", json={"unlocked": False, "confirm": True})
            assert lk.status_code == 200
            assert lk.json()["god_mode_enabled"] is False
            assert client.post("/api/god-mode/intervene", json={"action": "cast_boon", "payload": {"boon": "vitality"}}).status_code == 403
    finally:
        m.sim_manager.shutdown()
        test_db.close()
        m.db, m.sim_manager, m.ai_console, m.god_console, m.god_mode_unlocked = orig_db, orig_mgr, orig_ai, orig_god, orig_unlock
