"""Database Engine, Versioned Schema Migrations, and Persistence Helpers."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from ..config import CONFIG
from .models import (
    Base,
    BrainConfigRow,
    CommunityMemberRow,
    CommunityRow,
    EventRow,
    ExperimentEventRow,
    ExperimentMetricRow,
    ExperimentResultRow,
    ExperimentRow,
    ExperimentRunRow,
    GenomeRow,
    InventionRow,
    MemoryRow,
    OrganismRow,
    OrganismStateSnapshotRow,
    RelationshipRow,
    ResearchFindingRow,
    ResearchPaperRow,
    SchemaMigration,
    SimulationSessionRow,
    SpeciesRow,
    StatisticalAnalysisRow,
    StructureRow,
    WorldRow,
    WorldSnapshotRow,
    utcnow,
)

SCHEMA_VERSION = "002_prd_observatory_tables"


class DatabaseManager:
    def __init__(self, database_url: Optional[str] = None) -> None:
        url = database_url or CONFIG.database_url
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine = create_engine(url, connect_args=connect_args, future=True)
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False, future=True)
        self.run_migrations()

    def run_migrations(self) -> None:
        Base.metadata.create_all(self.engine)
        with self.SessionLocal() as db:
            existing = db.get(SchemaMigration, SCHEMA_VERSION)
            if existing is None:
                db.add(
                    SchemaMigration(
                        version=SCHEMA_VERSION,
                        description="Create all 16 EVOLIA tables (worlds, snapshots, organisms, species, genomes, brains, memories, relationships, structures, inventions, communities, members, events, experiments, experiment_results, sessions)",
                    )
                )
                db.commit()

    def get_session(self) -> Session:
        return self.SessionLocal()

    def close(self) -> None:
        self.engine.dispose()

    def upsert_world(self, world_id: str, name: str, seed: int, width: int, height: int, preset: str, config: Dict[str, Any]) -> None:
        with self.SessionLocal() as db:
            row = db.get(WorldRow, world_id)
            if row is None:
                row = WorldRow(
                    world_id=world_id,
                    name=name,
                    seed=seed,
                    width=width,
                    height=height,
                    preset=preset,
                    config_json=json.dumps(config),
                )
                db.add(row)
            else:
                row.name = name
                row.config_json = json.dumps(config)
            db.commit()

    def save_snapshot(
        self,
        snapshot_id: str,
        world_id: str,
        tick: int,
        generation_max: int,
        population: int,
        species_count: int,
        genetic_diversity: float,
        avg_intelligence: float,
        metrics: Dict[str, Any],
        state_blob: str,
    ) -> None:
        with self.SessionLocal() as db:
            row = WorldSnapshotRow(
                snapshot_id=snapshot_id,
                world_id=world_id,
                tick=tick,
                generation_max=generation_max,
                population=population,
                species_count=species_count,
                genetic_diversity=genetic_diversity,
                avg_intelligence=avg_intelligence,
                metrics_json=json.dumps(metrics),
                state_blob=state_blob,
            )
            db.merge(row)
            db.commit()

            # Keep only the 5 most recent full state_blobs per world so DB stays tiny
            recent_ids = [
                r[0]
                for r in db.query(WorldSnapshotRow.snapshot_id)
                .filter(WorldSnapshotRow.world_id == world_id)
                .order_by(WorldSnapshotRow.tick.desc())
                .limit(5)
                .all()
            ]
            if len(recent_ids) == 5:
                db.query(WorldSnapshotRow).filter(
                    WorldSnapshotRow.world_id == world_id,
                    ~WorldSnapshotRow.snapshot_id.in_(recent_ids),
                    WorldSnapshotRow.state_blob != "",
                ).update({"state_blob": ""}, synchronize_session=False)
                db.commit()

    def sync_simulation_entities(
        self,
        world_id: str,
        tick: int,
        species_list: List[Dict[str, Any]],
        organisms_list: List[Any],
        relationships_list: List[Dict[str, Any]],
        structures_list: List[Dict[str, Any]],
        inventions_list: List[Dict[str, Any]],
        communities_list: List[Dict[str, Any]],
        new_events: List[Dict[str, Any]],
    ) -> None:
        """Persist periodic state summary and important events without per-tick DB thrashing."""
        with self.SessionLocal() as db:
            for sp in species_list:
                db.merge(
                    SpeciesRow(
                        species_id=sp["species_id"],
                        world_id=world_id,
                        name=sp["name"],
                        color_hex=sp["color_hex"],
                        parent_species_id=sp["parent_species_id"],
                        founder_organism_id=sp["founder_organism_id"],
                        origin_tick=sp["origin_tick"],
                        extinct_tick=sp["extinct_tick"],
                        peak_population=sp["peak_population"],
                        total_births=sp["total_births"],
                        total_deaths=sp["total_deaths"],
                        morphology_shape=sp["morphology_shape"],
                    )
                )

            for org in organisms_list:
                db.merge(
                    OrganismRow(
                        organism_id=org.organism_id,
                        world_id=world_id,
                        species_id=org.species_id,
                        parent_a_id=org.parent_a_id,
                        parent_b_id=org.parent_b_id,
                        generation=org.generation,
                        birth_tick=org.birth_tick,
                        death_tick=org.death_tick,
                        alive=org.alive,
                        x=float(org.x),
                        y=float(org.y),
                        energy=float(org.energy),
                        health=float(org.health),
                        age=org.age,
                        offspring_count=org.offspring_count,
                        intelligence_score=float(org.intelligence_score),
                        fitness_score=float(org.fitness_score),
                        emotions_json=json.dumps(org.emotions.to_dict()),
                        inventory_json=json.dumps(org.inventory),
                        skills_json=json.dumps(org.skills),
                        role=org.role,
                    )
                )
                db.merge(
                    GenomeRow(
                        genome_id=f"gen-{org.organism_id}",
                        organism_id=org.organism_id,
                        world_id=world_id,
                        signature_hash=org.genome.signature_hash(),
                        generation=org.genome.generation,
                        mutation_count=org.genome.mutation_count,
                        genes_json=json.dumps(org.genome.genes),
                    )
                )
                b_sum = org.brain.architecture_summary()
                db.merge(
                    BrainConfigRow(
                        brain_id=f"brn-{org.organism_id}",
                        organism_id=org.organism_id,
                        world_id=world_id,
                        input_dim=b_sum["input_dim"],
                        hidden_neurons=b_sum["hidden_neurons"],
                        output_actions=b_sum["output_actions"],
                        active_connections=b_sum["active_connections"],
                        learning_rate=b_sum["learning_rate"],
                        learning_updates=b_sum["learning_updates"],
                        avg_reward=b_sum["avg_reward"],
                        topology_mutations=b_sum["topology_mutations"],
                    )
                )
                db.merge(
                    MemoryRow(
                        memory_id=f"mem-{org.organism_id}",
                        organism_id=org.organism_id,
                        world_id=world_id,
                        memory_type="composite",
                        tick=tick,
                        importance=1.0,
                        summary_json=json.dumps(org.memory.summarize()),
                    )
                )

            for rel in relationships_list[:200]:
                rid = f"{world_id}:{rel['org_a']}:{rel['org_b']}"
                db.merge(
                    RelationshipRow(
                        relationship_id=rid,
                        world_id=world_id,
                        org_a_id=rel["org_a"],
                        org_b_id=rel["org_b"],
                        familiarity=rel["familiarity"],
                        trust=rel["trust"],
                        cooperation=rel["cooperation"],
                        conflict=rel["conflict"],
                        attachment=rel["attachment"],
                        interaction_count=rel["interaction_count"],
                        last_tick=rel["last_tick"],
                    )
                )

            for st in structures_list:
                db.merge(
                    StructureRow(
                        structure_id=st["structure_id"],
                        world_id=world_id,
                        invention_id=st["invention_id"],
                        kind=st["kind"],
                        components_json=json.dumps(st["components"]),
                        x=st["x"],
                        y=st["y"],
                        builder_id=st["builder_id"],
                        community_id=st["community_id"],
                        durability=st["durability"],
                        created_tick=st["created_tick"],
                    )
                )

            for inv in inventions_list:
                db.merge(
                    InventionRow(
                        invention_id=inv["invention_id"],
                        world_id=world_id,
                        name=inv["name"],
                        creator_organism_id=inv["creator_organism_id"],
                        creator_species_id=inv["creator_species_id"],
                        generation_discovered=inv["generation_discovered"],
                        tick_discovered=inv["tick_discovered"],
                        components_json=json.dumps(inv["components"]),
                        materials_json=json.dumps(inv["materials_used"]),
                        original_problem=inv["original_problem"],
                        novelty_score=inv["novelty_score"],
                        utility_score=inv["utility_score"],
                        efficiency_score=inv["efficiency_score"],
                        adoption_count=inv["adoption_count"],
                        improvements_count=inv["improvements_count"],
                    )
                )

            for com in communities_list:
                db.merge(
                    CommunityRow(
                        community_id=com["community_id"],
                        world_id=world_id,
                        name=com["name"],
                        center_x=com["center_x"],
                        center_y=com["center_y"],
                        founded_tick=com["founded_tick"],
                        member_count=com["member_count"],
                        structure_count=com["structure_count"],
                        trade_volume=com["trade_volume"],
                        cohesion_score=com["cohesion_score"],
                        is_active=com["is_active"],
                        metadata_json=json.dumps(com),
                    )
                )
                for mid in com.get("member_ids", []):
                    db.merge(
                        CommunityMemberRow(
                            id=f"{com['community_id']}:{mid}",
                            world_id=world_id,
                            community_id=com["community_id"],
                            organism_id=mid,
                            role="member",
                            joined_tick=com["founded_tick"],
                            active=com["is_active"],
                        )
                    )

            for ev in new_events:
                db.merge(
                    EventRow(
                        event_id=ev["event_id"],
                        world_id=world_id,
                        tick=ev["tick"],
                        event_type=ev["event_type"],
                        subject_id=ev.get("subject_id"),
                        summary=ev["summary"],
                        payload_json=json.dumps(ev.get("payload", {})),
                    )
                )

            db.merge(
                SimulationSessionRow(
                    session_id=f"sess-{world_id}",
                    world_id=world_id,
                    status="active",
                    last_tick=tick,
                )
            )
            db.commit()

    def list_worlds(self) -> List[Dict[str, Any]]:
        with self.SessionLocal() as db:
            rows = db.query(WorldRow).order_by(WorldRow.updated_at.desc()).all()
            return [
                {
                    "world_id": r.world_id,
                    "name": r.name,
                    "seed": r.seed,
                    "width": r.width,
                    "height": r.height,
                    "preset": r.preset,
                    "config": json.loads(r.config_json),
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                    "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                }
                for r in rows
            ]

    def list_snapshots(self, world_id: str) -> List[Dict[str, Any]]:
        with self.SessionLocal() as db:
            rows = (
                db.query(
                    WorldSnapshotRow.snapshot_id,
                    WorldSnapshotRow.world_id,
                    WorldSnapshotRow.tick,
                    WorldSnapshotRow.generation_max,
                    WorldSnapshotRow.population,
                    WorldSnapshotRow.species_count,
                    WorldSnapshotRow.genetic_diversity,
                    WorldSnapshotRow.avg_intelligence,
                    WorldSnapshotRow.metrics_json,
                    WorldSnapshotRow.created_at,
                    WorldSnapshotRow.state_blob != "",
                )
                .filter(WorldSnapshotRow.world_id == world_id)
                .order_by(WorldSnapshotRow.tick.asc())
                .all()
            )
            return [
                {
                    "snapshot_id": r[0],
                    "world_id": r[1],
                    "tick": r[2],
                    "generation_max": r[3],
                    "population": r[4],
                    "species_count": r[5],
                    "genetic_diversity": r[6],
                    "avg_intelligence": r[7],
                    "metrics": json.loads(r[8]),
                    "created_at": r[9].isoformat() if r[9] else None,
                    "restorable": bool(r[10]),
                }
                for r in rows
            ]

    def get_snapshot_blob(self, snapshot_id: str) -> Optional[str]:
        with self.SessionLocal() as db:
            row = db.get(WorldSnapshotRow, snapshot_id)
            return row.state_blob if row else None

    def save_experiment(
        self,
        experiment_id: str,
        name: str,
        hypothesis: str,
        config: Dict[str, Any],
        results: List[Dict[str, Any]],
    ) -> None:
        with self.SessionLocal() as db:
            db.merge(
                ExperimentRow(
                    experiment_id=experiment_id,
                    name=name,
                    hypothesis=hypothesis,
                    config_json=json.dumps(config),
                    status="completed",
                )
            )
            for res in results:
                db.merge(
                    ExperimentResultRow(
                        result_id=res["result_id"],
                        experiment_id=experiment_id,
                        variant_name=res["variant_name"],
                        seed=res["seed"],
                        ticks_run=res["ticks_run"],
                        metrics_json=json.dumps(res["metrics"]),
                    )
                )
            db.commit()

    def list_experiments(self) -> List[Dict[str, Any]]:
        with self.SessionLocal() as db:
            exps = db.query(ExperimentRow).order_by(ExperimentRow.created_at.desc()).all()
            out = []
            for e in exps:
                res_rows = db.query(ExperimentResultRow).filter(ExperimentResultRow.experiment_id == e.experiment_id).all()
                out.append(
                    {
                        "experiment_id": e.experiment_id,
                        "name": e.name,
                        "hypothesis": e.hypothesis,
                        "config": json.loads(e.config_json),
                        "status": e.status,
                        "created_at": e.created_at.isoformat() if e.created_at else None,
                        "results": [
                            {
                                "result_id": r.result_id,
                                "variant_name": r.variant_name,
                                "seed": r.seed,
                                "ticks_run": r.ticks_run,
                                "metrics": json.loads(r.metrics_json),
                            }
                            for r in res_rows
                        ],
                    }
                )
            return out

    # ------------------------------------------------------------------
    # PRD v1.0 Research Observatory Persistence Helpers
    # ------------------------------------------------------------------

    def upsert_research_run(
        self,
        run_id: str,
        experiment_key: str,
        experiment_title: str,
        group_name: str,
        seed: int,
        status: str,
        progress: float,
        ticks_total: int,
        ticks_completed: int,
        config: Dict[str, Any],
        summary: Dict[str, Any] | None = None,
        completed: bool = False,
    ) -> None:
        with self.SessionLocal() as db:
            row = db.get(ExperimentRunRow, run_id)
            if row is None:
                row = ExperimentRunRow(
                    run_id=run_id,
                    experiment_key=experiment_key,
                    experiment_title=experiment_title,
                    group_name=group_name,
                    seed=seed,
                    status=status,
                    progress=progress,
                    ticks_total=ticks_total,
                    ticks_completed=ticks_completed,
                    config_json=json.dumps(config),
                    summary_json=json.dumps(summary or {}),
                    completed_at=utcnow() if completed else None,
                )
                db.add(row)
            else:
                row.status = status
                row.progress = float(progress)
                row.ticks_completed = int(ticks_completed)
                row.summary_json = json.dumps(summary or {})
                if completed:
                    row.completed_at = utcnow()
            db.commit()

    def save_research_metrics_batch(self, rows: List[Dict[str, Any]]) -> None:
        if not rows:
            return
        with self.SessionLocal() as db:
            for m in rows:
                db.merge(
                    ExperimentMetricRow(
                        metric_id=m["metric_id"],
                        run_id=m["run_id"],
                        experiment_key=m["experiment_key"],
                        group_name=m["group_name"],
                        tick=int(m["tick"]),
                        metrics_json=json.dumps(m["metrics"]),
                    )
                )
            db.commit()

    def save_organism_state_snapshots(self, snaps: List[Dict[str, Any]]) -> None:
        if not snaps:
            return
        with self.SessionLocal() as db:
            for s in snaps:
                db.merge(
                    OrganismStateSnapshotRow(
                        snap_id=s["snap_id"],
                        run_id=s["run_id"],
                        organism_id=s["organism_id"],
                        tick=int(s["tick"]),
                        actual_state_json=json.dumps(s["actual_state"]),
                        perceived_state_json=json.dumps(s["perceived_state"]),
                        emotion_vad_json=json.dumps(s["emotion_vad"]),
                        metacog_json=json.dumps(s["metacog"]),
                    )
                )
            db.commit()

    def list_research_runs(self, experiment_key: str | None = None, limit: int = 80) -> List[Dict[str, Any]]:
        with self.SessionLocal() as db:
            q = db.query(ExperimentRunRow)
            if experiment_key:
                q = q.filter(ExperimentRunRow.experiment_key == experiment_key)
            rows = q.order_by(ExperimentRunRow.started_at.desc()).limit(limit).all()
            return [
                {
                    "run_id": r.run_id,
                    "experiment_key": r.experiment_key,
                    "experiment_title": r.experiment_title,
                    "group_name": r.group_name,
                    "seed": r.seed,
                    "status": r.status,
                    "progress": round(float(r.progress), 3),
                    "ticks_total": r.ticks_total,
                    "ticks_completed": r.ticks_completed,
                    "config": json.loads(r.config_json),
                    "summary": json.loads(r.summary_json or "{}"),
                    "started_at": r.started_at.isoformat() if r.started_at else None,
                    "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                }
                for r in rows
            ]

    def cleanup_stale_runs(self, remove_failed: bool = False) -> int:
        """Remove orphaned queued/running run rows left behind by restarts while preserving failed run audit records by default."""
        statuses = ["queued", "running"] + (["failed"] if remove_failed else [])
        with self.SessionLocal() as db:
            stale_ids = [r.run_id for r in db.query(ExperimentRunRow.run_id).filter(ExperimentRunRow.status.in_(statuses)).all()]
            if not stale_ids:
                return 0
            db.query(ExperimentMetricRow).filter(ExperimentMetricRow.run_id.in_(stale_ids)).delete(synchronize_session=False)
            db.query(OrganismStateSnapshotRow).filter(OrganismStateSnapshotRow.run_id.in_(stale_ids)).delete(synchronize_session=False)
            db.query(ExperimentEventRow).filter(ExperimentEventRow.run_id.in_(stale_ids)).delete(synchronize_session=False)
            deleted = db.query(ExperimentRunRow).filter(ExperimentRunRow.run_id.in_(stale_ids)).delete(synchronize_session=False)
            db.commit()
            return int(deleted)

    def get_run_detail(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self.SessionLocal() as db:
            r = db.get(ExperimentRunRow, run_id)
            if r is None:
                return None
            metrics = (
                db.query(ExperimentMetricRow)
                .filter(ExperimentMetricRow.run_id == run_id)
                .order_by(ExperimentMetricRow.tick.asc())
                .all()
            )
            snaps = (
                db.query(OrganismStateSnapshotRow)
                .filter(OrganismStateSnapshotRow.run_id == run_id)
                .order_by(OrganismStateSnapshotRow.tick.asc())
                .limit(200)
                .all()
            )
            return {
                "run_id": r.run_id,
                "experiment_key": r.experiment_key,
                "experiment_title": r.experiment_title,
                "group_name": r.group_name,
                "seed": r.seed,
                "status": r.status,
                "progress": round(float(r.progress), 3),
                "ticks_total": r.ticks_total,
                "ticks_completed": r.ticks_completed,
                "config": json.loads(r.config_json),
                "summary": json.loads(r.summary_json or "{}"),
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                "trajectory": [{"tick": m.tick, "group": m.group_name, **json.loads(m.metrics_json)} for m in metrics],
                "organism_snapshots": [
                    {
                        "organism_id": s.organism_id,
                        "tick": s.tick,
                        "actual_state": json.loads(s.actual_state_json),
                        "perceived_state": json.loads(s.perceived_state_json),
                        "emotion_vad": json.loads(s.emotion_vad_json),
                        "metacog": json.loads(s.metacog_json),
                    }
                    for s in snaps
                ],
            }

    def save_research_finding(self, finding: Dict[str, Any]) -> None:
        with self.SessionLocal() as db:
            db.merge(
                ResearchFindingRow(
                    finding_id=finding["finding_id"],
                    title=finding["title"],
                    status=finding["status"],
                    domain=finding["domain"],
                    hypothesis=finding["hypothesis"],
                    effect_size=finding.get("effect_size"),
                    p_value=finding.get("p_value"),
                    confidence=finding.get("confidence", "low"),
                    evidence_runs_json=json.dumps(finding.get("evidence_runs", [])),
                    source_experiments_json=json.dumps(finding.get("source_experiments", [])),
                    limitations=finding.get("limitations", ""),
                )
            )
            db.commit()

    def list_research_findings(self) -> List[Dict[str, Any]]:
        with self.SessionLocal() as db:
            rows = db.query(ResearchFindingRow).order_by(ResearchFindingRow.created_at.desc()).all()
            return [
                {
                    "finding_id": r.finding_id,
                    "title": r.title,
                    "status": r.status,
                    "domain": r.domain,
                    "hypothesis": r.hypothesis,
                    "effect_size": r.effect_size,
                    "p_value": r.p_value,
                    "confidence": r.confidence,
                    "evidence_runs": json.loads(r.evidence_runs_json or "[]"),
                    "source_experiments": json.loads(r.source_experiments_json or "[]"),
                    "limitations": r.limitations,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]

    def save_research_paper(self, paper: Dict[str, Any]) -> None:
        with self.SessionLocal() as db:
            db.merge(
                ResearchPaperRow(
                    paper_id=paper["paper_id"],
                    title=paper["title"],
                    status=paper.get("status", "draft"),
                    completeness_score=float(paper.get("completeness_score", 0.0)),
                    selected_experiments_json=json.dumps(paper.get("selected_experiments", [])),
                    selected_runs_json=json.dumps(paper.get("selected_runs", [])),
                    sections_json=json.dumps(paper.get("sections", [])),
                    quality_checks_json=json.dumps(paper.get("quality_checks", {})),
                    citations_json=json.dumps(paper.get("citations", [])),
                )
            )
            db.commit()

    def list_research_papers(self, limit: int = 8) -> List[Dict[str, Any]]:
        """List recent papers; keep full PNG media on latest draft [0] and strip heavy blobs from older drafts."""
        with self.SessionLocal() as db:
            rows = (
                db.query(ResearchPaperRow)
                .order_by(ResearchPaperRow.updated_at.desc())
                .limit(limit)
                .all()
            )
            papers: List[Dict[str, Any]] = []
            for idx, r in enumerate(rows):
                qc = json.loads(r.quality_checks_json or "{}")
                # Strip duplicate/heavy PNG blobs from historical drafts so GET /papers stays < 2MB on 512MB containers
                if isinstance(qc.get("equations"), list):
                    qc["equations"] = [{k: v for k, v in eq.items() if k != "png_b64"} for eq in qc["equations"]]
                if idx > 0 and isinstance(qc.get("figures"), list):
                    qc["figures"] = [{k: v for k, v in fig.items() if k != "png_b64"} for fig in qc["figures"]]
                papers.append(
                    {
                        "paper_id": r.paper_id,
                        "title": r.title,
                        "status": r.status,
                        "completeness_score": round(float(r.completeness_score), 3),
                        "selected_experiments": json.loads(r.selected_experiments_json or "[]"),
                        "selected_runs": json.loads(r.selected_runs_json or "[]"),
                        "sections": json.loads(r.sections_json or "[]") if idx == 0 else [],
                        "quality_checks": qc,
                        "citations": json.loads(r.citations_json or "[]") if idx == 0 else [],
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                    }
                )
            return papers

    def get_research_paper(self, paper_id: str) -> Optional[Dict[str, Any]]:
        with self.SessionLocal() as db:
            r = db.get(ResearchPaperRow, paper_id)
            if r is None:
                return None
            return {
                "paper_id": r.paper_id,
                "title": r.title,
                "status": r.status,
                "completeness_score": round(float(r.completeness_score), 3),
                "selected_experiments": json.loads(r.selected_experiments_json or "[]"),
                "selected_runs": json.loads(r.selected_runs_json or "[]"),
                "sections": json.loads(r.sections_json or "[]"),
                "quality_checks": json.loads(r.quality_checks_json or "{}"),
                "citations": json.loads(r.citations_json or "[]"),
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
