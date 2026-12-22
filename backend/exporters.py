"""Excel (Master_Log + Stoichiometry_Details), CSV, and PDF lab-report exporters."""

from __future__ import annotations

import csv
import io
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import Experiment


def _master_rows(experiments: list[Experiment]) -> tuple[list[str], list[list]]:
    headers = [
        "Exp ID",
        "Date",
        "Title",
        "Project",
        "Status",
        "Limiting Reactant",
        "Limiting SMILES",
        "Scale (mmol)",
        "Reagents Summary",
        "Solvents",
        "Total Solvent (mL)",
        "Overall Conc (M)",
        "Temperature",
        "Duration",
        "Atmosphere",
        "Primary Product",
        "Product SMILES",
        "Theo Mass (mg)",
        "Actual Mass (mg)",
        "Isolated Yield (%)",
        "NMR Yield (%)",
        "RSM (%)",
        "Mass Balance (%)",
        "Tags",
        "Warnings",
    ]
    rows: list[list] = []
    for exp in experiments:
        lim = next((r for r in exp.reagents if r.is_limiting), exp.reagents[0] if exp.reagents else None)
        prod = exp.products[0] if exp.products else None
        reag_summary = "; ".join(
            f"{r.name} ({r.equiv if r.equiv is not None else '?'} eq)"
            for r in exp.reagents
            if not (lim and r.id == lim.id)
        )
        solv_summary = "; ".join(
            f"{s.name} ({s.volume_ml:.2f} mL)" if s.volume_ml is not None else s.name
            for s in exp.solvents
            if s.name
        )
        rows.append([
            exp.id,
            exp.reaction_date,
            exp.title,
            exp.project,
            exp.status,
            lim.name if lim else "",
            lim.smiles if lim else "",
            exp.scale_mmol,
            reag_summary,
            solv_summary,
            exp.total_solvent_ml,
            exp.overall_concentration_m,
            exp.temperature,
            exp.duration,
            exp.atmosphere,
            prod.name if prod else "",
            prod.smiles if prod else "",
            prod.theoretical_mass_mg if prod else None,
            prod.actual_mass_mg if prod else None,
            prod.isolated_yield_pct if prod else None,
            prod.nmr_yield_pct if prod else None,
            prod.rsm_pct if prod else None,
            prod.mass_balance_pct if prod else None,
            ", ".join(exp.tags),
            " | ".join(exp.warnings),
        ])
    return headers, rows


