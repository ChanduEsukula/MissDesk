"""Professional ReportLab PDF conversation transcript generator for MissDesk.

Renders the complete authorized conversation in memory (no permanent PDF files on disk)
with MissDesk branding, chronological messages, evidence statuses, numbered clickable
citations, confirmed appointments, unresolved limitations, page numbers, and disclaimer.
Never includes internal prompts, private reasoning, tokens, secrets, or other students' data.
"""
import html
import io
from datetime import datetime
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import config

FOREST = colors.HexColor("#123f35")
PINE = colors.HexColor("#164d40")
SAGE = colors.HexColor("#eef3ed")
LIME = colors.HexColor("#c7ed86")
INK = colors.HexColor("#173b33")
MUTED = colors.HexColor("#516c64")
BORDER = colors.HexColor("#d3ded7")
WARN_BG = colors.HexColor("#fff6e5")
WARN_INK = colors.HexColor("#8a5200")


def _esc(text: Any) -> str:
    return html.escape(str(text or ""), quote=True).replace("\n", "<br/>")


def _draw_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        0.7 * inch,
        0.45 * inch,
        "MissDesk · University of St. Thomas Graduate Admissions Assistant (SEIS 633 Demo) · Informational Transcript",
    )
    canvas.drawRightString(
        letter[0] - 0.7 * inch,
        0.45 * inch,
        f"Page {doc.page}",
    )
    canvas.restoreState()


