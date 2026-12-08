export interface TerrainPayload {
  width: number;
  height: number;
  seed: number;
  preset: string;
  sea_level?: number;
  is_spherical?: boolean;
  elevation: number[][];
  biome: number[][];
  moisture: number[][];
  temperature: number[][];
}

export interface CompactOrganism {
  id: string;
  species_id: string;
  color: string;
  shape: string;
  x: number;
  y: number;
  heading?: number;
  energy: number;
  health: number;
  age: number;
  gen: number;
  size: number;
  alive: boolean;
  stage: string;
  role: string;
  action: string;
  emotion: string;
  community_id: string | null;
  intel: number;
  evo_stage?: number;
  evo_stage_label?: string;
  bone_pose?: { spine_pitch?: number; head_tilt?: number; arm_raise?: number; leg_spread?: number } | null;
  thought?: string;
  arcane?: number;
  signal: number | null;
  carried_item?: string | null;
  carried_qty?: number;
  has_vessel?: boolean;
  sailing?: boolean;
  offspring_count?: number;
  fitness_score?: number;
  death_tick?: number | null;
  death_cause?: string | null;
  learning_updates?: number;
  inventions_created?: number;
}

export interface ResourceItem {
  kind: 'tree' | 'food_bush' | 'rock' | 'crystal' | 'organic';
  x: number;
  y: number;
  amount: number;
}

export interface StructureItem {
  structure_id: string;
  invention_id: string;
  kind: string;
  components: string[];
  x: number;
  y: number;
  builder_id: string;
  community_id: string | null;
  durability: number;
  max_durability: number;
  shelter_bonus: number;
  defense_bonus: number;
  storage_capacity: number;
  stored_food: number;
  created_tick: number;
  usage_count: number;
}

export interface CommunityItem {
  community_id: string;
  name: string;
  center_x: number;
  center_y: number;
  founded_tick: number;
  member_count: number;
  member_ids: string[];
  structure_count: number;
  shared_blueprints: string[];
  trade_volume: number;
  shared_food_reserve: number;
  roles_histogram: Record<string, number>;
  cohesion_score: number;
  persistence_ticks: number;
  is_active: boolean;
}

export interface HazardEvent {
  event_id: string;
  kind: string;
  x: number;
  y: number;
  radius: number;
  severity: number;
  start_tick: number;
  duration: number;
  remaining: number;
  description: string;
}

export interface ClimateState {
  season_phase: number;
  season_name: string;
  global_temp: number;
  rainfall: number;
  humidity: number;
  wind: [number, number];
}

export interface SimMetricsPoint {
  tick: number;
  population: number;
  total_births: number;
  total_deaths: number;
  generation_max: number;
  active_species: number;
  extinct_species: number;
  genetic_diversity: number;
  avg_lifespan: number;
  avg_intelligence: number;
  avg_fitness: number;
  avg_energy: number;
  structures: number;
  inventions: number;
  communities: number;
  settled_population: number;
  trade_volume: number;
  signal_accuracy: number;
  convention_convergence: number;
  evolution_points?: number;
  civilization_points?: number;
  magic_events?: number;
  tick_ms: number;
}

export interface PrayerItem {
  prayer_id: string;
  tick: number;
  organism_id: string;
  species_id: string;
  requested_boon: string;
  reason: string;
  at_temple: boolean;
  x: number;
  y: number;
  answered: boolean;
}

export interface SimEvent {
  event_id: string;
  tick: number;
  event_type: string;
  subject_id?: string | null;
  summary: string;
  payload?: Record<string, unknown>;
}

export interface VfxEvent {
  vfx_id: string;
  kind: 'meteor_strike' | 'lightning_bolt' | 'earthquake' | 'inferno' | 'flood' | 'plague_nova' | 'smite' | string;
  x: number;
  y: number;
  radius: number;
  tick: number;
  duration: number;
}

export interface WorldFrame {
  type: string;
  world_id: string;
  tick: number;
  terrain_version?: number;
  running?: boolean;
  climate: ClimateState;
  metrics: SimMetricsPoint;
  organisms: CompactOrganism[];
  structures: StructureItem[];
  communities: CommunityItem[];
  hazards: HazardEvent[];
  vfx?: VfxEvent[];
  prayers?: PrayerItem[];
  recent_events: SimEvent[];
  food_grid?: number[][];
  resource_items?: ResourceItem[];
}

export interface WorldSummary {
  world_id: string;
  name: string;
  seed: number;
  width: number;
  height: number;
  preset: string;
  tick: number;
  climate: ClimateState;
  active_hazards: HazardEvent[];
  resources_total: Record<string, number>;
  metrics: SimMetricsPoint;
  relationships: Record<string, number>;
  communication: {
    total_signals: number;
    vocabulary_active: number;
    vocabulary_capacity: number;
    signal_accuracy: number;
    information_transfer: number;
    convention_convergence: number;
    convention_matrix: number[][];
    contexts: string[];
    recent_transmissions: Array<{
      tick: number;
      speaker_id: string;
      context: string;
      symbol: number;
      listeners: number;
      accuracy: number;
    }>;
  };
  civilization: {
    active_communities: number;
    total_communities_ever: number;
    settled_population: number;
    total_trades: number;
    total_trade_volume: number;
    cultural_transmissions: number;
    avg_cohesion: number;
    communities: CommunityItem[];
  };
  learning_enabled: boolean;
}