def export_master_excel(experiments: list[Experiment]) -> bytes:
    """Create a styled multi-sheet Excel workbook ready for pandas / EDBO+ workflows."""
    wb = Workbook()

    header_fill = PatternFill(start_color="0F2942", end_color="0F2942", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    warn_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    good_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    def style_sheet(ws, headers: list[str], rows: list[list]):
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = thin_border
        ws.row_dimensions[1].height = 24

        for row_idx, rdata in enumerate(rows, start=2):
            ws.append(rdata)
            for col_idx in range(1, len(headers) + 1):
                c = ws.cell(row=row_idx, column=col_idx)
                c.border = thin_border
                c.alignment = Alignment(vertical="center", wrap_text=False)

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, len(rows) + 1)}"

        for col_idx, h in enumerate(headers, start=1):
            max_len = len(str(h))
            for rdata in rows[:200]:
                val = rdata[col_idx - 1]
                if val is not None:
                    max_len = max(max_len, min(len(str(val)), 40))
            ws.column_dimensions[get_column_letter(col_idx)].width = max(11, max_len + 3)

    # Sheet 1: Master_Log
    ws1 = wb.active
    ws1.title = "Master_Log"
    m_headers, m_rows = _master_rows(experiments)
    style_sheet(ws1, m_headers, m_rows)

    yield_col = m_headers.index("Isolated Yield (%)") + 1
    mb_col = m_headers.index("Mass Balance (%)") + 1
    for r_idx in range(2, len(m_rows) + 2):
        y_cell = ws1.cell(row=r_idx, column=yield_col)
        if isinstance(y_cell.value, (int, float)):
            if y_cell.value >= 80:
                y_cell.fill = good_fill
            elif y_cell.value > 105:
                y_cell.fill = warn_fill
        mb_cell = ws1.cell(row=r_idx, column=mb_col)
        if isinstance(mb_cell.value, (int, float)) and mb_cell.value < 70:
            mb_cell.fill = warn_fill

    # Sheet 2: Stoichiometry_Details
    ws2 = wb.create_sheet("Stoichiometry_Details")
    d_headers = [
        "Exp ID",
        "Date",
        "Entry Type",
        "Role / Mode",
        "Name",
        "SMILES",
        "Formula",
        "MW",
        "Limiting",
        "Equiv / Coeff",
        "mmol",
        "Mass (mg)",
        "Volume (mL)",
        "Density (g/mL)",
        "Molarity (M)",
        "Purity (%)",
        "Yield (%)",
        "Mass Balance (%)",
        "CAS",
        "Notes",
    ]
    d_rows: list[list] = []
    for exp in experiments:
        for r in exp.reagents:
            d_rows.append([
                exp.id, exp.reaction_date, "Reagent", r.role, r.name, r.smiles, r.formula,
                r.mw, "Yes" if r.is_limiting else "No", r.equiv, r.mmol, r.mass_mg,
                r.volume_ml, r.density_g_ml, r.molarity_m, r.purity_pct, None, None, r.cas, r.notes,
            ])
        for s in exp.solvents:
            d_rows.append([
                exp.id, exp.reaction_date, "Solvent", s.mode, s.name, s.smiles, "",
                s.mw, "", None, None, None, s.volume_ml, s.density_g_ml,
                s.target_concentration_m, 100.0, None, None, "", s.notes,
            ])
        for p in exp.products:
            d_rows.append([
                exp.id, exp.reaction_date, "Product", "product", p.name, p.smiles, p.formula,
                p.mw, "", p.stoich_coeff, p.actual_mmol or p.theoretical_mmol, p.actual_mass_mg,
                None, None, None, 100.0, p.isolated_yield_pct, p.mass_balance_pct, "", p.notes,
            ])
    style_sheet(ws2, d_headers, d_rows)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_master_csv(experiments: list[Experiment]) -> str:
    """Create UTF-8 BOM CSV for Master_Log."""
    headers, rows = _master_rows(experiments)
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue()


def _fmt(val, suffix: str = "") -> str:
    if val is None or val == "":
        return "—"
    if isinstance(val, float):
        return f"{val:.2f}{suffix}"
    return f"{val}{suffix}"


def _build_reaction_smiles(exp: Experiment) -> str:
    """Build a standard reaction SMILES string: reactants>agents>products."""
    reactants = [
        r.smiles.strip()
        for r in exp.reagents
        if (r.role == "reactant" or r.is_limiting) and r.smiles and r.smiles.strip()
    ]
    agents = [
        r.smiles.strip()
        for r in exp.reagents
        if not (r.role == "reactant" or r.is_limiting) and r.smiles and r.smiles.strip()
    ] + [
        s.smiles.strip()
        for s in exp.solvents
        if s.smiles and s.smiles.strip()
    ]
    products = [
        p.smiles.strip()
        for p in exp.products
        if p.smiles and p.smiles.strip()
    ]
    if not (reactants or agents or products):
        return ""
    return f"{'.'.join(reactants)}>{'.'.join(agents)}>{'.'.join(products)}"


