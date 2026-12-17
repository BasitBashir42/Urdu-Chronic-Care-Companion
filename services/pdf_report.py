from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fpdf import FPDF

from models.schemas import MedicationCheckIn, PatientProfile, ReadingRecord, ReadingType


class DoctorReportPDF(FPDF):
    def footer(self) -> None:
        self.set_y(-13)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            8,
            f"Urdu Chronic-Care Companion (Synthetic Demo Report - Not a Clinical Diagnosis)   |   Page {self.page_no()}",
            align="C",
        )


def _section_heading(pdf: FPDF, title: str, color: tuple[int, int, int]) -> None:
    pdf.ln(3)
    pdf.set_fill_color(*color)
    pdf.rect(pdf.l_margin, pdf.get_y() + 1, 2.5, 6, "F")
    pdf.set_x(pdf.l_margin + 5)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, title, ln=True)
    pdf.ln(1)


def _draw_table(
    pdf: FPDF,
    headers: List[str],
    widths: List[float],
    rows: List[List[str]],
    header_color: tuple[int, int, int] = (15, 118, 110),
) -> None:
    # Table Header
    pdf.set_fill_color(*header_color)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8.5)
    for h, w in zip(headers, widths):
        pdf.cell(w, 7.5, f" {h}", border=0, fill=True, align="L")
    pdf.ln()

    # Table Rows
    pdf.set_font("Helvetica", "", 8.2)
    for idx, row in enumerate(rows):
        if pdf.get_y() > 268:
            pdf.add_page()
            pdf.set_fill_color(*header_color)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 8.5)
            for h, w in zip(headers, widths):
                pdf.cell(w, 7.5, f" {h}", border=0, fill=True, align="L")
            pdf.ln()
            pdf.set_font("Helvetica", "", 8.2)

        if idx % 2 == 0:
            pdf.set_fill_color(248, 250, 252)
        else:
            pdf.set_fill_color(255, 255, 255)
        pdf.set_text_color(30, 41, 59)

        for val, w in zip(row, widths):
            safe_val = str(val).encode("latin-1", "replace").decode("latin-1")
            if len(safe_val) > 34:
                safe_val = safe_val[:31] + "..."
            pdf.cell(w, 7, f" {safe_val}", border="B", fill=True, align="L")
        pdf.ln()

    pdf.set_draw_color(226, 232, 240)
    pdf.ln(3)


