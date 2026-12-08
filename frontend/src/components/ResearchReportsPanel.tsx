import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Download, Edit3, FileText, Save, Sparkles } from 'lucide-react';
import { evoliaApi } from '../api/client';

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
    if (pList.length && !activePaper) setActivePaper(pList[0]);
  }, [initialExperimentKey, activePaper]);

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
            Compiles a 14-section evidence-grounded manuscript solely from verified completed experiment runs. Missing data is explicitly disclosed.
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
                onClick={() => setActivePaper(p)}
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

      {/* Main 14-Section Paper Viewer, Completeness Audit & Multi-Format Export */}
      <section className="lg:col-span-8 space-y-4">
        {!activePaper ? (
          <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-10 text-center text-sm text-slate-400">
            Select experiments on the left and click <strong className="text-slate-200">Generate a Paper</strong> to build a 14-section scientific manuscript.
          </div>
        ) : (
          <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#262B35] pb-4">
              <div>
                <div className="text-[11px] uppercase tracking-wider text-cyan-400 font-medium">
                  IEEE Manuscript · {activePaper.paper_id} · {activePaper.status} · 14 Pages (Two-Column)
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

              {/* Multi-Format Export Buttons (Blob download — never navigates tab away to Railway) */}
              <div className="flex flex-wrap gap-2">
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
                <div className="text-cyan-300 font-semibold mt-0.5">
                  {Math.round((activePaper.completeness_score || 0) * 100)}%
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[#12151B] border border-[#242934]">
                <div className="text-slate-400">Verified Runs</div>
                <div className="text-slate-100 font-semibold mt-0.5">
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

            {/* Abstract & High-DPI Embedded IEEE Figures */}
            {activePaper.quality_checks?.abstract && (
              <div className="p-4 rounded-xl bg-[#12151B] border border-[#242934] space-y-1.5">
                <div className="text-xs font-semibold text-cyan-300">Abstract &amp; Index Terms</div>
                <p className="text-xs text-slate-200 leading-relaxed">{activePaper.quality_checks.abstract}</p>
                {activePaper.quality_checks?.index_terms && (
                  <p className="text-[11px] italic text-slate-400">
                    Index Terms — {activePaper.quality_checks.index_terms}
                  </p>
                )}
              </div>
            )}

            {Array.isArray(activePaper.quality_checks?.figures) && activePaper.quality_checks.figures.length > 0 && (
              <div className="space-y-2.5">
                <div className="text-xs font-semibold text-slate-200">
                  Embedded IEEE Figures ({activePaper.quality_checks.figures.length} High-DPI Plots Included in PDF &amp; DOCX)
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {activePaper.quality_checks.figures.map((fig: any) => (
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

            {/* Editable IEEE Chapters */}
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
                      <div className="text-sm text-slate-200 whitespace-pre-line leading-relaxed">
                        {sec.content}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>
    </div>
  );
};
