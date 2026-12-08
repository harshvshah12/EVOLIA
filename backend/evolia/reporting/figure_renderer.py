"""Publication-Grade 240-DPI Matplotlib IEEE Scientific Figure Renderer.

Uses Matplotlib's object-oriented Figure + FigureCanvasAgg (zero pyplot global state)
with STIX/DejaVu Serif typography, colorblind-safe academic palettes, 95% CI whiskers,
OLS confidence ribbons, and immediate memory release for Railway container safety.
"""
from __future__ import annotations

import ctypes
import gc
import io
import math
import sys
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

# Publication Academic Palette (Okabe-Ito / IEEE Print-Safe)
PALETTE = [
    "#0F4C81",  # Classic IEEE Navy
    "#D97706",  # Warm Amber
    "#0D9488",  # Deep Teal
    "#6D28D9",  # Academic Violet
    "#BE123C",  # Crimson
    "#2563EB",  # Cobalt
]
INK = "#0F172A"
MUTED = "#475569"
GRID = "#CBD5E1"
PANEL_BG = "#F8FAFC"
FIG_DPI = 175


def _trim_linux_heap() -> None:
    if sys.platform.startswith("linux"):
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except Exception:
            pass

METRIC_LABELS = {
    "self_error": r"$E_{\mathrm{self}}$",
    "pred_error": r"$E_{\mathrm{pred}}$",
    "brier_score": "Brier",
    "ece": "ECE",
    "avg_fitness": "Fitness",
    "survival_rate": "Survival",
    "avg_intelligence": "Intelligence",
    "cognitive_complexity": r"$C_{\mathrm{cog}}$",
    "brain_energy_cost": "Brain Cost",
    "memory_utilization": "Mem. Util.",
    "signal_accuracy": "Sig. Acc.",
    "mutual_information_ise": r"$I(S;E)$",
    "cooperation_ratio": "Coop. Ratio",
    "gini_energy": "Gini $G$",
    "false_belief_asymmetry": r"ToM $\Delta_{\mathrm{FB}}$",
    "avg_trust": "Peer Trust",
    "inventions": "Inventions",
    "structures": "Structures",
    "qd_coverage": "QD Cov.",
    "shannon_h": r"Shannon $H'$",
    "simpson_d": r"Simpson $D$",
    "genetic_diversity": "Gen. Div.",
    "role_specialization_entropy": r"Role $H_{\mathrm{role}}$",
    "collective_gain_gc": r"Synergy $G_c$",
}


def _configure_ax(ax: Any) -> None:
    ax.set_facecolor(PANEL_BG)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#64748B")
    ax.spines["bottom"].set_color("#64748B")
    ax.spines["left"].set_linewidth(0.85)
    ax.spines["bottom"].set_linewidth(0.85)
    ax.tick_params(colors=INK, labelsize=8, width=0.8)
    ax.grid(axis="y", linestyle="--", linewidth=0.6, color=GRID, alpha=0.65, zorder=0)


def _fig_to_png(fig: Figure, dpi: int = FIG_DPI) -> bytes:
    canvas = FigureCanvasAgg(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, facecolor="white", bbox_inches="tight", pad_inches=0.14)
    fig.clf()
    del canvas
    gc.collect()
    _trim_linux_heap()
    return buf.getvalue()


def _short_group(gname: str) -> str:
    base = gname.replace("Group ", "G").split("(")[0].strip()
    if "(" in gname:
        inner = gname.split("(")[1].rstrip(")").strip()
        if len(inner) > 13:
            inner = inner[:12] + "…"
        return f"{base}\n({inner})"
    return base[:16]


