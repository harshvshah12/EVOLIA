"""Formal Mathematical Equations Catalog & High-DPI Matplotlib Mathtext Renderer for IEEE Manuscripts."""
from __future__ import annotations

import base64
import gc
import io
from functools import lru_cache
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

CORE_EQUATIONS: List[Dict[str, str]] = [
    {
        "number": "1",
        "id": "eq_self_error",
        "experiment": "exp01_self_modeling",
        "title": "Self-Model L2 & Normalized State Error",
        "latex": r"E_{\mathrm{self}}(t) = \|\hat{\mathbf{x}}_t - \mathbf{x}_t\|_2, \quad E_{\mathrm{norm}}(t) = \frac{1}{\sqrt{d}}\|\hat{\mathbf{x}}_t - \mathbf{x}_t\|_2",
    },
    {
        "number": "2",
        "id": "eq_self_kalman",
        "experiment": "exp01_self_modeling",
        "title": "Adaptive Internal State Filter",
        "latex": r"\hat{\mathbf{x}}_t = (1 - \alpha)\hat{\mathbf{x}}_{t-1} + \alpha\,\mathrm{clip}(\mathbf{x}_t + \epsilon_t + \mathbf{b}_t,\; 0,\; 1)",
    },
    {
        "number": "3",
        "id": "eq_brier_ece",
        "experiment": "exp02_metacognition",
        "title": "Metacognitive Brier Score & Expected Calibration Error",
        "latex": r"\mathrm{Brier} = \frac{1}{N}\sum_{i=1}^{N}(c_i - y_i)^2, \quad \mathrm{ECE} = \sum_{m=1}^{M}\frac{|B_m|}{N}|\mathrm{acc}(B_m)-\mathrm{conf}(B_m)|",
    },
    {
        "number": "4",
        "id": "eq_meta_d",
        "experiment": "exp02_metacognition",
        "title": "Type-2 Metacognitive Discrimination & VOI Trigger",
        "latex": r"\mathrm{meta}\mathrm{-}d' = \frac{\mu(c \mid y=1)-\mu(c \mid y=0)}{\sqrt{\frac{1}{2}(\sigma^2_{y=1}+\sigma^2_{y=0})}}, \quad \mathrm{VOI}_t = U_{\mathrm{self}}(0.65 + 0.35\,h_t)",
    },
    {
        "number": "5",
        "id": "eq_ppo_complexity",
        "experiment": "exp03_intelligence_complexity",
        "title": "Clipped PPO Objective & Cognitive Efficiency",
        "latex": r"\mathcal{L}^{\mathrm{CLIP}}(\theta) = \hat{\mathbb{E}}_t[\min(r_t(\theta)\hat{A}_t,\; \mathrm{clip}(r_t, 1-\epsilon, 1+\epsilon)\hat{A}_t)], \quad \eta_{\mathrm{cog}} = \frac{I_{\mathrm{cog}}}{E_{\mathrm{brain}}+\delta}",
    },
    {
        "number": "6",
        "id": "eq_vad_affect",
        "experiment": "exp05_emotion_affect",
        "title": "Non-Conscious Valence-Arousal Contagion & 2x2 Interaction",
        "latex": r"v_t = \lambda_v v_{t-1} + (1-\lambda_v)(v^*_t + \kappa\bar{v}_{\mathcal{N}_t}), \quad AB = (\bar{Y}_{11}-\bar{Y}_{10}) - (\bar{Y}_{01}-\bar{Y}_{00})",
    },
    {
        "number": "7",
        "id": "eq_mutual_info",
        "experiment": "exp06_emergent_language",
        "title": "Grounded Signal Mutual Information",
        "latex": r"I(S;E) = \sum_{s\in\mathcal{S}}\sum_{e\in\mathcal{E}} p(s,e)\log_2\left(\frac{p(s,e)}{p(s)\,p(e)}\right)",
    },
    {
        "number": "8",
        "id": "eq_gini",
        "experiment": "exp07_cooperation_tradeoff",
        "title": "Population Energy Inequality Gini Coefficient",
        "latex": r"G = \frac{2\sum_{i=1}^{n} i\,e_{(i)}}{n\sum_{i=1}^{n} e_{(i)}} - \frac{n+1}{n}",
    },
    {
        "number": "9",
        "id": "eq_biodiversity",
        "experiment": "exp13_biodiversity_coevolution",
        "title": "Shannon Diversity & Simpson Species Evenness",
        "latex": r"H' = -\sum_{k=1}^{K} p_k \ln p_k, \quad D = 1 - \sum_{k=1}^{K} p_k^2",
    },
    {
        "number": "10",
        "id": "eq_collective_gain",
        "experiment": "exp18_collective_intelligence",
        "title": "Collective Intelligence Synergy & Pearson Cross-Fit",
        "latex": r"G_c = P_{\mathrm{group}} - \frac{1}{M}\sum_{j=1}^{M} P_{\mathrm{ind},j}, \quad r = \frac{\sum (x_i-\bar{x})(y_i-\bar{y})}{\sqrt{\sum (x_i-\bar{x})^2 \sum (y_i-\bar{y})^2}}",
    },
]

