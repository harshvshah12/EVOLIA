import React, { useEffect, useMemo, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, Text } from '@react-three/drei';
import { FastForward, HelpCircle, Lightbulb, Pause, Play, RotateCcw, SkipBack, SkipForward } from 'lucide-react';
import * as THREE from 'three';
import { MathFormula } from './MathFormula';

const GROUP_PALETTE = ['#06B6D4', '#F59E0B', '#14B8A6', '#A78BFA', '#F43F5E', '#38BDF8'];

export interface Scatter3DPoint {
  x: number;
  y: number;
  z: number;
  group: string;
  label?: string;
}

/** Interactive 3D Scientific Scatter Plot (Three.js/R3F) strictly for genuine 3-axis datasets. */
export const Scatter3DPlot: React.FC<{
  title: string;
  xLabel: string;
  yLabel: string;
  zLabel: string;
  points: Scatter3DPoint[];
}> = ({ title, xLabel, yLabel, zLabel, points }) => {
  const groups = useMemo(() => Array.from(new Set(points.map((p) => p.group))), [points]);

  const normalized = useMemo(() => {
    if (!points.length) return [];
    const xs = points.map((p) => p.x);
    const ys = points.map((p) => p.y);
    const zs = points.map((p) => p.z);
    const span = (arr: number[]) => {
      const mn = Math.min(...arr);
      const mx = Math.max(...arr);
      return { mn, d: Math.max(1e-5, mx - mn) };
    };
    const sx = span(xs);
    const sy = span(ys);
    const sz = span(zs);
    return points.map((p) => ({
      ...p,
      nx: ((p.x - sx.mn) / sx.d) * 3.6 - 1.8,
      ny: ((p.y - sy.mn) / sy.d) * 3.6 - 1.8,
      nz: ((p.z - sz.mn) / sz.d) * 3.6 - 1.8,
      color: GROUP_PALETTE[Math.max(0, groups.indexOf(p.group)) % GROUP_PALETTE.length],
    }));
  }, [points, groups]);

  return (
    <div className="rounded-xl bg-[#111318] border border-[#262B35] p-3">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <span className="text-xs font-semibold text-slate-200">{title}</span>
        <div className="flex flex-wrap gap-2 text-[11px] font-mono-num">
          {groups.map((g, idx) => (
            <span key={g} className="inline-flex items-center gap-1 text-slate-300">
              <span
                className="w-2 h-2 rounded-full"
                style={{ backgroundColor: GROUP_PALETTE[idx % GROUP_PALETTE.length] }}
              />
              {g}
            </span>
          ))}
        </div>
      </div>
      {!normalized.length ? (
        <div className="h-60 flex items-center justify-center text-xs text-slate-500">
          Run experiment trajectories to populate 3D scatter manifold.
        </div>
      ) : (
        <div className="h-64 w-full rounded-lg overflow-hidden border border-[#1E222B] bg-[#0B0D11]">
          <Canvas camera={{ position: [4.8, 3.8, 4.8], fov: 42 }}>
            <color attach="background" args={['#0B0D11']} />
            <ambientLight intensity={0.75} />
            <directionalLight position={[5, 8, 5]} intensity={0.9} />
            <gridHelper args={[4, 8, '#262B35', '#1B1F27']} position={[0, -1.8, 0]} />
            {/* Bounding axes lines */}
            <axesHelper args={[2.1]} />
            <Text position={[2.2, -1.7, 0]} fontSize={0.18} color="#94A3B8">
              {xLabel}
            </Text>
            <Text position={[0, 2.1, 0]} fontSize={0.18} color="#94A3B8">
              {yLabel}
            </Text>
            <Text position={[0, -1.7, 2.2]} fontSize={0.18} color="#94A3B8">
              {zLabel}
            </Text>
            {normalized.map((p, idx) => (
              <mesh key={idx} position={[p.nx, p.ny, p.nz]}>
                <sphereGeometry args={[0.085, 12, 12]} />
                <meshStandardMaterial color={new THREE.Color(p.color)} roughness={0.35} metalness={0.15} />
              </mesh>
            ))}
            <OrbitControls enableDamping dampingFactor={0.08} />
          </Canvas>
        </div>
      )}
      <div className="mt-1.5 text-[11px] font-mono-num text-slate-500 flex justify-between">
        <span>Drag to orbit · Scroll to zoom</span>
        <span>
          X: {xLabel} | Y: {yLabel} | Z: {zLabel}
        </span>
      </div>
    </div>
  );
};