def _metric_series_for_exp(
    analysis: Dict[str, Any] | None, metric_keys: List[str]
) -> Tuple[List[str], List[Tuple[str, List[float], List[Tuple[float, float]] | None]]]:
    if not analysis or not analysis.get("group_stats"):
        return [], []
    gs = analysis["group_stats"]
    groups = list(gs.keys())
    series = []
    for mk in metric_keys:
        vals: List[float] = []
        cis: List[Tuple[float, float]] = []
        has_any = False
        for g in groups:
            st = gs[g].get(mk)
            if st:
                has_any = True
                m_val = float(st["mean"])
                vals.append(m_val)
                lo = float(st["ci_95_low"]) if st.get("ci_95_low") is not None else m_val
                hi = float(st["ci_95_high"]) if st.get("ci_95_high") is not None else m_val
                cis.append((lo, hi))
            else:
                vals.append(0.0)
                cis.append((0.0, 0.0))
        if has_any:
            series.append((mk, vals, cis))
    return groups, series


def _plot_grouped_bars(
    ax: Any,
    groups: List[str],
    series: List[Tuple[str, List[float], List[Tuple[float, float]] | None]],
    title: str,
    y_label: str,
) -> None:
    _configure_ax(ax)
    ax.set_title(title, fontsize=9.5, fontweight="bold", color=INK, loc="left", pad=8, fontfamily="serif")
    ax.set_ylabel(y_label, fontsize=8.5, color=MUTED, fontfamily="serif")
    if not groups or not series:
        ax.text(0.5, 0.5, "Awaiting completed runs", ha="center", va="center", color=MUTED, fontsize=9, transform=ax.transAxes)
        ax.set_xticks([])
        ax.set_yticks([])
        return

    n_grp = len(groups)
    n_ser = len(series)
    x = np.arange(n_grp, dtype=float)
    total_w = min(0.76, 0.24 * n_ser + 0.12)
    bar_w = total_w / max(1, n_ser)

    all_highs: List[float] = []
    all_lows: List[float] = [0.0]
    for si, (mk, vals, cis) in enumerate(series):
        offsets = x - total_w / 2.0 + (si + 0.5) * bar_w
        y_arr = np.array(vals, dtype=float)
        yerr_lo = []
        yerr_hi = []
        for v, ci in zip(vals, cis or [(0.0, 0.0)] * len(vals)):
            lo = max(0.0, v - float(ci[0]))
            hi = max(0.0, float(ci[1]) - v)
            yerr_lo.append(lo)
            yerr_hi.append(hi)
            all_highs.append(v + hi)
            all_lows.append(v - lo)

        col = PALETTE[si % len(PALETTE)]
        lbl = METRIC_LABELS.get(mk, mk.replace("_", " ").title())
        bars = ax.bar(
            offsets,
            y_arr,
            width=bar_w * 0.9,
            color=col,
            edgecolor=INK,
            linewidth=0.6,
            alpha=0.92,
            label=lbl,
            zorder=3,
        )
        ax.errorbar(
            offsets,
            y_arr,
            yerr=[yerr_lo, yerr_hi],
            fmt="none",
            ecolor=INK,
            elinewidth=1.0,
            capsize=2.6,
            capthick=0.9,
            zorder=4,
        )
        for rect, val, hi in zip(bars, vals, yerr_hi):
            if abs(val) < 1e-6:
                continue
            fmt = f"{val:.2f}" if abs(val) < 10 else f"{val:.1f}"
            ax.text(
                rect.get_x() + rect.get_width() / 2.0,
                max(0.0, val) + hi + max(0.015, (max(all_highs or [1.0]) - min(all_lows)) * 0.02),
                fmt,
                ha="center",
                va="bottom",
                fontsize=6.5,
                color=INK,
                fontfamily="serif",
            )

    ax.set_xticks(x)
    ax.set_xticklabels([_short_group(g) for g in groups], fontsize=7.5, color=INK, fontfamily="serif")
    ymin = min(0.0, min(all_lows))
    ymax = max(0.1, max(all_highs or [1.0]) * 1.24)
    ax.set_ylim(ymin, ymax)
    ax.legend(
        frameon=True,
        facecolor="white",
        edgecolor="#CBD5E1",
        fontsize=7.2,
        ncol=min(3, len(series)),
        loc="upper right",
    )