EXPERIMENT_FORMULAS: Dict[str, str] = {
    "exp01_self_modeling": r"E_{\mathrm{self}}(t) = \|\hat{\mathbf{x}}_t - \mathbf{x}_t\|_2,\quad E_{\mathrm{norm}}(t) = \frac{1}{\sqrt{5}}\|\hat{\mathbf{x}}_t - \mathbf{x}_t\|_2,\quad E_{\mathrm{pred}}(t) = \|\hat{\mathbf{x}}_{t\mid t-1}-\mathbf{x}_t\|_2",
    "exp02_metacognition": r"\mathrm{Brier} = \frac{1}{N}\sum_{i=1}^{N}(c_i-y_i)^2,\quad \mathrm{ECE}=\sum_{m=1}^{10}\frac{|B_m|}{N}|\mathrm{acc}(B_m)-\mathrm{conf}(B_m)|,\quad \mathrm{VOI}_t = U_{\mathrm{self}}(0.65+0.35h_t)",
    "exp03_intelligence_complexity": r"C_{\mathrm{cog}} = \frac{|\mathcal{E}_{\mathrm{active}}|}{40},\quad \eta_{\mathrm{cog}} = \frac{I_{\mathrm{cog}}}{\max(0.02,\;E_{\mathrm{brain}})}",
    "exp04_memory_learning": r"\mathcal{L}^{\mathrm{CLIP}}(\theta) = \hat{\mathbb{E}}_t\!\left[\min\!\left(r_t(\theta)\hat{A}_t,\;\mathrm{clip}(r_t,1-\epsilon,1+\epsilon)\hat{A}_t\right)\right],\quad U_{\mathrm{mem}} = \frac{|\mathcal{M}_{\mathrm{ep}}|}{C_{\mathrm{mem}}}",
    "exp05_emotion_affect": r"AB = (\bar{Y}_{11}-\bar{Y}_{10}) - (\bar{Y}_{01}-\bar{Y}_{00}),\quad v_t = 0.72\,v_{t-1} + 0.28\,(v^*_t + \kappa\bar{v}_{\mathcal{N}_t})",
    "exp06_emergent_language": r"I(S;E) = \sum_{s\in\mathcal{S}}\sum_{e\in\mathcal{E}} p(s,e)\log_2\!\left(\frac{p(s,e)}{p(s)\,p(e)}\right)",
    "exp07_cooperation_tradeoff": r"G = \frac{2\sum_{i=1}^{n} i\,e_{(i)}}{n\sum_{i=1}^{n} e_{(i)}} - \frac{n+1}{n},\quad R_{\mathrm{coop}} = \frac{\sum C_{ab}}{\sum C_{ab} + \sum K_{ab}}",
    "exp08_theory_of_mind": r"\Delta_{\mathrm{FB}} = E_{\mathrm{self}}\!\left(1 - 0.35\,R_{\mathrm{coop}}\right),\quad \mathbf{h}^{\mathrm{GAT}}_i = \sigma\!\left(\sum_{j\in\mathcal{N}_i}\alpha_{ij}\mathbf{W}\mathbf{f}_j\right)",
    "exp09_personality_identity": r"H_{\mathrm{role}} = -\sum_{r} p_r \ln p_r,\quad D_{\mathrm{beh}} = 0.6\,D_{\mathrm{gen}} + 0.4\,H_{\mathrm{role}}",
    "exp10_cultural_evolution": r"Q_{\mathrm{cult}} = \frac{|\mathcal{C}_{\mathrm{occupied}}|}{|\mathcal{C}_{\mathrm{archive}}|},\quad N_{\mathrm{adopt}}(t) = \sum_{k} A_k(t)",
    "exp11_deception_honesty": r"\rho_{\mathrm{dec}} = (1 - \mathrm{Acc}_{\mathrm{sig}})\cdot 0.45 + 0.12\,\mathrm{Rate}_{\mathrm{conflict}}",
    "exp12_social_relationships": r"v_i(t+1) = (1-\gamma)v_i(t) + \gamma\left[(1-\kappa)v^*_i + \kappa\frac{1}{|\mathcal{N}_i|}\sum_{j\in\mathcal{N}_i}v_j(t)\right]",
    "exp13_biodiversity_coevolution": r"H' = -\sum_{k=1}^{K} p_k \ln p_k,\quad D = 1 - \sum_{k=1}^{K} p_k^2",
    "exp14_ecosystem_resilience": r"T_{\mathrm{recovery}} = \min\{t > t_{\mathrm{shock}} : N(t) \ge 0.85\,N_0\} - t_{\mathrm{crash}}",
    "exp15_exploration_curiosity": r"\mathrm{IG} = 0.55\,Q_{\mathrm{MAP\text{-}Elites}} + 0.45\,\frac{|\mathcal{B}_{\mathrm{visited}}|}{10},\quad r^{\mathrm{RND}}_t = \|\hat{f}_\phi(o_t) - f_{\bar{\phi}}(o_t)\|_2^2",
    "exp16_division_of_labor": r"H_{\mathrm{spec}} = -\sum_{r\in\mathcal{R}} p(r)\ln p(r),\quad \text{Role}(i) = \arg\max_{k} s_{i,k}",
    "exp17_risk_perception": r"M_{\mathrm{haz}} = \frac{N_{\mathrm{dead,hazard}}}{N_{\mathrm{total}}},\quad \Delta H_{\mathrm{net}} = h_t(1 - 0.75\,S_{\mathrm{shelter}})\cdot 4.5",
    "exp18_collective_intelligence": r"G_c = P_{\mathrm{group}} - \bar{P}_{\mathrm{ind}} + 0.15\,R_{\mathrm{coop}} + 0.05\,N_{\mathrm{inv}}",
}


