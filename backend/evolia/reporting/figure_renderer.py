"""High-Resolution Print-White IEEE Scientific Figure Renderer (Pillow, Zero External Plotting Deps)."""
from __future__ import annotations

import io
import math
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/timesbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"]
        if bold
        else ["C:/Windows/Fonts/times.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


PALETTE = [
    (14, 116, 144),   # Deep cyan
    (217, 119, 6),    # Amber
    (13, 148, 136),   # Teal
    (109, 40, 217),   # Violet
    (190, 18, 60),    # Crimson
    (37, 99, 235),    # Royal blue
]
INK = (15, 23, 42)
MUTED = (71, 85, 105)
GRID = (226, 232, 240)
BG = (255, 255, 255)
PANEL_BG = (248, 250, 252)


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _draw_panel_box(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, title: str, font_title: ImageFont.ImageFont) -> None:
    draw.rectangle([x0, y0, x1, y1], fill=PANEL_BG, outline=(203, 213, 225), width=2)
    draw.text((x0 + 12, y0 + 8), title, fill=INK, font=font_title)


def _draw_grouped_bars(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    groups: List[str],
    series: List[Tuple[str, List[float], List[Tuple[float, float]] | None]],
    y_label: str,
    font_sm: ImageFont.ImageFont,
    font_xs: ImageFont.ImageFont,
) -> None:
    x0, y0, x1, y1 = box
    px0, py0, px1, py1 = x0 + 62, y0 + 38, x1 - 18, y1 - 48
    if not groups or not series:
        draw.text((px0 + 20, (py0 + py1) // 2), "No completed runs yet", fill=MUTED, font=font_sm)
        return

    all_vals = [v for _, vals, _ in series for v in vals]
    all_highs = [
        (ci[1] if ci else v)
        for _, vals, cis in series
        for v, ci in zip(vals, cis or [None] * len(vals))
    ]
    min_v = min(0.0, min(all_vals) if all_vals else 0.0)
    max_v = max(1e-3, max(all_highs) * 1.15 if all_highs else 1.0)
    span = max(1e-4, max_v - min_v)

    def sy(v: float) -> int:
        return int(py1 - ((v - min_v) / span) * (py1 - py0))

    # Grid & Y ticks
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        yv = min_v + frac * span
        yy = sy(yv)
        draw.line([(px0, yy), (px1, yy)], fill=GRID, width=1)
        draw.text((x0 + 8, yy - 7), f"{yv:.2f}", fill=MUTED, font=font_xs)

    draw.line([(px0, py0), (px0, py1)], fill=INK, width=2)
    draw.line([(px0, sy(0.0) if min_v <= 0 <= max_v else py1), (px1, sy(0.0) if min_v <= 0 <= max_v else py1)], fill=INK, width=2)

    n_grp = len(groups)
    n_ser = len(series)
    slot_w = (px1 - px0) / max(1, n_grp)
    bar_w = max(8, min(32, int((slot_w * 0.72) / max(1, n_ser))))
    base_y = sy(0.0) if min_v <= 0 <= max_v else py1

    for gi, gname in enumerate(groups):
        gx_center = px0 + (gi + 0.5) * slot_w
        total_w = n_ser * bar_w + max(0, n_ser - 1) * 3
        start_x = gx_center - total_w / 2
        for si, (_sname, vals, cis) in enumerate(series):
            val = vals[gi] if gi < len(vals) else 0.0
            bx0 = int(start_x + si * (bar_w + 3))
            bx1 = bx0 + bar_w
            by = sy(val)
            col = PALETTE[si % len(PALETTE)]
            draw.rectangle([bx0, min(by, base_y), bx1, max(by, base_y)], fill=col, outline=INK, width=1)
            if cis and gi < len(cis) and cis[gi] is not None:
                lo, hi = cis[gi]
                cx = (bx0 + bx1) // 2
                draw.line([(cx, sy(lo)), (cx, sy(hi))], fill=INK, width=2)
                draw.line([(cx - 4, sy(lo)), (cx + 4, sy(lo))], fill=INK, width=2)
                draw.line([(cx - 4, sy(hi)), (cx + 4, sy(hi))], fill=INK, width=2)
        short_lbl = gname.replace("Group ", "G").split("(")[0].strip()
        if "(" in gname:
            inner = gname.split("(")[1].rstrip(")")
            short_lbl = f"{short_lbl}: {inner[:14]}"
        draw.text((int(gx_center - min(42, len(short_lbl) * 3)), py1 + 6), short_lbl[:18], fill=INK, font=font_xs)

    # Legend top-right
    lx = px1 - 10
    for si in range(len(series) - 1, -1, -1):
        sname = series[si][0]
        col = PALETTE[si % len(PALETTE)]
        tw = len(sname) * 7 + 18
        lx -= tw
        draw.rectangle([lx, y0 + 12, lx + 10, y0 + 22], fill=col, outline=INK)
        draw.text((lx + 14, y0 + 10), sname, fill=INK, font=font_xs)
    draw.text((x0 + 8, y0 + 24), y_label, fill=MUTED, font=font_xs)


def _metric_series_for_exp(analysis: Dict[str, Any] | None, metric_keys: List[str]) -> Tuple[List[str], List[Tuple[str, List[float], List[Tuple[float, float]] | None]]]:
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
                vals.append(float(st["mean"]))
                cis.append((float(st["ci_95_low"]), float(st["ci_95_high"])))
            else:
                vals.append(0.0)
                cis.append((0.0, 0.0))
        if has_any:
            series.append((mk, vals, cis))
    return groups, series


def render_all_paper_figures(
    analyses: Dict[str, Dict[str, Any]],
    cross: Dict[str, Any],
    discovery: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Render all 7 high-DPI IEEE scientific figures directly from verified SQLite experiment data."""
    font_h = _load_font(20, bold=True)
    font_m = _load_font(15, bold=True)
    font_sm = _load_font(13, bold=False)
    font_xs = _load_font(11, bold=False)

    figures: List[Dict[str, Any]] = []

    # --- FIG 1: EVOLIA System Architecture & Physical Isolation ---
    img1 = Image.new("RGB", (1120, 480), BG)
    d1 = ImageDraw.Draw(img1)
    d1.text((24, 14), "EVOLIA Stratified Architecture: Physical Engine vs. Neural Control & Research Observatory", fill=INK, font=font_h)
    blocks = [
        ((30, 70, 340, 230), "1. Deterministic Simulation Engine", ["Spherical Planet (64x64 / 40x40 wrap)", "Hydrology, Climate, Scarcity & Hazards", "Energy & Mass Accounting Invariants"], (224, 242, 254)),
        ((395, 70, 725, 230), "2. Modular Neural Intelligence (9 Modules)", ["Perception + RND | PPO / GRU / MAPPO / NEAT", "Episodic & Differentiable Memory | Social GAT", "Ensemble World Model + MPC Foresight"], (220, 252, 231)),
        ((780, 70, 1090, 230), "3. Self-Model, Metacog & VAD", ["Actual vs Perceived State (E_self, E_pred)", "Brier, ECE, meta-d' & VOI Info-Seeking", "Non-Conscious VAD Affective Control"], (254, 243, 199)),
        ((30, 285, 340, 445), "4. Async 18-Experiment Runner", ["Single-Thread Serialized PyTorch", "Controlled Seeds & Group Ablations", "SQLite Research Run & Trajectory Store"], (241, 245, 249)),
        ((395, 285, 725, 445), "5. Cross-Analysis & Discovery", ["Welch t / Cohen's d / 95% CI / 2x2 ANOVA", "12-Pair Cross-Experiment Pearson & OLS", "7-Status Emergence Knowledge Graph"], (237, 233, 254)),
        ((780, 285, 1090, 445), "6. IEEE Paper & 5-Layer Reporting", ["5-Layer Plain-Language Explainability", "14-Page IEEE Double-Column PDF & DOCX", "Missing Evidence & Invariant Disclosures"], (255, 228, 230)),
    ]
    for (x0, y0, x1, y1), title, lines, fill_c in blocks:
        d1.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=fill_c, outline=INK, width=2)
        d1.text((x0 + 14, y0 + 14), title, fill=INK, font=font_m)
        for idx, ln in enumerate(lines):
            d1.text((x0 + 14, y0 + 52 + idx * 30), f"- {ln}", fill=MUTED, font=font_sm)
    # Arrows
    for (ax, ay, bx, by) in [(340, 150, 395, 150), (725, 150, 780, 150), (340, 365, 395, 365), (725, 365, 780, 365), (560, 230, 560, 285)]:
        d1.line([(ax, ay), (bx, by)], fill=INK, width=3)
    figures.append({
        "id": "fig1",
        "number": 1,
        "title": "System Architecture & Audit Separation",
        "caption": "Fig. 1. EVOLIA layered architecture enforcing strict isolation between physical simulation invariants, modular neural policies, metacognitive monitoring, and automated IEEE manuscript generation.",
        "bytes": _to_png_bytes(img1),
        "full_width": True,
    })

    # --- FIG 2: Core Cognitive (Exp 1, Exp 2, Exp 5 2x2) ---
    img2 = Image.new("RGB", (1120, 560), BG)
    d2 = ImageDraw.Draw(img2)
    d2.text((24, 12), "Core Cognitive & Affective Experimental Outcomes (Means & 95% Confidence Intervals)", fill=INK, font=font_h)
    _draw_panel_box(d2, 20, 54, 545, 295, "A. Exp 1: Self-Modeling Error (E_self, E_pred)", font_m)
    g1, s1 = _metric_series_for_exp(analyses.get("exp01_self_modeling"), ["self_error", "pred_error"])
    _draw_grouped_bars(d2, (20, 54, 545, 295), g1, s1, "L2 Error", font_sm, font_xs)

    _draw_panel_box(d2, 570, 54, 1100, 295, "B. Exp 2: Metacognition Calibration (Brier, ECE)", font_m)
    g2, s2 = _metric_series_for_exp(analyses.get("exp02_metacognition"), ["brier_score", "ece"])
    _draw_grouped_bars(d2, (570, 54, 1100, 295), g2, s2, "Error", font_sm, font_xs)

    _draw_panel_box(d2, 20, 312, 1100, 545, "C. Exp 5: 2x2 Self-Model x Affective Regulation Interaction (Fitness & Survival)", font_m)
    g5, s5 = _metric_series_for_exp(analyses.get("exp05_emotion_affect"), ["avg_fitness", "survival_rate"])
    _draw_grouped_bars(d2, (20, 312, 1100, 545), g5, s5, "Score", font_sm, font_xs)
    figures.append({
        "id": "fig2",
        "number": 2,
        "title": "Self-Modeling, Metacognition Calibration & 2x2 Affective Factorial",
        "caption": "Fig. 2. Quantitative ablation results across Exp. 1 (Self-Modeling L2 & prediction error), Exp. 2 (Metacognitive Brier score & ECE calibration), and Exp. 5 (2x2 Self-Model x VAD Affective factorial interaction).",
        "bytes": _to_png_bytes(img2),
        "full_width": True,
    })

    # --- FIG 3: Cognitive Complexity & Memory (Exp 3 & Exp 4) ---
    img3 = Image.new("RGB", (1120, 420), BG)
    d3 = ImageDraw.Draw(img3)
    d3.text((24, 12), "Neural Capacity vs. Metabolic Cost & Experiential Memory (Exp 3 & Exp 4)", fill=INK, font=font_h)
    _draw_panel_box(d3, 20, 54, 545, 400, "A. Exp 3: Architecture Intelligence vs Cost", font_m)
    g3, s3 = _metric_series_for_exp(analyses.get("exp03_intelligence_complexity"), ["avg_intelligence", "cognitive_complexity", "brain_energy_cost"])
    _draw_grouped_bars(d3, (20, 54, 545, 400), g3, s3, "Metric", font_sm, font_xs)

    _draw_panel_box(d3, 570, 54, 1100, 400, "B. Exp 4: Memory Utilization & Intelligence", font_m)
    g4, s4 = _metric_series_for_exp(analyses.get("exp04_memory_learning"), ["avg_intelligence", "memory_utilization", "avg_fitness"])
    _draw_grouped_bars(d3, (570, 54, 1100, 400), g4, s4, "Score", font_sm, font_xs)
    figures.append({
        "id": "fig3",
        "number": 3,
        "title": "Neural Architecture Efficiency & Memory Utilization",
        "caption": "Fig. 3. Comparison of NEAT, PPO Sparse, GRU-PPO, and MAPPO on measured intelligence, normalized synaptic complexity C_cog, and brain metabolic cost (Exp. 3), alongside memory utilization and fitness (Exp. 4).",
        "bytes": _to_png_bytes(img3),
        "full_width": True,
    })

    # --- FIG 4: Social Intelligence & Cultural Evolution (Exp 6-12) ---
    img4 = Image.new("RGB", (1120, 560), BG)
    d4 = ImageDraw.Draw(img4)
    d4.text((24, 12), "Social Intelligence, Symbolic Grounding, Cooperation & Culture (Exp 6 - Exp 12)", fill=INK, font=font_h)
    _draw_panel_box(d4, 20, 54, 545, 295, "A. Exp 6: Emergent Signal Acc & Mutual Info I(S;E)", font_m)
    g6, s6 = _metric_series_for_exp(analyses.get("exp06_emergent_language"), ["signal_accuracy", "mutual_information_ise"])
    _draw_grouped_bars(d4, (20, 54, 545, 295), g6, s6, "Bits / Acc", font_sm, font_xs)

    _draw_panel_box(d4, 570, 54, 1100, 295, "B. Exp 7: Cooperation Ratio vs Gini Inequality", font_m)
    g7, s7 = _metric_series_for_exp(analyses.get("exp07_cooperation_tradeoff"), ["cooperation_ratio", "gini_energy", "survival_rate"])
    _draw_grouped_bars(d4, (570, 54, 1100, 295), g7, s7, "Ratio", font_sm, font_xs)

    _draw_panel_box(d4, 20, 312, 545, 545, "C. Exp 8 & 11: Theory of Mind & Deception Trust", font_m)
    g8, s8 = _metric_series_for_exp(analyses.get("exp08_theory_of_mind"), ["false_belief_asymmetry", "cooperation_ratio", "avg_trust"])
    _draw_grouped_bars(d4, (20, 312, 545, 545), g8, s8, "Index", font_sm, font_xs)

    _draw_panel_box(d4, 570, 312, 1100, 545, "D. Exp 10: Cultural Evolution & Inventions", font_m)
    g10, s10 = _metric_series_for_exp(analyses.get("exp10_cultural_evolution"), ["inventions", "structures", "qd_coverage"])
    _draw_grouped_bars(d4, (570, 312, 1100, 545), g10, s10, "Count / Cov", font_sm, font_xs)
    figures.append({
        "id": "fig4",
        "number": 4,
        "title": "Social Intelligence, Emergent Language & Cultural Accumulation",
        "caption": "Fig. 4. Multi-seed outcomes across social domains: Exp. 6 signal mutual information I(S;E), Exp. 7 cooperation vs. energy Gini inequality G, Exp. 8 Theory of Mind peer alignment, and Exp. 10 cultural blueprint accumulation.",
        "bytes": _to_png_bytes(img4),
        "full_width": True,
    })

    # --- FIG 5: Ecological Biodiversity, Shock Resilience & Collective Intelligence (Exp 13-18) ---
    img5 = Image.new("RGB", (1120, 560), BG)
    d5 = ImageDraw.Draw(img5)
    d5.text((24, 12), "Ecological Diversity, Shock Resilience & Collective Intelligence Synergy (Exp 13 - Exp 18)", fill=INK, font=font_h)
    _draw_panel_box(d5, 20, 54, 545, 295, "A. Exp 13: Shannon H' & Simpson D Biodiversity", font_m)
    g13, s13 = _metric_series_for_exp(analyses.get("exp13_biodiversity_coevolution"), ["shannon_h", "simpson_d", "genetic_diversity"])
    _draw_grouped_bars(d5, (20, 54, 545, 295), g13, s13, "Diversity", font_sm, font_xs)

    _draw_panel_box(d5, 570, 54, 1100, 295, "B. Exp 14: Environmental Shock Survival & Fitness", font_m)
    g14, s14 = _metric_series_for_exp(analyses.get("exp14_ecosystem_resilience"), ["survival_rate", "qd_coverage", "avg_fitness"])
    _draw_grouped_bars(d5, (570, 54, 1100, 295), g14, s14, "Ratio", font_sm, font_xs)

    _draw_panel_box(d5, 20, 312, 545, 545, "C. Exp 15 & 16: Curiosity IG & Role Entropy", font_m)
    g16, s16 = _metric_series_for_exp(analyses.get("exp16_division_of_labor"), ["role_specialization_entropy", "avg_fitness"])
    _draw_grouped_bars(d5, (20, 312, 545, 545), g16, s16, "Entropy", font_sm, font_xs)

    _draw_panel_box(d5, 570, 312, 1100, 545, "D. Exp 18: Collective Synergy Gain G_c", font_m)
    g18, s18 = _metric_series_for_exp(analyses.get("exp18_collective_intelligence"), ["collective_gain_gc", "cooperation_ratio", "avg_fitness"])
    _draw_grouped_bars(d5, (570, 312, 1100, 545), g18, s18, "Gain", font_sm, font_xs)
    figures.append({
        "id": "fig5",
        "number": 5,
        "title": "Ecological Biodiversity, Resilience & Collective Synergy",
        "caption": "Fig. 5. Ecological & collective experimental metrics: Exp. 13 Shannon H' and Simpson D diversity indices, Exp. 14 shock resilience, Exp. 16 role specialization entropy, and Exp. 18 collective synergy gain G_c.",
        "bytes": _to_png_bytes(img5),
        "full_width": True,
    })

    # --- FIG 6: 12-Pair Cross-Experiment Pearson Correlation & Top OLS Regression ---
    img6 = Image.new("RGB", (1120, 480), BG)
    d6 = ImageDraw.Draw(img6)
    d6.text((24, 12), "Cross-Experiment Statistical Synthesis Across All 12 Domain Pairs", fill=INK, font=font_h)
    _draw_panel_box(d6, 20, 54, 620, 460, "A. Pearson r Effect Correlations (12 Comparisons)", font_m)
    cmps = cross.get("comparisons", [])
    cx0 = 330
    d6.line([(cx0, 96), (cx0, 445)], fill=INK, width=2)
    for idx, c in enumerate(cmps[:12]):
        yy = 100 + idx * 28
        d6.text((30, yy + 3), c["title"][:36], fill=INK, font=font_xs)
        if c.get("status") == "available" and c.get("stats") and c["stats"].get("pearson_r") is not None:
            r_val = float(c["stats"]["pearson_r"])
            bar_len = int(r_val * 210)
            col = PALETTE[0] if r_val >= 0 else PALETTE[4]
            x_left = min(cx0, cx0 + bar_len)
            x_right = max(cx0, cx0 + bar_len)
            d6.rectangle([x_left, yy + 2, max(x_left + 2, x_right), yy + 18], fill=col, outline=INK)
            d6.text((cx0 + (bar_len + 6 if r_val >= 0 else -50), yy + 3), f"r={r_val:+.2f}", fill=INK, font=font_xs)
        else:
            d6.text((cx0 + 8, yy + 3), "insufficient_data", fill=MUTED, font=font_xs)

    # Panel B: Scatter + OLS line for strongest available cross-experiment comparison
    _draw_panel_box(d6, 640, 54, 1100, 460, "B. Strongest Empirical Cross-Domain OLS Fit", font_m)
    avail = [c for c in cmps if c.get("status") == "available" and c.get("stats") and c["stats"].get("pearson_r") is not None and len(c.get("scatter", [])) >= 3]
    if avail:
        top_c = max(avail, key=lambda c: abs(float(c["stats"]["pearson_r"])))
        sc = top_c["scatter"]
        xs = [float(p["x"]) for p in sc]
        ys = [float(p["y"]) for p in sc]
        mnx, mxx = min(xs), max(min(xs) + 1e-4, max(xs))
        mny, mxy = min(ys), max(min(ys) + 1e-4, max(ys))
        sx0, sy0, sx1, sy1 = 695, 112, 1075, 405
        d6.line([(sx0, sy0), (sx0, sy1), (sx1, sy1)], fill=INK, width=2)
        for px, py in zip(xs, ys):
            cx = int(sx0 + ((px - mnx) / (mxx - mnx)) * (sx1 - sx0))
            cy = int(sy1 - ((py - mny) / (mxy - mny)) * (sy1 - sy0))
            d6.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=PALETTE[0], outline=INK)
        slope = float(top_c["stats"]["slope"] or 0.0)
        inter = float(top_c["stats"]["intercept"] or 0.0)
        y_at_mnx = slope * mnx + inter
        y_at_mxx = slope * mxx + inter
        ly0 = int(max(sy0, min(sy1, sy1 - ((y_at_mnx - mny) / (mxy - mny)) * (sy1 - sy0))))
        ly1 = int(max(sy0, min(sy1, sy1 - ((y_at_mxx - mny) / (mxy - mny)) * (sy1 - sy0))))
        d6.line([(sx0, ly0), (sx1, ly1)], fill=PALETTE[4], width=2)
        d6.text((660, 88), f"{top_c['title']} (r={top_c['stats']['pearson_r']}, R2={top_c['stats']['r_squared']}, p={top_c['stats']['p_value']})", fill=INK, font=font_xs)
        d6.text((700, 420), f"X: {top_c['x_label']} | Y: {top_c['y_label']}", fill=MUTED, font=font_xs)
    else:
        d6.text((680, 240), "Awaiting >= 3 runs for OLS cross-domain regression.", fill=MUTED, font=font_sm)

    figures.append({
        "id": "fig6",
        "number": 6,
        "title": "Cross-Experiment Correlation & OLS Regression Fit",
        "caption": "Fig. 6. Cross-experiment synthesis across 12 structured comparison hypotheses: (A) empirical Pearson r magnitudes; (B) OLS scatter regression of the highest-magnitude cross-domain pair.",
        "bytes": _to_png_bytes(img6),
        "full_width": True,
    })

    # --- FIG 7: Emergence Discovery Knowledge Graph ---
    img7 = Image.new("RGB", (1120, 500), BG)
    d7 = ImageDraw.Draw(img7)
    d7.text((24, 12), "Automated Emergence Discovery Engine & Evidence Provenance Graph", fill=INK, font=font_h)
    nodes = discovery.get("graph", {}).get("nodes", [])
    edges = discovery.get("graph", {}).get("edges", [])
    exp_nodes = [n for n in nodes if n.get("kind") == "experiment"]
    find_nodes = [n for n in nodes if n.get("kind") != "experiment"]
    pos: Dict[str, Tuple[int, int]] = {}
    cx_g, cy_g = 560, 270
    for i, n in enumerate(exp_nodes):
        ang = (i / max(1, len(exp_nodes))) * 2 * math.pi - math.pi / 2
        pos[n["id"]] = (int(cx_g + math.cos(ang) * 410), int(cy_g + math.sin(ang) * 185))
    for i, n in enumerate(find_nodes):
        ang = (i / max(1, len(find_nodes))) * 2 * math.pi - math.pi / 2 + 0.14
        pos[n["id"]] = (int(cx_g + math.cos(ang) * 235), int(cy_g + math.sin(ang) * 105))

    for e in edges:
        a = pos.get(e["source"])
        b = pos.get(e["target"])
        if a and b:
            is_cross = str(e.get("relation", "")).startswith("r=")
            d7.line([a, b], fill=PALETTE[1] if is_cross else (148, 163, 184), width=2 if is_cross else 1)

    for n in nodes:
        p = pos.get(n["id"])
        if not p:
            continue
        is_exp = n.get("kind") == "experiment"
        st = n.get("status", "")
        col = (30, 41, 59) if is_exp else (PALETTE[2] if "Validated" in st or "Replicated" in st else PALETTE[1] if "Exploratory" in st else (100, 116, 139))
        r_px = 12 if is_exp else 9
        d7.ellipse([p[0] - r_px, p[1] - r_px, p[0] + r_px, p[1] + r_px], fill=col, outline=INK, width=2)
        d7.text((p[0] - 45, p[1] + r_px + 2), n["label"][:18], fill=INK, font=font_xs)

    summary = discovery.get("summary", {})
    d7.text((24, 468), f"Discovery Summary: Total={summary.get('total_findings', 0)} | Validated={summary.get('validated', 0)} | Exploratory={summary.get('exploratory', 0)} | Inconclusive={summary.get('inconclusive', 0)}", fill=MUTED, font=font_sm)
    figures.append({
        "id": "fig7",
        "number": 7,
        "title": "Emergence Discovery Knowledge Graph",
        "caption": "Fig. 7. Interactive Emergence Discovery Knowledge Graph linking executed experimental protocols (outer ring) to automatically classified findings (inner ring) and cross-domain statistical correlations (amber arcs).",
        "bytes": _to_png_bytes(img7),
        "full_width": True,
    })

    return figures
