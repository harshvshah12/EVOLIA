import React, { useState } from 'react';
import { X, Brain, Dna, Heart, Database, GitBranch, Hammer, Wand2 } from 'lucide-react';
import { evoliaApi } from '../api/client';
import { OrganismProfile } from '../types/evolia';
import { EmotionRadar8 } from './Charts';

interface Props {
  profile: OrganismProfile | null;
  loading: boolean;
  godModeEnabled: boolean;
  onClose: () => void;
  onSelectOrganism: (id: string) => void;
  onProfileUpdated: (id: string) => void;
}

export const OrganismInspectorDrawer: React.FC<Props> = ({
  profile,
  loading,
  godModeEnabled,
  onClose,
  onSelectOrganism,
  onProfileUpdated,
}) => {
  const [tab, setTab] = useState<'overview' | 'brain' | 'genome' | 'memory' | 'social' | 'god'>('overview');

  if (!profile && !loading) return null;

  return (
    <aside className="fixed inset-y-0 right-0 z-40 w-full max-w-[420px] lg:static lg:w-[400px] lg:shrink-0 bg-[#161920] border-l border-[#2A2F3A] flex flex-col shadow-2xl">
      <div className="flex items-center justify-between px-5 py-4 border-b border-[#2A2F3A]">
        <div>
          <div className="flex items-center gap-2.5">
            <span
              className="w-2.5 h-2.5 rounded-full"
              style={{ backgroundColor: profile?.species_color || '#06B6D4' }}
            />
            <h2 className="text-lg font-semibold tracking-tight text-slate-100">
              {profile ? profile.organism_id : 'Loading organism...'}
            </h2>
            {profile && (
              <span
                className={`px-2 py-0.5 text-xs font-mono-num rounded border ${
                  profile.alive
                    ? 'border-teal-500/40 bg-teal-500/10 text-teal-300'
                    : 'border-rose-500/40 bg-rose-500/10 text-rose-300'
                }`}
              >
                {profile.alive ? profile.lifecycle_stage : `deceased (T${profile.death_tick})`}
              </span>
            )}
          </div>
          {profile && (
            <p className="text-xs text-slate-400 mt-0.5">
              {profile.species_name} · Gen {profile.generation} · {profile.evo_stage_label || `Stage ${profile.evo_stage ?? 0}`} · {profile.role}
            </p>
          )}
        </div>
        <button
          onClick={onClose}
          className="p-2 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-[#232833] transition-colors"
          aria-label="Close inspector"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {loading || !profile ? (
        <div className="p-6 space-y-4">
          <div className="h-20 rounded-lg bg-[#1F232B] animate-pulse" />
          <div className="h-44 rounded-lg bg-[#1F232B] animate-pulse" />
          <div className="h-32 rounded-lg bg-[#1F232B] animate-pulse" />
        </div>
      ) : (
        <>
          <div className="flex border-b border-[#2A2F3A] px-2 justify-between shrink-0 overflow-x-auto">
            {[
              { id: 'overview', label: 'Vitals', icon: Heart },
              { id: 'brain', label: 'Brain', icon: Brain },
              { id: 'genome', label: 'Genome', icon: Dna },
              { id: 'memory', label: 'Memory', icon: Database },
              { id: 'social', label: 'Lineage', icon: GitBranch },
              ...(godModeEnabled ? [{ id: 'god', label: 'God', icon: Wand2 }] : []),
            ].map((t) => {
              const Icon = t.icon;
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id as any)}
                  className={`flex items-center gap-1 px-2 py-2.5 text-xs font-medium border-b-2 transition-colors whitespace-nowrap ${
                    active
                      ? 'border-cyan-400 text-cyan-300'
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {t.label}
                </button>
              );
            })}
          </div>

          <div className="flex-1 overflow-y-auto p-5 space-y-5 text-sm">
            {tab === 'overview' && (
              <>
                <div className="grid grid-cols-3 gap-2.5">
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-xs text-slate-400">Energy</div>
                    <div className="text-base font-mono-num font-semibold text-cyan-300 mt-0.5">
                      {profile.energy.toFixed(1)} / {profile.max_energy}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-xs text-slate-400">Health</div>
                    <div className="text-base font-mono-num font-semibold text-teal-300 mt-0.5">
                      {profile.health.toFixed(1)} / {profile.max_health}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-xs text-slate-400">Age (ticks)</div>
                    <div className="text-base font-mono-num font-semibold text-slate-100 mt-0.5">
                      {profile.age}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-xs text-slate-400">Intelligence</div>
                    <div className="text-base font-mono-num font-semibold text-slate-100 mt-0.5">
                      {profile.intelligence_score.toFixed(3)}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-xs text-slate-400">Fitness</div>
                    <div className="text-base font-mono-num font-semibold text-slate-100 mt-0.5">
                      {profile.fitness_score.toFixed(3)}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-xs text-slate-400">Offspring</div>
                    <div className="text-base font-mono-num font-semibold text-amber-300 mt-0.5">
                      {profile.offspring_count}
                    </div>
                  </div>
                </div>

                <div className="p-4 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium">
                      Simulated Affective State
                    </h3>
                    <span className="text-xs font-mono-num text-cyan-300">
                      Last action: {profile.last_action}
                    </span>
                  </div>
                  <EmotionRadar8 emotions={profile.emotions} size={220} />
                  {profile.vad && (
                    <div className="grid grid-cols-3 gap-2 mt-2 text-xs font-mono-num">
                      <div className="px-2 py-1 rounded bg-[#14171D] border border-[#262B35]">
                        <span className="text-slate-400">Valence </span>
                        <span className="text-cyan-300">{profile.vad.valence.toFixed(2)}</span>
                      </div>
                      <div className="px-2 py-1 rounded bg-[#14171D] border border-[#262B35]">
                        <span className="text-slate-400">Arousal </span>
                        <span className="text-amber-300">{profile.vad.arousal.toFixed(2)}</span>
                      </div>
                      <div className="px-2 py-1 rounded bg-[#14171D] border border-[#262B35]">
                        <span className="text-slate-400">Dominance </span>
                        <span className="text-teal-300">{profile.vad.dominance.toFixed(2)}</span>
                      </div>
                    </div>
                  )}
                </div>

                {(profile.self_model || profile.metacognition) && (
                  <div className="p-4 rounded-lg bg-[#1B1F27] border border-[#2A2F3A] space-y-2.5">
                    <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium">
                      Self-Modeling &amp; Metacognition
                    </h3>
                    {profile.self_model && (
                      <div className="space-y-1.5 text-xs font-mono-num">
                        <div className="flex justify-between text-slate-300">
                          <span>Mode: {profile.self_model.mode}</span>
                          <span className="text-cyan-300">
                            E_self={profile.self_model.self_error.toFixed(3)} · {profile.self_model.bias_label}
                          </span>
                        </div>
                        <div className="grid grid-cols-2 gap-2">
                          <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                            <div className="text-slate-400">Actual Energy</div>
                            <div className="text-slate-100">{(profile.self_model.actual_state.energy * 100).toFixed(1)}%</div>
                          </div>
                          <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                            <div className="text-slate-400">Perceived Energy</div>
                            <div className="text-amber-300">{(profile.self_model.perceived_state.energy * 100).toFixed(1)}%</div>
                          </div>
                        </div>
                      </div>
                    )}
                    {profile.metacognition && (
                      <div className="grid grid-cols-3 gap-2 text-xs font-mono-num pt-1">
                        <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                          <div className="text-slate-400">Conf</div>
                          <div className="text-slate-100">{profile.metacognition.last_confidence.toFixed(2)}</div>
                        </div>
                        <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                          <div className="text-slate-400">Brier</div>
                          <div className="text-cyan-300">{profile.metacognition.brier_score.toFixed(3)}</div>
                        </div>
                        <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                          <div className="text-slate-400">ECE</div>
                          <div className="text-teal-300">{profile.metacognition.ece.toFixed(3)}</div>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                <div className="p-4 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2.5">
                    Inventory & Acquired Skills
                  </h3>
                  <div className="grid grid-cols-3 gap-2 text-xs font-mono-num mb-3">
                    {Object.entries(profile.inventory).map(([k, v]) => (
                      <div key={k} className="flex justify-between px-2 py-1.5 rounded bg-[#14171D] border border-[#262B35]">
                        <span className="text-slate-400">{k}</span>
                        <span className="text-slate-100">{v.toFixed(1)}</span>
                      </div>
                    ))}
                  </div>
                  <div className="space-y-1.5">
                    {Object.entries(profile.skills).map(([k, v]) => (
                      <div key={k} className="flex items-center gap-2 text-xs">
                        <span className="w-28 text-slate-400 capitalize">{k}</span>
                        <div className="flex-1 h-1.5 bg-[#14171D] rounded overflow-hidden">
                          <div
                            className="h-full bg-cyan-400"
                            style={{ width: `${Math.min(100, v * 50)}%` }}
                          />
                        </div>
                        <span className="w-12 text-right font-mono-num text-slate-200">{v.toFixed(2)}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="p-4 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Lifetime Events
                  </h3>
                  <div className="space-y-1.5 max-h-44 overflow-y-auto">
                    {profile.lifetime_events.slice().reverse().map((ev, i) => (
                      <div key={i} className="text-xs flex gap-2 text-slate-300">
                        <span className="font-mono-num text-slate-500 shrink-0">T{ev.tick}</span>
                        <span>{ev.detail}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}

            {tab === 'brain' && (
              <>
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-slate-400">Topology</div>
                    <div className="font-mono-num text-sm font-semibold text-slate-100 mt-0.5">
                      {profile.brain.input_dim} → {profile.brain.hidden_neurons} → {profile.brain.output_actions}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-slate-400">Active Connections</div>
                    <div className="font-mono-num text-sm font-semibold text-cyan-300 mt-0.5">
                      {profile.brain.active_connections} ({Math.round(profile.brain.mask_hid_density * 100)}% hid)
                    </div>
                  </div>
                    <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-slate-400">Policy Mode & Updates</div>
                    <div className="font-mono-num text-sm font-semibold text-teal-300 mt-0.5">
                      {profile.brain.policy_mode || 'ppo_sparse'} · {profile.brain.learning_updates}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <div className="text-slate-400">Mean RL Reward / KL</div>
                    <div className="font-mono-num text-sm font-semibold text-slate-100 mt-0.5">
                      {profile.brain.avg_reward.toFixed(4)} · {(profile.brain.last_kl_approx ?? 0).toFixed(4)}
                    </div>
                  </div>
                </div>

                {profile.benchmarks && (
                  <div className="p-4 rounded-lg bg-[#1B1F27] border border-[#2A2F3A] space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium">
                        Capability Decomposition
                      </h3>
                      <span className="text-[11px] font-mono-num text-cyan-300">{profile.benchmarks.benchmark_version}</span>
                    </div>
                    <div className="grid grid-cols-2 gap-2 text-xs font-mono-num">
                      <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                        <div className="text-slate-400">Inherited Prior</div>
                        <div className="text-cyan-300 font-semibold">{profile.benchmarks.separation.inherited_genetic_prior.toFixed(3)}</div>
                      </div>
                      <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                        <div className="text-slate-400">Lifetime Learned</div>
                        <div className="text-teal-300 font-semibold">{profile.benchmarks.separation.lifetime_learning_score.toFixed(3)}</div>
                      </div>
                      <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                        <div className="text-slate-400">RL Avg Reward</div>
                        <div className="text-amber-300 font-semibold">{profile.benchmarks.separation.calculated_rl_avg_reward.toFixed(3)}</div>
                      </div>
                      <div className="p-2 rounded bg-[#14171D] border border-[#262B35]">
                        <div className="text-slate-400">Offspring Success</div>
                        <div className="text-slate-100 font-semibold">{profile.benchmarks.separation.actual_reproductive_success}</div>
                      </div>
                    </div>

                    <h4 className="text-[11px] uppercase tracking-wider text-slate-400 pt-1">
                      12 Cognitive & Behavioral Benchmarks
                    </h4>
                    <div className="space-y-1.5 text-xs">
                      {Object.entries(profile.benchmarks.axes).map(([axis, metric]) => (
                        <div key={axis} className="space-y-0.5">
                          <div className="flex justify-between font-mono-num">
                            <span className="text-slate-300 capitalize font-sans">{axis.replace(/_/g, ' ')}</span>
                            <span className="text-cyan-300">
                              {metric.raw.toFixed(2)} ± {metric.uncertainty_se.toFixed(2)}{' '}
                              <span className="text-slate-500">({metric.trials}t)</span>
                            </span>
                          </div>
                          <div className="h-1 bg-[#14171D] rounded overflow-hidden">
                            <div className="h-full bg-cyan-400" style={{ width: `${Math.min(100, metric.raw * 100)}%` }} />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="p-4 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Hidden Recurrent Mask Topology (NEAT-Style Sparse Connectivity)
                  </h3>
                  <div className="overflow-x-auto">
                    <div
                      className="grid gap-0.5 w-fit"
                      style={{
                        gridTemplateColumns: `repeat(${profile.brain_weights_preview.mask_hid[0]?.length || 8}, 14px)`,
                      }}
                    >
                      {profile.brain_weights_preview.mask_hid.flatMap((row, rIdx) =>
                        row.map((val, cIdx) => (
                          <div
                            key={`${rIdx}-${cIdx}`}
                            className={`w-3.5 h-3.5 rounded-[2px] ${
                              val ? 'bg-cyan-400/80' : 'bg-[#14171D]'
                            }`}
                            title={`H${rIdx} -> H${cIdx}: ${val ? 'connected' : 'pruned'}`}
                          />
                        ))
                      )}
                    </div>
                  </div>
                </div>

                <div className="p-4 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Action Distribution History
                  </h3>
                  <div className="space-y-1.5">
                    {Object.entries(profile.action_counts)
                      .sort((a, b) => b[1] - a[1])
                      .slice(0, 8)
                      .map(([act, cnt]) => (
                        <div key={act} className="flex items-center justify-between text-xs font-mono-num">
                          <span className="text-slate-300">{act}</span>
                          <span className="text-cyan-300">{cnt}</span>
                        </div>
                      ))}
                  </div>
                </div>
              </>
            )}

            {tab === 'genome' && (
              <div className="space-y-3">
                <div className="p-3 rounded-lg bg-[#1B1F27] border border-[#2A2F3A] flex justify-between text-xs font-mono-num">
                  <span>Hash: {profile.genome.signature_hash}</span>
                  <span>Mutations: {profile.genome.mutation_count}</span>
                </div>
                {Object.entries(profile.genome.grouped).map(([group, genes]) => (
                  <div key={group} className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                    <h4 className="text-xs uppercase tracking-wider text-cyan-300 font-medium mb-2">
                      {group} Genes
                    </h4>
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
                      {Object.entries(genes).map(([gk, gv]) => (
                        <div key={gk} className="flex justify-between">
                          <span className="text-slate-400 truncate pr-2">{gk}</span>
                          <span className="font-mono-num text-slate-100">{Number(gv).toFixed(3)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {tab === 'memory' && (
              <div className="space-y-3">
                <div className="grid grid-cols-5 gap-1.5 text-center text-xs">
                  {Object.entries(profile.memory.counts).map(([k, v]) => (
                    <div key={k} className="p-2 rounded bg-[#1B1F27] border border-[#2A2F3A]">
                      <div className="text-slate-400 capitalize">{k}</div>
                      <div className="font-mono-num font-semibold text-cyan-300">{v}</div>
                    </div>
                  ))}
                </div>
                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h4 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Episodic Memories (Salient)
                  </h4>
                  <div className="space-y-1.5 max-h-44 overflow-y-auto text-xs">
                    {profile.memory.episodic.length === 0 ? (
                      <p className="text-slate-500">No high-salience episodes recorded yet.</p>
                    ) : (
                      profile.memory.episodic.map((ep, idx) => (
                        <div key={idx} className="flex justify-between gap-2 border-b border-[#262B35] pb-1">
                          <span className="text-slate-300">
                            <span className="font-mono-num text-slate-500 mr-1.5">T{ep.tick}</span>
                            {ep.summary}
                          </span>
                          <span className="font-mono-num text-amber-300 shrink-0">imp {ep.importance.toFixed(2)}</span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h4 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Spatial Resource & Shelter Map
                  </h4>
                  <div className="grid grid-cols-2 gap-1.5 text-xs font-mono-num">
                    {profile.memory.spatial.map((sp, i) => (
                      <div key={i} className="px-2 py-1 rounded bg-[#14171D] flex justify-between">
                        <span className="text-teal-300">{sp.kind}</span>
                        <span className="text-slate-300">({sp.x}, {sp.y})</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === 'social' && (
              <div className="space-y-4">
                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A] space-y-2 text-xs">
                  <h4 className="uppercase tracking-wider text-slate-400 font-medium">Biological Ancestry</h4>
                  <div className="flex gap-2 flex-wrap">
                    {profile.parent_a_id ? (
                      <button
                        onClick={() => onSelectOrganism(profile.parent_a_id!)}
                        className="px-2.5 py-1 rounded bg-[#14171D] border border-[#2A2F3A] text-cyan-300 hover:border-cyan-400 font-mono-num"
                      >
                        Parent A: {profile.parent_a_id}
                      </button>
                    ) : (
                      <span className="text-slate-500">Genesis Founder</span>
                    )}
                    {profile.parent_b_id && (
                      <button
                        onClick={() => onSelectOrganism(profile.parent_b_id!)}
                        className="px-2.5 py-1 rounded bg-[#14171D] border border-[#2A2F3A] text-cyan-300 hover:border-cyan-400 font-mono-num"
                      >
                        Parent B: {profile.parent_b_id}
                      </button>
                    )}
                  </div>
                  {profile.descendant_ids.length > 0 && (
                    <div className="pt-1">
                      <div className="text-slate-400 mb-1">Descendants ({profile.descendant_ids.length})</div>
                      <div className="flex flex-wrap gap-1.5">
                        {profile.descendant_ids.slice(0, 12).map((did) => (
                          <button
                            key={did}
                            onClick={() => onSelectOrganism(did)}
                            className="px-2 py-0.5 rounded bg-[#14171D] border border-[#2A2F3A] text-teal-300 hover:border-teal-400 font-mono-num"
                          >
                            {did}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h4 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2 flex items-center gap-1.5">
                    <Hammer className="w-3.5 h-3.5" /> Known Blueprints ({profile.known_blueprints.length})
                  </h4>
                  <div className="flex flex-wrap gap-1.5 text-xs font-mono-num">
                    {profile.known_blueprints.length === 0 ? (
                      <span className="text-slate-500">No blueprints learned yet.</span>
                    ) : (
                      profile.known_blueprints.map((bp) => (
                        <span key={bp} className="px-2 py-1 rounded bg-[#14171D] border border-[#2A2F3A] text-amber-300">
                          {bp}
                        </span>
                      ))
                    )}
                  </div>
                </div>

                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A]">
                  <h4 className="text-xs uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Social Relationships ({profile.relationships?.length || 0})
                  </h4>
                  <div className="space-y-2 text-xs">
                    {(profile.relationships || []).length === 0 ? (
                      <p className="text-slate-500">No peer relationships established yet.</p>
                    ) : (
                      profile.relationships!.map((rel) => (
                        <div
                          key={rel.peer_id}
                          className="p-2.5 rounded bg-[#14171D] border border-[#262B35] flex items-center justify-between"
                        >
                          <button
                            onClick={() => onSelectOrganism(rel.peer_id)}
                            className="font-mono-num text-cyan-300 hover:underline"
                          >
                            {rel.peer_id}
                          </button>
                          <div className="flex gap-3 font-mono-num text-slate-300">
                            <span>trust {rel.trust.toFixed(2)}</span>
                            <span>coop {rel.cooperation.toFixed(2)}</span>
                            <span>conf {rel.conflict.toFixed(2)}</span>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}

            {tab === 'god' && godModeEnabled && (
              <div className="space-y-4">
                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-amber-500/35 space-y-2.5">
                  <h4 className="text-xs uppercase tracking-wider text-teal-300 font-medium">
                    Bestow Boon or Inflict Bane on {profile.organism_id}
                  </h4>
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    {['vitality', 'genius', 'ascension', 'harmony', 'mastercraft'].map((b) => (
                      <button
                        key={b}
                        onClick={async () => {
                          await evoliaApi.godIntervene('cast_boon', { boon: b, organism_id: profile.organism_id });
                          onProfileUpdated(profile.organism_id);
                        }}
                        className="px-2.5 py-1 rounded bg-teal-500/15 border border-teal-500/40 text-teal-200 hover:bg-teal-500/25 capitalize"
                      >
                        + {b}
                      </button>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-1.5 text-xs pt-1">
                    {['famine', 'plague', 'discord', 'tempest'].map((b) => (
                      <button
                        key={b}
                        onClick={async () => {
                          await evoliaApi.godIntervene('cast_bane', { bane: b, organism_id: profile.organism_id });
                          onProfileUpdated(profile.organism_id);
                        }}
                        className="px-2.5 py-1 rounded bg-rose-500/15 border border-rose-500/40 text-rose-200 hover:bg-rose-500/25 capitalize"
                      >
                        - {b}
                      </button>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-1.5 text-xs pt-2 border-t border-[#2A2F3A]">
                    {[
                      { id: 'lightning_bolt', label: 'Strike Lightning' },
                      { id: 'meteor_strike', label: 'Drop Meteor' },
                      { id: 'smite', label: 'Smite' },
                    ].map((w) => (
                      <button
                        key={w.id}
                        onClick={async () => {
                          await evoliaApi.godIntervene('invoke_wrath', {
                            kind: w.id,
                            organism_id: profile.organism_id,
                            radius: 5,
                            severity: 0.9,
                          });
                          onProfileUpdated(profile.organism_id);
                        }}
                        className="px-2.5 py-1 rounded bg-orange-500/20 border border-orange-500/50 text-orange-200 hover:bg-orange-500/35"
                      >
                        {w.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A] space-y-2.5">
                  <h4 className="text-xs uppercase tracking-wider text-cyan-300 font-medium">
                    Evolutionary Posture & Bone Pose
                  </h4>
                  <div className="grid grid-cols-5 gap-1 text-[11px] font-mono-num">
                    {[0, 1, 2, 3, 4].map((st) => (
                      <button
                        key={st}
                        onClick={async () => {
                          await evoliaApi.godIntervene('control_bones_and_posture', {
                            organism_id: profile.organism_id,
                            evo_stage: st,
                          });
                          onProfileUpdated(profile.organism_id);
                        }}
                        className={`py-1.5 rounded border ${
                          profile.evo_stage === st
                            ? 'bg-cyan-500/25 border-cyan-400 text-cyan-200'
                            : 'bg-[#14171D] border-[#262B35] text-slate-300'
                        }`}
                      >
                        S{st}
                      </button>
                    ))}
                  </div>
                  <div className="space-y-2 text-xs">
                    {[
                      { key: 'spine_pitch', label: 'Spine Pitch', min: -0.6, max: 1.2 },
                      { key: 'arm_raise', label: 'Arm Raise', min: -1.2, max: 1.4 },
                      { key: 'head_tilt', label: 'Head Tilt', min: -0.8, max: 0.8 },
                    ].map((ctl) => (
                      <div key={ctl.key} className="flex items-center gap-2">
                        <span className="w-24 text-slate-400">{ctl.label}</span>
                        <input
                          type="range"
                          min={ctl.min}
                          max={ctl.max}
                          step={0.1}
                          defaultValue={(profile.bone_pose as any)?.[ctl.key] ?? 0}
                          onChange={async (e) => {
                            await evoliaApi.godIntervene('control_bones_and_posture', {
                              organism_id: profile.organism_id,
                              bone_pose: { [ctl.key]: Number(e.target.value) },
                            });
                            onProfileUpdated(profile.organism_id);
                          }}
                          className="flex-1 accent-cyan-500"
                        />
                      </div>
                    ))}
                  </div>
                </div>

                <div className="p-3.5 rounded-lg bg-[#1B1F27] border border-[#2A2F3A] space-y-2">
                  <h4 className="text-xs uppercase tracking-wider text-amber-300 font-medium">
                    Command Next Action (Brain Override)
                  </h4>
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    {['gather', 'consume', 'construct', 'experiment', 'worship', 'channel_magic', 'transcend', 'cooperate', 'reproduce'].map((act) => (
                      <button
                        key={act}
                        onClick={async () => {
                          await evoliaApi.godIntervene('control_brain_and_mind', {
                            organism_id: profile.organism_id,
                            forced_action: act,
                          });
                          onProfileUpdated(profile.organism_id);
                        }}
                        className="px-2.5 py-1 rounded bg-[#14171D] border border-[#262B35] text-slate-200 hover:border-amber-400"
                      >
                        {act}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </aside>
  );
};
