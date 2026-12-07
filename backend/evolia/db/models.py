"""SQLAlchemy Relational Schema (16 Required EVOLIA Tables + Schema Migrations)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class SchemaMigration(Base):
    __tablename__ = "schema_migrations"
    version = Column(String(32), primary_key=True)
    applied_at = Column(DateTime(timezone=True), default=utcnow)
    description = Column(String(256), nullable=False)


class WorldRow(Base):
    __tablename__ = "worlds"
    world_id = Column(String(64), primary_key=True)
    name = Column(String(128), nullable=False)
    seed = Column(Integer, nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    preset = Column(String(64), nullable=False)
    config_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WorldSnapshotRow(Base):
    __tablename__ = "world_snapshots"
    snapshot_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    tick = Column(Integer, index=True, nullable=False)
    generation_max = Column(Integer, nullable=False, default=0)
    population = Column(Integer, nullable=False, default=0)
    species_count = Column(Integer, nullable=False, default=0)
    genetic_diversity = Column(Float, nullable=False, default=0.0)
    avg_intelligence = Column(Float, nullable=False, default=0.0)
    metrics_json = Column(Text, nullable=False)
    state_blob = Column(Text, nullable=False)  # Serialized deterministic snapshot for replay/resume
    created_at = Column(DateTime(timezone=True), default=utcnow)


class SpeciesRow(Base):
    __tablename__ = "species"
    species_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    name = Column(String(128), nullable=False)
    color_hex = Column(String(16), nullable=False)
    parent_species_id = Column(String(64), nullable=True)
    founder_organism_id = Column(String(64), nullable=True)
    origin_tick = Column(Integer, nullable=False)
    extinct_tick = Column(Integer, nullable=True)
    peak_population = Column(Integer, default=1)
    total_births = Column(Integer, default=1)
    total_deaths = Column(Integer, default=0)
    morphology_shape = Column(String(32), default="hex")


class OrganismRow(Base):
    __tablename__ = "organisms"
    organism_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    species_id = Column(String(64), ForeignKey("species.species_id"), index=True, nullable=False)
    parent_a_id = Column(String(64), nullable=True)
    parent_b_id = Column(String(64), nullable=True)
    generation = Column(Integer, nullable=False, default=0)
    birth_tick = Column(Integer, nullable=False)
    death_tick = Column(Integer, nullable=True)
    alive = Column(Boolean, default=True, index=True)
    x = Column(Float, nullable=False)
    y = Column(Float, nullable=False)
    energy = Column(Float, nullable=False)
    health = Column(Float, nullable=False)
    age = Column(Integer, nullable=False, default=0)
    offspring_count = Column(Integer, nullable=False, default=0)
    intelligence_score = Column(Float, nullable=False, default=0.0)
    fitness_score = Column(Float, nullable=False, default=0.0)
    emotions_json = Column(Text, nullable=False)
    inventory_json = Column(Text, nullable=False)
    skills_json = Column(Text, nullable=False)
    role = Column(String(64), default="generalist")


class GenomeRow(Base):
    __tablename__ = "genomes"
    genome_id = Column(String(64), primary_key=True)
    organism_id = Column(String(64), ForeignKey("organisms.organism_id"), index=True, nullable=False)
    world_id = Column(String(64), index=True, nullable=False)
    signature_hash = Column(String(32), nullable=False)
    generation = Column(Integer, nullable=False)
    mutation_count = Column(Integer, nullable=False, default=0)
    genes_json = Column(Text, nullable=False)


class BrainConfigRow(Base):
    __tablename__ = "brain_configs"
    brain_id = Column(String(64), primary_key=True)
    organism_id = Column(String(64), ForeignKey("organisms.organism_id"), index=True, nullable=False)
    world_id = Column(String(64), index=True, nullable=False)
    input_dim = Column(Integer, nullable=False)
    hidden_neurons = Column(Integer, nullable=False)
    output_actions = Column(Integer, nullable=False)
    active_connections = Column(Integer, nullable=False)
    learning_rate = Column(Float, nullable=False)
    learning_updates = Column(Integer, default=0)
    avg_reward = Column(Float, default=0.0)
    topology_mutations = Column(Integer, default=0)


class MemoryRow(Base):
    __tablename__ = "memories"
    memory_id = Column(String(64), primary_key=True)
    organism_id = Column(String(64), ForeignKey("organisms.organism_id"), index=True, nullable=False)
    world_id = Column(String(64), index=True, nullable=False)
    memory_type = Column(String(32), nullable=False)  # working, episodic, semantic, spatial, social
    tick = Column(Integer, nullable=False)
    importance = Column(Float, default=0.5)
    summary_json = Column(Text, nullable=False)


class RelationshipRow(Base):
    __tablename__ = "relationships"
    relationship_id = Column(String(96), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    org_a_id = Column(String(64), index=True, nullable=False)
    org_b_id = Column(String(64), index=True, nullable=False)
    familiarity = Column(Float, default=0.0)
    trust = Column(Float, default=0.0)
    cooperation = Column(Float, default=0.0)
    conflict = Column(Float, default=0.0)
    attachment = Column(Float, default=0.0)
    interaction_count = Column(Integer, default=0)
    last_tick = Column(Integer, default=0)


class StructureRow(Base):
    __tablename__ = "structures"
    structure_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    invention_id = Column(String(64), nullable=True)
    kind = Column(String(64), nullable=False)
    components_json = Column(Text, nullable=False)
    x = Column(Integer, nullable=False)
    y = Column(Integer, nullable=False)
    builder_id = Column(String(64), nullable=False)
    community_id = Column(String(64), nullable=True)
    durability = Column(Float, default=1.0)
    created_tick = Column(Integer, default=0)


class InventionRow(Base):
    __tablename__ = "inventions"
    invention_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    name = Column(String(128), nullable=False)
    creator_organism_id = Column(String(64), nullable=False)
    creator_species_id = Column(String(64), nullable=False)
    generation_discovered = Column(Integer, nullable=False)
    tick_discovered = Column(Integer, nullable=False)
    components_json = Column(Text, nullable=False)
    materials_json = Column(Text, nullable=False)
    original_problem = Column(String(128), nullable=False)
    novelty_score = Column(Float, default=0.5)
    utility_score = Column(Float, default=0.5)
    efficiency_score = Column(Float, default=0.5)
    adoption_count = Column(Integer, default=1)
    improvements_count = Column(Integer, default=0)


class CommunityRow(Base):
    __tablename__ = "communities"
    community_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    name = Column(String(128), nullable=False)
    center_x = Column(Float, nullable=False)
    center_y = Column(Float, nullable=False)
    founded_tick = Column(Integer, nullable=False)
    member_count = Column(Integer, default=0)
    structure_count = Column(Integer, default=0)
    trade_volume = Column(Float, default=0.0)
    cohesion_score = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)
    metadata_json = Column(Text, nullable=False)


class CommunityMemberRow(Base):
    __tablename__ = "community_members"
    id = Column(String(128), primary_key=True)
    world_id = Column(String(64), index=True, nullable=False)
    community_id = Column(String(64), ForeignKey("communities.community_id"), index=True, nullable=False)
    organism_id = Column(String(64), ForeignKey("organisms.organism_id"), index=True, nullable=False)
    role = Column(String(64), default="generalist")
    joined_tick = Column(Integer, nullable=False)
    active = Column(Boolean, default=True)


class EventRow(Base):
    __tablename__ = "events"
    event_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    tick = Column(Integer, index=True, nullable=False)
    event_type = Column(String(64), index=True, nullable=False)
    subject_id = Column(String(64), nullable=True)
    summary = Column(Text, nullable=False)
    payload_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ExperimentRow(Base):
    __tablename__ = "experiments"
    experiment_id = Column(String(64), primary_key=True)
    name = Column(String(128), nullable=False)
    hypothesis = Column(Text, nullable=False)
    config_json = Column(Text, nullable=False)
    status = Column(String(32), default="completed")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ExperimentResultRow(Base):
    __tablename__ = "experiment_results"
    result_id = Column(String(64), primary_key=True)
    experiment_id = Column(String(64), ForeignKey("experiments.experiment_id"), index=True, nullable=False)
    variant_name = Column(String(64), nullable=False)
    seed = Column(Integer, nullable=False)
    ticks_run = Column(Integer, nullable=False)
    metrics_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class SimulationSessionRow(Base):
    __tablename__ = "simulation_sessions"
    session_id = Column(String(64), primary_key=True)
    world_id = Column(String(64), ForeignKey("worlds.world_id"), index=True, nullable=False)
    status = Column(String(32), default="running")  # running, paused, stopped
    last_tick = Column(Integer, default=0)
    ticks_per_second = Column(Float, default=5.0)
    started_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# ---------------------------------------------------------------------------
# PRD v1.0 Research Observatory, Statistical Analysis & Scientific Reporting
# ---------------------------------------------------------------------------

class ExperimentRunRow(Base):
    __tablename__ = "research_runs"
    run_id = Column(String(64), primary_key=True)
    experiment_key = Column(String(64), index=True, nullable=False)
    experiment_title = Column(String(200), nullable=False)
    group_name = Column(String(64), nullable=False)
    seed = Column(Integer, nullable=False)
    status = Column(String(32), default="queued", index=True)  # queued | running | completed | failed | cancelled
    progress = Column(Float, default=0.0)
    ticks_total = Column(Integer, nullable=False)
    ticks_completed = Column(Integer, default=0)
    config_json = Column(Text, nullable=False)
    summary_json = Column(Text, nullable=False, default="{}")
    started_at = Column(DateTime(timezone=True), default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class ExperimentMetricRow(Base):
    __tablename__ = "research_metrics"
    metric_id = Column(String(96), primary_key=True)
    run_id = Column(String(64), ForeignKey("research_runs.run_id"), index=True, nullable=False)
    experiment_key = Column(String(64), index=True, nullable=False)
    group_name = Column(String(64), nullable=False)
    tick = Column(Integer, index=True, nullable=False)
    metrics_json = Column(Text, nullable=False)


class ExperimentEventRow(Base):
    __tablename__ = "research_events"
    event_id = Column(String(64), primary_key=True)
    run_id = Column(String(64), ForeignKey("research_runs.run_id"), index=True, nullable=False)
    tick = Column(Integer, nullable=False)
    event_type = Column(String(64), nullable=False)
    organism_id = Column(String(64), nullable=True)
    description = Column(Text, nullable=False)
    payload_json = Column(Text, nullable=False, default="{}")


class OrganismStateSnapshotRow(Base):
    __tablename__ = "organism_state_snapshots"
    snap_id = Column(String(96), primary_key=True)
    run_id = Column(String(64), ForeignKey("research_runs.run_id"), index=True, nullable=False)
    organism_id = Column(String(64), index=True, nullable=False)
    tick = Column(Integer, nullable=False)
    actual_state_json = Column(Text, nullable=False)
    perceived_state_json = Column(Text, nullable=False)
    emotion_vad_json = Column(Text, nullable=False)
    metacog_json = Column(Text, nullable=False)


class StatisticalAnalysisRow(Base):
    __tablename__ = "statistical_analyses"
    analysis_id = Column(String(64), primary_key=True)
    experiment_key = Column(String(64), index=True, nullable=False)
    analysis_type = Column(String(64), nullable=False)
    comparison_name = Column(String(160), nullable=False)
    metrics_json = Column(Text, nullable=False)
    summary_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ResearchFindingRow(Base):
    __tablename__ = "research_findings"
    finding_id = Column(String(64), primary_key=True)
    title = Column(String(200), nullable=False)
    status = Column(String(48), nullable=False)  # Observation | Exploratory finding | Hypothesis | Validated finding | Replicated finding | Inconclusive | Unsupported
    domain = Column(String(64), nullable=False)
    hypothesis = Column(Text, nullable=False)
    effect_size = Column(Float, nullable=True)
    p_value = Column(Float, nullable=True)
    confidence = Column(String(32), default="low")
    evidence_runs_json = Column(Text, nullable=False, default="[]")
    source_experiments_json = Column(Text, nullable=False, default="[]")
    limitations = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ResearchPaperRow(Base):
    __tablename__ = "research_papers"
    paper_id = Column(String(64), primary_key=True)
    title = Column(String(240), nullable=False)
    status = Column(String(32), default="draft")
    completeness_score = Column(Float, default=0.0)
    selected_experiments_json = Column(Text, nullable=False, default="[]")
    selected_runs_json = Column(Text, nullable=False, default="[]")
    sections_json = Column(Text, nullable=False, default="[]")
    quality_checks_json = Column(Text, nullable=False, default="{}")
    citations_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