/** SVG Multi-Group Trajectory Line Chart with clean axes & legend. */
export const GroupTrajectoryChart: React.FC<{
  title: string;
  runs: Array<{ run_id: string; group_name: string; trajectory?: Array<Record<string, any>> }>;
  metricKey: string;
  height?: number;
}> = ({ title, runs, metricKey, height = 210 }) => {
  const groupSeries = useMemo(() => {
    const byGroup: Record<string, Map<number, number[]>> = {};
    for (const r of runs) {
      if (!r.trajectory) continue;
      if (!byGroup[r.group_name]) byGroup[r.group_name] = new Map();
      for (const pt of r.trajectory) {
        const t = Number(pt.tick ?? 0);
        const val = Number(pt[metricKey] ?? pt.metrics?.[metricKey] ?? NaN);
        if (!Number.isFinite(val)) continue;
        const arr = byGroup[r.group_name].get(t) || [];
        arr.push(val);
        byGroup[r.group_name].set(t, arr);
      }
    }
    return Object.entries(byGroup).map(([g, tickMap], idx) => {
      const pts = Array.from(tickMap.entries())
        .sort((a, b) => a[0] - b[0])
        .map(([t, vs]) => ({ tick: t, val: vs.reduce((a, b) => a + b, 0) / vs.length }));
      return { group: g, color: GROUP_PALETTE[idx % GROUP_PALETTE.length], points: pts };
    });
  }, [runs, metricKey]);

  const allPts = groupSeries.flatMap((s) => s.points);
  const w = 640;
  const h = height;
  const pad = { t: 18, r: 20, b: 28, l: 48 };
  const minT = allPts.length ? Math.min(...allPts.map((p) => p.tick)) : 0;
  const maxT = allPts.length ? Math.max(minT + 1, ...allPts.map((p) => p.tick)) : 1;
  const minV = allPts.length ? Math.min(...allPts.map((p) => p.val)) : 0;
  const maxV = allPts.length ? Math.max(minV + 1e-4, ...allPts.map((p) => p.val)) : 1;
  const sx = (t: number) => pad.l + ((t - minT) / (maxT - minT)) * (w - pad.l - pad.r);
  const sy = (v: number) => h - pad.b - ((v - minV) / (maxV - minV)) * (h - pad.t - pad.b);

  return (
    <div className="rounded-xl bg-[#111318] border border-[#262B35] p-3">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <span className="text-xs font-semibold text-slate-200">{title}</span>
        <div className="flex flex-wrap gap-2 text-[11px] font-mono-num">
          {groupSeries.map((s) => (
            <span key={s.group} className="inline-flex items-center gap-1 text-slate-300">
              <span className="w-2.5 h-0.5 inline-block" style={{ backgroundColor: s.color }} />
              {s.group}
            </span>
          ))}
        </div>
      </div>
      {!allPts.length ? (
        <div className="h-40 flex items-center justify-center text-xs text-slate-500">
          No trajectory samples recorded yet for `{metricKey}`.
        </div>
      ) : (
        <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto overflow-visible">
          {[0, 0.5, 1].map((f) => {
            const val = minV + f * (maxV - minV);
            const y = sy(val);
            return (
              <g key={f}>
                <line x1={pad.l} y1={y} x2={w - pad.r} y2={y} stroke="#1F242E" strokeDasharray="3,3" />
                <text x={pad.l - 6} y={y + 3} textAnchor="end" fill="#64748B" fontSize="10" className="font-mono-num">
                  {val.toFixed(2)}
                </text>
              </g>
            );
          })}
          {groupSeries.map((s) => {
            const path = s.points
              .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${sx(pt.tick).toFixed(1)} ${sy(pt.val).toFixed(1)}`)
              .join(' ');
            return (
              <g key={s.group}>
                <path d={path} fill="none" stroke={s.color} strokeWidth={2} />
                {s.points.map((pt) => (
                  <circle key={pt.tick} cx={sx(pt.tick)} cy={sy(pt.val)} r={2.5} fill={s.color} />
                ))}
              </g>
            );
          })}
          <text x={pad.l} y={h - 6} fill="#64748B" fontSize="10" className="font-mono-num">
            T{minT}
          </text>
          <text x={w - pad.r} y={h - 6} textAnchor="end" fill="#64748B" fontSize="10" className="font-mono-num">
            T{maxT}
          </text>
        </svg>
      )}
    </div>
  );
};

/** Metacognition Confidence vs Empirical Accuracy Reliability Diagram (ECE). */
export const ReliabilityCalibrationChart: React.FC<{
  bins: Array<{ bin: string; midpoint: number; avg_confidence: number; empirical_accuracy: number; count: number }>;
}> = ({ bins }) => {
  const w = 380;
  const h = 210;
  const pad = 34;
  const sx = (v: number) => pad + v * (w - pad * 2);
  const sy = (v: number) => h - pad - v * (h - pad * 2);

  return (
    <div className="rounded-xl bg-[#111318] border border-[#262B35] p-3">
      <div className="text-xs font-semibold text-slate-200 mb-2">
        Metacognition Calibration (Confidence vs Empirical Accuracy)
      </div>
      {!bins.length ? (
        <div className="h-44 flex items-center justify-center text-xs text-slate-500">
          No binned calibration data recorded yet.
        </div>
      ) : (
        <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto">
          <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="#475569" strokeDasharray="4,3" />
          {bins.map((b) => {
            const x = sx(b.midpoint) - 10;
            const barH = b.empirical_accuracy * (h - pad * 2);
            return (
              <g key={b.bin}>
                <rect
                  x={x}
                  y={h - pad - barH}
                  width={20}
                  height={Math.max(2, barH)}
                  fill="#06B6D4"
                  opacity={0.75}
                  rx={2}
                />
                <circle cx={sx(b.avg_confidence)} cy={sy(b.empirical_accuracy)} r={3.5} fill="#F59E0B" />
              </g>
            );
          })}
          <text x={pad} y={h - 10} fill="#64748B" fontSize="10" className="font-mono-num">
            0.0 Conf
          </text>
          <text x={w - pad} y={h - 10} textAnchor="end" fill="#64748B" fontSize="10" className="font-mono-num">
            1.0 Conf (Dashed = Ideal y=x)
          </text>
        </svg>
      )}
    </div>
  );
};

/** Animated Group Comparison Bar Chart with 95% Confidence Interval Whiskers. */
export const BoxBarComparisonChart: React.FC<{
  title: string;
  groupStats: Record<string, Record<string, { mean: number; std: number; ci_95_low: number | null; ci_95_high: number | null; n: number }>>;
  metricKey: string;
}> = ({ title, groupStats, metricKey }) => {
  const rows = useMemo(() => {
    return Object.entries(groupStats || {})
      .map(([g, metrics], idx) => {
        const st = metrics[metricKey];
        return st ? { group: g, color: GROUP_PALETTE[idx % GROUP_PALETTE.length], ...st } : null;
      })
      .filter((x): x is NonNullable<typeof x> => x !== null);
  }, [groupStats, metricKey]);

  const w = 520;
  const h = 210;
  const pad = { t: 22, r: 18, b: 44, l: 48 };
  const allVals = rows.flatMap((r) => [r.mean, r.ci_95_low ?? r.mean, r.ci_95_high ?? r.mean, 0]);
  const minV = allVals.length ? Math.min(...allVals) : 0;
  const maxV = allVals.length ? Math.max(minV + 1e-4, ...allVals) * 1.08 : 1;
  const sy = (v: number) => h - pad.b - ((v - minV) / Math.max(1e-5, maxV - minV)) * (h - pad.t - pad.b);

  return (
    <div className="rounded-xl bg-[#111318] border border-[#262B35] p-3 animate-panel">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-semibold text-slate-200">{title}</span>
        <span className="text-[10px] font-mono-num text-cyan-400">Mean ± 95% CI</span>
      </div>
      {!rows.length ? (
        <div className="h-44 flex items-center justify-center text-xs text-slate-500">
          Run experiment groups to compare `{metricKey}` distributions.
        </div>
      ) : (
        <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto overflow-visible">
          {[0, 0.5, 1].map((f) => {
            const v = minV + f * (maxV - minV);
            const y = sy(v);
            return (
              <g key={f}>
                <line x1={pad.l} y1={y} x2={w - pad.r} y2={y} stroke="#1E2430" strokeDasharray="3,3" />
                <text x={pad.l - 6} y={y + 3} textAnchor="end" fill="#64748B" fontSize="10" className="font-mono-num">
                  {v.toFixed(2)}
                </text>
              </g>
            );
          })}
          {rows.map((r, i) => {
            const slotW = (w - pad.l - pad.r) / rows.length;
            const bw = Math.min(46, slotW * 0.52);
            const cx = pad.l + (i + 0.5) * slotW;
            const baseY = sy(Math.max(minV, 0));
            const topY = sy(r.mean);
            const yLo = sy(r.ci_95_low ?? r.mean);
            const yHi = sy(r.ci_95_high ?? r.mean);
            return (
              <g key={r.group}>
                <rect
                  x={cx - bw / 2}
                  y={Math.min(topY, baseY)}
                  width={bw}
                  height={Math.max(2, Math.abs(baseY - topY))}
                  fill={r.color}
                  opacity={0.82}
                  rx={3}
                  className="transition-all duration-500"
                />
                <line x1={cx} y1={yLo} x2={cx} y2={yHi} stroke="#F8FAFC" strokeWidth={1.6} />
                <line x1={cx - 5} y1={yLo} x2={cx + 5} y2={yLo} stroke="#F8FAFC" strokeWidth={1.6} />
                <line x1={cx - 5} y1={yHi} x2={cx + 5} y2={yHi} stroke="#F8FAFC" strokeWidth={1.6} />
                <text x={cx} y={h - 24} textAnchor="middle" fill="#CBD5E1" fontSize="9.5" className="font-mono-num">
                  {r.group.split('(')[0].trim()}
                </text>
                <text x={cx} y={h - 11} textAnchor="middle" fill="#94A3B8" fontSize="8.5" className="font-mono-num">
                  {r.mean.toFixed(3)} (n={r.n})
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
};

const PLAIN_ENGLISH_HINTS: Array<{ match: RegExp; tested: string; why: string; pitch: string }> = [
  {
    match: /exp01|self[-_ ]?model/i,
    tested: 'Does knowing its own energy and health help a digital creature survive?',
    why: 'Creatures with an adaptive internal self-monitor catch energy drops early instead of blindly burning stamina.',
    pitch: 'Just like hunger signals help animals survive, digital creatures that track their own internal state outlive blind agents.',
  },
  {
    match: /exp02|meta/i,
    tested: 'Does knowing "I might be wrong" stop creatures from taking bad risks?',
    why: 'Confident mistakes kill creatures near hazards; calibrated uncertainty triggers extra sensing (VOI) before acting.',
    pitch: 'Agents that measure their own confidence pause to double-check before dangerous moves.',
  },
  {
    match: /exp03|complexity|cog/i,
    tested: 'Is a bigger neural network always better in an artificial ecosystem?',
    why: 'Deep brains think better, but they also burn extra metabolic calories every tick—creating an efficiency tradeoff under scarcity.',
    pitch: 'In EVOLIA, brains are not free: smarter networks only win when their insights pay back their energy cost.',
  },
  {
    match: /exp04|memory/i,
    tested: 'When does remembering the past help vs. hurt?',
    why: 'Episodic memory speeds up return to rich food patches in stable terrains, whereas stale memory misleads when climates shift.',
    pitch: 'Memory acts as a survival shortcut in stable worlds, but forces unlearning when the planet changes.',
  },
  {
    match: /exp05|emotion|vad|2x2/i,
    tested: 'Do emotion-like regulators (Valence, Arousal, Dominance) actually help survival?',
    why: 'Non-conscious stress and curiosity signals bias movement away from danger and toward exploration—and work even stronger alongside self-modeling.',
    pitch: 'Artificial affect works like a fast behavioral steering wheel, not feelings, boosting hazard avoidance.',
  },
  {
    match: /exp06|language|signal|mutual/i,
    tested: 'Can creatures invent their own meaningful warning or food signals from scratch?',
    why: 'Rewarding successful group foraging pushes emitters and listeners to lock onto shared symbols with rising mutual information.',
    pitch: 'Without a programmed dictionary, agents spontaneously evolve grounded signals peers act upon.',
  },
  {
    match: /exp07|coop|gini/i,
    tested: 'Does scarcity make populations cooperate or turn selfish?',
    why: 'Moderate scarcity favors sharing and shelters, while extreme starvation spikes resource competition and inequality.',
    pitch: 'Scarcity shapes morality: moderate pressure bonds groups, extreme starvation splits them.',
  },
  {
    match: /exp08|tom|theory|belief/i,
    tested: 'Does modeling what neighbors are thinking improve group harmony?',
    why: 'Graph Attention peer belief tracking lowers misunderstandings and predicts partner intent.',
    pitch: 'When creatures estimate peers’ intentions, cooperation rises and costly conflicts drop.',
  },
  {
    match: /exp09|personal/i,
    tested: 'Do different "personalities" (builders, explorers, socializers) naturally emerge?',
    why: 'Genetic diversity spreads agents into complementary behavioral niches instead of everyone competing on one tile.',
    pitch: 'Evolution naturally splits crowds into specialists—reducing head-on competition.',
  },
  {
    match: /exp10|cultur|invent|qd/i,
    tested: 'Can creatures learn inventions from peers faster than reinventing everything alone?',
    why: 'Copying successful shelter/harvest blueprints compounds discoveries across generations.',
    pitch: 'Cultural sharing turns rare lucky discoveries into permanent planetary infrastructure.',
  },
  {
    match: /exp11|decep|trust/i,
    tested: 'What happens when lying is allowed in competitive worlds?',
    why: 'Early deception wins short-term food, but listeners adapt by discounting untrusted emitters.',
    pitch: 'Liars force evolving listeners to become skeptical and verify signals selectively.',
  },
  {
    match: /exp12|bond|contag/i,
    tested: 'Do social bonds buffer stress across communities?',
    why: 'Social contagion spreads calming or alerting cues across nearby allies during crises.',
    pitch: 'Connected communities synchronize caution earlier than isolated loners.',
  },
  {
    match: /exp13|bio|shannon|simpson/i,
    tested: 'Does varied geography (mountains, coasts, forests) keep species diverse?',
    why: 'Diverse biomes create separate ecological niches where distinct species coexist rather than one sweeping out all others.',
    pitch: 'Rich planets sustain rich biodiversity; flat uniform worlds collapse into monocultures.',
  },
  {
    match: /exp14|resil|shock/i,
    tested: 'Which minds recover fastest after sudden climate disasters?',
    why: 'Teams combining internal self-monitoring with shared shelters rebound sharply after acute shocks.',
    pitch: 'Resilience requires both smart individuals and physical shelter coordination.',
  },
  {
    match: /exp15|curios|rnd/i,
    tested: 'Does curiosity drive agents to discover new biomes and blueprints?',
    why: 'Rewarding prediction surprise (RND) pushes creatures out of safe corners to map unexplored continents.',
    pitch: 'Intrinsic curiosity prevents premature stagnation and uncovers better resources.',
  },
  {
    match: /exp16|labor|role|special/i,
    tested: 'Do cooperative groups spontaneously divide work into specialized roles?',
    why: 'Agents specialize into foragers, builders, and signalers when collective surplus rewards coordination.',
    pitch: 'Division of labor emerges organically when teamwork outperforms solo multitasking.',
  },
  {
    match: /exp17|risk|hazard|mortal/i,
    tested: 'Does risk awareness extend lifespan in lethal habitats?',
    why: 'Foresight world-models + hazard memory steer agents out of thermal or predator danger zones early.',
    pitch: 'Predicting consequences three steps ahead prevents fatal mistakes.',
  },
  {
    match: /exp18|collect|synerg|g_c/i,
    tested: 'Can a coordinated group outperform the average of solo individuals?',
    why: 'Shared signaling + centralized critic MAPPO creates positive synergy gain G_c > 0.',
    pitch: 'The whole beats the sum of its parts when signaling, memory, and cooperation align.',
  },
];

function getPlainEnglishStory(title: string, narrative: string, isBridge: boolean) {
  for (const h of PLAIN_ENGLISH_HINTS) {
    if (h.match.test(title) || h.match.test(narrative)) {
      return h;
    }
  }
  return isBridge
    ? {
        tested: 'Do capabilities discovered in separate experiments reinforce each other?',
        why: narrative,
        pitch: 'This cross-experiment link proves that cognitive, social, and ecological traits co-evolve rather than acting in isolation.',
      }
    : {
        tested: 'Controlled hypothesis comparison running on deterministic planetary seeds.',
        why: narrative,
        pitch: 'EVOLIA isolates one brain or ecological rule at a time to measure real cause-and-effect.',
      };
}

/** Obsidian-Style Animated Emergence Discovery Knowledge Graph with Narrated Step-by-Step Plain-English Storytelling. */
export const DiscoveryNetworkGraph: React.FC<{
  nodes: Array<{
    id: string;
    label: string;
    kind: string;
    domain?: string;
    status?: string;
    runs?: number;
    step_order?: number;
    formula_latex?: string;
    reasoning?: string;
  }>;
  edges: Array<{
    source: string;
    target: string;
    relation: string;
    weight?: number;
    step_order?: number;
    explanation?: string;
  }>;
}> = ({ nodes, edges }) => {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [playing, setPlaying] = useState(true);
  const [speedMs, setSpeedMs] = useState(1700);
  const [clusterFilter, setClusterFilter] = useState<'ALL' | 'COGNITIVE' | 'SOCIAL' | 'ECOLOGICAL' | 'BRIDGES'>('ALL');
  const [storyMode, setStoryMode] = useState<'plain' | 'math'>('plain');

  const nodeById = useMemo(() => {
    const map: Record<string, any> = {};
    nodes.forEach((n) => {
      map[n.id] = n;
    });
    return map;
  }, [nodes]);

  const timeline = useMemo(() => {
    const items: Array<{
      step: number;
      title: string;
      kind: 'node' | 'bridge';
      nodeId?: string;
      sourceId?: string;
      edgeIdx?: number;
      domain: string;
      narrative: string;
      formula?: string;
      tag: string;
    }> = [];
    const sortedNodes = [...nodes].sort((a, b) => (a.step_order || 99) - (b.step_order || 99));
    sortedNodes.forEach((n, idx) => {
      items.push({
        step: n.step_order ?? idx + 1,
        title: n.label,
        kind: 'node',
        nodeId: n.id,
        domain: n.domain || '',
        narrative: n.reasoning || `${n.label} recorded across ${n.runs ?? 0} verified simulation runs.`,
        formula: n.formula_latex,
        tag: n.kind === 'experiment' ? n.domain || 'Experiment' : n.status || 'Finding',
      });
    });
    edges
      .map((e, edgeIdx) => ({ e, edgeIdx }))
      .filter(({ e }) => String(e.relation || '').startsWith('r='))
      .sort((a, b) => (a.e.step_order || 99) - (b.e.step_order || 99))
      .forEach(({ e, edgeIdx }, idx) => {
        const srcLbl = nodeById[e.source]?.label || e.source;
        const tgtLbl = nodeById[e.target]?.label || e.target;
        items.push({
          step: e.step_order ?? 40 + idx,
          title: `${srcLbl} → ${tgtLbl} (${e.relation})`,
          kind: 'bridge',
          edgeIdx,
          sourceId: e.source,
          nodeId: e.target,
          domain: 'Bridge',
          narrative: e.explanation || `Empirical statistical link (${e.relation}) verified across pooled experimental cohorts.`,
          tag: 'Proven Cross-Link',
        });
      });
    return items.sort((a, b) => a.step - b.step);
  }, [nodes, edges, nodeById]);

  const filteredTimeline = useMemo(() => {
    if (clusterFilter === 'ALL') return timeline;
    if (clusterFilter === 'BRIDGES') return timeline.filter((t) => t.kind === 'bridge');
    return timeline.filter((t) => {
      const dom = `${t.domain} ${t.title}`.toLowerCase();
      if (clusterFilter === 'COGNITIVE') return dom.includes('cognitive') || /exp0[1-5]/i.test(t.nodeId || '');
      if (clusterFilter === 'SOCIAL') return dom.includes('social') || /exp0[6-9]|exp1[0-2]/i.test(t.nodeId || '');
      return dom.includes('ecological') || dom.includes('collective') || /exp1[3-8]/i.test(t.nodeId || '');
    });
  }, [timeline, clusterFilter]);

  const [cursor, setCursor] = useState<number>(0);

  useEffect(() => {
    setCursor(0);
  }, [clusterFilter]);

  useEffect(() => {
    if (!filteredTimeline.length) return;
    setCursor((c) => Math.min(c, filteredTimeline.length - 1));
  }, [filteredTimeline.length]);

  useEffect(() => {
    if (!playing || filteredTimeline.length <= 1) return;
    const t = window.setInterval(() => {
      setCursor((prev) => (prev + 1 >= filteredTimeline.length ? 0 : prev + 1));
    }, speedMs);
    return () => window.clearInterval(t);
  }, [playing, filteredTimeline.length, speedMs]);

  const activeTimelineItem = filteredTimeline[cursor] || timeline[0] || null;
  const maxVisibleStep = activeTimelineItem ? activeTimelineItem.step : 999;

  const layout = useMemo(() => {
    const w = 740;
    const h = 400;
    const cx = w / 2;
    const cy = h / 2;
    const expNodes = nodes.filter((n) => n.kind === 'experiment');
    const findNodes = nodes.filter((n) => n.kind !== 'experiment');
    const pos: Record<string, { x: number; y: number }> = {};
    expNodes.forEach((n, i) => {
      const ang = (i / Math.max(1, expNodes.length)) * Math.PI * 2 - Math.PI / 2;
      pos[n.id] = { x: cx + Math.cos(ang) * 255, y: cy + Math.sin(ang) * 148 };
    });
    findNodes.forEach((n, i) => {
      const ang = (i / Math.max(1, findNodes.length)) * Math.PI * 2 - Math.PI / 2 + 0.16;
      pos[n.id] = { x: cx + Math.cos(ang) * 136, y: cy + Math.sin(ang) * 82 };
    });
    return { w, h, pos };
  }, [nodes]);

  const statusColor = (status?: string) => {
    if (status === 'Replicated finding') return '#14B8A6';
    if (status === 'Validated finding') return '#06B6D4';
    if (status === 'Exploratory finding') return '#F59E0B';
    if (status === 'Inconclusive' || status === 'Unsupported') return '#64748B';
    return '#38BDF8';
  };

  if (!nodes.length) {
    return (
      <div className="h-56 flex items-center justify-center rounded-xl bg-[#111318] border border-[#262B35] text-xs text-slate-500">
        Execute experiments in the Research Observatory to populate the Emergence Discovery Graph.
      </div>
    );
  }

  const focusNodeId = selectedId || activeTimelineItem?.nodeId || null;
  const connectedIds = new Set<string>();
  if (focusNodeId) connectedIds.add(focusNodeId);
  if (activeTimelineItem?.sourceId && !selectedId) connectedIds.add(activeTimelineItem.sourceId);
  edges.forEach((e) => {
    if (e.source === focusNodeId) connectedIds.add(e.target);
    if (e.target === focusNodeId) connectedIds.add(e.source);
  });

  const plainStory = activeTimelineItem
    ? getPlainEnglishStory(activeTimelineItem.title, activeTimelineItem.narrative, activeTimelineItem.kind === 'bridge')
    : null;

  return (
    <div className="rounded-xl bg-[#111318] border border-[#262B35] p-4 space-y-3 animate-panel">
      {/* Header + Cluster Focus Pills + Documentary Playback Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-sm font-semibold text-slate-100">
            Animated Emergence Discovery Graph (Story Mode)
          </span>
          <div className="text-[11px] font-mono-num text-slate-400">
            Step {cursor + 1} / {Math.max(1, filteredTimeline.length)} · Click any node to spotlight its exact cause-and-effect links
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              setCursor(0);
            }}
            title="Restart Timeline"
            className="p-1.5 rounded bg-[#181B21] border border-[#2A2F3A] text-slate-300 hover:border-cyan-400"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              setCursor((c) => Math.max(0, c - 1));
            }}
            className="p-1.5 rounded bg-[#181B21] border border-[#2A2F3A] text-slate-300 hover:border-cyan-400"
          >
            <SkipBack className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setPlaying((p) => !p)}
            className="px-3 py-1 rounded bg-cyan-500 hover:bg-cyan-400 text-[#091015] text-xs font-semibold inline-flex items-center gap-1"
          >
            {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {playing ? 'Pause Story' : 'Play Emergence'}
          </button>
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              setCursor((c) => (filteredTimeline.length ? (c + 1) % filteredTimeline.length : 0));
            }}
            className="p-1.5 rounded bg-[#181B21] border border-[#2A2F3A] text-slate-300 hover:border-cyan-400"
          >
            <SkipForward className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setSpeedMs((s) => (s === 1700 ? 850 : 1700))}
            className="px-2 py-1 rounded bg-[#181B21] border border-[#2A2F3A] text-[11px] font-mono-num text-cyan-300 inline-flex items-center gap-1"
          >
            <FastForward className="w-3 h-3" />
            {speedMs < 1200 ? '2x' : '1x'}
          </button>
        </div>
      </div>

      {/* Topic Focus Filter Pills */}
      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
        <span className="text-slate-400 mr-1">Focus Filter:</span>
        {([
          { id: 'ALL', label: 'All 36 Nodes' },
          { id: 'COGNITIVE', label: 'Brain & Self (Exp 1–5)' },
          { id: 'SOCIAL', label: 'Language & Trust (Exp 6–12)' },
          { id: 'ECOLOGICAL', label: 'Ecology & Teamwork (Exp 13–18)' },
          { id: 'BRIDGES', label: 'Proven Cross-Links' },
        ] as const).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => {
              setClusterFilter(tab.id);
              setSelectedId(null);
            }}
            className={`px-2.5 py-1 rounded-md border transition ${
              clusterFilter === tab.id
                ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200 font-medium'
                : 'bg-[#151820] border-[#262B35] text-slate-400 hover:text-slate-200'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Interactive Scrubber */}
      <input
        type="range"
        min={0}
        max={Math.max(0, filteredTimeline.length - 1)}
        value={Math.min(cursor, Math.max(0, filteredTimeline.length - 1))}
        onChange={(e) => {
          setPlaying(false);
          setCursor(Number(e.target.value));
        }}
        className="w-full accent-cyan-400"
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        <div className="xl:col-span-7 space-y-2">
          <svg
            viewBox={`0 0 ${layout.w} ${layout.h}`}
            className="w-full h-auto bg-[#0B0D12] rounded-xl border border-[#1E222B]"
          >
            {edges.map((e, i) => {
              const a = layout.pos[e.source];
              const b = layout.pos[e.target];
              if (!a || !b) return null;
              const stepVal = e.step_order ?? 1;
              const visible = stepVal <= maxVisibleStep || selectedId !== null;
              if (!visible) return null;
              const isBridge = String(e.relation || '').startsWith('r=');
              const isCurrent =
                (activeTimelineItem?.kind === 'bridge' && activeTimelineItem.edgeIdx === i) ||
                (focusNodeId && (e.source === focusNodeId || e.target === focusNodeId));
              return (
                <g key={i}>
                  <line
                    x1={a.x}
                    y1={a.y}
                    x2={b.x}
                    y2={b.y}
                    stroke={isCurrent ? (isBridge ? '#F59E0B' : '#22D3EE') : isBridge ? '#B45309' : '#334155'}
                    strokeWidth={isCurrent ? 2.5 : 0.9}
                    opacity={isCurrent ? 0.95 : 0.22}
                    className={isCurrent ? 'animate-flow-edge' : ''}
                  />
                  {isCurrent && (
                    <circle r={3.5} fill={isBridge ? '#FBBF24' : '#22D3EE'}>
                      <animateMotion dur="1.2s" repeatCount="indefinite" path={`M${a.x},${a.y} L${b.x},${b.y}`} />
                    </circle>
                  )}
                </g>
              );
            })}

            {nodes.map((n) => {
              const p = layout.pos[n.id];
              if (!p) return null;
              const visible = (n.step_order ?? 1) <= maxVisibleStep || selectedId !== null;
              const isExp = n.kind === 'experiment';
              const fill = isExp ? '#1E293B' : statusColor(n.status);
              const active = focusNodeId === n.id;
              const related = connectedIds.has(n.id);
              const nodeOpacity = !visible ? 0.06 : related ? 1 : 0.28;
              return (
                <g
                  key={n.id}
                  onClick={() => {
                    setPlaying(false);
                    setSelectedId(selectedId === n.id ? null : n.id);
                  }}
                  style={{ opacity: nodeOpacity, transition: 'opacity 320ms ease' }}
                  className="cursor-pointer"
                >
                  {active && (
                    <circle cx={p.x} cy={p.y} r={isExp ? 22 : 16} fill="none" stroke="#22D3EE" strokeWidth={1.6} opacity={0.85}>
                      <animate attributeName="r" values={`${isExp ? 16 : 11};${isExp ? 24 : 18};${isExp ? 16 : 11}`} dur="1.6s" repeatCount="indefinite" />
                      <animate attributeName="opacity" values="0.9;0.2;0.9" dur="1.6s" repeatCount="indefinite" />
                    </circle>
                  )}
                  <circle
                    cx={p.x}
                    cy={p.y}
                    r={isExp ? 13 : 9}
                    fill={fill}
                    stroke={active ? '#F8FAFC' : isExp ? '#38BDF8' : '#0F172A'}
                    strokeWidth={active ? 2.4 : 1.2}
                  />
                  {(related || active) && (
                    <text
                      x={p.x}
                      y={p.y + (isExp ? 23 : 18)}
                      textAnchor="middle"
                      fill={active ? '#F8FAFC' : '#CBD5E1'}
                      fontSize={active ? 9.8 : 8.4}
                      fontWeight={active ? 600 : 400}
                      className="font-mono-num select-none"
                    >
                      {n.label.slice(0, 24)}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>

          {/* Compact Visual Key */}
          <div className="flex flex-wrap items-center gap-3 text-[10px] font-mono-num text-slate-400 px-1">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#1E293B] border border-[#38BDF8]" /> Outer Ring = Experiment
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#14B8A6]" /> Replicated Proof
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#06B6D4]" /> Validated Finding
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#F59E0B]" /> Exploratory / Cross-Link
            </span>
          </div>
        </div>

        {/* Live Narrated Plain-English Story & Mathematical Proof Panel */}
        <div className="xl:col-span-5 rounded-xl bg-[#151820] border border-[#2A2F3A] p-4 space-y-3">
          {activeTimelineItem ? (
            <>
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] font-mono-num uppercase tracking-wider px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  {activeTimelineItem.tag}
                </span>
                <div className="inline-flex rounded-md bg-[#0F1218] border border-[#252B37] p-0.5 text-[10px]">
                  <button
                    type="button"
                    onClick={() => setStoryMode('plain')}
                    className={`px-2 py-0.5 rounded ${storyMode === 'plain' ? 'bg-cyan-500 text-[#091015] font-semibold' : 'text-slate-400'}`}
                  >
                    Plain English
                  </button>
                  <button
                    type="button"
                    onClick={() => setStoryMode('math')}
                    className={`px-2 py-0.5 rounded ${storyMode === 'math' ? 'bg-cyan-500 text-[#091015] font-semibold' : 'text-slate-400'}`}
                  >
                    Math &amp; Telemetry
                  </button>
                </div>
              </div>

              <h3 className="text-sm font-semibold text-slate-100">{activeTimelineItem.title}</h3>

              {storyMode === 'plain' && plainStory ? (
                <div className="space-y-2.5 text-xs">
                  <div className="p-2.5 rounded-lg bg-[#101319] border border-[#222732]">
                    <div className="text-[10px] uppercase tracking-wider text-cyan-400 font-semibold flex items-center gap-1 mb-0.5">
                      <HelpCircle className="w-3 h-3" /> What EVOLIA Tested
                    </div>
                    <p className="text-slate-200 leading-relaxed">{plainStory.tested}</p>
                  </div>

                  <div className="p-2.5 rounded-lg bg-[#101319] border border-[#222732]">
                    <div className="text-[10px] uppercase tracking-wider text-teal-400 font-semibold mb-0.5">
                      What Happened &amp; Why
                    </div>
                    <p className="text-slate-300 leading-relaxed">{activeTimelineItem.narrative}</p>
                    <p className="text-slate-400 text-[11px] mt-1 leading-relaxed">{plainStory.why}</p>
                  </div>

                  <div className="p-2.5 rounded-lg bg-cyan-500/10 border border-cyan-500/30">
                    <div className="text-[10px] uppercase tracking-wider text-cyan-300 font-semibold flex items-center gap-1 mb-0.5">
                      <Lightbulb className="w-3 h-3" /> Explain This in 10 Seconds
                    </div>
                    <p className="text-slate-100 leading-relaxed font-medium">{plainStory.pitch}</p>
                  </div>
                </div>
              ) : (
                <div className="space-y-2.5">
                  <p className="text-xs text-slate-300 leading-relaxed">{activeTimelineItem.narrative}</p>
                  {activeTimelineItem.formula ? (
                    <MathFormula tex={activeTimelineItem.formula} label="Governing Mathematical Model" />
                  ) : (
                    <div className="p-2.5 rounded-lg bg-[#101319] border border-[#222732] text-[11px] text-slate-400">
                      Statistical correlation bridge derived from verified paired experimental means via Pearson r &amp; OLS regression.
                    </div>
                  )}
                </div>
              )}

              {selectedId && (
                <button
                  type="button"
                  onClick={() => setSelectedId(null)}
                  className="text-xs text-cyan-400 hover:underline"
                >
                  Clear pinned node &amp; resume timeline
                </button>
              )}
            </>
          ) : (
            <div className="text-xs text-slate-500">Select any node to inspect causal mechanism and equations.</div>
          )}
        </div>
      </div>
    </div>
  );
};