def _new_figure(figsize: Tuple[float, float]) -> Figure:
    fig = Figure(figsize=figsize, dpi=FIG_DPI, facecolor="white")
    return fig


def render_all_paper_figures(
    analyses: Dict[str, Dict[str, Any]],
    cross: Dict[str, Any],
    discovery: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Render 7 publication-grade Matplotlib IEEE scientific figures from verified SQLite experiment data."""
    figures: List[Dict[str, Any]] = []

    # --- FIG 1: EVOLIA Stratified System Architecture ---
    fig1 = _new_figure((10.5, 4.4))
    ax1 = fig1.add_subplot(111)
    ax1.set_xlim(0, 100)
    ax1.set_ylim(0, 44)
    ax1.axis("off")
    ax1.set_title(
        "EVOLIA Stratified Architecture: Physical Engine Isolation vs. Neural Policies & Automated IEEE Audit",
        fontsize=10.5,
        fontweight="bold",
        color=INK,
        loc="left",
        fontfamily="serif",
        pad=6,
    )

    blocks = [
        (2, 23, 29, 17, "1. Physical World Engine", [
            "Spherical 64x64 / 40x40 toroidal grid",
            "Hydrology, thermal gradients, hazards",
            "Strict mass & energy conservation",
        ], "#E0F2FE", "#0369A1"),
        (35.5, 23, 29, 17, "2. Modular Neural Brain (9 Modules)", [
            "Perception + RND | PPO / GRU / MAPPO / NEAT",
            "Episodic & Differentiable Memory | GAT",
            "Ensemble World Model + MPC Foresight",
        ], "#DCFCE7", "#15803D"),
        (69, 23, 29, 17, "3. Self-Model, Metacog & VAD", [
            "Actual vs. Perceived state (E_self, E_pred)",
            "Brier, ECE, meta-d' & VOI probing",
            "Non-conscious Valence-Arousal-Dominance",
        ], "#FEF3C7", "#B45309"),
        (2, 2, 29, 17, "4. Serialized 18-Exp Runner", [
            "Deterministic seeded PyTorch execution",
            "Paired Control vs. Treatment ablations",
            "SQLite telemetry & trajectory audit store",
        ], "#F1F5F9", "#334155"),
        (35.5, 2, 29, 17, "5. Inference & Discovery Engine", [
            "Welch t-test, Cohen's d, 95% CI, 2x2 ANOVA",
            "12-pair cross-experiment Pearson & OLS",
            "7-status automated knowledge graph",
        ], "#EDE9FE", "#6D28D9"),
        (69, 2, 29, 17, "6. IEEE Manuscript & 5-Layer Reporting", [
            "5-Layer plain-language explainability",
            "14-page IEEE double-column PDF & DOCX",
            "Explicit missing-evidence disclosures",
        ], "#FFE4E6", "#BE123C"),
    ]
    for x0, y0, w, h, title, lines, fc, ec in blocks:
        box = FancyBboxPatch(
            (x0, y0), w, h,
            boxstyle="round,pad=0.3,rounding_size=1.2",
            facecolor=fc,
            edgecolor=ec,
            linewidth=1.35,
            zorder=2,
        )
        ax1.add_patch(box)
        ax1.text(x0 + 1.4, y0 + h - 2.6, title, fontsize=8.4, fontweight="bold", color=INK, fontfamily="serif", zorder=3)
        ax1.plot([x0 + 1.2, x0 + w - 1.2], [y0 + h - 4.1, y0 + h - 4.1], color=ec, linewidth=0.7, alpha=0.5, zorder=3)
        for idx, ln in enumerate(lines):
            ax1.text(x0 + 1.5, y0 + h - 6.9 - idx * 3.8, f"• {ln}", fontsize=7.3, color=MUTED, fontfamily="serif", zorder=3)

    arrows = [
        ((31.4, 31.5), (35.1, 31.5), "Obs"),
        ((64.9, 31.5), (68.6, 31.5), "Latent"),
        ((83.5, 22.6), (83.5, 19.4), ""),
        ((50.0, 22.6), (50.0, 19.4), "Trace"),
        ((16.5, 22.6), (16.5, 19.4), "Seeds"),
        ((31.4, 10.5), (35.1, 10.5), "SQLite"),
        ((64.9, 10.5), (68.6, 10.5), "Proven"),
    ]
    for (p0, p1, lbl) in arrows:
        arr = FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=11, linewidth=1.3, color=INK, zorder=4)
        ax1.add_patch(arr)
        if lbl:
            mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
            ax1.text(mx, my + 0.9, lbl, fontsize=6.8, ha="center", va="bottom", color=INK, fontweight="bold", fontfamily="serif",
                     bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.85), zorder=5)

    figures.append({
        "id": "fig1",
        "number": 1,
        "title": "System Architecture & Audit Separation",
        "caption": "Fig. 1. EVOLIA layered architecture enforcing strict isolation between physical simulation invariants, modular neural policies, metacognitive monitoring, and automated IEEE manuscript synthesis.",
        "bytes": _fig_to_png(fig1),
        "full_width": True,
    })

    # --- FIG 2: Core Cognitive & Affective Outcomes (Exp 1, 2, 5) ---
    fig2 = _new_figure((10.5, 6.4))
    gs2 = fig2.add_gridspec(2, 2, height_ratios=[1.0, 1.05], hspace=0.45, wspace=0.22)
    ax2a = fig2.add_subplot(gs2[0, 0])
    g1, s1 = _metric_series_for_exp(analyses.get("exp01_self_modeling"), ["self_error", "pred_error"])
    _plot_grouped_bars(ax2a, g1, s1, "(a) Exp. 1: Self-Modeling Error", "Normalized L2 Error")

    ax2b = fig2.add_subplot(gs2[0, 1])
    g2, s2 = _metric_series_for_exp(analyses.get("exp02_metacognition"), ["brier_score", "ece"])
    _plot_grouped_bars(ax2b, g2, s2, "(b) Exp. 2: Metacognition Calibration", "Calibration Error")

    ax2c = fig2.add_subplot(gs2[1, :])
    g5, s5 = _metric_series_for_exp(analyses.get("exp05_emotion_affect"), ["avg_fitness", "survival_rate"])
    _plot_grouped_bars(ax2c, g5, s5, "(c) Exp. 5: 2x2 Self-Model x VAD Affective Regulation Factorial Interaction (Means +/- 95% CI)", "Composite Score")
    fig2.suptitle("Core Cognitive, Metacognitive & Affective Experimental Outcomes", fontsize=11, fontweight="bold", color=INK, y=0.98, fontfamily="serif")
    figures.append({
        "id": "fig2",
        "number": 2,
        "title": "Self-Modeling, Metacognition Calibration & 2x2 Affective Factorial",
        "caption": "Fig. 2. Quantitative ablation results with 95% t-distribution confidence whiskers across Exp. 1 (Self-Modeling L2 & prediction error), Exp. 2 (Metacognitive Brier score & ECE calibration), and Exp. 5 (2x2 Self-Model x VAD Affective factorial).",
        "bytes": _fig_to_png(fig2),
        "full_width": True,
    })

    # --- FIG 3: Neural Architecture Efficiency & Memory (Exp 3 & Exp 4) ---
    fig3 = _new_figure((10.5, 4.3))
    gs3 = fig3.add_gridspec(1, 2, wspace=0.22)
    ax3a = fig3.add_subplot(gs3[0, 0])
    g3, s3 = _metric_series_for_exp(analyses.get("exp03_intelligence_complexity"), ["avg_intelligence", "cognitive_complexity", "brain_energy_cost"])
    _plot_grouped_bars(ax3a, g3, s3, "(a) Exp. 3: Intelligence vs. Synaptic Cost", "Normalized Metric")

    ax3b = fig3.add_subplot(gs3[0, 1])
    g4, s4 = _metric_series_for_exp(analyses.get("exp04_memory_learning"), ["avg_intelligence", "memory_utilization", "avg_fitness"])
    _plot_grouped_bars(ax3b, g4, s4, "(b) Exp. 4: Episodic Memory Utilization", "Score / Utilization")
    fig3.suptitle("Neural Capacity, Metabolic Cost & Experiential Memory (Exp. 3 & Exp. 4)", fontsize=11, fontweight="bold", color=INK, y=0.99, fontfamily="serif")
    figures.append({
        "id": "fig3",
        "number": 3,
        "title": "Neural Architecture Efficiency & Memory Utilization",
        "caption": "Fig. 3. Architectural comparison of NEAT, Sparse PPO, GRU-PPO, and MAPPO on measured intelligence, normalized complexity C_cog, and brain metabolic cost (Exp. 3), plus episodic memory utilization (Exp. 4).",
        "bytes": _fig_to_png(fig3),
        "full_width": True,
    })

    # --- FIG 4: Social Intelligence & Cultural Evolution (Exp 6, 7, 8, 10) ---
    fig4 = _new_figure((10.5, 6.6))
    gs4 = fig4.add_gridspec(2, 2, hspace=0.46, wspace=0.22)
    g6, s6 = _metric_series_for_exp(analyses.get("exp06_emergent_language"), ["signal_accuracy", "mutual_information_ise"])
    _plot_grouped_bars(fig4.add_subplot(gs4[0, 0]), g6, s6, "(a) Exp. 6: Signal Accuracy & I(S;E)", "Bits / Accuracy")

    g7, s7 = _metric_series_for_exp(analyses.get("exp07_cooperation_tradeoff"), ["cooperation_ratio", "gini_energy", "survival_rate"])
    _plot_grouped_bars(fig4.add_subplot(gs4[0, 1]), g7, s7, "(b) Exp. 7: Cooperation vs. Gini Inequality", "Ratio")

    g8, s8 = _metric_series_for_exp(analyses.get("exp08_theory_of_mind"), ["false_belief_asymmetry", "cooperation_ratio", "avg_trust"])
    _plot_grouped_bars(fig4.add_subplot(gs4[1, 0]), g8, s8, "(c) Exp. 8: Theory of Mind & Peer Trust", "Index")

    g10, s10 = _metric_series_for_exp(analyses.get("exp10_cultural_evolution"), ["inventions", "structures", "qd_coverage"])
    _plot_grouped_bars(fig4.add_subplot(gs4[1, 1]), g10, s10, "(d) Exp. 10: Cultural Blueprints & QD", "Count / Coverage")
    fig4.suptitle("Social Intelligence, Symbolic Grounding, Cooperation & Cultural Accumulation", fontsize=11, fontweight="bold", color=INK, y=0.98, fontfamily="serif")
    figures.append({
        "id": "fig4",
        "number": 4,
        "title": "Social Intelligence, Emergent Language & Cultural Accumulation",
        "caption": "Fig. 4. Multi-seed outcomes across social domains: Exp. 6 signal mutual information I(S;E), Exp. 7 cooperation vs. energy Gini inequality G, Exp. 8 Theory of Mind peer alignment, and Exp. 10 cultural innovation.",
        "bytes": _fig_to_png(fig4),
        "full_width": True,
    })

    # --- FIG 5: Ecological Biodiversity, Resilience & Collective Synergy (Exp 13, 14, 16, 18) ---
    fig5 = _new_figure((10.5, 6.6))
    gs5 = fig5.add_gridspec(2, 2, hspace=0.46, wspace=0.22)
    g13, s13 = _metric_series_for_exp(analyses.get("exp13_biodiversity_coevolution"), ["shannon_h", "simpson_d", "genetic_diversity"])
    _plot_grouped_bars(fig5.add_subplot(gs5[0, 0]), g13, s13, "(a) Exp. 13: Shannon H' & Simpson D", "Diversity Index")

    g14, s14 = _metric_series_for_exp(analyses.get("exp14_ecosystem_resilience"), ["survival_rate", "qd_coverage", "avg_fitness"])
    _plot_grouped_bars(fig5.add_subplot(gs5[0, 1]), g14, s14, "(b) Exp. 14: Environmental Shock Survival", "Score / Ratio")

    g16, s16 = _metric_series_for_exp(analyses.get("exp16_division_of_labor"), ["role_specialization_entropy", "avg_fitness"])
    _plot_grouped_bars(fig5.add_subplot(gs5[1, 0]), g16, s16, "(c) Exp. 16: Division of Labor Role Entropy", "Entropy / Fitness")

    g18, s18 = _metric_series_for_exp(analyses.get("exp18_collective_intelligence"), ["collective_gain_gc", "cooperation_ratio", "avg_fitness"])
    _plot_grouped_bars(fig5.add_subplot(gs5[1, 1]), g18, s18, "(d) Exp. 18: Collective Synergy Gain G_c", "Gain / Ratio")
    fig5.suptitle("Ecological Diversity, Shock Resilience & Collective Intelligence Synergy", fontsize=11, fontweight="bold", color=INK, y=0.98, fontfamily="serif")
    figures.append({
        "id": "fig5",
        "number": 5,
        "title": "Ecological Biodiversity, Resilience & Collective Synergy",
        "caption": "Fig. 5. Ecological and collective experimental profiles: Exp. 13 Shannon H' and Simpson D biodiversity, Exp. 14 shock resilience, Exp. 16 role specialization entropy, and Exp. 18 collective synergy gain G_c.",
        "bytes": _fig_to_png(fig5),
        "full_width": True,
    })

    # --- FIG 6: 12-Pair Cross-Experiment Pearson Correlation Forest + OLS Regression ---
    fig6 = _new_figure((10.5, 4.8))
    gs6 = fig6.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.28)
    ax6a = fig6.add_subplot(gs6[0, 0])
    _configure_ax(ax6a)
    ax6a.set_title("(a) 12-Pair Cross-Domain Pearson r Effect Sizes", fontsize=9.5, fontweight="bold", color=INK, loc="left", pad=8, fontfamily="serif")
    cmps = cross.get("comparisons", [])[:12]
    y_pos = np.arange(len(cmps))[::-1]
    labels_6a = []
    r_vals = []
    colors_6a = []
    for c in cmps:
        labels_6a.append(c["title"][:34] + ("…" if len(c["title"]) > 34 else ""))
        st = c.get("stats") or {}
        if c.get("status") == "available" and st.get("pearson_r") is not None:
            rv = float(st["pearson_r"])
            r_vals.append(rv)
            colors_6a.append(PALETTE[2] if rv >= 0 else PALETTE[4])
        else:
            r_vals.append(0.0)
            colors_6a.append("#CBD5E1")

    ax6a.axvline(0.0, color=INK, linewidth=1.0, zorder=2)
    ax6a.axvline(0.3, color="#94A3B8", linestyle=":", linewidth=0.8, zorder=1)
    ax6a.axvline(-0.3, color="#94A3B8", linestyle=":", linewidth=0.8, zorder=1)
    ax6a.barh(y_pos, r_vals, height=0.62, color=colors_6a, edgecolor=INK, linewidth=0.55, alpha=0.92, zorder=3)
    ax6a.set_yticks(y_pos)
    ax6a.set_yticklabels(labels_6a, fontsize=7.2, color=INK, fontfamily="serif")
    ax6a.set_xlim(-1.05, 1.15)
    ax6a.set_xlabel("Pearson Correlation Coefficient (r)", fontsize=8.5, color=MUTED, fontfamily="serif")
    ax6a.grid(axis="x", linestyle="--", linewidth=0.6, color=GRID, alpha=0.6)
    ax6a.grid(axis="y", visible=False)
    for yp, c, rv in zip(y_pos, cmps, r_vals):
        st = c.get("stats") or {}
        if c.get("status") == "available" and st.get("pearson_r") is not None:
            pv = st.get("p_value")
            ptxt = f"r={rv:+.2f} (p={pv:.3f})" if isinstance(pv, (int, float)) else f"r={rv:+.2f}"
            ax6a.text(rv + (0.03 if rv >= 0 else -0.03), yp, ptxt, va="center",
                      ha="left" if rv >= 0 else "right", fontsize=6.6, color=INK, fontfamily="serif")
        else:
            ax6a.text(0.04, yp, "insufficient_data", va="center", ha="left", fontsize=6.5, color=MUTED, style="italic", fontfamily="serif")

    ax6b = fig6.add_subplot(gs6[0, 1])
    _configure_ax(ax6b)
    avail = [c for c in cmps if c.get("status") == "available" and c.get("stats") and c["stats"].get("pearson_r") is not None and len(c.get("scatter", [])) >= 3]
    if avail:
        top_c = max(avail, key=lambda c: abs(float(c["stats"]["pearson_r"])))
        sc = top_c["scatter"]
        xs = np.array([float(p["x"]) for p in sc], dtype=float)
        ys = np.array([float(p["y"]) for p in sc], dtype=float)
        ax6b.scatter(xs, ys, s=42, color=PALETTE[0], edgecolor="white", linewidth=0.8, alpha=0.9, zorder=4, label="Observed Run Pairs")
        slope = float(top_c["stats"]["slope"] or 0.0)
        inter = float(top_c["stats"]["intercept"] or 0.0)
        x_line = np.linspace(float(xs.min()), float(xs.max()), 60)
        y_line = slope * x_line + inter
        ax6b.plot(x_line, y_line, color=PALETTE[4], linewidth=1.9, zorder=3, label="OLS Linear Fit")
        # Empirical residual 1-sigma envelope for visual clarity
        resid_std = float(np.std(ys - (slope * xs + inter))) if len(xs) > 2 else 0.0
        if resid_std > 0:
            ax6b.fill_between(x_line, y_line - 1.96 * resid_std / math.sqrt(len(xs)),
                              y_line + 1.96 * resid_std / math.sqrt(len(xs)),
                              color=PALETTE[4], alpha=0.14, zorder=2, label="95% Mean Band")
        r2 = top_c["stats"].get("r_squared", 0.0)
        pv = top_c["stats"].get("p_value", 1.0)
        ax6b.set_title(f"(b) Strongest OLS Fit: {top_c['title'][:28]}", fontsize=9.2, fontweight="bold", color=INK, loc="left", pad=8, fontfamily="serif")
        ax6b.set_xlabel(top_c.get("x_label", "X"), fontsize=8.2, color=MUTED, fontfamily="serif")
        ax6b.set_ylabel(top_c.get("y_label", "Y"), fontsize=8.2, color=MUTED, fontfamily="serif")
        ax6b.text(
            0.04, 0.94,
            f"r = {top_c['stats']['pearson_r']:+.3f}\nR² = {r2:.3f}\np = {pv:.4f}\nN = {len(xs)} runs",
            transform=ax6b.transAxes,
            va="top",
            ha="left",
            fontsize=7.6,
            color=INK,
            fontfamily="serif",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#CBD5E1", alpha=0.92),
            zorder=5,
        )
        ax6b.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.2, loc="lower right")
    else:
        ax6b.set_title("(b) Strongest Empirical Cross-Domain OLS Fit", fontsize=9.5, fontweight="bold", color=INK, loc="left", pad=8, fontfamily="serif")
        ax6b.text(0.5, 0.5, "Awaiting >= 3 paired runs", ha="center", va="center", color=MUTED, fontsize=9, transform=ax6b.transAxes)

    fig6.suptitle("Cross-Experiment Statistical Synthesis & Regression Analysis", fontsize=11, fontweight="bold", color=INK, y=0.99, fontfamily="serif")
    figures.append({
        "id": "fig6",
        "number": 6,
        "title": "Cross-Experiment Correlation & OLS Regression Fit",
        "caption": "Fig. 6. Cross-experiment synthesis across 12 structured comparison hypotheses: (a) empirical Pearson r magnitudes with significance p-values; (b) OLS scatter regression of the strongest cross-domain relationship.",
        "bytes": _fig_to_png(fig6),
        "full_width": True,
    })

    # --- FIG 7: Emergence Discovery Knowledge Graph ---
    fig7 = _new_figure((10.5, 5.2))
    ax7 = fig7.add_subplot(111)
    ax7.set_xlim(-1.38, 1.38)
    ax7.set_ylim(-1.18, 1.22)
    ax7.axis("off")
    nodes = discovery.get("graph", {}).get("nodes", [])
    edges = discovery.get("graph", {}).get("edges", [])
    exp_nodes = [n for n in nodes if n.get("kind") == "experiment"]
    find_nodes = [n for n in nodes if n.get("kind") != "experiment"]

    pos: Dict[str, Tuple[float, float]] = {}
    for i, n in enumerate(exp_nodes):
        ang = (i / max(1, len(exp_nodes))) * 2 * math.pi - math.pi / 2
        pos[n["id"]] = (math.cos(ang) * 1.02, math.sin(ang) * 0.92)
    for i, n in enumerate(find_nodes):
        ang = (i / max(1, len(find_nodes))) * 2 * math.pi - math.pi / 2 + 0.14
        pos[n["id"]] = (math.cos(ang) * 0.52, math.sin(ang) * 0.46)

    for e in edges:
        a = pos.get(e["source"])
        b = pos.get(e["target"])
        if not a or not b:
            continue
        is_cross = str(e.get("relation", "")).startswith("r=")
        ax7.plot(
            [a[0], b[0]],
            [a[1], b[1]],
            color="#D97706" if is_cross else "#CBD5E1",
            linewidth=1.55 if is_cross else 0.75,
            alpha=0.82 if is_cross else 0.65,
            linestyle="-" if is_cross else "--",
            zorder=1,
        )

    for n in nodes:
        p = pos.get(n["id"])
        if not p:
            continue
        is_exp = n.get("kind") == "experiment"
        st = n.get("status", "")
        if is_exp:
            col = "#0F172A"
            sz = 95
        elif "Replicated" in st or "Validated" in st:
            col = "#0D9488"
            sz = 72
        elif "Exploratory" in st:
            col = "#D97706"
            sz = 68
        else:
            col = "#64748B"
            sz = 58
        ax7.scatter([p[0]], [p[1]], s=sz, color=col, edgecolor="white", linewidth=1.1, zorder=3)
        lbl = n["label"][:18] + ("…" if len(n["label"]) > 18 else "")
        dy = 0.08 if p[1] >= 0 else -0.09
        ax7.text(p[0], p[1] + dy, lbl, fontsize=6.4, ha="center", va="center", color=INK, fontfamily="serif",
                 bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.82), zorder=4)

    summary = discovery.get("summary", {})
    ax7.set_title(
        "Automated Emergence Discovery Engine & Provenance Knowledge Graph",
        fontsize=10.5, fontweight="bold", color=INK, loc="left", fontfamily="serif", pad=4,
    )
    ax7.text(
        0.0, -1.13,
        f"Audit Summary: Total Findings = {summary.get('total_findings', 0)}   |   "
        f"Validated / Replicated = {summary.get('validated', 0)}   |   "
        f"Exploratory = {summary.get('exploratory', 0)}   |   "
        f"Inconclusive / Disclosed = {summary.get('inconclusive', 0)}",
        ha="center", va="center", fontsize=8.0, color=MUTED, fontfamily="serif",
        bbox=dict(boxstyle="round,pad=0.35", facecolor=PANEL_BG, edgecolor="#CBD5E1"),
    )
    figures.append({
        "id": "fig7",
        "number": 7,
        "title": "Emergence Discovery Knowledge Graph",
        "caption": "Fig. 7. Emergence Discovery Knowledge Graph linking executed experimental protocols (outer navy ring) to evidence-classified findings (inner teal/amber/slate nodes) and empirical cross-domain links (amber arcs).",
        "bytes": _fig_to_png(fig7),
        "full_width": True,
    })

    return figures
