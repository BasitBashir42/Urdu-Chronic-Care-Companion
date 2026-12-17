from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fpdf import FPDF

from models.schemas import MedicationCheckIn, PatientProfile, ReadingRecord, ReadingType


def generate_doctor_pdf(
    profile: PatientProfile,
    readings: List[ReadingRecord],
    checkins: List[MedicationCheckIn],
    days: int = 14,
) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Urdu Chronic-Care Companion - Doctor-Ready Summary", ln=True)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(120, 40, 40)
    pdf.multi_cell(0, 5, "DISCLAIMER: Synthetic demo report only. Not a diagnosis or treatment plan. Missing days are NOT normal readings.")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 6, f"Demo Patient ID: {profile.patient_id}", ln=True)
    pdf.cell(0, 6, f"Age Band: {profile.age_band.value}", ln=True)
    pdf.cell(0, 6, f"Conditions: {profile.conditions.value.replace('_', ' ').title()}", ln=True)
    pdf.cell(0, 6, f"Allergy Status: {profile.allergy_status.value.replace('_', ' ').title()}", ln=True)
    pdf.cell(0, 6, f"Reporting Period: Last {days} days", ln=True)
    pdf.cell(0, 6, f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}", ln=True)
    pdf.ln(5)

    bp_list = [r for r in readings if r.reading_type == ReadingType.BP]
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, f"Blood Pressure History ({len(bp_list)} records)", ln=True)
    pdf.set_font("Helvetica", "", 9)
    for r in bp_list:
        note = f" | Note: {r.notes}" if r.notes else ""
        pdf.cell(0, 6, f"{r.measured_at.strftime('%Y-%m-%d %H:%M')} | {r.systolic}/{r.diastolic} {r.unit} | By: {r.entered_by_role.value}{note}", ln=True)
    if not bp_list:
        pdf.cell(0, 6, "No BP records (missing data).", ln=True)
    pdf.ln(4)

    glu_list = [r for r in readings if r.reading_type == ReadingType.GLUCOSE]
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, f"Blood Glucose History ({len(glu_list)} records)", ln=True)
    pdf.set_font("Helvetica", "", 9)
    for r in glu_list:
        ctx = r.glucose_context.value.replace("_", " ") if r.glucose_context else "unknown"
        note = f" | Note: {r.notes}" if r.notes else ""
        pdf.cell(0, 6, f"{r.measured_at.strftime('%Y-%m-%d %H:%M')} | {r.glucose_value} {r.unit} ({ctx}) | By: {r.entered_by_role.value}{note}", ln=True)
    if not glu_list:
        pdf.cell(0, 6, "No glucose records (missing data).", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, f"Medication Adherence Check-ins ({len(checkins)} records)", ln=True)
    pdf.set_font("Helvetica", "", 9)
    for c in checkins:
        pdf.cell(0, 6, f"{c.checkin_date.isoformat()} | Status: {c.status.value} | By: {c.entered_by_role.value}", ln=True)
    if not checkins:
        pdf.cell(0, 6, "No medication check-ins recorded.", ln=True)

    return bytes(pdf.output())
