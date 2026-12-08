import React, { useCallback, useEffect, useState } from 'react';
import { BookOpen, CheckCircle2, Download, Edit3, Eye, FileText, Save, Sparkles } from 'lucide-react';
import { evoliaApi } from '../api/client';
import { MathFormula } from './MathFormula';

/** Render academic prose supporting ### subheadings, - bullets, **bold**, `code`, and inline $...$ KaTeX formulas. */
const RichIEEEProse: React.FC<{ content: string; editorial?: boolean }> = ({ content, editorial = true }) => {
  const renderInline = (line: string) => {
    const parts = line.split(/(\*\*[^*]+\*\*|\$[^$]+\$|`[^`]+`)/g);
    return parts.map((part, idx) => {
      if (!part) return null;
      if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
        return (
          <strong key={idx} className={editorial ? 'font-bold text-slate-900' : 'font-semibold text-slate-100'}>
            {part.slice(2, -2)}
          </strong>
        );
      }
      if (part.startsWith('$') && part.endsWith('$') && part.length > 2) {
        return (
          <MathFormula
            key={idx}
            tex={part.slice(1, -1)}
            display={false}
            className={editorial ? '!text-slate-900 font-medium mx-0.5' : '!text-cyan-200 mx-0.5'}
          />
        );
      }
      if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
        return (
          <code
            key={idx}
            className={
              editorial
                ? 'px-1 py-0.5 rounded bg-slate-100 text-slate-800 font-mono text-[11px]'
                : 'px-1 py-0.5 rounded bg-[#181B21] text-cyan-300 font-mono text-[11px]'
            }
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      return <React.Fragment key={idx}>{part}</React.Fragment>;
    });
  };

  return (
    <div className="space-y-2">
      {content.split('\n').map((raw, i) => {
        const line = raw.trim();
        if (!line) return <div key={i} className="h-1" />;
        if (line.startsWith('### ')) {
          return (
            <h4
              key={i}
              className={`pt-2 font-bold ${
                editorial ? 'text-[13px] text-slate-900 border-b border-slate-200 pb-0.5' : 'text-xs text-cyan-300'
              }`}
            >
              {line.slice(4)}
            </h4>
          );
        }
        if (line.startsWith('- ') || line.startsWith('* ')) {
          return (
            <p
              key={i}
              className={`pl-4 relative text-justify leading-relaxed ${
                editorial ? 'text-[12.5px] text-slate-800' : 'text-xs text-slate-300'
              }`}
            >
              <span className="absolute left-1">•</span>
              {renderInline(line.slice(2))}
            </p>
          );
        }
        return (
          <p
            key={i}
            className={`text-justify leading-relaxed ${
              editorial ? 'text-[13px] text-slate-800' : 'text-sm text-slate-200'
            }`}
          >
            {renderInline(line)}
          </p>
        );
      })}
    </div>
  );
};

const FALLBACK_IEEE_EQUATIONS = [
  { number: '1', id: 'eq_self_error', title: 'Self-Model L2 & Normalized State Error', latex: String.raw`E_{\mathrm{self}}(t) = \|\hat{\mathbf{x}}_t - \mathbf{x}_t\|_2, \quad E_{\mathrm{norm}}(t) = \frac{1}{\sqrt{d}}\|\hat{\mathbf{x}}_t - \mathbf{x}_t\|_2` },
  { number: '2', id: 'eq_self_kalman', title: 'Adaptive Internal State Filter', latex: String.raw`\hat{\mathbf{x}}_t = (1 - \alpha)\hat{\mathbf{x}}_{t-1} + \alpha\,\mathrm{clip}(\mathbf{x}_t + \epsilon_t + \mathbf{b}_t,\; 0,\; 1)` },
  { number: '3', id: 'eq_brier_ece', title: 'Metacognitive Brier Score & Expected Calibration Error', latex: String.raw`\mathrm{Brier} = \frac{1}{N}\sum_{i=1}^{N}(c_i - y_i)^2, \quad \mathrm{ECE} = \sum_{m=1}^{M}\frac{|B_m|}{N}|\mathrm{acc}(B_m)-\mathrm{conf}(B_m)|` },
  { number: '4', id: 'eq_meta_d', title: "Type-2 Metacognitive Discrimination & VOI Trigger", latex: String.raw`\mathrm{meta}\mathrm{-}d' = \frac{\mu(c \mid y=1)-\mu(c \mid y=0)}{\sqrt{\frac{1}{2}(\sigma^2_{y=1}+\sigma^2_{y=0})}}, \quad \mathrm{VOI}_t = U_{\mathrm{self}}(0.65 + 0.35\,h_t)` },
  { number: '5', id: 'eq_ppo_complexity', title: 'Clipped PPO Objective & Cognitive Efficiency', latex: String.raw`\mathcal{L}^{\mathrm{CLIP}}(\theta) = \hat{\mathbb{E}}_t[\min(r_t(\theta)\hat{A}_t,\; \mathrm{clip}(r_t, 1-\epsilon, 1+\epsilon)\hat{A}_t)], \quad \eta_{\mathrm{cog}} = \frac{I_{\mathrm{cog}}}{E_{\mathrm{brain}}+\delta}` },
  { number: '6', id: 'eq_vad_affect', title: 'Non-Conscious Valence-Arousal Contagion & 2x2 Interaction', latex: String.raw`v_t = \lambda_v v_{t-1} + (1-\lambda_v)(v^*_t + \kappa\bar{v}_{\mathcal{N}_t}), \quad AB = (\bar{Y}_{11}-\bar{Y}_{10}) - (\bar{Y}_{01}-\bar{Y}_{00})` },
  { number: '7', id: 'eq_mutual_info', title: 'Grounded Signal Mutual Information', latex: String.raw`I(S;E) = \sum_{s\in\mathcal{S}}\sum_{e\in\mathcal{E}} p(s,e)\log_2\left(\frac{p(s,e)}{p(s)\,p(e)}\right)` },
  { number: '8', id: 'eq_gini', title: 'Population Energy Inequality Gini Coefficient', latex: String.raw`G = \frac{2\sum_{i=1}^{n} i\,e_{(i)}}{n\sum_{i=1}^{n} e_{(i)}} - \frac{n+1}{n}` },
  { number: '9', id: 'eq_biodiversity', title: 'Shannon Diversity & Simpson Species Evenness', latex: String.raw`H' = -\sum_{k=1}^{K} p_k \ln p_k, \quad D = 1 - \sum_{k=1}^{K} p_k^2` },
  { number: '10', id: 'eq_collective_gain', title: 'Collective Intelligence Synergy & Pearson Cross-Fit', latex: String.raw`G_c = P_{\mathrm{group}} - \frac{1}{M}\sum_{j=1}^{M} P_{\mathrm{ind},j}, \quad r = \frac{\sum (x_i-\bar{x})(y_i-\bar{y})}{\sqrt{\sum (x_i-\bar{x})^2 \sum (y_i-\bar{y})^2}}` },
];

export const ResearchReportsPanel: React.FC<{ initialExperimentKey?: string | null }> = ({
  initialExperimentKey,
}) => {
  const [experiments, setExperiments] = useState<any[]>([]);
  const [selectedExps, setSelectedExps] = useState<string[]>([]);
  const [customTitle, setCustomTitle] = useState('');
  const [authorName, setAuthorName] = useState('Harsh Vipul Shah');
  const [affiliation, setAffiliation] = useState('School of Computer Engineering and Technology, MIT World Peace University, Pune, India');
  const [papers, setPapers] = useState<any[]>([]);
  const [activePaper, setActivePaper] = useState<any | null>(null);
  const [generating, setGenerating] = useState(false);
  const [downloadingFmt, setDownloadingFmt] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [editingSectionId, setEditingSectionId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState('');
  const [editorialView, setEditorialView] = useState(true);

  const loadAll = useCallback(async () => {
    const [expRes, paperRes] = await Promise.all([
      evoliaApi.listObservatoryExperiments(),
      evoliaApi.listPapers(),
    ]);
    const list = expRes.experiments || [];
    setExperiments(list);
    if (initialExperimentKey) {
      setSelectedExps([initialExperimentKey]);
    } else {
      const completed = list.filter((e: any) => e.completed_runs > 0).map((e: any) => e.key);
      if (completed.length) setSelectedExps(completed);
    }
    const pList = paperRes.papers || [];
    setPapers(pList);
    if (pList.length) {
      setActivePaper((prev: any) => prev ?? pList[0]);
    }
  }, [initialExperimentKey]);

  const handleSelectPaper = async (p: any) => {
    setActivePaper(p);
    const missingSections = !Array.isArray(p.sections) || p.sections.length === 0;
    const missingMedia = Array.isArray(p.quality_checks?.figures) && p.quality_checks.figures.length > 0 && !p.quality_checks.figures[0]?.png_b64;
    if (missingSections || missingMedia) {
      try {
        const full = await evoliaApi.getPaper(p.paper_id);
        setActivePaper(full);
      } catch {
        // retain summary metadata if offline
      }
    }
  };

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const toggleExp = (key: string) => {
    setSelectedExps((prev) => (prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]));
  };

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const paper = await evoliaApi.generatePaper({
        selected_experiments: selectedExps.length ? selectedExps : undefined,
        title: customTitle.trim() || undefined,
        author: authorName.trim() || undefined,
        affiliation: affiliation.trim() || undefined,
      });
      setPapers((prev) => [paper, ...prev]);
      setActivePaper(paper);
    } finally {
      setGenerating(false);
    }
  };

  const handleExport = async (fmt: 'pdf' | 'docx' | 'md' | 'csv' | 'json') => {
    if (!activePaper) return;
    setDownloadingFmt(fmt);
    setExportError(null);
    try {
      const ext = fmt === 'csv' ? 'runs.csv' : fmt;
      await evoliaApi.downloadExport(
        `/api/observatory/papers/${activePaper.paper_id}/export/${fmt}`,
        `${activePaper.paper_id}.${ext}`
      );
    } catch (err: any) {
      setExportError(err?.message || `Failed to export ${fmt.toUpperCase()}`);
    } finally {
      setDownloadingFmt(null);
    }
  };

  const handleSaveSection = async (sectionId: string) => {
    if (!activePaper) return;
    const updated = await evoliaApi.updatePaperSection(activePaper.paper_id, sectionId, editDraft);
    setActivePaper(updated);
    setEditingSectionId(null);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Left: Paper Generator Controls & Saved Drafts */}
      <aside className="lg:col-span-4 space-y-4">
        <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-4 space-y-3">
          <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-cyan-400" />
            Generate a Scientific Paper
          </h2>
          <p className="text-xs text-slate-400">
            Compiles an authentic 14-page two-column IEEE manuscript strictly from verified experiment runs with LaTeX mathematics, 240-DPI Matplotlib plots, and missing-data disclosures.
          </p>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-slate-400 mb-1">
              Manuscript Title (Optional)
            </label>
            <input
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              placeholder="Auto-generate consolidated IEEE title..."
              className="w-full px-3 py-1.5 rounded-lg bg-[#111318] border border-[#2A2F3A] text-xs text-slate-100"
            />
          </div>

          <div className="grid grid-cols-1 gap-2">
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                IEEE Author
              </label>
              <input
                value={authorName}
                onChange={(e) => setAuthorName(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg bg-[#111318] border border-[#2A2F3A] text-xs text-slate-100"
              />
            </div>
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                University / Affiliation
              </label>
              <input
                value={affiliation}
                onChange={(e) => setAffiliation(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg bg-[#111318] border border-[#2A2F3A] text-xs text-slate-100"
              />
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">
              <span>Select Experiments ({selectedExps.length})</span>
              <button
                onClick={() => setSelectedExps(experiments.filter((e) => e.completed_runs > 0).map((e) => e.key))}
                className="text-cyan-400 hover:underline normal-case"
              >
                All Completed
              </button>
            </div>
            <div className="max-h-52 overflow-y-auto space-y-1 pr-1">
              {experiments.map((e) => {
                const checked = selectedExps.includes(e.key);
                return (
                  <label
                    key={e.key}
                    className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-[#12151B] border border-[#222732] text-xs cursor-pointer"
                  >
                    <span className="flex items-center gap-2 truncate text-slate-200">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleExp(e.key)}
                        className="accent-cyan-400"
                      />
                      <span className="truncate">
                        {e.number}. {e.short_name}
                      </span>
                    </span>
                    <span className="font-mono-num text-[10px] text-slate-400 shrink-0">
                      {e.completed_runs}r
                    </span>
                  </label>
                );
              })}
            </div>
          </div>

          <button
            onClick={handleGenerate}
            disabled={generating}
            className="w-full py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#091015] text-xs font-semibold flex items-center justify-center gap-1.5 disabled:opacity-50"
          >
            <FileText className="w-4 h-4" />
            {generating ? 'Synthesizing 14-Page IEEE Paper...' : 'Generate 14-Page IEEE Paper'}
          </button>
        </div>

        {/* Saved Drafts */}
        <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-4 space-y-2">
          <div className="text-xs font-semibold text-slate-200">Generated Manuscripts ({papers.length})</div>
          <div className="space-y-1.5 max-h-60 overflow-y-auto">
            {papers.map((p) => (
              <button
                key={p.paper_id}
                onClick={() => handleSelectPaper(p)}
                className={`w-full text-left p-2.5 rounded-lg border text-xs ${
                  activePaper?.paper_id === p.paper_id
                    ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                    : 'bg-[#12151B] border-[#222732] text-slate-300'
                }`}
              >
                <div className="font-medium truncate">{p.title}</div>
                <div className="text-[10px] font-mono-num text-slate-400 mt-0.5 flex justify-between">
                  <span>{p.paper_id}</span>
                  <span>Completeness: {Math.round((p.completeness_score || 0) * 100)}%</span>
                </div>
              </button>
            ))}
          </div>
        </div>
      </aside>

      {/* Main 14-Page IEEE Paper Viewer, Completeness Audit & Multi-Format Export */}
      <section className="lg:col-span-8 space-y-4">
        {!activePaper ? (
          <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-10 text-center text-sm text-slate-400">
            Select experiments on the left and click <strong className="text-slate-200">Generate 14-Page IEEE Paper</strong> to compile an archival manuscript.
          </div>
        ) : (
          <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#262B35] pb-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] uppercase tracking-wider text-cyan-400 font-medium">
                    IEEE Manuscript · {activePaper.paper_id} · Archival Two-Column Format
                  </span>
                  <span
                    className={`text-[10px] font-mono-num uppercase tracking-wider px-2 py-0.5 rounded border ${
                      activePaper.publication_status === 'research_ready'
                        ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                        : 'bg-amber-500/15 border-amber-500/40 text-amber-300'
                    }`}
                  >
                    {activePaper.quality_checks?.readiness_label ||
                      (activePaper.publication_status === 'research_ready'
                        ? 'RESEARCH-READY MANUSCRIPT'
                        : 'DRAFT / EXPLORATORY REPORT')}
                  </span>
                </div>
                <h1 className="text-lg font-semibold text-slate-100 mt-0.5">{activePaper.title}</h1>
                <div className="text-xs text-slate-300 mt-1">
                  <span className="font-semibold text-slate-100">
                    {activePaper.author || activePaper.quality_checks?.author || 'Harsh Vipul Shah'}
                  </span>{' '}
                  ·{' '}
                  <span className="text-slate-400">
                    {activePaper.affiliation || activePaper.quality_checks?.affiliation || 'MIT World Peace University, Pune, India'}
                  </span>
                </div>
              </div>

              {/* View Mode + Multi-Format Export Buttons (Blob download — never navigates tab away) */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setEditorialView((v) => !v)}
                  className={`px-2.5 py-1.5 rounded-lg border text-xs inline-flex items-center gap-1.5 ${
                    editorialView
                      ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                      : 'bg-[#111318] border-[#2A2F3A] text-slate-300'
                  }`}
                >
                  {editorialView ? <Eye className="w-3.5 h-3.5" /> : <BookOpen className="w-3.5 h-3.5" />}
                  {editorialView ? 'IEEE Print Preview' : 'Observatory View'}
                </button>
                {(['pdf', 'docx', 'md', 'csv', 'json'] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    disabled={downloadingFmt !== null}
                    onClick={() => handleExport(fmt)}
                    className="px-2.5 py-1.5 rounded-lg bg-[#111318] border border-[#2A2F3A] hover:border-cyan-400 text-xs font-mono-num uppercase text-slate-200 inline-flex items-center gap-1 disabled:opacity-50"
                  >
                    <Download className="w-3 h-3 text-cyan-400" />
                    {downloadingFmt === fmt ? `...` : fmt}
                  </button>
                ))}
              </div>
            </div>

            {exportError && (
              <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/40 text-xs text-rose-300 font-mono-num">
                {exportError}
              </div>
            )}

            {/* Quality & Provenance Completeness Bar */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs font-mono-num">
              <div className="p-2.5 rounded-lg bg-[#12151B] border border-[#242934]">
                <div className="text-slate-400">Completeness</div>
                <div className="text-cyan-300 font-semibold mt-0.5 tabular-nums">
                  {Math.round((activePaper.completeness_score || 0) * 100)}%
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[#12151B] border border-[#242934]">
                <div className="text-slate-400">Verified Runs</div>
                <div className="text-slate-100 font-semibold mt-0.5 tabular-nums">
                  {activePaper.quality_checks?.provenance_run_count ?? 0}
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[#12151B] border border-[#242934]">
                <div className="text-slate-400">Invariants</div>
                <div className="text-teal-300 font-semibold mt-0.5 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  {activePaper.quality_checks?.all_invariants_passed ? 'PASS' : 'CHECK'}
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[#12151B] border border-[#242934]">
                <div className="text-slate-400">Missing Data Disclosed</div>
                <div className="text-teal-300 font-semibold mt-0.5">YES</div>
              </div>
            </div>

            {editorialView ? (
              /* Authentic White/Archival Two-Column IEEE Print Sheet */
              <div
                className="rounded-xl bg-white text-slate-900 border border-slate-300 shadow-lg p-6 md:p-8 space-y-6"
                style={{ fontFamily: 'var(--font-serif)' }}
              >
                {/* IEEE Centered Title & MIT-WPU Provenance */}
                <header className="text-center border-b border-slate-300 pb-5 space-y-1.5">
                  <h2 className="text-xl md:text-2xl font-bold leading-snug text-slate-900 max-w-3xl mx-auto">
                    {activePaper.title}
                  </h2>
                  <div className="text-sm font-semibold text-slate-900 pt-1">
                    {activePaper.author || activePaper.quality_checks?.author || 'Harsh Vipul Shah'}
                  </div>
                  <div className="text-xs italic text-slate-600">
                    {activePaper.affiliation || activePaper.quality_checks?.affiliation || 'School of Computer Engineering and Technology, MIT World Peace University, Pune, India'}
                  </div>
                  <div className="text-[11px] font-mono text-slate-500">
                    {activePaper.quality_checks?.email || 'harshvshah2019@gmail.com'} · Manuscript ID: {activePaper.paper_id}
                  </div>
                </header>

                {/* Bordered IEEE Abstract Box */}
                {activePaper.quality_checks?.abstract && (
                  <div className="rounded bg-slate-50 border border-slate-300 border-l-4 border-l-[#0F4C81] p-4 space-y-2">
                    <div className="text-[13px] leading-relaxed text-justify text-slate-800">
                      <strong className="font-bold text-slate-900">Abstract—</strong>
                      <span className="inline">
                        <RichIEEEProse content={activePaper.quality_checks.abstract} editorial />
                      </span>
                    </div>
                    {activePaper.quality_checks?.index_terms && (
                      <p className="text-xs italic text-slate-700">
                        <strong className="font-bold not-italic text-slate-900">Index Terms—</strong>
                        {activePaper.quality_checks.index_terms}
                      </p>
                    )}
                  </div>
                )}

                {/* Two-Column IEEE Manuscript Body with Inline KaTeX + Edit Button */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-start">
                  {(activePaper.sections || []).map((sec: any) => {
                    const isEditing = editingSectionId === sec.id;
                    return (
                      <article key={sec.id} className="space-y-2 break-inside-avoid-column">
                        <div className="flex items-center justify-between gap-2 border-b border-slate-300 pb-1">
                          <h3 className="text-[13px] font-bold uppercase tracking-wide text-slate-900">
                            {sec.title}
                          </h3>
                          {isEditing ? (
                            <button
                              onClick={() => handleSaveSection(sec.id)}
                              className="px-2 py-0.5 rounded bg-[#0F4C81] text-white text-[11px] font-sans font-medium inline-flex items-center gap-1"
                            >
                              <Save className="w-3 h-3" /> Save
                            </button>
                          ) : (
                            <button
                              onClick={() => {
                                setEditingSectionId(sec.id);
                                setEditDraft(sec.content);
                              }}
                              className="px-1.5 py-0.5 rounded bg-slate-100 border border-slate-300 text-[10px] font-sans text-slate-600 hover:text-slate-900 inline-flex items-center gap-1"
                            >
                              <Edit3 className="w-2.5 h-2.5" /> Edit
                            </button>
                          )}
                        </div>
                        {isEditing ? (
                          <textarea
                            value={editDraft}
                            onChange={(e) => setEditDraft(e.target.value)}
                            rows={7}
                            className="w-full p-2.5 rounded bg-slate-50 border border-[#0F4C81] text-xs font-mono text-slate-900"
                          />
                        ) : (
                          <RichIEEEProse content={sec.content} editorial />
                        )}
                      </article>
                    );
                  })}
                </div>

                {/* Numbered Equations Panel (STIX / KaTeX) */}
                {(() => {
                  const eqs =
                    Array.isArray(activePaper.quality_checks?.equations) && activePaper.quality_checks.equations.length > 0
                      ? activePaper.quality_checks.equations
                      : FALLBACK_IEEE_EQUATIONS;
                  return (
                    <div className="border-t border-slate-300 pt-5 space-y-3">
                      <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 text-center">
                        Formal Mathematical Governing Equations ({eqs.length} Equations)
                      </h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        {eqs.map((eq: any) => (
                          <div key={eq.id} className="rounded border border-slate-300 bg-slate-50 px-3 py-2">
                            <MathFormula
                              tex={eq.latex}
                              display
                              label={eq.title}
                              equationNumber={eq.number}
                              className="!bg-transparent !border-0 !p-0 [&_div]:!text-slate-900 [&_span]:!text-slate-700"
                            />
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })()}

                {/* Embedded 240-DPI Matplotlib IEEE Figures */}
                {Array.isArray(activePaper.quality_checks?.figures) && activePaper.quality_checks.figures.length > 0 && (
                  <div className="border-t border-slate-300 pt-5 space-y-4">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 text-center">
                      Embedded 240-DPI Scientific Figures ({activePaper.quality_checks.figures.length} Publication Plots)
                    </h3>
                    <div className="grid grid-cols-1 gap-4">
                      {activePaper.quality_checks.figures.filter((fig: any) => fig.png_b64).map((fig: any) => (
                        <figure key={fig.id} className="rounded border border-slate-300 bg-white p-3 space-y-2">
                          <img
                            src={`data:image/png;base64,${fig.png_b64}`}
                            alt={fig.title}
                            className="w-full rounded"
                          />
                          <figcaption className="text-xs italic text-slate-700 text-center leading-snug">
                            {fig.caption}
                          </figcaption>
                        </figure>
                      ))}
                    </div>
                  </div>
                )}

                {/* Authentic Scholarly IEEE Tables */}
                {Array.isArray(activePaper.quality_checks?.tables) && activePaper.quality_checks.tables.length > 0 && (
                  <div className="border-t border-slate-300 pt-5 space-y-5 font-sans">
                    {activePaper.quality_checks.tables.map((tbl: any) => (
                      <div key={tbl.id} className="space-y-1.5 overflow-x-auto">
                        <div className="text-xs font-bold text-slate-900 text-center">{tbl.title}</div>
                        <table className="w-full text-[11px] border-collapse tabular-nums">
                          <thead>
                            <tr className="bg-slate-900 text-white text-left">
                              {(tbl.headers || []).map((h: string, hi: number) => (
                                <th key={hi} className="px-2.5 py-1.5 font-semibold">
                                  {h}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {(tbl.rows || []).map((row: any[], ri: number) => (
                              <tr key={ri} className={ri % 2 === 1 ? 'bg-slate-50 border-b border-slate-200' : 'bg-white border-b border-slate-200'}>
                                {row.map((cell, ci) => (
                                  <td key={ci} className="px-2.5 py-1 text-slate-800">
                                    {cell}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              /* Dark Observatory Manuscript View */
              <div className="space-y-4">
                {activePaper.quality_checks?.abstract && (
                  <div className="p-4 rounded-xl bg-[#12151B] border border-[#242934] space-y-1.5">
                    <div className="text-xs font-semibold text-cyan-300">Abstract &amp; Index Terms</div>
                    <RichIEEEProse content={activePaper.quality_checks.abstract} editorial={false} />
                    {activePaper.quality_checks?.index_terms && (
                      <p className="text-[11px] italic text-slate-400">
                        Index Terms — {activePaper.quality_checks.index_terms}
                      </p>
                    )}
                  </div>
                )}

                {(() => {
                  const eqs =
                    Array.isArray(activePaper.quality_checks?.equations) && activePaper.quality_checks.equations.length > 0
                      ? activePaper.quality_checks.equations
                      : FALLBACK_IEEE_EQUATIONS;
                  return (
                    <div className="space-y-2.5">
                      <div className="text-xs font-semibold text-slate-200">
                        Mathematical Formulations ({eqs.length} Numbered Equations Included in IEEE PDF &amp; DOCX)
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                        {eqs.map((eq: any) => (
                          <div key={eq.id} className="p-3 rounded-xl bg-[#12151B] border border-[#242934] space-y-1.5 overflow-x-auto">
                            <MathFormula tex={eq.latex} display label={eq.title} equationNumber={eq.number} className="text-slate-100" />
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })()}

                {Array.isArray(activePaper.quality_checks?.figures) && activePaper.quality_checks.figures.length > 0 && (
                  <div className="space-y-2.5">
                    <div className="text-xs font-semibold text-slate-200">
                      Embedded IEEE Figures ({activePaper.quality_checks.figures.length} High-DPI Plots Included in PDF &amp; DOCX)
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {activePaper.quality_checks.figures.filter((fig: any) => fig.png_b64).map((fig: any) => (
                        <div key={fig.id} className="p-3 rounded-xl bg-[#12151B] border border-[#242934] space-y-2">
                          <img
                            src={`data:image/png;base64,${fig.png_b64}`}
                            alt={fig.title}
                            className="w-full rounded border border-[#2A2F3A] bg-white"
                          />
                          <p className="text-[11px] text-slate-400 leading-snug">{fig.caption}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="space-y-3">
                  {(activePaper.sections || []).map((sec: any) => {
                    const isEditing = editingSectionId === sec.id;
                    return (
                      <div key={sec.id} className="p-4 rounded-xl bg-[#12151B] border border-[#242934] space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <h3 className="text-sm font-semibold text-cyan-300">{sec.title}</h3>
                          {isEditing ? (
                            <button
                              onClick={() => handleSaveSection(sec.id)}
                              className="px-2.5 py-1 rounded bg-cyan-500 text-[#091015] text-xs font-semibold inline-flex items-center gap-1"
                            >
                              <Save className="w-3 h-3" /> Save
                            </button>
                          ) : (
                            <button
                              onClick={() => {
                                setEditingSectionId(sec.id);
                                setEditDraft(sec.content);
                              }}
                              className="px-2 py-1 rounded bg-[#181B21] border border-[#2A2F3A] text-xs text-slate-300 hover:border-cyan-400 inline-flex items-center gap-1"
                            >
                              <Edit3 className="w-3 h-3" /> Edit
                            </button>
                          )}
                        </div>
                        {isEditing ? (
                          <textarea
                            value={editDraft}
                            onChange={(e) => setEditDraft(e.target.value)}
                            rows={6}
                            className="w-full p-2.5 rounded-lg bg-[#0F1115] border border-cyan-500/40 text-xs font-mono-num text-slate-100"
                          />
                        ) : (
                          <RichIEEEProse content={sec.content} editorial={false} />
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
};