def generate_doctor_pdf(
    profile: PatientProfile,
    readings: List[ReadingRecord],
    checkins: List[MedicationCheckIn],
    days: int = 14,
) -> bytes:
    pdf = DoctorReportPDF()
    pdf.set_margins(14, 14, 14)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_draw_color(226, 232, 240)

    # Top Emerald Header Banner
    pdf.set_fill_color(6, 95, 70)
    pdf.rect(0, 0, 210, 32, "F")
    pdf.set_xy(14, 8)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 17)
    pdf.cell(0, 8, "Urdu Chronic-Care Companion", ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(209, 250, 229)
    pdf.cell(
        0,
        6,
        f"Doctor-Ready Health Summary  |  Last {days} Days  |  Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        ln=True,
    )

    pdf.set_y(37)

    # Amber Disclaimer Box
    pdf.set_fill_color(255, 251, 235)
    pdf.set_draw_color(245, 158, 11)
    pdf.set_text_color(146, 64, 14)
    pdf.set_font("Helvetica", "B", 8)
    pdf.multi_cell(
        0,
        5,
        "IMPORTANT DISCLAIMER: This is a synthetic demonstration report, not a medical diagnosis or treatment plan. "
        "Missing days represent unrecorded data and are NOT normal readings. Please review clinically.",
        border=1,
        fill=True,
    )
    pdf.set_draw_color(226, 232, 240)
    pdf.ln(4)

    # Patient Info Box
    pdf.set_fill_color(248, 250, 252)
    pdf.set_text_color(15, 23, 42)
    y_box = pdf.get_y()
    pdf.rect(14, y_box, 182, 20, "DF")
    pdf.set_xy(18, y_box + 3)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(42, 6, "Demo Patient ID:", 0, 0)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(48, 6, profile.patient_id, 0, 0)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(35, 6, "Age Band:", 0, 0)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(45, 6, profile.age_band.value, 0, 1)

    pdf.set_x(18)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(42, 6, "Conditions:", 0, 0)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(48, 6, profile.conditions.value.replace("_", " ").title(), 0, 0)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(35, 6, "Allergy Status:", 0, 0)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(45, 6, profile.allergy_status.value.replace("_", " ").title(), 0, 1)
    pdf.set_y(y_box + 24)

    # KPI Summary Cards
    bp_list = [r for r in readings if r.reading_type == ReadingType.BP]
    glu_list = [r for r in readings if r.reading_type == ReadingType.GLUCOSE]

    latest_bp_str = f"{bp_list[-1].systolic}/{bp_list[-1].diastolic} mmHg" if bp_list else "No data"
    latest_glu_str = f"{glu_list[-1].glucose_value:g} {glu_list[-1].unit}" if glu_list else "No data"

    kpis = [
        ("LATEST BLOOD PRESSURE", latest_bp_str, (5, 150, 105)),
        ("LATEST BLOOD GLUCOSE", latest_glu_str, (37, 99, 235)),
        ("TOTAL SAVED RECORDS", f"BP: {len(bp_list)}  |  Glucose: {len(glu_list)}", (124, 58, 237)),
    ]
    card_w = 58
    gap = 4
    y_kpi = pdf.get_y()
    for i, (label, val, accent) in enumerate(kpis):
        x = 14 + i * (card_w + gap)
        pdf.set_fill_color(255, 255, 255)
        pdf.rect(x, y_kpi, card_w, 18, "DF")
        pdf.set_fill_color(*accent)
        pdf.rect(x, y_kpi, card_w, 2, "F")
        pdf.set_xy(x + 3, y_kpi + 4)
        pdf.set_font("Helvetica", "B", 6.8)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(card_w - 6, 4, label, 0, 1)
        pdf.set_xy(x + 3, y_kpi + 9)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(card_w - 6, 6, val, 0, 0)
    pdf.set_y(y_kpi + 22)

    # Blood Pressure Table
    _section_heading(pdf, f"Blood Pressure History ({len(bp_list)} records)", (5, 150, 105))
    if bp_list:
        bp_rows = [
            [
                r.measured_at.strftime("%Y-%m-%d %H:%M"),
                f"{r.systolic}/{r.diastolic} {r.unit}",
                r.entered_by_role.value.title(),
                r.notes or "-",
            ]
            for r in reversed(bp_list)
        ]
        _draw_table(pdf, ["Date & Time (UTC)", "Reading", "Entered By", "Notes"], [42, 36, 30, 74], bp_rows, (5, 150, 105))
    else:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 7, "No blood pressure records entered in this period (missing data).", ln=True)

    # Blood Glucose Table
    _section_heading(pdf, f"Blood Glucose History ({len(glu_list)} records)", (37, 99, 235))
    if glu_list:
        glu_rows = [
            [
                r.measured_at.strftime("%Y-%m-%d %H:%M"),
                f"{r.glucose_value:g} {r.unit}",
                r.glucose_context.value.replace("_", " ").title() if r.glucose_context else "Unknown",
                r.entered_by_role.value.title(),
                r.notes or "-",
            ]
            for r in reversed(glu_list)
        ]
        _draw_table(pdf, ["Date & Time (UTC)", "Value", "Context", "Entered By", "Notes"], [38, 28, 30, 26, 60], glu_rows, (37, 99, 235))
    else:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 7, "No blood glucose records entered in this period (missing data).", ln=True)

    # Medication Check-ins Table
    _section_heading(pdf, f"Daily Medicine Check-ins ({len(checkins)} records)", (124, 58, 237))
    if checkins:
        med_rows = [
            [
                c.checkin_date.isoformat(),
                c.status.value.replace("_", " ").title(),
                c.entered_by_role.value.title(),
            ]
            for c in reversed(checkins)
        ]
        _draw_table(pdf, ["Date", "Status", "Entered By"], [50, 70, 62], med_rows, (124, 58, 237))
    else:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 7, "No medication check-ins recorded.", ln=True)

    return bytes(pdf.output())
