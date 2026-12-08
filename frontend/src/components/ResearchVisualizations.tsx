import React, { useEffect, useMemo, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, Text } from '@react-three/drei';
import { FastForward, Pause, Play, RotateCcw, SkipBack, SkipForward } from 'lucide-react';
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
  groupStats: Record<string, Record<string, { mean: number; std: number; ci_95_low: number; ci_95_high: number; n: number }>>;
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
  const allVals = rows.flatMap((r) => [r.mean, r.ci_95_low, r.ci_95_high, 0]);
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
            const yLo = sy(r.ci_95_low);
            const yHi = sy(r.ci_95_high);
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

/** Obsidian-Style Animated Emergence Discovery Knowledge Graph with Narrated Step-by-Step Playback. */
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
  const [speedMs, setSpeedMs] = useState(1400);

  const timeline = useMemo(() => {
    const items: Array<{
      step: number;
      title: string;
      kind: 'node' | 'bridge';
      nodeId?: string;
      edgeIdx?: number;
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
        items.push({
          step: e.step_order ?? 40 + idx,
          title: `Bridge: ${e.source} ↔ ${e.target} (${e.relation})`,
          kind: 'bridge',
          edgeIdx,
          nodeId: e.target,
          narrative: e.explanation || `Empirical statistical link (${e.relation}) verified across pooled experimental cohorts.`,
          tag: 'Cross-Experiment Bridge',
        });
      });
    return items.sort((a, b) => a.step - b.step);
  }, [nodes, edges]);

  const [cursor, setCursor] = useState<number>(0);

  useEffect(() => {
    if (!timeline.length) return;
    setCursor((c) => Math.min(c, timeline.length - 1));
  }, [timeline.length]);

  useEffect(() => {
    if (!playing || timeline.length <= 1) return;
    const t = window.setInterval(() => {
      setCursor((prev) => (prev + 1 >= timeline.length ? 0 : prev + 1));
    }, speedMs);
    return () => window.clearInterval(t);
  }, [playing, timeline.length, speedMs]);

  const activeTimelineItem = timeline[cursor] || null;
  const maxVisibleStep = activeTimelineItem ? activeTimelineItem.step : 999;

  const layout = useMemo(() => {
    const w = 740;
    const h = 380;
    const cx = w / 2;
    const cy = h / 2;
    const expNodes = nodes.filter((n) => n.kind === 'experiment');
    const findNodes = nodes.filter((n) => n.kind !== 'experiment');
    const pos: Record<string, { x: number; y: number }> = {};
    expNodes.forEach((n, i) => {
      const ang = (i / Math.max(1, expNodes.length)) * Math.PI * 2 - Math.PI / 2;
      pos[n.id] = { x: cx + Math.cos(ang) * 245, y: cy + Math.sin(ang) * 145 };
    });
    findNodes.forEach((n, i) => {
      const ang = (i / Math.max(1, findNodes.length)) * Math.PI * 2 - Math.PI / 2 + 0.18;
      pos[n.id] = { x: cx + Math.cos(ang) * 135, y: cy + Math.sin(ang) * 82 };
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

  return (
    <div className="rounded-xl bg-[#111318] border border-[#262B35] p-4 space-y-3 animate-panel">
      {/* Header + Obsidian Documentary Playback Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="text-sm font-semibold text-slate-100">
            Animated Emergence Discovery Graph (Obsidian Timeline Mode)
          </span>
          <div className="text-[11px] font-mono-num text-slate-400">
            Step {cursor + 1} / {timeline.length} · {nodes.length} nodes · {edges.length} evidence links
          </div>
        </div>
        <div className="flex items-center gap-1.5">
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
              setCursor((c) => (c + 1) % timeline.length);
            }}
            className="p-1.5 rounded bg-[#181B21] border border-[#2A2F3A] text-slate-300 hover:border-cyan-400"
          >
            <SkipForward className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setSpeedMs((s) => (s === 1400 ? 650 : 1400))}
            className="px-2 py-1 rounded bg-[#181B21] border border-[#2A2F3A] text-[11px] font-mono-num text-cyan-300 inline-flex items-center gap-1"
          >
            <FastForward className="w-3 h-3" />
            {speedMs < 1000 ? '2x' : '1x'}
          </button>
        </div>
      </div>

      {/* Interactive Scrubber */}
      <input
        type="range"
        min={0}
        max={Math.max(0, timeline.length - 1)}
        value={cursor}
        onChange={(e) => {
          setPlaying(false);
          setCursor(Number(e.target.value));
        }}
        className="w-full accent-cyan-400"
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        <div className="xl:col-span-7">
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
                    strokeWidth={isCurrent ? 2.4 : 1.0}
                    opacity={isCurrent ? 0.95 : 0.4}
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
              return (
                <g
                  key={n.id}
                  onClick={() => {
                    setPlaying(false);
                    setSelectedId(selectedId === n.id ? null : n.id);
                  }}
                  style={{ opacity: visible ? 1 : 0.08, transition: 'opacity 320ms ease' }}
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
                  <text
                    x={p.x}
                    y={p.y + (isExp ? 23 : 18)}
                    textAnchor="middle"
                    fill={active ? '#F8FAFC' : '#94A3B8'}
                    fontSize={active ? 9.5 : 8.2}
                    className="font-mono-num select-none"
                  >
                    {n.label.slice(0, 22)}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        {/* Live Narrated Causal Reasoning & Equation Panel */}
        <div className="xl:col-span-5 rounded-xl bg-[#151820] border border-[#2A2F3A] p-4 space-y-3">
          {activeTimelineItem ? (
            <>
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] font-mono-num uppercase tracking-wider px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  {activeTimelineItem.tag}
                </span>
                <span className="text-[11px] font-mono-num text-slate-400">
                  Sequence #{cursor + 1}
                </span>
              </div>
              <h3 className="text-sm font-semibold text-slate-100">{activeTimelineItem.title}</h3>
              <p className="text-xs text-slate-300 leading-relaxed">{activeTimelineItem.narrative}</p>
              {activeTimelineItem.formula && (
                <MathFormula tex={activeTimelineItem.formula} label="Governing Mathematical Model" />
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