def generate_conversation_pdf(
    conversation: Dict[str, Any],
    student_profile: Dict[str, Any],
    messages: List[Dict[str, Any]],
    appointments: List[Dict[str, Any]],
) -> bytes:
    """Render an authorized conversation transcript as a polished multi-page PDF byte stream."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.75 * inch,
        title=f"MissDesk Transcript {conversation.get('conversation_id', '')}",
        author="MissDesk Graduate Admissions Assistant",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MissTitle", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=18, textColor=colors.white, spaceAfter=2
    )
    sub_style = ParagraphStyle(
        "MissSub", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, textColor=LIME, leading=13
    )
    h2_style = ParagraphStyle(
        "MissH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12, textColor=FOREST, spaceBefore=10, spaceAfter=5
    )
    meta_style = ParagraphStyle(
        "MissMeta", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=INK, leading=13
    )
    student_lbl = ParagraphStyle(
        "StuLbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=PINE, spaceAfter=2
    )
    asst_lbl = ParagraphStyle(
        "AsstLbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=FOREST, spaceAfter=2
    )
    body_style = ParagraphStyle(
        "MissBody", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, textColor=INK, leading=13.5, wordWrap="CJK"
    )
    cite_style = ParagraphStyle(
        "MissCite", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=MUTED, leading=12, leftIndent=10, wordWrap="CJK"
    )
    disclaimer_style = ParagraphStyle(
        "MissDisc", parent=styles["Normal"], fontName="Helvetica-Oblique", fontSize=8.2, textColor=WARN_INK, leading=11.5
    )

    story: List[Any] = []

    # Branded Header Banner
    banner_data = [
        [
            Paragraph("MissDesk · Graduate Admissions Assistant", title_style),
        ],
        [
            Paragraph(
                "An Agentic Graduate Admissions Assistant with Grounded Policy Retrieval &amp; Human-in-the-Loop Scheduling · University of St. Thomas (MN)",
                sub_style,
            ),
        ],
    ]
    banner = Table(banner_data, colWidths=[7.1 * inch])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), FOREST),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 10))

    # Session & Student Metadata Table
    now_str = datetime.now(config.CENTRAL).strftime("%B %-d, %Y at %-I:%M %p %Z")
    conv_ref = conversation.get("conversation_id", "N/A")
    meta_rows = [
        [
            Paragraph(f"<b>Conversation Reference:</b> {_esc(conv_ref)}", meta_style),
            Paragraph(f"<b>Generated:</b> {_esc(now_str)}", meta_style),
        ],
        [
            Paragraph(f"<b>Student:</b> {_esc(student_profile.get('full_name'))}", meta_style),
            Paragraph(f"<b>Program:</b> {_esc(student_profile.get('program'))}", meta_style),
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[3.55 * inch, 3.55 * inch])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SAGE),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 12))

    # Chronological Conversation Messages
    story.append(Paragraph("Conversation Transcript", h2_style))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BORDER))
    story.append(Spacer(1, 6))

    all_citations: List[Dict[str, Any]] = []
    seen_cite_keys = set()
    unresolved_notes: List[str] = []

    if not messages:
        story.append(Paragraph("No messages recorded in this conversation.", body_style))
    else:
        for msg in messages:
            role = msg.get("role", "assistant")
            ts = msg.get("created_at")
            ts_str = (
                datetime.fromtimestamp(ts, tz=config.CENTRAL).strftime("%-I:%M %p CT")
                if ts
                else ""
            )
            meta = msg.get("metadata") or {}
            ev_status = meta.get("evidence_status")
            badge_txt = f"  [Evidence: {ev_status.replace('_', ' ').upper()}]" if ev_status else ""

            if role == "user":
                lbl = Paragraph(f"STUDENT ({_esc(student_profile.get('full_name'))}) · {_esc(ts_str)}", student_lbl)
                bg = colors.HexColor("#f8faf8")
            else:
                lbl = Paragraph(f"MISSDESK ASSISTANT · {_esc(ts_str)}{_esc(badge_txt)}", asst_lbl)
                bg = SAGE

            content_p = Paragraph(_esc(msg.get("content", "")), body_style)
            msg_box = Table([[lbl], [content_p]], colWidths=[7.1 * inch])
            msg_box.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), bg),
                        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                        ("NOSPLIT", (0, 0), (-1, -1)),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("LEFTPADDING", (0, 0), (-1, -1), 10),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ]
                )
            )
            story.append(msg_box)

            # Collect verified citations & limitations from this turn
            for c in meta.get("citations") or []:
                key = (c.get("document_id"), c.get("page_start"), c.get("section"))
                if key not in seen_cite_keys:
                    seen_cite_keys.add(key)
                    all_citations.append(c)
            for lim in meta.get("limitations") or []:
                if lim not in unresolved_notes:
                    unresolved_notes.append(lim)
            story.append(Spacer(1, 7))

    # Numbered Official Citations
    if all_citations:
        story.append(Paragraph("Verified Official Policy Citations", h2_style))
        story.append(HRFlowable(width="100%", thickness=0.8, color=BORDER))
        story.append(Spacer(1, 5))
        for idx, c in enumerate(all_citations, start=1):
            url = c.get("source_url", "")
            pages = (
                f"pp. {c['page_start']}-{c['page_end']}"
                if c.get("page_start") != c.get("page_end")
                else f"p. {c.get('page_start', 1)}"
            )
            cite_html = (
                f"<b>[{idx}] {_esc(c.get('title'))}</b> ({_esc(c.get('academic_unit'))}, AY {_esc(c.get('academic_year'))}, {_esc(pages)})<br/>"
                f"Section: {_esc(c.get('section'))}<br/>"
                f"Official Link: <a href=\"{_esc(url)}\" color=\"#164d40\"><u>{_esc(url)}</u></a>"
            )
            story.append(Paragraph(cite_html, cite_style))
            story.append(Spacer(1, 5))

    # Unresolved Questions / Limitations
    if unresolved_notes:
        story.append(Paragraph("Limitations &amp; Items Requiring Official Confirmation", h2_style))
        story.append(HRFlowable(width="100%", thickness=0.8, color=BORDER))
        story.append(Spacer(1, 5))
        for note in unresolved_notes:
            story.append(Paragraph(f"• {_esc(note)}", body_style))
            story.append(Spacer(1, 3))

    # Confirmed Appointments
    story.append(Paragraph("Confirmed Upcoming Appointments", h2_style))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BORDER))
    story.append(Spacer(1, 5))
    if not appointments:
        story.append(Paragraph("No confirmed upcoming admissions appointments on file.", body_style))
    else:
        for a in appointments:
            meet = f" · Meet: <a href=\"{_esc(a['meet_link'])}\" color=\"#164d40\"><u>{_esc(a['meet_link'])}</u></a>" if a.get("meet_link") else ""
            story.append(
                Paragraph(
                    f"• <b>{_esc(a.get('label'))} ({_esc(config.CENTRAL_TZ_NAME)})</b> — Email confirmation: {_esc(a.get('email_status'))}{meet}",
                    body_style,
                )
            )
            story.append(Spacer(1, 3))

    story.append(Spacer(1, 14))

    # Informational Disclaimer Box
    disc_tbl = Table(
        [
            [
                Paragraph(
                    "<b>Informational Disclaimer:</b> This transcript summarizes an automated graduate admissions session "
                    "generated by MissDesk (SEIS 633 academic project). Policy excerpts are retrieved from publicly available "
                    "University of St. Thomas documents and may be updated by academic units. Individual admissions decisions, "
                    "transfer credit approvals, scholarship awards, immigration determinations, and policy exceptions require "
                    "written confirmation from the appropriate University of St. Thomas office.",
                    disclaimer_style,
                )
            ]
        ],
        colWidths=[7.1 * inch],
    )
    disc_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#e6c78a")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(disc_tbl)

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()
