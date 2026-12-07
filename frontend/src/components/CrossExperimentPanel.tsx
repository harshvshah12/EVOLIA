import React, { useCallback, useEffect, useState } from 'react';
import { GitCompare, Network, RefreshCw } from 'lucide-react';
import { evoliaApi } from '../api/client';
import { DiscoveryNetworkGraph } from './ResearchVisualizations';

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

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#181B21] border border-[#262B35] p-5">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
            <GitCompare className="w-5 h-5 text-cyan-400" />
            Cross-Experiment Analysis &amp; Emergence Discovery Engine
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

      {/* Discovery Graph + Automated Findings Classification */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7">
          <DiscoveryNetworkGraph
            nodes={discovery?.graph?.nodes || []}
            edges={discovery?.graph?.edges || []}
          />
        </div>
        <div className="lg:col-span-5 rounded-xl bg-[#181B21] border border-[#262B35] p-4 space-y-3">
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
                <div key={f.finding_id} className="p-3 rounded-lg bg-[#12151B] border border-[#242934] space-y-1">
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

      {/* 12 Specified Cross-Experiment Comparisons Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {(crossData?.comparisons || []).map((cmp: any) => {
          const avail = cmp.status === 'available';
          const scatter = cmp.scatter || [];
          return (
            <div key={cmp.id} className="rounded-xl bg-[#181B21] border border-[#262B35] p-4 space-y-2.5 flex flex-col justify-between">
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
                  {/* Mini inline scatter preview */}
                  <svg viewBox="0 0 240 80" className="w-full h-20 bg-[#111318] rounded border border-[#222732]">
                    {scatter.map((pt: any, i: number) => {
                      const xs = scatter.map((s: any) => s.x);
                      const ys = scatter.map((s: any) => s.y);
                      const minX = Math.min(...xs);
                      const maxX = Math.max(minX + 1e-4, ...xs);
                      const minY = Math.min(...ys);
                      const maxY = Math.max(minY + 1e-4, ...ys);
                      const cx = 14 + ((pt.x - minX) / (maxX - minX)) * 212;
                      const cy = 68 - ((pt.y - minY) / (maxY - minY)) * 56;
                      return <circle key={i} cx={cx} cy={cy} r={3} fill="#06B6D4" opacity={0.8} />;
                    })}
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
