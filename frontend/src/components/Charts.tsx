import React from 'react';
import { SpeciesRecord } from '../types/evolia';

export const MultiSeriesChart: React.FC<{
  data: Array<Record<string, number>>;
  series: Array<{ key: string; label: string; color: string }>;
  height?: number;
}> = ({ data, series, height = 180 }) => {
  if (!data || data.length < 2) {
    return (
      <div className="flex items-center justify-center text-xs text-slate-500 border border-[#2A2F3A] rounded-lg" style={{ height }}>
        Collecting live simulation telemetry points...
      </div>
    );
  }

  const w = 640;
  const h = height;
  const padL = 44;
  const padR = 14;
  const padT = 16;
  const padB = 26;
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;

  const allVals: number[] = [];
  for (const row of data) {
    for (const s of series) {
      allVals.push(Number(row[s.key] ?? 0));
    }
  }
  const minV = Math.min(0, ...allVals);
  const maxV = Math.max(1e-3, ...allVals);
  const span = maxV - minV || 1;

  const xPos = (idx: number) => padL + (idx / Math.max(1, data.length - 1)) * innerW;
  const yPos = (val: number) => padT + innerH - ((val - minV) / span) * innerH;

  return (
    <div className="w-full">
      <div className="flex flex-wrap gap-4 mb-2">
        {series.map((s) => {
          const latest = data[data.length - 1]?.[s.key];
          return (
            <div key={s.key} className="flex items-center gap-2 text-xs text-slate-300">
              <span className="inline-block w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: s.color }} />
              <span>{s.label}</span>
              <span className="font-mono-num text-slate-100 font-medium">
                {typeof latest === 'number' ? (Number.isInteger(latest) ? latest : latest.toFixed(3)) : '—'}
              </span>
            </div>
          );
        })}
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full overflow-visible bg-[#14171D] rounded-lg border border-[#262B35]">
        {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
          const y = padT + innerH * (1 - frac);
          const v = minV + span * frac;
          return (
            <g key={frac}>
              <line x1={padL} y1={y} x2={w - padR} y2={y} stroke="#232833" strokeWidth="1" />
              <text x={padL - 6} y={y + 3} textAnchor="end" fill="#64748B" fontSize="10" fontFamily="JetBrains Mono">
                {v >= 10 ? Math.round(v) : v.toFixed(2)}
              </text>
            </g>
          );
        })}

        {series.map((s) => {
          const pts = data
            .map((row, idx) => `${xPos(idx).toFixed(1)},${yPos(Number(row[s.key] ?? 0)).toFixed(1)}`)
            .join(' ');
          return <polyline key={s.key} fill="none" stroke={s.color} strokeWidth="2" points={pts} />;
        })}

        <text x={padL} y={h - 6} fill="#64748B" fontSize="10" fontFamily="JetBrains Mono">
          T{data[0]?.tick ?? 0}
        </text>
        <text x={w - padR} y={h - 6} textAnchor="end" fill="#64748B" fontSize="10" fontFamily="JetBrains Mono">
          T{data[data.length - 1]?.tick ?? 0}
        </text>
      </svg>
    </div>
  );
};

export const EmotionRadar8: React.FC<{ emotions: Record<string, number>; size?: number }> = ({
  emotions,
  size = 240,
}) => {
  const keys = ['curiosity', 'excitement', 'satisfaction', 'attachment', 'loneliness', 'frustration', 'stress', 'fear'];
  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.34;

  const pointAt = (idx: number, val: number) => {
    const angle = (Math.PI * 2 * idx) / keys.length - Math.PI / 2;
    return [cx + Math.cos(angle) * r * val, cy + Math.sin(angle) * r * val];
  };

  const polyPts = keys
    .map((k, i) => {
      const [px, py] = pointAt(i, Math.max(0.04, Math.min(1, emotions[k] ?? 0)));
      return `${px.toFixed(1)},${py.toFixed(1)}`;
    })
    .join(' ');

  return (
    <svg viewBox={`0 0 ${size} ${size}`} className="w-full max-w-[260px] mx-auto">
      {[0.25, 0.5, 0.75, 1].map((ring) => (
        <circle key={ring} cx={cx} cy={cy} r={r * ring} fill="none" stroke="#262B35" strokeWidth="1" />
      ))}
      {keys.map((k, i) => {
        const [ex, ey] = pointAt(i, 1);
        const [lx, ly] = pointAt(i, 1.24);
        return (
          <g key={k}>
            <line x1={cx} y1={cy} x2={ex} y2={ey} stroke="#262B35" strokeWidth="1" />
            <text
              x={lx}
              y={ly + 3}
              textAnchor="middle"
              fill="#94A3B8"
              fontSize="9.5"
              fontFamily="JetBrains Mono"
            >
              {k.slice(0, 6)}
            </text>
          </g>
        );
      })}
      <polygon points={polyPts} fill="rgba(6, 182, 212, 0.22)" stroke="#06B6D4" strokeWidth="2" />
    </svg>
  );
};

