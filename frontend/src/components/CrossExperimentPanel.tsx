import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { GitCompare, Network, RefreshCw } from 'lucide-react';
import { evoliaApi } from '../api/client';
import { MathFormula } from './MathFormula';
import { DiscoveryNetworkGraph, Scatter3DPlot, Scatter3DPoint } from './ResearchVisualizations';

export const CrossExperimentPanel: React.FC = () => {
  const [crossData, setCrossData] = useState<any | null>(null);
  const [discovery, setDiscovery] = useState<any | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [cx, disc] = await Promise.all([
        evoliaApi.getCrossAnalysis(),
        evoliaApi.getDiscoveryGraph(),
      ]);
      setCrossData(cx);
      setDiscovery(disc);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const findings = (discovery?.findings || []).filter(
    (f: any) => statusFilter === 'ALL' || f.status === statusFilter
  );

  // Build 3D cross-domain statistical manifold using 3 genuinely independent dimensions
  const manifoldPoints: Scatter3DPoint[] = useMemo(() => {
    const pts: Scatter3DPoint[] = [];
    for (const c of crossData?.comparisons || []) {
      if (c.status !== 'available' || !c.stats || c.stats.pearson_r === null || c.stats.pearson_r === undefined) continue;
      const pEff = Number(c.stats.p_adjusted_holm ?? c.stats.p_value ?? 1);
      pts.push({
        x: Number(c.stats.pearson_r),
        y: Number((-Math.log10(Math.max(1e-6, pEff))).toFixed(3)),
        z: Number(c.stats.n ?? c.runs_count ?? 0),
        group: c.title.slice(0, 22),
      });
    }
    return pts;
  }, [crossData]);

  return (
    <div className="space-y-6 animate-panel">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#181B21] border border-[#262B35] p-5">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
            <GitCompare className="w-5 h-5 text-cyan-400" />
            Cross-Experiment Analysis &amp; Animated Discovery Engine
          </h1>
          <p className="text-sm text-slate-400 mt-0.5">
            12 structured cross-domain statistical comparisons computed strictly across verified runs (
            <span className="font-mono-num text-cyan-300">{crossData?.total_completed_runs ?? 0}</span> completed runs).
          </p>
        </div>
        <button
          onClick={refresh}
          disabled={loading}
          className="px-3.5 py-1.5 rounded-lg bg-[#12151B] border border-[#2A2F3A] hover:border-cyan-400 text-xs text-slate-200 inline-flex items-center gap-1.5"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Recompute Synthesis
        </button>
      </div>

      {/* Formal Cross-Experiment Mathematical Framework */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <MathFormula
          label="Cross-Domain Linear Correlation & OLS Model"
          equationNumber="14"
          tex={String.raw`r = \frac{\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y})}{\sqrt{\sum_{i=1}^{n}(x_i-\bar{x})^2\sum_{i=1}^{n}(y_i-\bar{y})^2}},\quad \hat{y} = \hat{\beta}_1 x + \hat{\beta}_0,\quad R^2 = r^2`}
        />
        <MathFormula
          label="Two-Sample Significance & Effect Size Magnitude"
          equationNumber="15"
          tex={String.raw`d_{\mathrm{Cohen}} = \frac{\bar{X}_1 - \bar{X}_2}{\sqrt{\frac{1}{2}(s_1^2 + s_2^2)}},\quad t_{\mathrm{Welch}} = \frac{\bar{X}_1 - \bar{X}_2}{\sqrt{s_1^2/n_1 + s_2^2/n_2}}`}
        />
      </div>

      {/* Full-Width Exploratory Evidence Map (Animated Discovery Graph) */}
      {discovery?.explanatory_disclaimer && (
        <div className="rounded-lg bg-[#14171F] border border-[#2A303D] px-4 py-2.5 text-xs text-slate-300 flex items-center justify-between gap-3">
          <span>
            <strong className="text-cyan-300">Exploratory Evidence Map:</strong>{' '}
            {discovery.explanatory_disclaimer}
          </span>
        </div>
      )}
      <DiscoveryNetworkGraph
        nodes={discovery?.graph?.nodes || []}
        edges={discovery?.graph?.edges || []}
      />

      {/* 3D Cross-Comparison Statistical Manifold + Filterable Findings Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6">
          <Scatter3DPlot
            title="3D Independent Statistical Manifold (r vs -log10(p_Holm) vs Sample n)"
            xLabel="Pearson r"
            yLabel="-log10(p_Holm)"
            zLabel="Sample Runs (n)"
            points={manifoldPoints}
          />
        </div>

        <div className="lg:col-span-6 rounded-xl bg-[#181B21] border border-[#262B35] p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
              <Network className="w-4 h-4 text-teal-400" />
              Emergence Findings ({findings.length})
            </h2>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-2 py-1 rounded bg-[#111318] border border-[#2A2F3A] text-xs text-slate-200"
            >
              <option value="ALL">All Statuses</option>
              <option value="Replicated finding">Replicated finding</option>
              <option value="Validated finding">Validated finding</option>
              <option value="Exploratory finding">Exploratory finding</option>
              <option value="Observation">Observation</option>
              <option value="Hypothesis">Hypothesis</option>
              <option value="Inconclusive">Inconclusive</option>
              <option value="Unsupported">Unsupported</option>
            </select>
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {findings.length === 0 ? (
              <div className="text-xs text-slate-500 py-8 text-center">
                No findings match filter yet. Run experiments in Research Observatory.
              </div>
            ) : (
              findings.map((f: any) => (
                <div key={f.finding_id} className="p-3 rounded-lg bg-[#12151B] border border-[#242934] space-y-1 transition-colors hover:border-cyan-500/40">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-100">{f.title}</span>
                    <span className="text-[10px] font-mono-num px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300">
                      {f.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">{f.limitations}</p>
                  <div className="text-[11px] font-mono-num text-slate-500">
                    Runs: {f.evidence_runs?.length || 0}
                    {f.effect_size !== null && f.effect_size !== undefined ? ` · d=${f.effect_size}` : ''}
                    {f.p_value !== null && f.p_value !== undefined ? ` · p=${f.p_value}` : ''}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* 12 Specified Cross-Experiment Comparisons Grid with OLS Line Overlay */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {(crossData?.comparisons || []).map((cmp: any) => {
          const avail = cmp.status === 'available';
          const scatter = cmp.scatter || [];
          const xs = scatter.map((s: any) => Number(s.x));
          const ys = scatter.map((s: any) => Number(s.y));
          const minX = xs.length ? Math.min(...xs) : 0;
          const maxX = xs.length ? Math.max(minX + 1e-4, ...xs) : 1;
          const minY = ys.length ? Math.min(...ys) : 0;
          const maxY = ys.length ? Math.max(minY + 1e-4, ...ys) : 1;
          const sx = (x: number) => 14 + ((x - minX) / (maxX - minX)) * 212;
          const sy = (y: number) => 68 - ((y - minY) / (maxY - minY)) * 54;
          const slope = Number(cmp.stats?.slope ?? 0);
          const inter = Number(cmp.stats?.intercept ?? 0);
          return (
            <div key={cmp.id} className="rounded-xl bg-[#181B21] border border-[#262B35] hover:border-cyan-500/40 transition-colors p-4 space-y-2.5 flex flex-col justify-between">
              <div className="space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-100">{cmp.title}</h3>
                  <span
                    className={`text-[10px] font-mono-num px-2 py-0.5 rounded shrink-0 ${
                      avail ? 'bg-teal-500/15 text-teal-300' : 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    {avail ? `n=${cmp.runs_count}` : 'Missing Data'}
                  </span>
                </div>
                <p className="text-xs text-slate-400">{cmp.expected_relation}</p>
              </div>

              {avail && cmp.stats ? (
                <>
                  <div className="grid grid-cols-3 gap-1.5 text-[11px] font-mono-num">
                    <div className="p-2 rounded bg-[#12151B] border border-[#242934]">
                      <div className="text-slate-500">Pearson r</div>
                      <div className="text-cyan-300 font-semibold">{cmp.stats.pearson_r}</div>
                    </div>
                    <div className="p-2 rounded bg-[#12151B] border border-[#242934]">
                      <div className="text-slate-500">R²</div>
                      <div className="text-slate-200 font-semibold">{cmp.stats.r_squared}</div>
                    </div>
                    <div className="p-2 rounded bg-[#12151B] border border-[#242934]">
                      <div className="text-slate-500">p-value</div>
                      <div className="text-teal-300 font-semibold">{cmp.stats.p_value}</div>
                    </div>
                  </div>
                  <svg viewBox="0 0 240 80" className="w-full h-20 bg-[#111318] rounded border border-[#222732]">
                    {scatter.length >= 2 && (
                      <line
                        x1={sx(minX)}
                        y1={Math.max(6, Math.min(74, sy(slope * minX + inter)))}
                        x2={sx(maxX)}
                        y2={Math.max(6, Math.min(74, sy(slope * maxX + inter)))}
                        stroke="#F59E0B"
                        strokeWidth={1.5}
                        strokeDasharray="4,3"
                      />
                    )}
                    {scatter.map((pt: any, i: number) => (
                      <circle key={i} cx={sx(pt.x)} cy={sy(pt.y)} r={3.2} fill="#06B6D4" opacity={0.85} />
                    ))}
                  </svg>
                  <p className="text-[11px] text-slate-400 leading-relaxed">{cmp.note}</p>
                </>
              ) : (
                <div className="p-3 rounded-lg bg-[#12151B] border border-[#242934] text-xs text-slate-400">
                  {cmp.note}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
