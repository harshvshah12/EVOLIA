"""Multi-Format Exporter for Research Papers & Experiments: PDF (fpdf2), DOCX (python-docx), Markdown, CSV, JSON."""
from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List

from docx import Document
from fpdf import FPDF


def _latin1_safe(text: str) -> str:
    """Ensure fpdf2 core fonts (Helvetica) never fail on Unicode punctuation/math symbols or unbreakable tokens."""
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2206": "Delta",
        "\u0394": "Delta",
        "\u03b7": "eta",
        "\u00b2": "^2",
        "\u2265": ">=",
        "\u2264": "<=",
        "\u2248": "~",
        "\u2192": "->",
        "\u2022": "*",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    safe = text.encode("latin-1", "replace").decode("latin-1")
    # Insert soft breaks inside ultra-long unbroken tokens (> 60 chars) so fpdf2 never raises width exceptions
    words = []
    for tok in safe.split(" "):
        if len(tok) > 60:
            tok = " ".join(tok[i : i + 60] for i in range(0, len(tok), 60))
        words.append(tok)
    return " ".join(words)


def export_paper_markdown(paper: Dict[str, Any]) -> bytes:
    lines = [
        f"# {paper['title']}",
        "",
        f"- **Paper ID:** `{paper['paper_id']}`",
        f"- **Status:** `{paper['status']}` | **Completeness Score:** `{paper['completeness_score']:.3f}`",
        f"- **Verified Source Runs:** `{len(paper.get('selected_runs', []))}`",
        "",
        "---",
        "",
    ]
    for sec in paper.get("sections", []):
        lines.append(f"## {sec['title']}")
        lines.append("")
        lines.append(sec["content"])
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def export_paper_pdf(paper: Dict[str, Any]) -> bytes:
    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin

    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 14)
    pdf.multi_cell(usable_w, 7.5, _latin1_safe(paper["title"]), wrapmode="CHAR")
    pdf.ln(2)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 9)
    meta = f"Paper ID: {paper['paper_id']} | Status: {paper['status']} | Completeness: {paper['completeness_score']:.3f} | Verified Runs: {len(paper.get('selected_runs', []))}"
    pdf.multi_cell(usable_w, 5, _latin1_safe(meta), wrapmode="CHAR")
    pdf.ln(4)

    for sec in paper.get("sections", []):
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(usable_w, 6.5, _latin1_safe(sec["title"]), wrapmode="CHAR")
        pdf.set_font("Helvetica", "", 9.5)
        clean_body = sec["content"].replace("**", "").replace("`", "")
        for para in clean_body.split("\n"):
            txt = para.strip()
            if txt:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(usable_w, 5.0, _latin1_safe(txt), wrapmode="CHAR")
            else:
                pdf.ln(2)
        pdf.ln(3)

    return bytes(pdf.output())


def export_paper_docx(paper: Dict[str, Any]) -> bytes:
    doc = Document()
    doc.add_heading(paper["title"], level=0)
    p = doc.add_paragraph()
    p.add_run(
        f"Paper ID: {paper['paper_id']} | Status: {paper['status']} | Completeness: {paper['completeness_score']:.3f} | Verified Runs: {len(paper.get('selected_runs', []))}"
    ).italic = True

    for sec in paper.get("sections", []):
        doc.add_heading(sec["title"], level=1)
        clean_body = sec["content"].replace("**", "").replace("`", "")
        for para in clean_body.split("\n"):
            if para.strip():
                doc.add_paragraph(para.strip())

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_runs_csv(runs: List[Dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    if not runs:
        buf.write("run_id,experiment_key,group_name,seed,status,note\n")
        return buf.getvalue().encode("utf-8")

    # Collect stable metric keys
    metric_keys: List[str] = []
    for r in runs:
        fm = (r.get("summary") or {}).get("final_metrics") or {}
        for k in fm.keys():
            if k not in metric_keys:
                metric_keys.append(k)

    fieldnames = ["run_id", "experiment_key", "group_name", "seed", "status", "ticks_completed", "invariants_passed"] + metric_keys
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for r in runs:
        summary = r.get("summary") or {}
        fm = summary.get("final_metrics") or {}
        row = {
            "run_id": r["run_id"],
            "experiment_key": r["experiment_key"],
            "group_name": r["group_name"],
            "seed": r["seed"],
            "status": r["status"],
            "ticks_completed": r["ticks_completed"],
            "invariants_passed": summary.get("invariants_passed", ""),
        }
        for k in metric_keys:
            row[k] = fm.get(k, "")
        writer.writerow(row)
    return buf.getvalue().encode("utf-8")


def export_paper_json(paper: Dict[str, Any], runs: List[Dict[str, Any]]) -> bytes:
    payload = {
        "paper": paper,
        "verified_runs": [
            {
                "run_id": r["run_id"],
                "experiment_key": r["experiment_key"],
                "group_name": r["group_name"],
                "seed": r["seed"],
                "ticks_completed": r["ticks_completed"],
                "summary": r.get("summary", {}),
            }
            for r in runs
        ],
    }
    return json.dumps(payload, indent=2).encode("utf-8")
