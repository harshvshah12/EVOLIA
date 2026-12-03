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
    ExperimentResultRow,
    ExperimentRow,
    GenomeRow,
    InventionRow,
    MemoryRow,
    OrganismRow,
    RelationshipRow,
    SchemaMigration,
    SimulationSessionRow,
    SpeciesRow,
    StructureRow,
    WorldRow,
    WorldSnapshotRow,
)

SCHEMA_VERSION = "001_initial_16_tables"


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

            # Keep only the 10 most recent full state_blobs per world so DB never bloats
            recent_ids = [
                r[0]
                for r in db.query(WorldSnapshotRow.snapshot_id)
                .filter(WorldSnapshotRow.world_id == world_id)
                .order_by(WorldSnapshotRow.tick.desc())
                .limit(10)
                .all()
            ]
            if len(recent_ids) == 10:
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