export interface SpeciesRecord {
  species_id: string;
  name: string;
  color_hex: string;
  parent_species_id: string | null;
  origin_tick: number;
  extinct_tick: number | null;
  founder_organism_id: string;
  peak_population: number;
  living_population: number;
  total_births: number;
  total_deaths: number;
  morphology_shape: string;
}

export interface InventionItem {
  invention_id: string;
  name: string;
  creator_organism_id: string;
  creator_species_id: string;
  generation_discovered: number;
  tick_discovered: number;
  components: string[];
  materials_used: Record<string, number>;
  original_problem: string;
  novelty_score: number;
  utility_score: number;
  efficiency_score: number;
  adoption_count: number;
  persistence_ticks: number;
  improvements_count: number;
  parent_invention_id: string | null;
}

export interface OrganismProfile {
  organism_id: string;
  species_id: string;
  species_name: string;
  species_color: string;
  parent_a_id: string | null;
  parent_b_id: string | null;
  generation: number;
  birth_tick: number;
  death_tick: number | null;
  death_cause: string | null;
  alive: boolean;
  lifecycle_stage: string;
  position: { x: number; y: number };
  energy: number;
  max_energy: number;
  health: number;
  max_health: number;
  hydration: number;
  age: number;
  offspring_count: number;
  descendant_ids: string[];
  known_blueprints: string[];
  community_id: string | null;
  role: string;
  last_action: string;
  intelligence_score: number;
  fitness_score: number;
  evo_stage?: number;
  evo_stage_label?: string;
  bone_pose?: { spine_pitch?: number; head_tilt?: number; arm_raise?: number; leg_spread?: number } | null;
  forced_action?: string | null;
  thought?: string;
  arcane_energy?: number;
  magic_discoveries?: number;
  total_resources_gathered: number;
  structures_built: number;
  inventions_created: number;
  social_transmissions: number;
  genome: {
    generation: number;
    mutation_count: number;
    signature_hash: string;
    grouped: Record<string, Record<string, number>>;
  };
  brain: {
    policy_mode?: string;
    policy_version?: string;
    input_dim: number;
    hidden_neurons: number;
    output_actions: number;
    active_connections: number;
    total_neurons: number;
    learning_rate: number;
    learning_updates: number;
    last_loss: number;
    last_kl_approx?: number;
    last_clip_fraction?: number;
    learning_speed_slope?: number;
    avg_reward: number;
    cumulative_reward: number;
    topology_mutations: number;
    metabolic_cost: number;
    mask_in_density: number;
    mask_hid_density: number;
  };
  benchmarks?: {
    benchmark_version: string;
    composite_index: number;
    axes: Record<string, { raw: number; trials: number; difficulty: number; uncertainty_se: number; version: string }>;
    separation: {
      inherited_genetic_prior: number;
      lifetime_learning_score: number;
      calculated_rl_avg_reward: number;
      calculated_rl_cumulative_reward: number;
      actual_reproductive_success: number;
      actual_living_offspring_links: number;
    };
  };
  affective_framing?: string;
  brain_weights_preview: {
    hidden_size: number;
    fc_in_sample: number[][];
    fc_policy_sample: number[][];
    mask_hid: number[][];
  };
  emotions: Record<string, number>;
  vad?: {
    valence: number;
    arousal: number;
    dominance: number;
    enabled: boolean;
  };
  self_model?: {
    mode: string;
    actual_state: Record<string, number>;
    perceived_state: Record<string, number>;
    self_error: number;
    norm_error: number;
    pred_error: number;
    uncertainty: number;
    bias_label: string;
    error_history: Array<Record<string, number>>;
  };
  metacognition?: {
    mode: string;
    last_confidence: number;
    brier_score: number;
    ece: number;
    meta_d_prime: number;
    info_seeking_count: number;
    overconfident_errors: number;
    underconfident_misses: number;
    trials_recorded: number;
    reliability_bins: Array<Record<string, any>>;
  };
  emotions_history: Array<Record<string, number>>;
  memory: {
    capacity: number;
    working: Array<{ tick: number; action: string; biome: string; reward: number }>;
    episodic: Array<{ tick: number; kind: string; action: string; x: number; y: number; outcome_delta: number; importance: number; summary: string }>;
    semantic: Record<string, number>;
    spatial: Array<{ kind: string; x: number; y: number; strength: number; last_tick: number }>;
    social: Record<string, { last_outcome: number; trust_hint: number; last_tick: number; count: number }>;
    counts: Record<string, number>;
  };
  inventory: Record<string, number>;
  skills: Record<string, number>;
  action_counts: Record<string, number>;
  lifetime_events: Array<{ tick: number; kind: string; detail: string }>;
  relationships?: Array<{
    peer_id: string;
    familiarity: number;
    trust: number;
    cooperation: number;
    conflict: number;
    attachment: number;
    interaction_count: number;
  }>;
}

export type NavSection =
  | 'overview'
  | 'walkthrough'
  | 'explorer'
  | 'organisms'
  | 'brain'
  | 'evolution'
  | 'social'
  | 'construction'
  | 'civilization'
  | 'museum'
  | 'ai'
  | 'analytics'
  | 'research'
  | 'cross_analysis'
  | 'reports'
  | 'timeline'
  | 'guide'
  | 'settings';
