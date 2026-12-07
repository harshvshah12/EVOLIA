import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  Award,
  BookOpen,
  Brain,
  Compass,
  Cpu,
  Dna,
  Globe2,
  Layers,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { evoliaApi } from '../api/client';
import { CompactOrganism, SimMetricsPoint, WorldSummary } from '../types/evolia';

interface GuideSectionItem {
  id: string;
  category: 'project' | 'neural' | 'benchmarks' | 'ui' | 'evolution';
  title: string;
  moduleRef: string;
  inputs?: string;
  architecture?: string;
  outputs?: string;
  summary: string;
  whatItDoes: string[];
  liveValue?: string;
}

export const ArchitectureGuidePanel: React.FC<{
  summary: WorldSummary | null;
  organisms: CompactOrganism[];
  history: SimMetricsPoint[];
  onNavigate?: (tab: any) => void;
}> = ({ summary, organisms, history, onNavigate }) => {
  const [query, setQuery] = useState('');
  const [cat, setCat] = useState<'all' | 'project' | 'neural' | 'benchmarks' | 'ui' | 'evolution'>('all');
  const [intelOverview, setIntelOverview] = useState<any>(null);

  useEffect(() => {
    evoliaApi.getIntelligenceOverview().then(setIntelOverview).catch(() => {});
  }, [summary?.tick]);

  const latest = history[history.length - 1];
  const firstHub: any = intelOverview?.species_hubs ? Object.values(intelOverview.species_hubs)[0] : null;
  const popBench = intelOverview?.population_benchmarks;
  const gov = intelOverview?.governance;
  const inv = intelOverview?.invariants;
  const qd = intelOverview?.map_elites;
  const cVal = intelOverview?.construction_validation;

  const items: GuideSectionItem[] = useMemo(
    () => [
      {
        id: 'what-is-evolia',
        category: 'project',
        title: 'What EVOLIA Is & Core Scientific Architecture',
        moduleRef: 'backend/evolia/simulation/engine.py + manager.py + world/terrain.py',
        inputs: 'Spherical Planet Grid (64×64 lon/lat wrap) + Deterministic Seed + Environmental Resources',
        architecture: 'Decoupled Physical Simulator <-> 9-Module PyTorch Intelligence Stack <-> Continuous Host Daemon (Railway /data SQLite) <-> Three.js / Blender 5.3 Planet Renderer',
        outputs: 'Live Tick Frames (/ws/world), Evolutionary Species Trees, 12-Axis Benchmarks, Checkpoints & Grounded AI Analysis',
        summary:
          'EVOLIA is a persistent artificial-life observatory and scientific research engine. Unlike scripted games or black-box simulations, physical rules (energy conservation, resource locks, ageing, coastal sailing, building validation) are strictly isolated from the neural networks.',
        whatItDoes: [
          'Always-On 24/7 World: SimulationManager runs continuously on Railway with /data volume snapshots so the planet keeps evolving even when all browsers close.',
          'Spherical Continents & Oceans: 3D unit-sphere noise separates tectonic landmasses with abyssal oceans, coastal harbors, polar ice caps, and East-West wrap-around.',
          'Photorealistic Skeletal Rendering: Each organism uses a Blender 5.3 bone-rigged SkinnedMesh + baked PBR textures + 7 blended skeletal animation clips.',
          'Scientific Integrity: Every transition, death, invention rejection, benchmark trial, and Gemini AI response is auditable against real simulation state.',
        ],
        liveValue: summary
          ? `World "${summary.name}" · Tick ${summary.tick} · Pop ${organisms.length} · Speed ~10 TPS`
          : 'Connecting to live engine',
      },
      {
        id: 'nn-perception-cnn',
        category: 'neural',
        title: '1. Spatial Perception 2D CNN Autoencoder',
        moduleRef: 'backend/evolia/intelligence/perception.py (PerceptionEncoder)',
        inputs: '4 × 5 × 5 local tile patch around organism: [food, water, hazard_pressure, structure_presence]',
        architecture: 'Conv2d(4 -> 8, kernel=3, padding=1) -> ReLU -> Linear(200 -> 8) latent encoder + Linear(8 -> 100) reconstruction decoder',
        outputs: '8-dim compressed spatial embedding fed into species perception + Reconstruction MSE loss ("Recon MSE")',
        summary:
          'Shared per species so hundreds of organisms do not waste memory training duplicate vision encoders. Compresses local terrain grids into an 8-number spatial summary.',
        whatItDoes: [
          'Scans the 5×5 neighborhood immediately surrounding an organism (wrapping seamlessly across planetary longitude).',
          'Recon MSE output measures how accurately the CNN compresses terrain patches back to input values — lower MSE means better environmental understanding.',
          'Trained online in minibatches across the species hub every 5 ticks when learning is enabled.',
        ],
        liveValue: firstHub?.perception
          ? `Updates: ${firstHub.perception.updates} · Recon MSE: ${firstHub.perception.last_recon_loss}`
          : 'Awaiting species hub update',
      },
      {
        id: 'nn-rnd-curiosity',
        category: 'neural',
        title: '2. Random Network Distillation (RND) Curiosity',
        moduleRef: 'backend/evolia/intelligence/perception.py (PerceptionEncoder)',
        inputs: '24-dim normalized organism observation vector',
        architecture: 'Frozen random target MLP (24 -> 16 -> 8) vs trainable distillation predictor MLP (24 -> 16 -> 8)',
        outputs: 'Intrinsic novelty bonus ("rnd_novelty_last") + RND Loss MSE ("RND Loss")',
        summary:
          'Drives exploration of unfamiliar biomes, continents, and situations without hardcoding scripted exploration paths.',
        whatItDoes: [
          'Measures the prediction error between the fixed random target and the trained predictor network on the current state.',
          'High RND output indicates unfamiliar terrain or novel states, boosting explore/search curiosity incentives.',
          'Low RND Loss shows the species has seen and mapped that regime thoroughly.',
        ],
        liveValue: firstHub?.perception
          ? `RND Loss: ${firstHub.perception.last_rnd_loss}`
          : 'Measured per species hub',
      },
      {
        id: 'nn-ppo-policy',
        category: 'neural',
        title: '3. PPO-Clip Behavioral Actor-Critic Policy (Sparse / GRU / MAPPO / NEAT)',
        moduleRef: 'backend/evolia/intelligence/brain.py (EvoliaBrain)',
        inputs: '24-dim observation: [energy, health, hydration, 5 local tile resources, hazard, shelter, dx/dy food, dx/dy peer, peer_trust, 4 affect states, food_inv, mat_inv, heard_signal]',
        architecture: 'fc_in(24 -> H, max H=32) + binary NEAT topology mask -> optional GRUCell(H, H) -> policy head(H -> 19) & state value head V(s)(H -> 1)',
        outputs: '19-action Softmax probability distribution + State Value V(s) + Clipped PPO policy loss + GAE advantages',
        summary:
          'Each organism owns a compact neural brain whose hidden neuron count and connectivity mask are genetically inherited, while synaptic weights adapt through lifetime Proximal Policy Optimization (PPO-Clip, eps=0.2).',
        whatItDoes: [
          'Policy Output: Chooses among all 19 physical/social actions (move_forage, explore, search, gather, consume, rest, hide, defend, communicate, cooperate, compete, trade, construct, repair, experiment, reproduce, worship, channel_magic, transcend).',
          'Supports 4 benchmarkable policy architectures: ppo_sparse (default NEAT-masked PPO), gru_ppo (recurrent temporal memory), mappo (centralized social critic), and neat_pure (zero gradient updates, pure neuroevolution baseline).',
          'Brain Inspector Output: Shows live Neuron count, Active Connections (non-zero mask edges), PPO Updates count, Metabolic Cost/tick, and sample policy weight matrices.',
        ],
        liveValue: `OBS=24 -> Hidden<=32 -> 19 Actions · Active Pop: ${organisms.length}`,
      },
      {
        id: 'nn-diff-memory',
        category: 'neural',
        title: '4. Differentiable Episodic Memory Bank + 5-Tier Memory',
        moduleRef: 'backend/evolia/intelligence/memory.py (DifferentiableMemoryBank & OrganismMemory)',
        inputs: 'Normalized current observation vector as query key + past stored episode keys & reward outcomes',
        architecture: 'Cosine similarity attention softmax(Q·K^T / tau) over up to 16 key-value memory slots',
        outputs: '19-dim action logit bias vector shifting immediate action probabilities + recall hit strength',
        summary:
          'Guarantees past trauma or foraging success directly alters future decisions inside the same lifetime without needing re-training.',
        whatItDoes: [
          'Recalls past actions in similar environments: positive outcome deltas bias toward repeating the winning action; negative hazards suppress repeating fatal actions.',
          'Pairs with Working (short buffer), Episodic (major life logs), Spatial (resource coordinate map), Semantic (biome safety averages), and Social (per-peer trust history) memory shown in the Organism Inspector Memory tab.',
        ],
        liveValue: 'Verified in test_18: recalling negative episodes shifts action probabilities deterministically',
      },
      {
        id: 'nn-world-model',
        category: 'neural',
        title: '5. 2-Head Deep Ensemble Predictive World Model + 1-Step MPC + ECE Calibration',
        moduleRef: 'backend/evolia/intelligence/world_model.py (EnsembleWorldModel)',
        inputs: '43-dim vector = [obs(24), action_one_hot(19)]',
        architecture: 'Two independent 2-layer MLPs (Head A & Head B: Linear(43 -> 32) -> ReLU -> Linear(32 -> 4)) trained against real tick outcomes',
        outputs: '4 predictions per action: [delta_energy_norm, delta_health_norm, hazard_pressure, expected_reward] + Epistemic Uncertainty (sigma) + Expected Calibration Error (ECE)',
        summary:
          'Allows organisms to mentally simulate consequences of candidate actions before executing them (1-step Model Predictive Control) while exposing epistemic disagreement and probability calibration.',
        whatItDoes: [
          'MPC Output Bias: Ranks candidate actions by predicted survival/reward gain minus epistemic risk penalty.',
          'Epistemic Sigma Output: Measures how strongly Head A and Head B disagree — high uncertainty signals unmapped territory.',
          'ECE Calibration Output: Measures whether predicted survival/hazard confidence matches actual real-world empirical outcomes (lower is better, 0.000 = perfectly calibrated).',
        ],
        liveValue: firstHub?.world_model
          ? `MSE: ${firstHub.world_model.last_mse} · ECE: ${firstHub.world_model.ece} · Epistemic σ: ${firstHub.world_model.last_epistemic_std}`
          : 'Tracked per species hub',
      },
      {
        id: 'nn-social-gat',
        category: 'neural',
        title: '6. Social Graph Attention Network (GAT) & MAPPO Centralized Critic',
        moduleRef: 'backend/evolia/intelligence/social_gnn.py (SocialGAT)',
        inputs: '6-dim peer node features [energy, health, trust, familiarity, cooperation, same_species] + 4 team extras [pop_pressure, hazard_mean, food_mean, cohesion]',
        architecture: 'Permutation-invariant GAT projection (6 -> 8), bilinear pairwise attention alpha_ij, social bias (8 -> 19), and MAPPO Centralized Critic (36 -> 32 -> 1)',
        outputs: '8-dim social context embedding + 19-dim cooperative action bias + top neighbor attention score + Centralized Team Value V_central',
        summary:
          'Lets organisms dynamically weigh nearby tribemates vs strangers regardless of neighbor ordering, and enables cooperative Multi-Agent PPO experiments.',
        whatItDoes: [
          'High attention weights focus on trusted kin or struggling tribemates, encouraging cooperate, trade, and communicate actions.',
          'Critic Loss & Updates track how well the centralized MAPPO critic predicts multi-agent group value.',
          'Can be toggled cleanly on/off experimentally via social_learning_enabled for scientific ablation trials.',
        ],
        liveValue: firstHub?.social_gat
          ? `GAT Updates: ${firstHub.social_gat.updates} · Critic Loss: ${firstHub.social_gat.last_critic_loss}`
          : 'Shared species relational module',
      },
      {
        id: 'nn-affect-state',
        category: 'neural',
        title: '7. Homeostatic Affective Control State (8 Dimensions)',
        moduleRef: 'backend/evolia/emotions/affect.py (AffectiveState)',
        inputs: 'Starvation pressure, injury, local hazards, novelty discoveries, social isolation, crowding, goal failures',
        architecture: 'Bounded homeostatic decay & event update equations in [0.0, 1.0]',
        outputs: '8 continuous control variables: [fear, curiosity, satisfaction, frustration, attachment, loneliness, stress, excitement]',
        summary:
          'Modulates exploration epsilon, flee vs fight bias, social seeking, and decision urgency. Explicitly labeled as non-conscious control variables — never claimed as subjective consciousness.',
        whatItDoes: [
          'High Fear/Stress prioritizes flee, hide, or seeking shelters.',
          'High Curiosity/Excitement increases exploration rate and blueprint experimentation.',
          'High Loneliness shifts behavior toward seek/communicate/cooperate; High Attachment deepens kin loyalty.',
        ],
        liveValue: 'Framing: non_conscious_homeostatic_control_state (audited in Governance)',
      },
      {
        id: 'bench-12-axes',
        category: 'benchmarks',
        title: '12-Axis Independent Intelligence Benchmarks (bench-v2.0) & Separation Triad',
        moduleRef: 'backend/evolia/intelligence/benchmarks.py',
        inputs: 'Raw measured lifetime actions, discoveries, structure builds, signal matches, and survival outcomes',
        architecture: '12 orthogonal empirical axes storing {raw, trials, difficulty, uncertainty_se, version} instead of one opaque scalar',
        outputs: '12 axis scores [0..1] + Composite Index + Separate Inheritance / Learning / RL Reward / Reproductive Success readouts',
        summary:
          'Prevents conflating lucky survival or internal reward hacking with genuine intelligence.',
        whatItDoes: [
          '12 Axes: navigation_spatial, memory_retention, learning_speed, generalization, problem_solving, planning, environmental_adaptation, social_learning, cooperation, communication, construction, novelty_innovation.',
          'Inherited Genetic Prior: Baseline neural capacity encoded at birth by parent genome genes.',
          'Lifetime Learning Score vs Calculated RL Reward vs Actual Reproductive Success: Separately proves whether organisms improved through learning vs innate genes vs actual living offspring.',
        ],
        liveValue: popBench?.composite_mean !== undefined
          ? `Composite Mean: ${Number(popBench.composite_mean).toFixed(3)} · Version: ${popBench.version || 'bench-v2.0'}`
          : 'bench-v2.0 active',
      },
      {
        id: 'governance-invariants',
        category: 'benchmarks',
        title: 'Model Governance, Physical Invariants, Reward-Hacking Audit & MAP-Elites',
        moduleRef: 'backend/evolia/intelligence/governance.py',
        inputs: 'World energy/resource arrays, birth/death ledgers, organism rewards vs real energy/health/offspring, behavioral niches',
        architecture: 'Physical conservation checks + Pearson correlation r audit + 9×9 (81-niche) MAP-Elites grid + PyTorch state_dict checkpoints',
        outputs: 'Invariants (ALL PASSED/FAILED), Reward-Hacking status ("aligned" vs "divergence_detected"), MAP-Elites coverage %, Checkpoint IDs for instant rollback',
        summary:
          'Guards scientific validity by ensuring resources never go negative, dead organisms halt learning, rewards align with real physical fitness, and neural checkpoints can always be rolled back.',
        whatItDoes: [
          'Physical Invariants verify 5 strict conservation laws every snapshot/check: non_negative_resources, organism_energy_bounds, organism_health_bounds, population_conservation (births - deaths == living), dead_organisms_halted.',
          'Reward-Hacking Audit flags any wireheaded organism obtaining high RL reward while starving or dying.',
          'MAP-Elites (81 Niches) measures behavioral biodiversity across (Exploration × Social/Construction) axes instead of collapsing everyone into one clone.',
        ],
        liveValue: `Invariants: ${inv?.all_passed ? 'ALL PASSED' : 'CHECKING'} · MAP-Elites: ${qd ? `${qd.occupied_niches}/${qd.total_niches} (${Math.round((qd.coverage_ratio || 0) * 100)}%)` : '—'} · Audit: ${gov?.reward_hacking_audit?.status || '—'}`,
      },
      {
        id: 'ui-kpis-topbar',
        category: 'ui',
        title: 'Top Bar Controls, Viewport KPI Strip, Live Minds & Sacred Shrines',
        moduleRef: 'frontend/src/App.tsx + WorldCanvas25D.tsx',
        inputs: 'Live /ws/world WebSocket frames (falling back to /api/world/current HTTP poll)',
        architecture: 'Real-time HUD + Three.js Planetary Observatory',
        outputs: 'Tick, Gen, Season, Pop, Species, Campaign/Civ Pts, Evolution Pts, Inventions, Structures, Arcane Phenomena, Births/Deaths, Mean Intel, Thoughts & Shrine Prayers',
        summary:
          'Every badge directly reflects real underlying counters in the active SimulationWorld.',
        whatItDoes: [
          'Stream: LIVE WS means real-time binary-rate WebSocket streaming straight from the always-on Railway backend.',
          'Speed Buttons (2/s, 10/s, 20/s, Auto): Auto dynamically targets ~10 TPS while scaling down gracefully if neural load increases.',
          'Campaign / Civ Pts & Evolution Pts: Derived from settled population, inventions, trades, active structures, generations, and species diversity.',
          'Arcane Phenomena & Sacred Shrines: Counts emergent magic/transcendence discoveries and temple prayers organisms voluntarily submit for you to bless (Grant Boon) or smite (Wrath).',
          'Documentary Camera Bar: Switch between Planet Orbit, Follow-Cam (telephoto tracking of selected organism), Solar Angle scrubber (Day / Golden Hour / Night hearth glow), and REC HUD toggle.',
        ],
        liveValue: latest
          ? `Civ Pts: ${latest.civilization_points ?? 0} · Evo Pts: ${latest.evolution_points ?? 0} · Inventions: ${latest.inventions} · Structures: ${latest.structures}`
          : 'Live telemetry ready',
      },
      {
        id: 'ui-navigation-tabs',
        category: 'ui',
        title: 'All 14 Observatory Tabs Explained',
        moduleRef: 'frontend/src/App.tsx + ObservatoryPanels.tsx + AiConsoleView.tsx',
        summary: 'Quick directory of what every sidebar tab computes and displays.',
        whatItDoes: [
          'Universe Overview: Birth/Death/Population history charts, Create & Boot Universe (Planetary Continents, Archipelago, Lush Basin, Alpine, Arid), and saved worlds switcher.',
          'World Explorer: Interactive 3D Spherical Globe with oceans, continents, vessels, Blender rigged creatures, zone cursor, live minds, and God Mode dock.',
          'Organism Database: Searchable & filterable ledger of all living and historical organisms; click any row to open its full Inspector drawer.',
          'Digital Brain Lab: Live Governance & Invariants audits, Model Checkpoint/Rollback, Shared Species Perception/World-Model Calibration/Social GAT readouts, 12-Axis Population Benchmarks, and searchable 77-Algorithm Research Matrix.',
          'Evolution Lab: Evolutionary Morphology Stages (0..4) breakdown, phylogenetic lineage tree, extinct vs active species, and genetic diversity trajectory.',
          'Emotions & Social: Population 8-emotion telemetry, relationship trust/conflict network edges, and Communication lexicon convention convergence.',
          'Construction Studio & Civilization Explorer: Physical build validation pass/rejection stats, active villages, community roles, shared blueprints, trade volume, and storage reserves.',
          'Invention Museum: Every autonomous blueprint discovered by organisms solving real survival problems (shelter, ocean voyages, preservation, sanctuaries), ranked by adoption & measured utility.',
          'AI Observation Console: Google Gemini analytical assistant armed with 15 strictly read-only simulation tools — inspects actual records with zero hallucination.',
          'Analytics & Experiments: Deterministic multi-seed ablation experiment runner reporting Control vs Experimental means, 95% Confidence Intervals, Cohen’s d effect sizes, and p-values.',
          'Historical Timeline & Guide/Settings: World snapshot save/restore points, event ledger, server parameters, and this interactive Guide.',
        ],
      },
      {
        id: 'evo-stages-actions',
        category: 'evolution',
        title: 'Evolutionary Stages (0–4), Coastal Sailing Vessels & God Mode Controls',
        moduleRef: 'scripts/generate_blender_assets.py + engine.py + god_mode.py',
        summary: 'How organisms evolve physically across generations, sail across oceans, and respond to natural-language God commands.',
        whatItDoes: [
          'Morphology Stages 0 -> 4: Progresses dynamically from Basal Quadruped (Stage 0) -> Knuckle-Walking Primate (Stage 1) -> Rising Hominid (Stage 2) -> Upright Hominin (Stage 3) -> Sapient Builder (Stage 4) as cognitive benchmarks, generations, construction & social skills grow.',
          '7 Skeletal Animation Clips: Baked in Blender 5.3 NLA tracks (Idle, Walk, Work, Eat, Pray, Magic, Sail) smoothly cross-faded on SkinnedMesh joints.',
          'Coastal Vessels ("vessel"): Stage 2+ builders near coastlines construct wooden sailing boats to cross deep oceans and colonize uninhabited continents (allopatric biogeography).',
          'God Mode Reality Engine: Combines targeted Zone radius selection, animated Boons (Vitality blooms, Ascension +Stage, Harmony, Mastercraft), Banes, and animated Wrath disasters (Meteor craters, Lightning flashes, Tectonic Earthquakes, Inferno, Tidal Flood, Plague Nova) triggered by click or natural-language / voice command.',
        ],
        liveValue: `Validation Pass Rate: ${cVal ? `${Math.round((cVal.pass_rate || 0) * 100)}% (${cVal.accepted} ok / ${cVal.rejected} physical rejections)` : 'Active'}`,
      },
    ],
    [summary, organisms.length, latest, firstHub, popBench, gov, inv, qd, cVal]
  );

  const filtered = items.filter((it) => {
    const matchCat = cat === 'all' || it.category === cat;
    const q = query.trim().toLowerCase();
    const matchQ =
      !q ||
      it.title.toLowerCase().includes(q) ||
      it.summary.toLowerCase().includes(q) ||
      it.moduleRef.toLowerCase().includes(q) ||
      (it.inputs || '').toLowerCase().includes(q) ||
      (it.outputs || '').toLowerCase().includes(q) ||
      it.whatItDoes.some((line) => line.toLowerCase().includes(q));
    return matchCat && matchQ;
  });

  const catIcons: Record<string, React.ComponentType<any>> = {
    project: Globe2,
    neural: Brain,
    benchmarks: ShieldCheck,
    ui: Layers,
    evolution: Dna,
  };

  return (
    <div className="space-y-6">
      {/* Header & Overview */}
      <div className="bg-[#15181E] border border-[#262B35] rounded-xl p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2 max-w-3xl">
            <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded bg-cyan-500/10 border border-cyan-500/30 text-xs font-mono-num uppercase tracking-wider text-cyan-300">
              <BookOpen className="w-3.5 h-3.5" />
              EVOLIA Complete Reference &amp; Outputs Guide
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-100">
              Every Neural Network, Algorithm Output &amp; UI Element Explained
            </h1>
            <p className="text-sm text-slate-400 leading-relaxed">
              Use this interactive guide to trace exactly how EVOLIA works from the spherical planetary physics grid up
              through every PyTorch module, tensor shape, empirical benchmark, governance invariant, and 3D indicator.
            </p>
          </div>
          {onNavigate && (
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => onNavigate('explorer')}
                className="px-3.5 py-2 rounded-lg bg-cyan-500 text-[#091015] text-xs font-semibold hover:bg-cyan-400 transition-colors flex items-center gap-1.5"
              >
                <Globe2 className="w-3.5 h-3.5" />
                Back to 3D Globe
              </button>
              <button
                onClick={() => onNavigate('brain')}
                className="px-3.5 py-2 rounded-lg bg-[#1F242E] border border-[#2E3440] text-slate-200 text-xs font-medium hover:border-cyan-400 transition-colors flex items-center gap-1.5"
              >
                <Brain className="w-3.5 h-3.5 text-cyan-300" />
                Open Digital Brain Lab
              </button>
            </div>
          )}
        </div>

        {/* Visual Dataflow Pipeline Strip */}
        <div className="mt-5 grid grid-cols-1 md:grid-cols-5 gap-2.5 text-xs">
          {[
            { icon: Globe2, title: '1. Spherical World', desc: 'Continents, oceans, weather & 6 physical resources' },
            { icon: Cpu, title: '2. Perception & RND', desc: '4×5×5 patch CNN -> 8-dim state + curiosity novelty' },
            { icon: Brain, title: '3. PPO + Memory + MPC', desc: '24-dim obs + recall + GAT + 2-head world model lookahead' },
            { icon: Activity, title: '4. Validated Action', desc: '19 actions executed under conservation & build checks' },
            { icon: Award, title: '5. Benchmarks & Audit', desc: '12 empirical axes, 95% CIs, MAP-Elites & Checkpoints' },
          ].map((step, i) => {
            const Icon = step.icon;
            return (
              <div key={i} className="p-3 rounded-lg bg-[#111318] border border-[#262B35]">
                <div className="flex items-center gap-1.5 font-semibold text-slate-100 mb-1">
                  <Icon className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                  <span>{step.title}</span>
                </div>
                <p className="text-[11px] text-slate-400 leading-snug">{step.desc}</p>
              </div>
            );
          })}
        </div>

        {/* Search & Filter Controls */}
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search any network, metric, output, action, or tab (e.g. ECE, PPO, RND, GAT, boats, MAP-Elites)..."
              className="w-full pl-9 pr-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-400"
            />
          </div>
          <div className="flex flex-wrap gap-1.5 text-xs">
            {[
              { id: 'all', label: `All (${items.length})` },
              { id: 'project', label: 'Project' },
              { id: 'neural', label: 'Neural Nets & Outputs' },
              { id: 'benchmarks', label: 'Benchmarks & Audits' },
              { id: 'ui', label: 'UI & Telemetry' },
              { id: 'evolution', label: 'Evolution & God Mode' },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setCat(tab.id as any)}
                className={`px-3 py-1.5 rounded-lg border transition-colors ${
                  cat === tab.id
                    ? 'bg-cyan-500 text-[#091015] border-cyan-500 font-semibold'
                    : 'bg-[#111318] border-[#262B35] text-slate-300 hover:border-slate-500'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Detailed Documentation Cards */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        {filtered.map((item) => {
          const CatIcon = catIcons[item.category] || Compass;
          return (
            <div key={item.id} className="bg-[#15181E] border border-[#262B35] rounded-xl p-5 flex flex-col justify-between space-y-4">
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <CatIcon className="w-4 h-4 text-cyan-400 shrink-0" />
                      <h2 className="text-base font-semibold tracking-tight text-slate-100">{item.title}</h2>
                    </div>
                    <div className="text-[11px] font-mono-num text-slate-500 mt-1">{item.moduleRef}</div>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-[#111318] border border-[#262B35] text-[10px] font-mono-num uppercase tracking-wider text-slate-400 shrink-0">
                    {item.category}
                  </span>
                </div>

                <p className="text-xs text-slate-300 leading-relaxed">{item.summary}</p>

                {(item.inputs || item.architecture || item.outputs) && (
                  <div className="p-3 rounded-lg bg-[#111318] border border-[#242934] space-y-1.5 text-[11px] font-mono-num">
                    {item.inputs && (
                      <div>
                        <span className="text-cyan-400 uppercase tracking-wider">Inputs: </span>
                        <span className="text-slate-200">{item.inputs}</span>
                      </div>
                    )}
                    {item.architecture && (
                      <div>
                        <span className="text-amber-300 uppercase tracking-wider">Model: </span>
                        <span className="text-slate-200">{item.architecture}</span>
                      </div>
                    )}
                    {item.outputs && (
                      <div>
                        <span className="text-teal-300 uppercase tracking-wider">Outputs: </span>
                        <span className="text-slate-100">{item.outputs}</span>
                      </div>
                    )}
                  </div>
                )}

                <ul className="space-y-1.5 text-xs text-slate-300">
                  {item.whatItDoes.map((point, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="text-cyan-400 mt-1 text-[10px]">●</span>
                      <span className="leading-relaxed">{point}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {item.liveValue && (
                <div className="pt-2.5 border-t border-[#262B35] flex items-center justify-between gap-2 text-[11px] font-mono-num">
                  <span className="text-slate-400 uppercase tracking-wider">Live Reading</span>
                  <span className="text-teal-300 text-right">{item.liveValue}</span>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {filtered.length === 0 && (
        <div className="p-10 text-center bg-[#15181E] border border-[#262B35] rounded-xl text-sm text-slate-400">
          No matching section found for &ldquo;{query}&rdquo;. Clear the search filter to browse all modules and outputs.
        </div>
      )}
    </div>
  );
};