def export_experiment_pdf(exp: Experiment) -> bytes:
    """Generate a clean printable A4 PDF lab report for a single experiment."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"{exp.id} - {exp.title}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ExpTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0f2942"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "ExpSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "SecH2",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#0f2942"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=8.8,
        leading=12,
        textColor=colors.HexColor("#1e293b"),
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.4,
        leading=9.2,
        textColor=colors.HexColor("#1e293b"),
        splitLongWords=1,
    )
    smiles_cell_style = ParagraphStyle(
        "SmilesCell",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=6.6,
        leading=8.4,
        textColor=colors.HexColor("#334155"),
        splitLongWords=1,
    )
    smiles_block_style = ParagraphStyle(
        "SmilesBlock",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=7.4,
        leading=10.2,
        textColor=colors.HexColor("#0f172a"),
        splitLongWords=1,
        spaceAfter=2,
    )

    def _name_smiles_cell(name: str, smiles: str) -> Paragraph:
        text = f"<b>{escape(name or '—')}</b>"
        s_clean = (smiles or "").strip()
        if s_clean:
            text += f'<br/><font name="Courier" size="6.4" color="#475569">SMILES: {escape(s_clean)}</font>'
        return Paragraph(text, cell_style)

    story = []
    story.append(Paragraph(escape(f"{exp.id}: {exp.title}"), title_style))
    meta_line = (
        f"Project: <b>{escape(exp.project)}</b> &nbsp;|&nbsp; "
        f"Date: <b>{escape(exp.reaction_date)}</b> &nbsp;|&nbsp; "
        f"Status: <b>{escape(exp.status.upper())}</b> &nbsp;|&nbsp; "
        f"Temp: <b>{escape(exp.temperature or '—')}</b> &nbsp;|&nbsp; "
        f"Time: <b>{escape(exp.duration or '—')}</b> &nbsp;|&nbsp; "
        f"Atm: <b>{escape(exp.atmosphere or '—')}</b>"
    )
    story.append(Paragraph(meta_line, sub_style))

    def build_table(data: list[list[str]], col_widths: list[float]):
        t = Table(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2942")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    # Stoichiometry table
    story.append(Paragraph("Stoichiometry", h2_style))
    r_data = [["Lim", "Role", "Name / SMILES", "Formula", "MW", "Equiv", "mmol", "Mass (mg)", "Vol (mL)", "Purity"]]
    for r in exp.reagents:
        r_data.append([
            "*" if r.is_limiting else "",
            r.role,
            _name_smiles_cell(r.name, r.smiles),
            r.formula or "—",
            _fmt(r.mw),
            _fmt(r.equiv),
            _fmt(r.mmol),
            _fmt(r.mass_mg),
            _fmt(r.volume_ml),
            f"{r.purity_pct:.0f}%",
        ])
    if len(r_data) > 1:
        story.append(build_table(r_data, [9*mm, 16*mm, 49*mm, 18*mm, 14*mm, 13*mm, 15*mm, 17*mm, 16*mm, 13*mm]))
    else:
        story.append(Paragraph("No reagents recorded.", body_style))

    # Solvents
    if exp.solvents:
        story.append(Paragraph("Solvents", h2_style))
        s_data = [["Solvent", "SMILES", "Mode", "Target Conc (M)", "mL/mmol", "Volume (mL)"]]
        for s in exp.solvents:
            s_data.append([
                s.name or "—",
                Paragraph(escape((s.smiles or "").strip() or "—"), smiles_cell_style),
                s.mode,
                _fmt(s.target_concentration_m),
                _fmt(s.ml_per_mmol),
                _fmt(s.volume_ml),
            ])
        s_data.append([
            "Total / Overall", "", "", _fmt(exp.overall_concentration_m), "", _fmt(exp.total_solvent_ml)
        ])
        story.append(build_table(s_data, [34*mm, 46*mm, 26*mm, 26*mm, 22*mm, 26*mm]))

    # Products
    if exp.products:
        story.append(Paragraph("Products & Yield", h2_style))
        p_data = [["Product / SMILES", "Formula", "MW", "Theo (mg)", "Actual (mg)", "Iso Yield", "NMR Yield", "Mass Bal"]]
        for p in exp.products:
            p_data.append([
                _name_smiles_cell(p.name, p.smiles),
                p.formula or "—",
                _fmt(p.mw),
                _fmt(p.theoretical_mass_mg),
                _fmt(p.actual_mass_mg),
                _fmt(p.isolated_yield_pct, "%"),
                _fmt(p.nmr_yield_pct, "%"),
                _fmt(p.mass_balance_pct, "%"),
            ])
        story.append(build_table(p_data, [48*mm, 20*mm, 15*mm, 19*mm, 20*mm, 19*mm, 19*mm, 20*mm]))

    # Dedicated AI-readable SMILES block (full width to minimize line wrapping)
    rxn_smiles = _build_reaction_smiles(exp)
    if rxn_smiles:
        story.append(Paragraph("Chemical Structures &amp; SMILES (AI-Readable)", h2_style))
        story.append(Paragraph(f"<b>Reaction SMILES:</b> {escape(rxn_smiles)}", smiles_block_style))
        for r in exp.reagents:
            if r.smiles and r.smiles.strip():
                lim_tag = ", limiting" if r.is_limiting else ""
                formula_tag = f" ({escape(r.formula)})" if r.formula else ""
                story.append(Paragraph(
                    f"<b>[{escape(r.role)}{lim_tag}] {escape(r.name or 'Unnamed')}{formula_tag}:</b> {escape(r.smiles.strip())}",
                    smiles_block_style,
                ))
        for s in exp.solvents:
            if s.smiles and s.smiles.strip():
                story.append(Paragraph(
                    f"<b>[solvent] {escape(s.name or 'Unnamed')}:</b> {escape(s.smiles.strip())}",
                    smiles_block_style,
                ))
        for p in exp.products:
            if p.smiles and p.smiles.strip():
                formula_tag = f" ({escape(p.formula)})" if p.formula else ""
                story.append(Paragraph(
                    f"<b>[product] {escape(p.name or 'Unnamed')}{formula_tag}:</b> {escape(p.smiles.strip())}",
                    smiles_block_style,
                ))

    if exp.warnings:
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph("<b>Warnings:</b> " + escape(" ; ".join(exp.warnings)), body_style))

    # Notebook sections
    for label, content in [
        ("Procedure", exp.procedure),
        ("Workup & Purification", exp.workup),
        ("Observations", exp.observations),
        ("Conclusion", exp.conclusion),
    ]:
        if content and content.strip():
            story.append(Paragraph(label, h2_style))
            story.append(Paragraph(escape(content).replace("\n", "<br/>"), body_style))

    # TLC plates summary
    if exp.tlc_plates:
        def _fmt_spot(sp) -> str:
            details = [x.strip() for x in (sp.label, getattr(sp, "color_note", "")) if x and x.strip()]
            if details:
                return f"{sp.rf:.2f} ({', '.join(details)})"
            return f"{sp.rf:.2f}"

        story.append(Paragraph("TLC Plates", h2_style))
        t_data = [["Title", "Timepoint", "Eluent", "Visualization", "Lanes / Rf Summary"]]
        for pl in exp.tlc_plates:
            lane_txt = "; ".join(
                f"{ln.label}: [{', '.join(_fmt_spot(sp) for sp in ln.spots)}]"
                for ln in pl.lanes
            )
            t_data.append([
                pl.title,
                pl.timepoint or "—",
                pl.eluent,
                pl.visualization,
                Paragraph(escape(lane_txt or "—"), cell_style),
            ])
        story.append(build_table(t_data, [30*mm, 20*mm, 34*mm, 26*mm, 70*mm]))

    # Attachments
    if exp.attachments:
        story.append(Paragraph("Analytical Attachments", h2_style))
        a_data = [["Category", "Original Filename", "Size (KB)", "Notes"]]
        for a in exp.attachments:
            a_data.append([a.category, a.original_name, f"{a.size_bytes/1024:.1f}", a.notes or "—"])
        story.append(build_table(a_data, [24*mm, 72*mm, 20*mm, 64*mm]))

    doc.build(story)
    return buf.getvalue()
