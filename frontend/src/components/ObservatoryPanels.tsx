import React, { useEffect, useState } from 'react';
import {
  Activity,
  Award,
  Brain,
  Building2,
  Clock,
  Compass,
  Dna,
  FlaskConical,
  Globe2,
  Lock,
  Play,
  Plus,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Users,
} from 'lucide-react';
import { evoliaApi } from '../api/client';
import {
  CompactOrganism,
  InventionItem,
  OrganismProfile,
  SimEvent,
  SimMetricsPoint,
  SpeciesRecord,
  StructureItem,
  WorldFrame,
  WorldSummary,
} from '../types/evolia';
import { BlueprintSVG, EmotionRadar8, MultiSeriesChart, PhylogeneticTreeSVG } from './Charts';
import { MathFormula } from './MathFormula';

const Card: React.FC<{ title?: string; subtitle?: string; children: React.ReactNode; className?: string }> = ({
  title,
  subtitle,
  children,
  className = '',
}) => (
  <section className={`bg-[#181B21] border border-[#2A2F3A] rounded-xl p-5 animate-panel transition-colors hover:border-[#373E4D] ${className}`}>
    {title && (
      <div className="mb-4">
        <h3 className="text-base font-semibold tracking-tight text-slate-100">{title}</h3>
        {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
      </div>
    )}
    {children}
  </section>
);

export const UniverseOverviewPanel: React.FC<{
  summary: WorldSummary | null;
  frame: WorldFrame | null;
  history: SimMetricsPoint[];
  onNavigateExplorer: () => void;
  onWorldChanged: () => void;
}> = ({ summary, frame, history, onNavigateExplorer, onWorldChanged }) => {
  const [worlds, setWorlds] = useState<Array<Record<string, any>>>([]);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState('Boreal Crucible');
  const [seed, setSeed] = useState(108);
  const [preset, setPreset] = useState('planetary_continents');
  const [pop, setPop] = useState(90);
  const [scarcity, setScarcity] = useState(1.0);
  const [learning, setLearning] = useState(true);

  useEffect(() => {
    evoliaApi.listWorlds().then((r) => setWorlds(r.worlds)).catch(() => {});
  }, [summary?.world_id]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      await evoliaApi.createWorld({
        name,
        seed: Number(seed),
        width: 64,
        height: 64,
        preset,
        initial_population: Number(pop),
        scarcity_factor: Number(scarcity),
        learning_enabled: learning,
      });
      onWorldChanged();
      onNavigateExplorer();
    } finally {
      setCreating(false);
    }
  };

  const m = frame?.metrics || summary?.metrics;

  return (
    <div className="space-y-6">
      <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
        <div className="max-w-2xl">
          <div className="text-xs font-mono-num uppercase tracking-wider text-cyan-400 mb-2">
            Autonomous Artificial Life Observatory · Observer Mode
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-100">
            {summary?.name || 'EVOLIA Digital Universe'}
          </h1>
          <p className="text-sm text-slate-300 mt-2 leading-relaxed max-w-[65ch]">
            A persistent 2.5D ecosystem where organisms inherit 26 modular genes, learn policies through
            PyTorch neural networks, retain five memory systems, regulate eight affective states, invent
            structures, and self-organize into settlements.
          </p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <button
            onClick={onNavigateExplorer}
            className="px-5 py-2.5 rounded-lg bg-cyan-500 text-[#091015] font-semibold text-sm hover:bg-cyan-400 transition-colors flex items-center gap-2"
          >
            <Globe2 className="w-4 h-4" />
            Enter 2.5D World Explorer
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-3">
        {[
          { label: 'Living Organisms', val: m?.population ?? 0, accent: 'text-cyan-300' },
          { label: 'Max Generation', val: m?.generation_max ?? 0, accent: 'text-slate-100' },
          { label: 'Active Species', val: m?.active_species ?? 0, accent: 'text-teal-300' },
          { label: 'Mean Intelligence', val: (m?.avg_intelligence ?? 0).toFixed(3), accent: 'text-slate-100' },
          { label: 'Inventions Discovered', val: m?.inventions ?? 0, accent: 'text-amber-300' },
          { label: 'Active Communities', val: m?.communities ?? 0, accent: 'text-emerald-300' },
        ].map((item) => (
          <div key={item.label} className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
            <div className="text-xs text-slate-400">{item.label}</div>
            <div className={`text-2xl font-mono-num font-semibold mt-1 ${item.accent}`}>{item.val}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card
          title="Live Ecosystem Vital Signs"
          subtitle="Derived directly from active organism counts, births, and deaths"
          className="lg:col-span-2"
        >
          <MultiSeriesChart
            data={history as any}
            series={[
              { key: 'population', label: 'Living Population', color: '#06B6D4' },
              { key: 'total_births', label: 'Cumulative Births', color: '#14B8A6' },
              { key: 'total_deaths', label: 'Cumulative Deaths', color: '#FB7185' },
            ]}
            height={220}
          />
        </Card>

        <Card title="Seed New Digital Universe" subtitle="Launch an independent deterministic world">
          <form onSubmit={handleCreate} className="space-y-3 text-xs">
            <div>
              <label className="block text-slate-400 mb-1">World Name</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-slate-100"
              />
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-slate-400 mb-1">Random Seed</label>
                <input
                  type="number"
                  value={seed}
                  onChange={(e) => setSeed(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-slate-100 font-mono-num"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Initial Organisms</label>
                <input
                  type="number"
                  min={15}
                  max={400}
                  value={pop}
                  onChange={(e) => setPop(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-slate-100 font-mono-num"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-slate-400 mb-1">Terrain Biome Preset</label>
                <select
                  value={preset}
                  onChange={(e) => setPreset(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-slate-100"
                >
                  <option value="planetary_continents">Planetary Continents &amp; Oceans</option>
                  <option value="temperate_archipelago">Temperate Archipelago</option>
                  <option value="lush_basin">Lush Basin</option>
                  <option value="alpine_valleys">Alpine Valleys</option>
                  <option value="arid_canyon">Arid Canyon</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Resource Multiplier</label>
                <input
                  type="number"
                  step="0.1"
                  min={0.3}
                  max={2.0}
                  value={scarcity}
                  onChange={(e) => setScarcity(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-slate-100 font-mono-num"
                />
              </div>
            </div>
            <label className="flex items-center gap-2 text-slate-300 pt-1">
              <input type="checkbox" checked={learning} onChange={(e) => setLearning(e.target.checked)} />
              Enable online PyTorch RL policy updates
            </label>
            <button
              type="submit"
              disabled={creating}
              className="w-full py-2.5 rounded-lg bg-teal-500 text-[#091015] font-semibold hover:bg-teal-400 transition-colors flex items-center justify-center gap-1.5"
            >
              <Plus className="w-4 h-4" />
              {creating ? 'Generating World...' : 'Create & Boot Universe'}
            </button>
          </form>
        </Card>
      </div>

      {worlds.length > 0 && (
        <Card title="Persisted Universes on This Server" subtitle="Resume any previously simulated world">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {worlds.map((w) => (
              <div
                key={w.world_id}
                className={`p-4 rounded-lg border flex items-center justify-between ${
                  w.world_id === summary?.world_id
                    ? 'bg-[#1D242E] border-cyan-500/50'
                    : 'bg-[#14171D] border-[#262B35]'
                }`}
              >
                <div>
                  <div className="font-medium text-sm text-slate-100">{w.name}</div>
                  <div className="text-xs font-mono-num text-slate-400 mt-0.5">
                    Seed {w.seed} · {w.preset}
                  </div>
                </div>
                {w.world_id === summary?.world_id ? (
                  <span className="text-xs font-mono-num text-cyan-300 px-2 py-1 rounded bg-cyan-500/10">ACTIVE</span>
                ) : (
                  <button
                    onClick={async () => {
                      await evoliaApi.activateWorld(w.world_id);
                      onWorldChanged();
                    }}
                    className="px-3 py-1.5 rounded text-xs bg-[#232833] text-slate-200 hover:bg-cyan-500 hover:text-[#091015] transition-colors"
                  >
                    Switch
                  </button>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};

export const OrganismDatabasePanel: React.FC<{ onSelectOrganism: (id: string) => void }> = ({
  onSelectOrganism,
}) => {
  const [orgs, setOrgs] = useState<CompactOrganism[]>([]);
  const [aliveOnly, setAliveOnly] = useState(false);
  const [query, setQuery] = useState('');

  useEffect(() => {
    evoliaApi.listOrganisms(aliveOnly).then((r) => setOrgs(r.organisms)).catch(() => {});
  }, [aliveOnly]);

  const filtered = orgs.filter(
    (o) =>
      o.id.toLowerCase().includes(query.toLowerCase()) ||
      o.species_id.toLowerCase().includes(query.toLowerCase()) ||
      o.role.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <Card title="Organism Database" subtitle="Persistent registry of living and historical deceased organisms">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter by ID, species, or role..."
          className="px-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-xs text-slate-100 w-64"
        />
        <label className="flex items-center gap-2 text-xs text-slate-300">
          <input type="checkbox" checked={aliveOnly} onChange={(e) => setAliveOnly(e.target.checked)} />
          Living organisms only
        </label>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="border-b border-[#2A2F3A] text-slate-400 uppercase tracking-wider">
            <tr>
              <th className="py-2.5 pr-3">ID</th>
              <th className="py-2.5 pr-3">Species</th>
              <th className="py-2.5 pr-3">Status</th>
              <th className="py-2.5 pr-3">Gen</th>
              <th className="py-2.5 pr-3">Age</th>
              <th className="py-2.5 pr-3">Energy</th>
              <th className="py-2.5 pr-3">Intel</th>
              <th className="py-2.5 pr-3">Offspring</th>
              <th className="py-2.5 pr-3">Role</th>
              <th className="py-2.5">Inspect</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#232833] font-mono-num">
            {filtered.slice(0, 100).map((o) => (
              <tr key={o.id} className="hover:bg-[#1E222A]">
                <td className="py-2 pr-3 text-cyan-300">{o.id}</td>
                <td className="py-2 pr-3">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: o.color }} />
                    {o.species_id}
                  </span>
                </td>
                <td className="py-2 pr-3">
                  <span className={o.alive ? 'text-teal-300' : 'text-rose-400'}>
                    {o.alive ? o.stage : o.death_cause || 'deceased'}
                  </span>
                </td>
                <td className="py-2 pr-3">{o.gen}</td>
                <td className="py-2 pr-3">{o.age}</td>
                <td className="py-2 pr-3">{o.energy.toFixed(1)}</td>
                <td className="py-2 pr-3">{o.intel.toFixed(3)}</td>
                <td className="py-2 pr-3">{o.offspring_count ?? 0}</td>
                <td className="py-2 pr-3 text-slate-300 font-sans">{o.role}</td>
                <td className="py-2">
                  <button
                    onClick={() => onSelectOrganism(o.id)}
                    className="px-2.5 py-1 rounded bg-[#232833] text-slate-200 hover:bg-cyan-500 hover:text-[#091015] font-sans"
                  >
                    Profile
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
};

export const DigitalBrainLabPanel: React.FC<{
  organisms: CompactOrganism[];
  history: SimMetricsPoint[];
  onSelectOrganism: (id: string) => void;
}> = ({ organisms, history, onSelectOrganism }) => {
  const [topProfile, setTopProfile] = useState<OrganismProfile | null>(null);
  const [intelOverview, setIntelOverview] = useState<any>(null);
  const [algoFilter, setAlgoFilter] = useState<'all' | 'included' | 'rejected'>('all');
  const [algoQuery, setAlgoQuery] = useState('');
  const [ckptMsg, setCkptMsg] = useState<string | null>(null);
  const topOrg = [...organisms].sort((a, b) => b.intel - a.intel)[0];

  const loadOverview = () => {
    evoliaApi.getIntelligenceOverview().then(setIntelOverview).catch(() => {});
  };

  useEffect(() => {
    loadOverview();
  }, [organisms.length]);

  useEffect(() => {
    if (topOrg) {
      evoliaApi.getOrganism(topOrg.id).then(setTopProfile).catch(() => {});
    }
  }, [topOrg?.id]);

  const gov = intelOverview?.governance;
  const inv = intelOverview?.invariants;
  const qd = intelOverview?.map_elites;
  const popBench = intelOverview?.population_benchmarks;
  const cVal = intelOverview?.construction_validation;
  const algos: any[] = intelOverview?.algorithm_registry?.algorithms || [];
  const filteredAlgos = algos.filter((a) => {
    const matchStatus =
      algoFilter === 'all' ||
      (algoFilter === 'included' && a.status !== 'rejected_deferred') ||
      (algoFilter === 'rejected' && a.status === 'rejected_deferred');
    const q = algoQuery.trim().toLowerCase();
    const matchQ =
      !q ||
      a.name.toLowerCase().includes(q) ||
      a.category.toLowerCase().includes(q) ||
      a.justification.toLowerCase().includes(q);
    return matchStatus && matchQ;
  });

  const firstHub: any = intelOverview?.species_hubs ? Object.values(intelOverview.species_hubs)[0] : null;

  return (
    <div className="space-y-6 animate-panel">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <MathFormula
          label="Clipped PPO Objective & Advantage Estimate"
          tex={String.raw`\mathcal{L}^{\mathrm{CLIP}}(\theta) = \hat{\mathbb{E}}_t\!\left[\min\!\left(r_t(\theta)\hat{A}_t,\;\mathrm{clip}(r_t(\theta), 1-\epsilon, 1+\epsilon)\hat{A}_t\right)\right]`}
        />
        <MathFormula
          label="Metabolic Efficiency & World-Model ECE"
          tex={String.raw`\eta_{\mathrm{cog}} = \frac{I_{\mathrm{cog}}}{E_{\mathrm{brain}}+\delta},\quad \mathrm{ECE}=\sum_{m=1}^{M}\frac{|B_m|}{N}\left|\mathrm{acc}(B_m)-\mathrm{conf}(B_m)\right|`}
        />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title="Population Intelligence & Learning Trajectory"
          subtitle="Derived from 12 empirical benchmarks, PPO updates, and differentiable memory impact"
        >
          <MultiSeriesChart
            data={history as any}
            series={[
              { key: 'avg_intelligence', label: 'Mean Composite Index', color: '#06B6D4' },
              { key: 'avg_fitness', label: 'Mean Fitness', color: '#14B8A6' },
            ]}
            height={200}
          />
        </Card>

        <Card
          title="Top Cognitive Agent Neural Topology"
          subtitle={topProfile ? `${topProfile.organism_id} (${topProfile.species_name})` : 'Inspecting top agent'}
        >
          {topProfile ? (
            <div className="space-y-4">
              <div className="grid grid-cols-3 gap-2 text-xs font-mono-num">
                <div className="p-3 rounded bg-[#14171D] border border-[#262B35]">
                  <div className="text-slate-400">Neurons</div>
                  <div className="text-lg font-semibold text-cyan-300">{topProfile.brain.total_neurons}</div>
                </div>
                <div className="p-3 rounded bg-[#14171D] border border-[#262B35]">
                  <div className="text-slate-400">Connections</div>
                  <div className="text-lg font-semibold text-teal-300">{topProfile.brain.active_connections}</div>
                </div>
                <div className="p-3 rounded bg-[#14171D] border border-[#262B35]">
                  <div className="text-slate-400">PPO Updates</div>
                  <div className="text-lg font-semibold text-amber-300">{topProfile.brain.learning_updates}</div>
                </div>
              </div>
              <div className="flex items-center justify-between text-xs text-slate-300">
                <span>
                  Mode <span className="font-mono-num text-cyan-300">{topProfile.brain.policy_mode || 'ppo_sparse'}</span> · Cost{' '}
                  <span className="font-mono-num text-slate-100">{topProfile.brain.metabolic_cost}</span>/tick
                </span>
                <button
                  onClick={() => onSelectOrganism(topProfile.organism_id)}
                  className="px-3 py-1.5 rounded bg-cyan-500/15 border border-cyan-500/40 text-cyan-300 hover:bg-cyan-500/25"
                >
                  Open Full Brain Inspector
                </button>
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-500">Waiting for organism brain telemetry...</div>
          )}
        </Card>
      </div>

      {intelOverview && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card
              title="Model Governance & Safety Audits"
              subtitle={`Version ${gov?.governance_version} · Hash ${gov?.hyperparams_hash}`}
            >
              <div className="space-y-2.5 text-xs">
                <div className="grid grid-cols-2 gap-2 font-mono-num">
                  <div className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
                    <div className="text-slate-400">Physical Invariants</div>
                    <div className={inv?.all_passed ? 'text-teal-300 font-semibold' : 'text-rose-400 font-semibold'}>
                      {inv?.all_passed ? 'ALL PASSED' : 'VIOLATION'}
                    </div>
                  </div>
                  <div className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
                    <div className="text-slate-400">Reward-Hacking Audit</div>
                    <div className={gov?.reward_hacking_audit?.status === 'aligned' ? 'text-cyan-300 font-semibold' : 'text-amber-300 font-semibold'}>
                      {gov?.reward_hacking_audit?.status} (r={gov?.reward_hacking_audit?.reward_outcome_corr ?? 0})
                    </div>
                  </div>
                  <div className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
                    <div className="text-slate-400">MAP-Elites QD</div>
                    <div className="text-slate-100 font-semibold">
                      {qd?.occupied_niches}/{qd?.total_niches} ({((qd?.coverage_ratio || 0) * 100).toFixed(0)}%)
                    </div>
                  </div>
                  <div className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
                    <div className="text-slate-400">Build Validation Pass</div>
                    <div className="text-slate-100 font-semibold">
                      {((cVal?.pass_rate ?? 1) * 100).toFixed(0)}% ({cVal?.rejected ?? 0} rej)
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    onClick={async () => {
                      const r = await evoliaApi.createModelCheckpoint(`T${intelOverview.tick}`);
                      setCkptMsg(`Saved ${r.checkpoint.checkpoint_id}`);
                      loadOverview();
                    }}
                    className="px-3 py-1.5 rounded bg-cyan-500/15 border border-cyan-500/40 text-cyan-300 hover:bg-cyan-500/25"
                  >
                    Checkpoint Weights
                  </button>
                  {gov?.checkpoints?.[0] && (
                    <button
                      onClick={async () => {
                        const r = await evoliaApi.rollbackModelCheckpoint(gov.checkpoints[0].checkpoint_id);
                        setCkptMsg(`Rolled back ${r.rollback.restored_hubs} hubs, ${r.rollback.restored_brains} brains`);
                        loadOverview();
                      }}
                      className="px-3 py-1.5 rounded bg-[#232833] text-slate-200 hover:bg-amber-500/20 hover:text-amber-300"
                    >
                      Rollback Latest
                    </button>
                  )}
                  {ckptMsg && <span className="text-[11px] font-mono-num text-teal-300">{ckptMsg}</span>}
                </div>
                <p className="text-[11px] text-slate-400 leading-snug">{gov?.affective_disclaimer}</p>
              </div>
            </Card>

            <Card
              title="Shared Species Hubs & World-Model Calibration"
              subtitle="Batched 2D CNN, RND Curiosity, GAT Context, and 2-Head Deep Ensemble"
            >
              {firstHub ? (
                <div className="space-y-2.5 text-xs font-mono-num">
                  <div className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
                    <div className="text-slate-400 font-sans">Perception (CNN Autoencoder + RND)</div>
                    <div className="text-cyan-300 mt-0.5">
                      Updates: {firstHub.perception?.updates} · Recon MSE: {firstHub.perception?.last_recon_loss} · RND Loss:{' '}
                      {firstHub.perception?.last_rnd_loss}
                    </div>
                  </div>
                  <div className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
                    <div className="text-slate-400 font-sans">World Model Ensemble Calibration & MPC</div>
                    <div className="text-teal-300 mt-0.5">
                      MSE: {firstHub.world_model?.prediction_mse} · ECE: {firstHub.world_model?.ece} · Epistemic σ:{' '}
                      {firstHub.world_model?.epistemic_std}
                    </div>
                  </div>
                  <div className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
                    <div className="text-slate-400 font-sans">Social GAT + MAPPO Centralized Critic</div>
                    <div className="text-slate-200 mt-0.5">
                      Critic Loss: {firstHub.social_gat?.last_critic_loss} · Updates: {firstHub.social_gat?.updates}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="text-xs text-slate-400">Initializing species hubs...</div>
              )}
            </Card>

            <Card
              title="12-Axis Population Benchmarks"
              subtitle={`Version ${popBench?.benchmark_version} (n=${popBench?.population_sampled} living sampled)`}
            >
              <div className="space-y-1.5 max-h-[235px] overflow-y-auto pr-1 text-xs">
                {Object.entries(popBench?.axes || {}).map(([ax, st]: [string, any]) => (
                  <div key={ax} className="space-y-0.5">
                    <div className="flex justify-between font-mono-num">
                      <span className="text-slate-300 capitalize font-sans">{ax.replace(/_/g, ' ')}</span>
                      <span className="text-cyan-300">
                        {Number(st.mean).toFixed(3)} ± {Number(st.se).toFixed(3)}
                      </span>
                    </div>
                    <div className="h-1 bg-[#14171D] rounded overflow-hidden">
                      <div className="h-full bg-teal-400" style={{ width: `${Math.min(100, Number(st.mean) * 100)}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <Card
            title={`Neural Algorithm Research & Justification Matrix (${intelOverview?.algorithm_registry?.total_evaluated || 0} Evaluated)`}
            subtitle="Explicit technical inclusion vs rejection audit across topologies, RL, MARL, neuroevolution, world models, and generative methods"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div className="flex gap-2 text-xs">
                {[
                  { id: 'all', label: `All (${algos.length})` },
                  { id: 'included', label: `Included (${(intelOverview?.algorithm_registry?.counts?.included_core || 0) + (intelOverview?.algorithm_registry?.counts?.included_experimental || 0)})` },
                  { id: 'rejected', label: `Rejected (${intelOverview?.algorithm_registry?.counts?.rejected_deferred || 0})` },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() => setAlgoFilter(tab.id as any)}
                    className={`px-3 py-1.5 rounded-lg border ${
                      algoFilter === tab.id
                        ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-300 font-medium'
                        : 'bg-[#14171D] border-[#262B35] text-slate-300'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
              <input
                type="text"
                value={algoQuery}
                onChange={(e) => setAlgoQuery(e.target.value)}
                placeholder="Search PPO, GAT, Dreamer, PINNs..."
                className="px-3 py-1.5 rounded-lg bg-[#111318] border border-[#2A2F3A] text-xs text-slate-100 w-64"
              />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-[380px] overflow-y-auto pr-1 text-xs">
              {filteredAlgos.map((a) => (
                <div key={a.id} className="p-3 rounded-lg bg-[#14171D] border border-[#262B35] space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-100">{a.name}</span>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-mono-num border shrink-0 ${
                        a.status === 'included_core'
                          ? 'border-teal-500/40 bg-teal-500/10 text-teal-300'
                          : a.status === 'included_experimental'
                          ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-300'
                          : 'border-slate-600 bg-slate-800/50 text-slate-400'
                      }`}
                    >
                      {a.status.replace('_', ' ')}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400 font-mono-num">
                    {a.category} · {a.io_schema}
                  </div>
                  <div className="text-slate-300 leading-snug">{a.justification}</div>
                  <div className="text-[11px] text-slate-500">Cost: {a.cost}</div>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </div>
  );
};

export const EvolutionLabPanel: React.FC = () => {
  const [data, setData] = useState<{ species: SpeciesRecord[]; metrics_history: SimMetricsPoint[] } | null>(null);

  useEffect(() => {
    evoliaApi.getEvolution().then(setData).catch(() => {});
  }, []);

  return (
    <div className="space-y-6 animate-panel">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <MathFormula
          label="Shannon Species Diversity & Simpson Evenness"
          tex={String.raw`H' = -\sum_{k=1}^{K} p_k \ln p_k,\quad D = 1 - \sum_{k=1}^{K} p_k^2`}
        />
        <MathFormula
          label="Allometric Metabolic Expenditure"
          tex={String.raw`E_{\mathrm{step}} = \frac{0.34\,S_{\mathrm{body}}^{1.1}}{\eta_{\mathrm{eff}}} + 8.0\,E_{\mathrm{brain}}`}
        />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Interactive Phylogenetic Lineage Tree" subtitle="Speciation events triggered by genetic distance divergence">
          <PhylogeneticTreeSVG species={data?.species || []} />
        </Card>
        <Card title="Genetic Diversity & Mean Lifespan" subtitle="Pairwise normalized genome distance across living population">
          <MultiSeriesChart
            data={(data?.metrics_history || []) as any}
            series={[
              { key: 'genetic_diversity', label: 'Genetic Diversity', color: '#06B6D4' },
              { key: 'active_species', label: 'Active Species', color: '#14B8A6' },
            ]}
            height={220}
          />
        </Card>
      </div>

      <Card title="Species Catalog" subtitle="Lineage ancestry, peak populations, births, deaths, and extinction ticks">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {(data?.species || []).map((sp) => (
            <div key={sp.species_id} className="p-4 rounded-lg bg-[#14171D] border border-[#262B35]">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-3 h-3 rounded-full" style={{ backgroundColor: sp.color_hex }} />
                  <span className="font-medium text-sm text-slate-100">{sp.name}</span>
                </div>
                <span className="text-xs font-mono-num text-slate-400">{sp.species_id}</span>
              </div>
              <div className="grid grid-cols-3 gap-2 mt-3 text-xs font-mono-num">
                <div>
                  <div className="text-slate-500">Living</div>
                  <div className="text-cyan-300">{sp.living_population}</div>
                </div>
                <div>
                  <div className="text-slate-500">Peak</div>
                  <div className="text-slate-200">{sp.peak_population}</div>
                </div>
                <div>
                  <div className="text-slate-500">Births</div>
                  <div className="text-teal-300">{sp.total_births}</div>
                </div>
              </div>
              <div className="text-xs text-slate-400 mt-2">
                {sp.extinct_tick ? `Extinct at tick ${sp.extinct_tick}` : `Origin tick ${sp.origin_tick} · Shape: ${sp.morphology_shape}`}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};

export const EmotionSocialPanel: React.FC<{ onSelectOrganism: (id: string) => void }> = ({ onSelectOrganism }) => {
  const [social, setSocial] = useState<any>(null);

  useEffect(() => {
    evoliaApi.getSocial().then(setSocial).catch(() => {});
  }, []);

  if (!social) return <div className="text-xs text-slate-400">Loading social & affective metrics...</div>;

  return (
    <div className="space-y-6 animate-panel">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <MathFormula
          label="Homeostatic Valence-Arousal Contagion"
          tex={String.raw`v_t = 0.72\,v_{t-1} + 0.28\left(v^*_t + \kappa\bar{v}_{\mathcal{N}_t}\right)`}
        />
        <MathFormula
          label="Symbolic Mutual Information & Trust Ratio"
          tex={String.raw`I(S;E) = \sum_{s,e} p(s,e)\log_2\frac{p(s,e)}{p(s)p(e)},\quad R_{\mathrm{coop}} = \frac{\sum C_{ab}}{\sum C_{ab} + \sum K_{ab}}`}
        />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Population Affective Profile" subtitle="Mean simulated emotional state across living organisms">
          <EmotionRadar8 emotions={social.avg_emotions || {}} size={250} />
        </Card>

        <Card title="Emergent Communication Convention Matrix" subtitle="Frequency of symbols (0..7) emitted across behavioral contexts">
          <div className="grid grid-cols-2 gap-2.5 mb-4 text-xs font-mono-num">
            <div className="p-3 rounded bg-[#14171D] border border-[#262B35]">
              <div className="text-slate-400">Signal Accuracy</div>
              <div className="text-lg text-cyan-300">{((social.communication?.signal_accuracy || 0) * 100).toFixed(1)}%</div>
            </div>
            <div className="p-3 rounded bg-[#14171D] border border-[#262B35]">
              <div className="text-slate-400">Convention Convergence</div>
              <div className="text-lg text-teal-300">{((social.communication?.convention_convergence || 0) * 100).toFixed(1)}%</div>
            </div>
          </div>
          <div className="space-y-1.5 text-xs font-mono-num">
            {(social.communication?.contexts || []).map((ctx: string, rIdx: number) => {
              const row: number[] = social.communication?.convention_matrix?.[rIdx] || [];
              const rowMax = Math.max(1, ...row);
              return (
                <div key={ctx} className="flex items-center gap-2">
                  <span className="w-28 text-slate-400 truncate">{ctx}</span>
                  <div className="flex-1 grid grid-cols-8 gap-1">
                    {row.map((cnt, cIdx) => {
                      const alpha = Math.min(0.95, 0.08 + (cnt / rowMax) * 0.85);
                      return (
                        <div
                          key={cIdx}
                          className="h-5 rounded flex items-center justify-center text-[10px]"
                          style={{ backgroundColor: cnt > 0 ? `rgba(6, 182, 212, ${alpha})` : '#14171D' }}
                          title={`${ctx} -> Symbol ${cIdx}: ${cnt}`}
                        >
                          {cnt > 0 ? cnt : ''}
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      <Card title="Active Social Relationship Bonds" subtitle="Familiarity, trust, cooperation, and conflict tracked from direct interactions">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs font-mono-num">
          {(social.relationship_edges || []).slice(0, 18).map((e: any, i: number) => (
            <div key={i} className="p-3 rounded-lg bg-[#14171D] border border-[#262B35] flex items-center justify-between">
              <div>
                <button onClick={() => onSelectOrganism(e.org_a)} className="text-cyan-300 hover:underline">{e.org_a}</button>
                <span className="text-slate-500 mx-1.5">↔</span>
                <button onClick={() => onSelectOrganism(e.org_b)} className="text-cyan-300 hover:underline">{e.org_b}</button>
              </div>
              <div className="text-slate-300">
                trust {e.trust.toFixed(2)} · n={e.interaction_count}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};

export const InventionMuseumPanel: React.FC<{
  mode: 'museum' | 'construction' | 'civilization';
  onSelectOrganism: (id: string) => void;
}> = ({ mode, onSelectOrganism }) => {
  const [data, setData] = useState<{ inventions: InventionItem[]; structures: StructureItem[]; civilization: any } | null>(
    null
  );

  useEffect(() => {
    evoliaApi.getInnovation().then(setData).catch(() => {});
  }, []);

  if (!data) return <div className="text-xs text-slate-400">Loading simulation records...</div>;

  if (mode === 'civilization') {
    const civ = data.civilization;
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
            <div className="text-xs text-slate-400">Active Settlements</div>
            <div className="text-2xl font-mono-num font-semibold text-teal-300 mt-1">{civ.active_communities}</div>
          </div>
          <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
            <div className="text-xs text-slate-400">Settled Population</div>
            <div className="text-2xl font-mono-num font-semibold text-cyan-300 mt-1">{civ.settled_population}</div>
          </div>
          <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
            <div className="text-xs text-slate-400">Economic Trade Volume</div>
            <div className="text-2xl font-mono-num font-semibold text-amber-300 mt-1">{civ.total_trade_volume}</div>
          </div>
          <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
            <div className="text-xs text-slate-400">Cultural Transmissions</div>
            <div className="text-2xl font-mono-num font-semibold text-slate-100 mt-1">{civ.cultural_transmissions}</div>
          </div>
        </div>

        <Card title="Emergent Communities & Settlements" subtitle="Detected organically from spatial clustering, trust edges, and shared structures">
          {civ.communities.length === 0 ? (
            <p className="text-xs text-slate-400">
              No persistent settlements detected yet. Communities emerge naturally once 4+ organisms cluster with positive ties.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {civ.communities.map((c: any) => (
                <div key={c.community_id} className="p-4 rounded-xl bg-[#14171D] border border-[#262B35] space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-semibold text-slate-100">{c.name}</h4>
                      <div className="text-xs font-mono-num text-slate-400">
                        Center ({c.center_x}, {c.center_y}) · Founded T{c.founded_tick}
                      </div>
                    </div>
                    <span className="px-2.5 py-1 rounded text-xs font-mono-num bg-teal-500/15 text-teal-300">
                      Cohesion {c.cohesion_score.toFixed(2)}
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-xs font-mono-num">
                    <div>Members: <span className="text-cyan-300">{c.member_count}</span></div>
                    <div>Structures: <span className="text-slate-100">{c.structure_count}</span></div>
                    <div>Trade: <span className="text-amber-300">{c.trade_volume}</span></div>
                  </div>
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    {Object.entries(c.roles_histogram || {}).map(([role, count]) => (
                      <span key={role} className="px-2 py-0.5 rounded bg-[#1B1F27] border border-[#2A2F3A] text-slate-300">
                        {role}: {String(count)}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {mode === 'construction' && (
        <Card title="Active Constructed Structures" subtitle="Physically validated structures providing shelter, defense, bridges, and storage">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
            {data.structures.length === 0 ? (
              <p className="text-slate-400">Organisms are still gathering wood, stone, and minerals before building.</p>
            ) : (
              data.structures.slice(0, 30).map((s) => (
                <div key={s.structure_id} className="p-3.5 rounded-lg bg-[#14171D] border border-[#262B35] flex gap-3">
                  <BlueprintSVG components={s.components} />
                  <div className="space-y-1">
                    <div className="font-mono-num text-cyan-300 font-medium">{s.structure_id} ({s.kind})</div>
                    <div className="text-slate-300">At ({s.x}, {s.y}) · Durability {(s.durability * 100).toFixed(0)}%</div>
                    <div className="text-slate-400 font-mono-num">
                      Shelter +{s.shelter_bonus.toFixed(2)} · Uses {s.usage_count}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>
      )}

      <Card
        title="Invention Museum"
        subtitle="Permanent archive of authentic blueprint discoveries created by organisms during simulation"
      >
        {data.inventions.length === 0 ? (
          <p className="text-xs text-slate-400">
            No novel inventions have been registered yet. Let the simulation run so organisms experiment with materials.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.inventions.map((inv) => (
              <div key={inv.invention_id} className="p-4 rounded-xl bg-[#14171D] border border-[#262B35] flex gap-4">
                <BlueprintSVG components={inv.components} />
                <div className="flex-1 space-y-1.5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm text-slate-100">{inv.name}</span>
                    <span className="font-mono-num text-amber-300">Adoptions: {inv.adoption_count}</span>
                  </div>
                  <div className="text-slate-400">
                    Problem solved: <span className="text-teal-300">{inv.original_problem.replace('_', ' ')}</span>
                  </div>
                  <div className="text-slate-400 font-mono-num">
                    Creator:{' '}
                    <button onClick={() => onSelectOrganism(inv.creator_organism_id)} className="text-cyan-300 hover:underline">
                      {inv.creator_organism_id}
                    </button>{' '}
                    · Gen {inv.generation_discovered} · Tick {inv.tick_discovered}
                  </div>
                  <div className="flex gap-3 font-mono-num pt-1 text-slate-300">
                    <span>Novelty {inv.novelty_score.toFixed(2)}</span>
                    <span>Utility {inv.utility_score.toFixed(2)}</span>
                    <span>Efficiency {inv.efficiency_score.toFixed(2)}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};

export const AnalyticsExperimentsPanel: React.FC<{ history: SimMetricsPoint[] }> = ({ history }) => {
  const [presets, setPresets] = useState<Record<string, any>>({});
  const [expHistory, setExpHistory] = useState<any[]>([]);
  const [running, setRunning] = useState(false);
  const [selectedPreset, setSelectedPreset] = useState('learning_ablation');

  useEffect(() => {
    evoliaApi.listExperiments().then((r) => {
      setPresets(r.presets);
      setExpHistory(r.history);
    }).catch(() => {});
  }, []);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await evoliaApi.runExperiment({ preset_key: selectedPreset, seeds: [101, 202, 303], ticks: 70 });
      setExpHistory((prev) => [res, ...prev]);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6 animate-panel">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <MathFormula
          label="Two-Sample Effect Size & Welch Statistic"
          tex={String.raw`d = \frac{\bar{X}_1-\bar{X}_2}{\sqrt{\frac{1}{2}(s_1^2+s_2^2)}},\quad t = \frac{\bar{X}_1-\bar{X}_2}{\sqrt{s_1^2/n_1 + s_2^2/n_2}}`}
        />
        <MathFormula
          label="95% Student-t Confidence Interval"
          tex={String.raw`\mathrm{CI}_{0.95} = \bar{X} \pm t_{0.025,\,n-1}\,\frac{s}{\sqrt{n}}`}
        />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Construction, Innovation & Civilization Growth">
          <MultiSeriesChart
            data={history as any}
            series={[
              { key: 'structures', label: 'Structures', color: '#06B6D4' },
              { key: 'inventions', label: 'Inventions', color: '#F59E0B' },
              { key: 'communities', label: 'Communities', color: '#14B8A6' },
            ]}
            height={200}
          />
        </Card>
        <Card title="Communication & Economic Trade Telemetry">
          <MultiSeriesChart
            data={history as any}
            series={[
              { key: 'signal_accuracy', label: 'Signal Accuracy', color: '#38BDF8' },
              { key: 'convention_convergence', label: 'Convention Convergence', color: '#34D399' },
            ]}
            height={200}
          />
        </Card>
      </div>

      <Card
        title="Controlled Multi-Seed Experiment Runner"
        subtitle="Compare paired simulation rules across identical seeds (correlation is reported without overclaiming causation)"
      >
        <div className="flex flex-wrap items-center gap-3 mb-5">
          <select
            value={selectedPreset}
            onChange={(e) => setSelectedPreset(e.target.value)}
            className="px-3 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-sm text-slate-100"
          >
            {Object.entries(presets).map(([k, v]) => (
              <option key={k} value={k}>{v.name}</option>
            ))}
          </select>
          <button
            onClick={handleRun}
            disabled={running}
            className="px-4 py-2 rounded-lg bg-cyan-500 text-[#091015] font-semibold text-sm hover:bg-cyan-400 disabled:opacity-50 flex items-center gap-1.5"
          >
            <FlaskConical className="w-4 h-4" />
            {running ? 'Running Paired Seeds...' : 'Run Controlled Experiment'}
          </button>
        </div>

        <div className="space-y-4">
          {expHistory.map((exp) => (
            <div key={exp.experiment_id} className="p-4 rounded-xl bg-[#14171D] border border-[#262B35] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="font-semibold text-slate-100">{exp.name}</h4>
                <div className="flex items-center gap-2 text-xs font-mono-num">
                  {exp.invariants_all_passed !== undefined && (
                    <span className={exp.invariants_all_passed ? 'text-teal-300' : 'text-rose-400'}>
                      Invariants: {exp.invariants_all_passed ? 'PASS' : 'FAIL'}
                    </span>
                  )}
                  <span className="text-slate-400">{exp.experiment_id}</span>
                </div>
              </div>
              <p className="text-xs text-slate-400">{exp.hypothesis}</p>
              {exp.statistical_comparisons && Object.keys(exp.statistical_comparisons).length > 0 && (
                <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-[11px] font-mono-num">
                  {Object.entries(exp.statistical_comparisons).map(([metric, cmp]: [string, any]) => (
                    <div key={metric} className="p-2 rounded bg-[#181B21] border border-[#2A2F3A]">
                      <div className="text-slate-400">{metric}</div>
                      <div className="text-cyan-300">
                        Δ {cmp.delta_mean >= 0 ? '+' : ''}{cmp.delta_mean} · d={cmp.cohens_d} · p={cmp.p_value}
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs font-mono-num">
                {(exp.results || []).map((r: any) => (
                  <div key={r.result_id} className="p-3 rounded bg-[#181B21] border border-[#2A2F3A]">
                    <div className="text-cyan-300 font-medium mb-1">
                      {r.variant_name} (Seed {r.seed}, {r.ticks_run} ticks)
                    </div>
                    <div className="grid grid-cols-2 gap-1 text-slate-300">
                      <span>Pop: {r.metrics.final_population}</span>
                      <span>Intel: {r.metrics.avg_intelligence}</span>
                      <span>Inventions: {r.metrics.inventions}</span>
                      <span>Signal Acc: {r.metrics.signal_accuracy}</span>
                      {r.world_model_ece !== undefined && <span>WM ECE: {r.world_model_ece}</span>}
                      {r.qd_coverage !== undefined && <span>QD Cov: {(r.qd_coverage * 100).toFixed(0)}%</span>}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};

export const HistoricalTimelinePanel: React.FC<{ onRestored: () => void }> = ({ onRestored }) => {
  const [snapshots, setSnapshots] = useState<any[]>([]);
  const [events, setEvents] = useState<SimEvent[]>([]);
  const [filter, setFilter] = useState<string>('');

  const load = () => {
    evoliaApi.listSnapshots().then((r) => setSnapshots(r.snapshots)).catch(() => {});
    evoliaApi.getEvents(filter || undefined).then((r) => setEvents(r.events)).catch(() => {});
  };

  useEffect(load, [filter]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <Card title="Saved World Snapshots & Replay" subtitle="Restore deterministic universe state at any saved checkpoint">
        <div className="space-y-2.5 max-h-[460px] overflow-y-auto">
          {snapshots.map((s) => (
            <div key={s.snapshot_id} className="p-3.5 rounded-lg bg-[#14171D] border border-[#262B35] flex items-center justify-between text-xs">
              <div>
                <div className="font-mono-num text-cyan-300">Tick {s.tick} · Gen {s.generation_max}</div>
                <div className="text-slate-400 mt-0.5 font-mono-num">
                  Pop {s.population} · Species {s.species_count} · Intel {Number(s.avg_intelligence).toFixed(3)}
                </div>
              </div>
              {s.restorable !== false ? (
                <button
                  onClick={async () => {
                    await evoliaApi.restoreSnapshot(s.snapshot_id);
                    onRestored();
                  }}
                  className="px-3 py-1.5 rounded bg-[#232833] text-slate-200 hover:bg-cyan-500 hover:text-[#091015] flex items-center gap-1"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Restore
                </button>
              ) : (
                <span className="text-[11px] font-mono-num text-slate-500">Archived Metrics</span>
              )}
            </div>
          ))}
        </div>
      </Card>

      <Card title="Chronological Simulation Event Ledger" subtitle="Speciation, extinction, invention, and environmental records">
        <div className="flex gap-2 mb-3 flex-wrap">
          {['', 'speciation', 'extinction', 'invention', 'environment'].map((f) => (
            <button
              key={f || 'all'}
              onClick={() => setFilter(f)}
              className={`px-2.5 py-1 rounded text-xs capitalize ${
                filter === f ? 'bg-cyan-500 text-[#091015] font-semibold' : 'bg-[#14171D] text-slate-300 border border-[#262B35]'
              }`}
            >
              {f || 'all'}
            </button>
          ))}
        </div>
        <div className="space-y-2 max-h-[420px] overflow-y-auto text-xs">
          {events.map((ev) => (
            <div key={ev.event_id} className="p-2.5 rounded bg-[#14171D] border border-[#262B35]">
              <div className="flex justify-between font-mono-num text-slate-400 mb-0.5">
                <span className="uppercase text-cyan-300">{ev.event_type}</span>
                <span>Tick {ev.tick}</span>
              </div>
              <div className="text-slate-200">{ev.summary}</div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};

export const SettingsPanel: React.FC<{
  health: any;
  speed: number;
  onChangeSpeed: (tps: number) => void;
}> = ({ health, speed, onChangeSpeed }) => {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <Card title="Simulation Runtime Parameters" subtitle="Adjust background daemon tick frequency on host PC">
        <div className="space-y-4 text-sm">
          <div>
            <div className="flex justify-between text-xs text-slate-300 mb-2">
              <span>Simulation Speed (ticks / second)</span>
              <span className="font-mono-num text-cyan-300">{speed} tps</span>
            </div>
            <input
              type="range"
              min={1}
              max={20}
              step={1}
              value={speed}
              onChange={(e) => onChangeSpeed(Number(e.target.value))}
              className="w-full accent-cyan-500"
            />
          </div>
          <div className="p-3.5 rounded-lg bg-[#14171D] border border-[#262B35] text-xs font-mono-num space-y-1.5">
            <div>Backend Status: <span className="text-teal-300">{health?.status || 'connecting'}</span></div>
            <div>Gemini Configured: <span className="text-cyan-300">{String(health?.gemini_configured)} ({health?.gemini_model})</span></div>
            <div>AI Queries Served: <span className="text-slate-200">{health?.ai_requests_total ?? 0}</span></div>
          </div>
        </div>
      </Card>

      <Card title="Permission Architecture & God Mode Gate" subtitle="PRD Section 11 security boundary">
        <div className="p-4 rounded-xl bg-[#14171D] border border-[#262B35] space-y-3">
          <div className="flex items-center gap-2 text-amber-300 text-sm font-medium">
            <Lock className="w-4 h-4" />
            Observer Mode Active (God Mode Locked)
          </div>
          <p className="text-xs text-slate-400 leading-relaxed">
            Direct terrain editing, disaster injection, and species spawning are disabled in the default Observer
            release. Gemini AI tools are strictly read-only and cannot mutate simulation state.
          </p>
          <div className="flex items-center gap-2 text-xs font-mono-num text-slate-400">
            <ShieldAlert className="w-4 h-4 text-slate-500" />
            ENV gate: EVOLIA_GOD_MODE_ENABLED = {String(health?.god_mode_enabled ?? false)}
          </div>
        </div>
      </Card>
    </div>
  );
};