export const PhylogeneticTreeSVG: React.FC<{
  species: SpeciesRecord[];
  onSelectSpecies?: (sid: string) => void;
}> = ({ species, onSelectSpecies }) => {
  if (!species || species.length === 0) {
    return <div className="text-xs text-slate-500 p-4">No evolutionary lineages recorded yet.</div>;
  }

  // Compute depth in lineage tree
  const byId = new Map(species.map((s) => [s.species_id, s]));
  const depthOf = (sid: string, seen = new Set<string>()): number => {
    if (seen.has(sid)) return 0;
    seen.add(sid);
    const sp = byId.get(sid);
    if (!sp || !sp.parent_species_id || !byId.has(sp.parent_species_id)) return 0;
    return 1 + depthOf(sp.parent_species_id, seen);
  };

  const sorted = [...species].sort((a, b) => a.origin_tick - b.origin_tick);
  const w = 680;
  const rowH = 36;
  const h = Math.max(180, sorted.length * rowH + 36);
  const maxTick = Math.max(10, ...sorted.map((s) => s.extinct_tick ?? s.origin_tick + 20));
  const yIndex = new Map(sorted.map((s, idx) => [s.species_id, 24 + idx * rowH]));

  const xForTick = (t: number, depth: number) => 30 + (t / maxTick) * 340 + depth * 26;

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full bg-[#14171D] rounded-lg border border-[#262B35]">
      {sorted.map((sp) => {
        const d = depthOf(sp.species_id);
        const x = Math.min(w - 220, xForTick(sp.origin_tick, d));
        const y = yIndex.get(sp.species_id) ?? 24;
        const parent = sp.parent_species_id ? byId.get(sp.parent_species_id) : null;
        const px = parent ? Math.min(w - 220, xForTick(parent.origin_tick, depthOf(parent.species_id))) : x;
        const py = parent ? yIndex.get(parent.species_id) ?? y : y;

        return (
          <g key={sp.species_id} className="cursor-pointer" onClick={() => onSelectSpecies?.(sp.species_id)}>
            {parent && (
              <path
                d={`M ${px} ${py} L ${px} ${y} L ${x} ${y}`}
                fill="none"
                stroke="#334155"
                strokeWidth="1.5"
              />
            )}
            <circle
              cx={x}
              cy={y}
              r={sp.extinct_tick ? 4.5 : 6}
              fill={sp.extinct_tick ? '#475569' : sp.color_hex}
              stroke="#0F172A"
              strokeWidth="1.5"
            />
            <text x={x + 12} y={y + 4} fill={sp.extinct_tick ? '#64748B' : '#E2E8F0'} fontSize="11" fontFamily="Space Grotesk">
              {sp.name}
            </text>
            <text x={w - 14} y={y + 4} textAnchor="end" fill="#94A3B8" fontSize="10" fontFamily="JetBrains Mono">
              {sp.extinct_tick ? `Extinct T${sp.extinct_tick} · Peak ${sp.peak_population}` : `Alive ${sp.living_population} · Origin T${sp.origin_tick}`}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

export const BlueprintSVG: React.FC<{ components: string[] }> = ({ components }) => {
  const hasFoundation = components.includes('foundation');
  const hasWall = components.includes('wall');
  const hasSupport = components.includes('support');
  const hasRoof = components.includes('roof');
  const hasStorage = components.includes('storage');
  const hasPlatform = components.includes('platform');
  const hasTunnel = components.includes('tunnel');

  return (
    <svg viewBox="0 0 120 90" className="w-28 h-20 bg-[#111318] rounded border border-[#2A2F3A] shrink-0">
      <line x1="10" y1="74" x2="110" y2="74" stroke="#334155" strokeWidth="1" />
      {hasPlatform && <rect x="20" y="66" width="80" height="8" fill="#38BDF8" fillOpacity="0.4" stroke="#38BDF8" />}
      {hasFoundation && <rect x="26" y="64" width="68" height="10" fill="#94A3B8" fillOpacity="0.35" stroke="#94A3B8" />}
      {hasWall && <rect x="32" y="36" width="56" height="28" fill="#14B8A6" fillOpacity="0.2" stroke="#14B8A6" strokeWidth="1.5" />}
      {hasSupport && (
        <>
          <line x1="38" y1="36" x2="38" y2="66" stroke="#F59E0B" strokeWidth="2.5" />
          <line x1="82" y1="36" x2="82" y2="66" stroke="#F59E0B" strokeWidth="2.5" />
        </>
      )}
      {hasStorage && <rect x="46" y="48" width="28" height="18" fill="#F59E0B" fillOpacity="0.35" stroke="#F59E0B" />}
      {hasTunnel && <path d="M 35 74 A 25 26 0 0 1 85 74" fill="none" stroke="#06B6D4" strokeWidth="2.5" strokeDasharray="4 2" />}
      {hasRoof && <polygon points="26,36 60,14 94,36" fill="#06B6D4" fillOpacity="0.25" stroke="#06B6D4" strokeWidth="1.5" />}
    </svg>
  );
};
