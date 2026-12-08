import React, { useEffect, useMemo, useState } from 'react';
import { ArrowRight, Brain, Dna, FileText, FlaskConical, GitCompare, Search, X } from 'lucide-react';
import { OBSERVATORY_CATALOG } from '../data/observatoryCatalog';
import { NavSection } from '../types/evolia';
import { MathFormula } from './MathFormula';

interface SearchResultItem {
  id: string;
  category: 'Experiment' | 'Formula' | 'Architecture' | 'Organism';
  title: string;
  subtitle: string;
  formula?: string;
  targetNav: NavSection;
  experimentKey?: string;
  organismId?: string;
}

const ARCHITECTURE_INDEX: SearchResultItem[] = [
  {
    id: 'arch-self-model',
    category: 'Formula',
    title: 'SelfModelState: E_self & Normalized Internal Error',
    subtitle: 'Explicit Actual vs. Perceived state estimation across fixed, adaptive & evolvable filters',
    formula: String.raw`E_{\mathrm{self}}(t) = \|\hat{\mathbf{x}}_t - \mathbf{x}_t\|_2,\quad E_{\mathrm{norm}} = \frac{E_{\mathrm{self}}}{\sqrt{5}}`,
    targetNav: 'research',
    experimentKey: 'exp01_self_modeling',
  },
  {
    id: 'arch-metacog',
    category: 'Formula',
    title: 'Metacognition: Brier Score, 10-Bin ECE & VOI Control',
    subtitle: 'Confidence calibration & Value-of-Information exploration trigger',
    formula: String.raw`\mathrm{ECE} = \sum_{m=1}^{10}\frac{|B_m|}{N}|\mathrm{acc}(B_m)-\mathrm{conf}(B_m)|,\quad \mathrm{VOI}_t = U_{\mathrm{self}}(0.65+0.35h_t)`,
    targetNav: 'research',
    experimentKey: 'exp02_metacognition',
  },
  {
    id: 'arch-ppo',
    category: 'Architecture',
    title: 'Clipped PPO, GRU-PPO & MAPPO Multi-Agent Policy',
    subtitle: 'Reinforcement learning policy architectures & brain metabolic cost efficiency',
    formula: String.raw`\mathcal{L}^{\mathrm{CLIP}}(\theta) = \hat{\mathbb{E}}_t[\min(r_t\hat{A}_t,\,\mathrm{clip}(r_t,1-\epsilon,1+\epsilon)\hat{A}_t)],\quad \eta_{\mathrm{cog}}=\frac{I_{\mathrm{cog}}}{E_{\mathrm{brain}}}`,
    targetNav: 'brain',
  },
  {
    id: 'arch-vad',
    category: 'Formula',
    title: 'Non-Conscious Valence-Arousal-Dominance (VAD) & 2x2 ANOVA',
    subtitle: 'Homeostatic policy & salience modulation with emotional contagion',
    formula: String.raw`v_t = 0.72v_{t-1} + 0.28(v^*_t + \kappa\bar{v}_{\mathcal{N}_t}),\quad AB = (\bar{Y}_{11}-\bar{Y}_{10}) - (\bar{Y}_{01}-\bar{Y}_{00})`,
    targetNav: 'social',
  },
  {
    id: 'arch-cross',
    category: 'Architecture',
    title: 'Cross-Experiment Synthesis & Emergence Discovery Graph',
    subtitle: '12 cross-domain Pearson r / OLS comparisons & animated Obsidian-style discovery graph',
    formula: String.raw`r = \frac{\sum (x_i-\bar{x})(y_i-\bar{y})}{\sqrt{\sum (x_i-\bar{x})^2\sum (y_i-\bar{y})^2}}`,
    targetNav: 'cross_analysis',
  },
  {
    id: 'arch-reports',
    category: 'Architecture',
    title: '14-Page Two-Column IEEE Manuscript & Paper Studio',
    subtitle: 'Harsh Vipul Shah · MIT World Peace University · PDF, DOCX, Markdown, CSV & JSON exports',
    targetNav: 'reports',
  },
];

export const GlobalSearchModal: React.FC<{
  open: boolean;
  onClose: () => void;
  organisms: Array<any>;
  onNavigate: (nav: NavSection, opts?: { experimentKey?: string; organismId?: string }) => void;
}> = ({ open, onClose, organisms, onNavigate }) => {
  const [query, setQuery] = useState('');

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (open) onClose();
      } else if (e.key === 'Escape' && open) {
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  const items = useMemo<SearchResultItem[]>(() => {
    const expItems: SearchResultItem[] = OBSERVATORY_CATALOG.map((exp: any) => ({
      id: exp.key,
      category: 'Experiment',
      title: `Exp ${exp.number}: ${exp.title}`,
      subtitle: `${exp.domain} · ${exp.hypothesis}`,
      formula: exp.formula_latex,
      targetNav: 'research',
      experimentKey: exp.key,
    }));
    const orgItems: SearchResultItem[] = organisms.slice(0, 60).map((o: any) => ({
      id: `org-${o.id}`,
      category: 'Organism',
      title: `${o.id} (Gen ${o.gen}, S${o.evo_stage ?? 0})`,
      subtitle: `Action: ${o.action} · Intel: ${Number(o.intel ?? 0).toFixed(2)} · Emotion: ${o.emotion}`,
      targetNav: 'explorer',
      organismId: o.id,
    }));
    return [...expItems, ...ARCHITECTURE_INDEX, ...orgItems];
  }, [organisms]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items.slice(0, 14);
    return items
      .filter(
        (it) =>
          it.title.toLowerCase().includes(q) ||
          it.subtitle.toLowerCase().includes(q) ||
          it.category.toLowerCase().includes(q)
      )
      .slice(0, 18);
  }, [items, query]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 flex items-start justify-center pt-16 px-4 backdrop-blur-[2px] animate-fadeIn"
      onClick={onClose}
    >
      <div
        className="w-full max-w-2xl rounded-2xl bg-[#14171D] border border-[#2B3240] shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3 border-b border-[#262B35] bg-[#181B21]">
          <Search className="w-4 h-4 text-cyan-400 shrink-0" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search 18 experiments, mathematical formulas, neural modules, organisms, or IEEE papers..."
            className="w-full bg-transparent text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none"
          />
          <button onClick={onClose} className="text-slate-400 hover:text-slate-200">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-[65vh] overflow-y-auto divide-y divide-[#1E232D]">
          {filtered.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-500">
              No matching experiments, equations, or organisms found for &ldquo;{query}&rdquo;.
            </div>
          ) : (
            filtered.map((item) => (
              <button
                key={item.id}
                onClick={() => {
                  onNavigate(item.targetNav, {
                    experimentKey: item.experimentKey,
                    organismId: item.organismId,
                  });
                  onClose();
                }}
                className="w-full text-left px-4 py-3 hover:bg-[#1B2029] transition-colors space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-mono-num px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                      {item.category}
                    </span>
                    <span className="text-xs font-semibold text-slate-100">{item.title}</span>
                  </div>
                  <ArrowRight className="w-3.5 h-3.5 text-slate-500" />
                </div>
                <p className="text-xs text-slate-400 line-clamp-2">{item.subtitle}</p>
                {item.formula && (
                  <MathFormula tex={item.formula} display={false} className="text-[11px] opacity-90" />
                )}
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
