import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Download,
  FileText,
  FlaskConical,
  Layers,
  Play,
  Sliders,
  StopCircle,
} from 'lucide-react';
import { evoliaApi } from '../api/client';
import { OBSERVATORY_CATALOG } from '../data/observatoryCatalog';
import { MathFormula } from './MathFormula';
import {
  BoxBarComparisonChart,
  GroupTrajectoryChart,
  ReliabilityCalibrationChart,
  Scatter3DPlot,
  Scatter3DPoint,
} from './ResearchVisualizations';

type SubTab = 'overview' | 'configuration' | 'live' | 'analytics' | 'explainability' | 'results';

const SUB_TABS: Array<{ id: SubTab; label: string; icon: React.ComponentType<any> }> = [
  { id: 'overview', label: 'Overview', icon: BookOpen },
  { id: 'configuration', label: 'Configuration', icon: Sliders },
  { id: 'live', label: 'Live Experiment', icon: Activity },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'explainability', label: 'Explainability', icon: Layers },
  { id: 'results', label: 'Results and Export', icon: Download },
];

const DOMAINS = [
  'Core Cognitive & Affective',
  'Social Intelligence',
  'Ecological & Collective',
];

export const ResearchObservatoryPanel: React.FC<{
  initialExperimentKey?: string | null;
  onNavigateToReports?: (expKey: string) => void;
}> = ({ initialExperimentKey, onNavigateToReports }) => {
  const [experiments, setExperiments] = useState<any[]>(() =>
    OBSERVATORY_CATALOG.map((e) => ({ ...e, total_runs: 0, completed_runs: 0, active_runs: 0 }))
  );
  const [selectedKey, setSelectedKey] = useState<string>(initialExperimentKey || 'exp01_self_modeling');
  const [subTab, setSubTab] = useState<SubTab>('overview');
  const [detail, setDetail] = useState<any | null>(null);

  useEffect(() => {
    if (initialExperimentKey) setSelectedKey(initialExperimentKey);
  }, [initialExperimentKey]);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const activeKeyRef = useRef<string>(selectedKey);
  activeKeyRef.current = selectedKey;

  // Run configuration state
  const [seedsText, setSeedsText] = useState('101, 202');
  const [ticks, setTicks] = useState(50);
  const [initialPop, setInitialPop] = useState(22);
  const [customGroups, setCustomGroups] = useState<any[]>([]);
  const [activeBatch, setActiveBatch] = useState<any | null>(null);
  const [launching, setLaunching] = useState(false);
  const [selectedTrajectoryMetric, setSelectedTrajectoryMetric] = useState<string>('avg_fitness');

  const loadExperiments = useCallback(async () => {
    try {
      const res = await evoliaApi.listObservatoryExperiments();
      if (res.experiments?.length) {
        setExperiments(res.experiments);
        setApiError(null);
      }
    } catch (err: any) {
      setApiError(err?.message || 'Unable to reach Research Observatory API');
    }
  }, []);

  const loadDetail = useCallback(async (key: string) => {
    const fallbackSpec = OBSERVATORY_CATALOG.find((e) => e.key === key) || OBSERVATORY_CATALOG[0];
    setCustomGroups(fallbackSpec?.groups || []);
    setSelectedTrajectoryMetric(fallbackSpec?.primary_metrics?.[0] || 'avg_fitness');
    setLoadingDetail(true);
    try {
      const res = await evoliaApi.getObservatoryExperiment(key);
      if (activeKeyRef.current !== key) return;
      setDetail(res);
      setCustomGroups(res.spec?.groups || fallbackSpec?.groups || []);
      const firstMetric = res.spec?.primary_metrics?.[0] || 'avg_fitness';
      setSelectedTrajectoryMetric(firstMetric);
      setApiError(null);
    } catch (err: any) {
      if (activeKeyRef.current !== key) return;
      setDetail({
        spec: fallbackSpec,
        runs: [],
        analysis: { status: 'insufficient_data', hypothesis_verdict: 'Unavailable (Backend Syncing)' },
        explainability: { layers: [] },
        organism_snapshots: [],
        reliability_bins: [],
      });
      setApiError(err?.message || 'Backend Research Observatory endpoint unavailable');
    } finally {
      if (activeKeyRef.current === key) {
        setLoadingDetail(false);
      }
    }
  }, []);

  useEffect(() => {
    loadExperiments();
  }, [loadExperiments]);

  useEffect(() => {
    if (selectedKey) loadDetail(selectedKey);
  }, [selectedKey, loadDetail]);

  // Poll active batch cleanly using activeBatchId so progress updates never re-create intervals
  const activeBatchId = activeBatch?.status === 'running' ? activeBatch.batch_id : null;
  useEffect(() => {
    if (!activeBatchId) return;
    let cancelled = false;
    let inFlight = false;
    const timer = window.setInterval(async () => {
      if (cancelled || inFlight) return;
      inFlight = true;
      try {
        const st = await evoliaApi.getObservatoryBatch(activeBatchId);
        if (cancelled) return;
        setActiveBatch(st);
        if (st.status !== 'running') {
          window.clearInterval(timer);
          await loadDetail(activeKeyRef.current);
          await loadExperiments();
        }
      } catch {
        window.clearInterval(timer);
        if (!cancelled) {
          setActiveBatch(null);
          await loadDetail(activeKeyRef.current);
          await loadExperiments();
        }
      } finally {
        inFlight = false;
      }
    }, 1800);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activeBatchId, loadDetail, loadExperiments]);

  const handleLaunch = async () => {
    if (launching || activeBatch?.status === 'running') return;
    setLaunching(true);
    setApiError(null);
    const parsedSeeds = seedsText
      .split(',')
      .map((s) => parseInt(s.trim(), 10))
      .filter((n) => Number.isFinite(n));
    const seeds = parsedSeeds.length ? parsedSeeds : [101, 202];
    try {
      const started = await evoliaApi.startObservatoryBatch({
        experiment_key: selectedKey,
        seeds,
        ticks,
        initial_population: initialPop,
        custom_groups: customGroups.length ? customGroups : undefined,
      });
      setActiveBatch({ ...started, progress: 0.02, runs: [] });
      setSubTab('live');
    } catch (err: any) {
      setApiError(`Failed to start experiment: ${err?.message || 'Backend unavailable'}`);
    } finally {
      setLaunching(false);
    }
  };

  const handleCancel = async () => {
    if (!activeBatch?.batch_id) return;
    await evoliaApi.cancelObservatoryBatch(activeBatch.batch_id);
    setActiveBatch((prev: any) => (prev ? { ...prev, status: 'cancelled' } : prev));
  };

  const spec = detail?.spec || OBSERVATORY_CATALOG.find((e) => e.key === selectedKey) || OBSERVATORY_CATALOG[0];
  const analysis = detail?.analysis;
  const completedRuns = useMemo(
    () => (detail?.runs || []).filter((r: any) => r.status === 'completed'),
    [detail]
  );

  // Build 3D scatter points for ALL 18 experiments (custom plot_3d axes or primary_metrics fallback)
  const points3D: Scatter3DPoint[] = useMemo(() => {
    const snaps = detail?.organism_snapshots || [];
    if (spec.key === 'exp01_self_modeling' && snaps.length) {
      return snaps.slice(0, 120).map((s: any) => ({
        x: Number(s.actual_state?.energy ?? 0),
        y: Number(s.perceived_state?.energy ?? 0),
        z: Number(s.metacog?.self_error ?? 0),
        group: s.organism_id?.slice(0, 6) || 'Organism',
      }));
    }
    const pm = spec?.primary_metrics || [];
    const axX = spec?.plot_3d?.x || pm[0] || 'avg_intelligence';
    const axY = spec?.plot_3d?.y || pm[1] || 'survival_rate';
    const axZ = spec?.plot_3d?.z || 'avg_fitness';
    return completedRuns.map((r: any) => {
      const fm = r.summary?.final_metrics || {};
      return {
        x: Number(fm[axX] ?? 0),
        y: Number(fm[axY] ?? 0),
        z: Number(fm[axZ] ?? 0),
        group: r.group_name,
      };
    });
  }, [spec, detail, completedRuns]);

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
      {/* Left 18-Experiment Navigator */}
      <aside className="xl:col-span-3 space-y-4">
        <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-4">
          <div className="flex items-center justify-between mb-2">
            <h2 className="text-sm font-semibold tracking-tight text-slate-100 flex items-center gap-2">
              <FlaskConical className="w-4 h-4 text-cyan-400" />
              18 Research Experiments
            </h2>
            <span className="text-[11px] font-mono-num text-slate-400">
              {experiments.filter((e) => e.completed_runs > 0).length}/18 active
            </span>
          </div>
          <button
            type="button"
            disabled={launching || activeBatch?.status === 'running'}
            onClick={async () => {
              setLaunching(true);
              setApiError(null);
              try {
                const res = await evoliaApi.runAllObservatory({ seeds: [101, 202], ticks: 40, initial_population: 18 });
                if (res.batch_ids?.length) {
                  setActiveBatch({ batch_id: res.batch_ids[0], experiment_key: selectedKey, status: 'running', total_runs: res.total_batches * 2, completed_runs: 0, progress: 0.05 });
                  setSubTab('live');
                }
                await loadExperiments();
              } catch (err: any) {
                setApiError(err?.message || 'Failed to launch full suite');
              } finally {
                setLaunching(false);
              }
            }}
            className="w-full mb-3 py-1.5 rounded-lg bg-[#12151B] border border-[#2A2F3A] hover:border-cyan-400 text-xs font-medium text-cyan-300 flex items-center justify-center gap-1.5 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            Run Remaining / All 18 Experiments
          </button>

          <div className="space-y-4 max-h-[72vh] overflow-y-auto pr-1">
            {DOMAINS.map((dom) => {
              const items = experiments.filter((e) => e.domain === dom);
              return (
                <div key={dom}>
                  <div className="text-[11px] uppercase tracking-wider text-slate-500 font-semibold mb-1.5">
                    {dom}
                  </div>
                  <div className="space-y-1">
                    {items.map((exp) => {
                      const active = exp.key === selectedKey;
                      return (
                        <button
                          key={exp.key}
                          onClick={() => setSelectedKey(exp.key)}
                          className={`w-full text-left px-2.5 py-2 rounded-lg border text-xs transition-colors flex items-center justify-between gap-2 ${
                            active
                              ? 'bg-cyan-500/15 border-cyan-500/50 text-cyan-200'
                              : 'bg-[#12151B] border-[#222732] text-slate-300 hover:border-slate-600'
                          }`}
                        >
                          <span className="truncate">
                            <span className="font-mono-num text-slate-500 mr-1.5">
                              {String(exp.number).padStart(2, '0')}
                            </span>
                            {exp.short_name}
                          </span>
                          <span
                            className={`text-[10px] font-mono-num px-1.5 py-0.5 rounded shrink-0 ${
                              exp.completed_runs > 0
                                ? 'bg-teal-500/15 text-teal-300 border border-teal-500/30'
                                : 'bg-[#1B1F27] text-slate-500'
                            }`}
                          >
                            {exp.completed_runs}r
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </aside>

      {/* Main 6-Tab Experiment Workspace */}
      <section className="xl:col-span-9 space-y-4">
        {spec && (
          <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="text-[11px] uppercase tracking-wider text-cyan-400 font-medium">
                  Experiment {spec.number} · {spec.domain}
                </div>
                <h1 className="text-xl font-semibold tracking-tight text-slate-100 mt-0.5">
                  {spec.title}
                </h1>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {analysis?.hypothesis_verdict && (
                  <span className="px-2.5 py-1 rounded-md bg-[#111318] border border-[#2A2F3A] text-xs font-mono-num text-cyan-300">
                    Verdict: {analysis.hypothesis_verdict}
                  </span>
                )}
                <button
                  onClick={handleLaunch}
                  disabled={activeBatch?.status === 'running'}
                  className="px-3.5 py-1.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#091015] text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5" />
                  {activeBatch?.status === 'running' ? 'Running Batch...' : 'Run Experiment'}
                </button>
              </div>
            </div>

            {apiError && (
              <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/40 text-xs text-rose-300 font-mono-num">
                {apiError}
              </div>
            )}

            {/* Standardized 6-Tab Sub-Navigation */}
            <div className="flex flex-wrap gap-1 border-b border-[#262B35] pb-2">
              {SUB_TABS.map((t) => {
                const Icon = t.icon;
                const active = subTab === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => setSubTab(t.id)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 transition-colors ${
                      active
                        ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/40'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-[#1E222B]'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {t.label}
                  </button>
                );
              })}
            </div>

            {loadingDetail && (
              <div className="text-xs text-slate-400 py-4 font-mono-num">Loading experiment state...</div>
            )}

            {/* TAB 1: OVERVIEW */}
            {!loadingDetail && subTab === 'overview' && (
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-[#12151B] border border-[#242934]">
                    <div className="text-[11px] uppercase tracking-wider text-slate-400 font-medium mb-1">
                      Scientific Question
                    </div>
                    <p className="text-sm text-slate-200 leading-relaxed">{spec.scientific_question}</p>
                  </div>
                  <div className="p-4 rounded-xl bg-[#12151B] border border-[#242934]">
                    <div className="text-[11px] uppercase tracking-wider text-slate-400 font-medium mb-1">
                      Hypothesis
                    </div>
                    <p className="text-sm text-slate-200 leading-relaxed">{spec.hypothesis}</p>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-[#12151B] border border-[#242934]">
                  <div className="text-[11px] uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Experimental Control &amp; Treatment Groups ({spec.groups.length})
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                    {spec.groups.map((g: any) => (
                      <div key={g.group_name} className="p-3 rounded-lg bg-[#181B21] border border-[#2A2F3A] text-xs">
                        <div className="font-semibold text-cyan-300 mb-1">{g.group_name}</div>
                        <div className="space-y-0.5 font-mono-num text-[11px] text-slate-400">
                          {Object.entries(g)
                            .filter(([k]) => k !== 'group_name')
                            .map(([k, v]) => (
                              <div key={k} className="flex justify-between">
                                <span>{k}:</span>
                                <span className="text-slate-200">{String(v)}</span>
                              </div>
                            ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-[#12151B] border border-[#242934] flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-xs font-semibold text-slate-200">Primary Measured Metrics</div>
                    <div className="flex flex-wrap gap-1.5 mt-1.5">
                      {spec.primary_metrics.map((m: string) => (
                        <span key={m} className="px-2 py-0.5 rounded bg-[#1B1F27] border border-[#2A2F3A] text-[11px] font-mono-num text-teal-300">
                          {m}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div className="text-xs font-mono-num text-slate-400">
                    Completed Runs: <span className="text-slate-100 font-semibold">{completedRuns.length}</span>
                  </div>
                </div>

                {spec.formula_latex && (
                  <MathFormula
                    label={`Formal Mathematical Formulation — Exp ${spec.number}`}
                    equationNumber={spec.number}
                    tex={spec.formula_latex}
                  />
                )}
              </div>
            )}

            {/* TAB 2: CONFIGURATION */}
            {!loadingDetail && subTab === 'configuration' && (
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 p-4 rounded-xl bg-[#12151B] border border-[#242934]">
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Random Seeds (comma separated)</label>
                    <input
                      value={seedsText}
                      onChange={(e) => setSeedsText(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-[#181B21] border border-[#2A2F3A] text-sm font-mono-num text-slate-100"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Horizon Ticks ({ticks})</label>
                    <input
                      type="range"
                      min={30}
                      max={200}
                      step={10}
                      value={ticks}
                      onChange={(e) => setTicks(Number(e.target.value))}
                      className="w-full accent-cyan-400 mt-2"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Initial Population ({initialPop})</label>
                    <input
                      type="range"
                      min={14}
                      max={60}
                      step={2}
                      value={initialPop}
                      onChange={(e) => setInitialPop(Number(e.target.value))}
                      className="w-full accent-cyan-400 mt-2"
                    />
                  </div>
                </div>

                <div className="space-y-2.5">
                  <div className="text-xs uppercase tracking-wider text-slate-400 font-medium">
                    Group Variable Overrides
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {customGroups.map((grp, idx) => (
                      <div key={grp.group_name} className="p-3.5 rounded-xl bg-[#12151B] border border-[#242934] space-y-2">
                        <div className="text-xs font-semibold text-cyan-300">{grp.group_name}</div>
                        <div className="grid grid-cols-2 gap-2 text-xs">
                          {Object.entries(grp)
                            .filter(([k]) => k !== 'group_name')
                            .map(([k, v]) => (
                              <div key={k}>
                                <label className="text-[11px] text-slate-400 block mb-0.5">{k}</label>
                                {typeof v === 'boolean' ? (
                                  <button
                                    onClick={() => {
                                      const next = [...customGroups];
                                      next[idx] = { ...next[idx], [k]: !v };
                                      setCustomGroups(next);
                                    }}
                                    className="px-2.5 py-1 rounded bg-[#181B21] border border-[#2A2F3A] text-xs font-mono-num text-slate-200 w-full text-left"
                                  >
                                    {String(v)}
                                  </button>
                                ) : (
                                  <input
                                    value={String(v)}
                                    onChange={(e) => {
                                      const raw = e.target.value;
                                      const parsed = Number.isFinite(Number(raw)) && raw.trim() !== '' ? Number(raw) : raw;
                                      const next = [...customGroups];
                                      next[idx] = { ...next[idx], [k]: parsed };
                                      setCustomGroups(next);
                                    }}
                                    className="w-full px-2 py-1 rounded bg-[#181B21] border border-[#2A2F3A] text-xs font-mono-num text-slate-200"
                                  />
                                )}
                              </div>
                            ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <button
                  onClick={handleLaunch}
                  disabled={activeBatch?.status === 'running'}
                  className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#091015] text-xs font-semibold inline-flex items-center gap-1.5"
                >
                  <Play className="w-4 h-4" />
                  Launch Non-Blocking Batch ({customGroups.length} groups x {seedsText.split(',').filter((x) => x.trim()).length} seeds)
                </button>
              </div>
            )}

            {/* TAB 3: LIVE EXPERIMENT */}
            {!loadingDetail && subTab === 'live' && (
              <div className="space-y-4">
                {activeBatch && activeBatch.experiment_key === selectedKey && (
                  <div className="p-4 rounded-xl bg-[#12151B] border border-cyan-500/40 space-y-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="text-xs font-semibold text-cyan-300">
                          Batch {activeBatch.batch_id} · Status: {activeBatch.status.toUpperCase()}
                        </div>
                        <div className="text-xs font-mono-num text-slate-400 mt-0.5">
                          Completed {activeBatch.completed_runs || 0} / {activeBatch.total_runs} runs
                        </div>
                      </div>
                      {activeBatch.status === 'running' && (
                        <button
                          onClick={handleCancel}
                          className="px-3 py-1 rounded bg-rose-500/20 border border-rose-500/40 text-rose-300 text-xs flex items-center gap-1"
                        >
                          <StopCircle className="w-3.5 h-3.5" /> Cancel Batch
                        </button>
                      )}
                    </div>
                    <div className="w-full h-2 rounded-full bg-[#1E222B] overflow-hidden">
                      <div
                        className="h-full bg-cyan-400 transition-all duration-300"
                        style={{ width: `${Math.round((activeBatch.progress || 0.05) * 100)}%` }}
                      />
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs text-slate-400">Trajectory Metric:</span>
                  {spec.primary_metrics.map((mk: string) => (
                    <button
                      key={mk}
                      onClick={() => setSelectedTrajectoryMetric(mk)}
                      className={`px-2.5 py-1 rounded text-xs font-mono-num ${
                        selectedTrajectoryMetric === mk
                          ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                          : 'bg-[#12151B] text-slate-400 border border-[#242934]'
                      }`}
                    >
                      {mk}
                    </button>
                  ))}
                </div>

                <GroupTrajectoryChart
                  title={`Trajectory: ${selectedTrajectoryMetric}`}
                  runs={activeBatch?.runs?.length ? activeBatch.runs : completedRuns}
                  metricKey={selectedTrajectoryMetric}
                />
              </div>
            )}

            {/* TAB 4: ANALYTICS */}
            {!loadingDetail && subTab === 'analytics' && (
              <div className="space-y-4">
                {analysis?.status === 'insufficient_data' ? (
                  <div className="p-5 rounded-xl bg-[#12151B] border border-[#242934] text-sm text-slate-400">
                    No completed runs available yet for statistical analysis. Switch to Configuration or click Run Experiment.
                  </div>
                ) : (
                  <>
                    <div className="p-4 rounded-xl bg-[#12151B] border border-[#242934] space-y-2">
                      <div className="text-xs uppercase tracking-wider text-cyan-400 font-medium">
                        Hypothesis Assessment ({analysis?.hypothesis_verdict})
                      </div>
                      <p className="text-sm text-slate-200">{analysis?.verdict_rationale}</p>
                    </div>

                    {analysis?.factorial_2x2 && (
                      <div className="p-4 rounded-xl bg-[#12151B] border border-amber-500/30 space-y-2">
                        <div className="text-xs font-semibold text-amber-300">
                          2x2 Factorial ANOVA (Self-Modeling x Affective Modulation)
                        </div>
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-xs font-mono-num">
                          <div className="p-2 rounded bg-[#181B21]">SM- Em-: {analysis.factorial_2x2.y_00_sm_off_em_off}</div>
                          <div className="p-2 rounded bg-[#181B21]">SM+ Em-: {analysis.factorial_2x2.y_10_sm_on_em_off}</div>
                          <div className="p-2 rounded bg-[#181B21]">SM- Em+: {analysis.factorial_2x2.y_01_sm_off_em_on}</div>
                          <div className="p-2 rounded bg-[#181B21]">SM+ Em+: {analysis.factorial_2x2.y_11_sm_on_em_on}</div>
                        </div>
                        <div className="text-xs font-mono-num text-cyan-300">
                          Main SM = {analysis.factorial_2x2.main_effect_self_model} · Main Emotion = {analysis.factorial_2x2.main_effect_emotion} · Interaction AB = {analysis.factorial_2x2.interaction_ab}
                        </div>
                      </div>
                    )}

                    {/* Pairwise Comparison Table */}
                    {analysis?.pairwise_comparisons?.length > 0 && (
                      <div className="rounded-xl bg-[#12151B] border border-[#242934] overflow-x-auto">
                        <table className="w-full text-xs text-left font-mono-num">
                          <thead className="border-b border-[#242934] text-slate-400">
                            <tr>
                              <th className="p-3">Metric</th>
                              <th className="p-3">Treatment</th>
                              <th className="p-3">Baseline</th>
                              <th className="p-3">Δ Mean</th>
                              <th className="p-3">Cohen&apos;s d</th>
                              <th className="p-3">Welch p</th>
                            </tr>
                          </thead>
                          <tbody>
                            {analysis.pairwise_comparisons.map((c: any, i: number) => (
                              <tr key={i} className="border-b border-[#1D222B] text-slate-200">
                                <td className="p-3 text-cyan-300">{c.metric}</td>
                                <td className="p-3">{c.treatment_group} ({c.treatment_mean})</td>
                                <td className="p-3">{c.baseline_group} ({c.baseline_mean})</td>
                                <td className="p-3">{c.delta_mean >= 0 ? '+' : ''}{c.delta_mean}</td>
                                <td className="p-3">{c.cohens_d}</td>
                                <td className={`p-3 ${c.significant_05 ? 'text-teal-300 font-semibold' : 'text-slate-400'}`}>
                                  {c.p_value}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                      {analysis?.group_stats && (
                        <BoxBarComparisonChart
                          title={`Group Distribution: ${selectedTrajectoryMetric}`}
                          groupStats={analysis.group_stats}
                          metricKey={selectedTrajectoryMetric}
                        />
                      )}
                      {detail?.reliability_bins?.length > 0 ? (
                        <ReliabilityCalibrationChart bins={detail.reliability_bins} />
                      ) : (
                        <GroupTrajectoryChart
                          title={`Time Evolution: ${selectedTrajectoryMetric}`}
                          runs={completedRuns}
                          metricKey={selectedTrajectoryMetric}
                        />
                      )}
                    </div>

                    <Scatter3DPlot
                      title={
                        spec.plot_3d?.title ||
                        `3D Experimental Manifold (${spec.short_name})`
                      }
                      xLabel={spec.plot_3d?.x || spec.primary_metrics?.[0] || 'avg_intelligence'}
                      yLabel={spec.plot_3d?.y || spec.primary_metrics?.[1] || 'survival_rate'}
                      zLabel={spec.plot_3d?.z || 'avg_fitness'}
                      points={points3D}
                    />
                  </>
                )}
              </div>
            )}

            {/* TAB 5: EXPLAINABILITY (5 LAYERS) */}
            {!loadingDetail && subTab === 'explainability' && (
              <div className="space-y-3 animate-panel">
                <div className="text-xs text-slate-400">
                  5-Layer Scientific Explainability Report synthesized strictly from recorded simulation trajectories, equations, and invariants.
                </div>
                {(detail?.explainability?.formula_latex || spec.formula_latex) && (
                  <MathFormula
                    label="Governing Mathematical Formulation"
                    equationNumber={spec.number}
                    tex={detail?.explainability?.formula_latex || spec.formula_latex}
                  />
                )}
                {(detail?.explainability?.layers || []).map((layer: any) => (
                  <div key={layer.layer} className="p-4 rounded-xl bg-[#12151B] border border-[#242934] hover:border-cyan-500/35 transition-colors space-y-1.5">
                    <div className="text-xs font-semibold text-cyan-300">
                      Layer {layer.layer} · {layer.title}
                    </div>
                    <p className="text-sm text-slate-200 whitespace-pre-line leading-relaxed">{layer.body}</p>
                  </div>
                ))}
              </div>
            )}

            {/* TAB 6: RESULTS AND EXPORT */}
            {!loadingDetail && subTab === 'results' && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="text-xs font-mono-num text-slate-400">
                    {detail?.runs?.length || 0} persisted runs in SQLite database
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        evoliaApi
                          .downloadExport(`/api/observatory/experiments/${selectedKey}/export/csv`, `${selectedKey}_runs.csv`)
                          .catch((err) => setApiError(err?.message || 'CSV export failed'))
                      }
                      className="px-3 py-1.5 rounded-lg bg-[#12151B] border border-[#2A2F3A] hover:border-cyan-400 text-xs text-slate-200 inline-flex items-center gap-1.5"
                    >
                      <Download className="w-3.5 h-3.5 text-cyan-400" /> Export CSV
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        evoliaApi
                          .downloadExport(`/api/observatory/experiments/${selectedKey}/export/json`, `${selectedKey}_dataset.json`)
                          .catch((err) => setApiError(err?.message || 'JSON export failed'))
                      }
                      className="px-3 py-1.5 rounded-lg bg-[#12151B] border border-[#2A2F3A] hover:border-cyan-400 text-xs text-slate-200 inline-flex items-center gap-1.5"
                    >
                      <Download className="w-3.5 h-3.5 text-teal-400" /> Export JSON
                    </button>
                    {onNavigateToReports && (
                      <button
                        onClick={() => onNavigateToReports(selectedKey)}
                        className="px-3 py-1.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#091015] text-xs font-semibold inline-flex items-center gap-1.5"
                      >
                        <FileText className="w-3.5 h-3.5" /> Generate a Paper
                      </button>
                    )}
                  </div>
                </div>

                <div className="rounded-xl bg-[#12151B] border border-[#242934] overflow-x-auto">
                  <table className="w-full text-xs text-left font-mono-num">
                    <thead className="border-b border-[#242934] text-slate-400">
                      <tr>
                        <th className="p-3">Run ID</th>
                        <th className="p-3">Group</th>
                        <th className="p-3">Seed</th>
                        <th className="p-3">Status</th>
                        <th className="p-3">Invariants</th>
                        <th className="p-3">Fitness</th>
                        <th className="p-3">Survival</th>
                        <th className="p-3">Intel</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(detail?.runs || []).map((r: any) => {
                        const fm = r.summary?.final_metrics || {};
                        const inv = r.summary?.invariants_passed;
                        return (
                          <tr key={r.run_id} className="border-b border-[#1D222B] text-slate-200">
                            <td className="p-3 text-cyan-300">{r.run_id}</td>
                            <td className="p-3">{r.group_name}</td>
                            <td className="p-3">{r.seed}</td>
                            <td className="p-3">{r.status}</td>
                            <td className="p-3">
                              {inv === true ? (
                                <span className="text-teal-300 inline-flex items-center gap-1">
                                  <CheckCircle2 className="w-3 h-3" /> PASS
                                </span>
                              ) : inv === false ? (
                                <span className="text-rose-400">FAIL</span>
                              ) : (
                                '—'
                              )}
                            </td>
                            <td className="p-3">{fm.avg_fitness ?? '—'}</td>
                            <td className="p-3">{fm.survival_rate ?? '—'}</td>
                            <td className="p-3">{fm.avg_intelligence ?? '—'}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
};
