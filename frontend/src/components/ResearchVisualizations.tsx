import React, { useMemo, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, Text } from '@react-three/drei';
import * as THREE from 'three';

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

/** Interactive SVG Discovery Knowledge Graph showing Experiments, Findings (7 statuses), and Cross-Links. */
export const DiscoveryNetworkGraph: React.FC<{
  nodes: Array<{ id: string; label: string; kind: string; domain?: string; status?: string; runs?: number }>;
  edges: Array<{ source: string; target: string; relation: string; weight?: number }>;
}> = ({ nodes, edges }) => {
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const layout = useMemo(() => {
    const w = 720;
    const h = 360;
    const cx = w / 2;
    const cy = h / 2;
    const expNodes = nodes.filter((n) => n.kind === 'experiment');
    const findNodes = nodes.filter((n) => n.kind !== 'experiment');
    const pos: Record<string, { x: number; y: number }> = {};
    expNodes.forEach((n, i) => {
      const ang = (i / Math.max(1, expNodes.length)) * Math.PI * 2 - Math.PI / 2;
      pos[n.id] = { x: cx + Math.cos(ang) * 195, y: cy + Math.sin(ang) * 115 };
    });
    findNodes.forEach((n, i) => {
      const ang = (i / Math.max(1, findNodes.length)) * Math.PI * 2 - Math.PI / 2 + 0.25;
      pos[n.id] = { x: cx + Math.cos(ang) * 102, y: cy + Math.sin(ang) * 62 };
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

  return (
    <div className="rounded-xl bg-[#111318] border border-[#262B35] p-3">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2 text-xs">
        <span className="font-semibold text-slate-200">Interactive Emergence Discovery Graph</span>
        <span className="font-mono-num text-slate-400">
          {nodes.length} nodes · {edges.length} evidence links
        </span>
      </div>
      <svg viewBox={`0 0 ${layout.w} ${layout.h}`} className="w-full h-auto bg-[#0D0F14] rounded-lg border border-[#1E222B]">
        {edges.map((e, i) => {
          const a = layout.pos[e.source];
          const b = layout.pos[e.target];
          if (!a || !b) return null;
          const highlighted = selectedId && (e.source === selectedId || e.target === selectedId);
          return (
            <g key={i}>
              <line
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                stroke={highlighted ? '#22D3EE' : '#334155'}
                strokeWidth={highlighted ? 2.2 : 1.1}
                opacity={selectedId && !highlighted ? 0.25 : 0.75}
              />
            </g>
          );
        })}
        {nodes.map((n) => {
          const p = layout.pos[n.id];
          if (!p) return null;
          const isExp = n.kind === 'experiment';
          const fill = isExp ? '#1E293B' : statusColor(n.status);
          const active = selectedId === n.id;
          return (
            <g
              key={n.id}
              onClick={() => setSelectedId(active ? null : n.id)}
              className="cursor-pointer"
            >
              <circle
                cx={p.x}
                cy={p.y}
                r={isExp ? 15 : 10}
                fill={fill}
                stroke={active ? '#F8FAFC' : isExp ? '#38BDF8' : '#0F172A'}
                strokeWidth={active ? 2.2 : 1.3}
              />
              <text
                x={p.x}
                y={p.y + (isExp ? 25 : 19)}
                textAnchor="middle"
                fill="#CBD5E1"
                fontSize={9}
                className="font-mono-num select-none"
              >
                {n.label.slice(0, 26)}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