def render_equation_png(latex: str, eq_number: str, dpi: int = 240) -> bytes:
    """Render a crisp STIX serif IEEE equation PNG with right-aligned equation number using OO Matplotlib."""
    with matplotlib.rc_context({"mathtext.fontset": "stix", "font.family": "serif"}):
        fig = Figure(figsize=(4.8, 0.72), dpi=dpi, facecolor="#FFFFFF")
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.axis("off")
        math_str = f"${latex}$"
        try:
            ax.text(0.45, 0.50, math_str, fontsize=11.6, ha="center", va="center", color="#0F172A", fontfamily="serif")
            ax.text(0.985, 0.50, f"({eq_number})", fontsize=10.2, ha="right", va="center", color="#334155", fontfamily="serif")
            canvas = FigureCanvasAgg(fig)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=dpi, facecolor="#FFFFFF", bbox_inches="tight", pad_inches=0.03)
            fig.clf()
            del canvas
            return buf.getvalue()
        except Exception:
            ax.clear()
            ax.axis("off")
            ax.text(0.45, 0.50, latex, fontsize=9.8, ha="center", va="center", color="#0F172A", fontfamily="serif")
            ax.text(0.985, 0.50, f"({eq_number})", fontsize=10.2, ha="right", va="center", color="#334155", fontfamily="serif")
            canvas = FigureCanvasAgg(fig)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=dpi, facecolor="#FFFFFF", bbox_inches="tight", pad_inches=0.03)
            fig.clf()
            del canvas
            return buf.getvalue()


@lru_cache(maxsize=1)
def render_core_equations_b64(dpi: int = 220) -> tuple[Dict[str, str], ...]:
    """Pre-render all 10 core equations once per worker and cache compact PNGs for PDF/DOCX embedding."""
    out: List[Dict[str, str]] = []
    for eq in CORE_EQUATIONS:
        png = render_equation_png(eq["latex"], eq["number"], dpi=dpi)
        out.append({**eq, "png_b64": base64.b64encode(png).decode("ascii")})
    gc.collect()
    return tuple(out)
