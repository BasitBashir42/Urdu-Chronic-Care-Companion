from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from data.seed_demo_data import seed_if_empty
from models.schemas import (
    AgeBand,
    AlertLevel,
    AllergyStatus,
    ConditionType,
    GlucoseContext,
    GlucoseUnit,
    Language,
    MedicationCheckIn,
    MedicationStatus,
    PatientProfile,
    ReadingRecord,
    ReadingType,
    RecorderRole,
    ReminderPreference,
    ReminderType,
)
from services.charts import build_bp_chart, build_glucose_chart
from services.chatbot import EducationalChatbot
from services.pdf_report import generate_doctor_pdf
from services.safety_engine import SafetyEngine
from storage.repository import DemoRepository

st.set_page_config(
    page_title="Urdu Chronic-Care Companion",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

repo = DemoRepository()
safety_engine = SafetyEngine()
profile = seed_if_empty(repo)

groq_key = st.secrets.get("GROQ_API_KEY", None) if hasattr(st, "secrets") else None
groq_model = (
    st.secrets.get("GROQ_MODEL_ID", "llama-3.3-70b-versatile")
    if hasattr(st, "secrets")
    else "llama-3.3-70b-versatile"
)
chatbot = EducationalChatbot(api_key=groq_key, model_id=groq_model)

# ---------------------------------------------------------------------------
# Sidebar Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🩺 Care Companion")
    lang_choice = st.radio(
        "زبان منتخب کریں / Language",
        options=[Language.URDU, Language.ENGLISH],
        format_func=lambda x: "اردو (Urdu)" if x == Language.URDU else "English",
        index=0 if profile.preferred_language == Language.URDU else 1,
    )
    is_urdu = lang_choice == Language.URDU

    st.divider()
    recorder_role = st.selectbox(
        "ریڈنگ کون درج کر رہا ہے؟\nWho is entering this reading?",
        options=[RecorderRole.PATIENT, RecorderRole.CAREGIVER],
        format_func=lambda r: "مریض / Patient"
        if r == RecorderRole.PATIENT
        else "نگہداشت کنندہ / Caregiver",
    )

    st.divider()
    st.caption(
        f"**Demo ID:** `{profile.patient_id}`\n\n"
        f"**Age Band:** {profile.age_band.value}\n\n"
        "**Mode:** Synthetic Demo Data"
    )

# ---------------------------------------------------------------------------
# Custom Responsive CSS (Healthcare Theme + Urdu RTL)
# ---------------------------------------------------------------------------
direction_css = "direction: rtl; text-align: right;" if is_urdu else "direction: ltr; text-align: left;"
font_css = "'Noto Nastaliq Urdu', 'Inter', sans-serif" if is_urdu else "'Inter', -apple-system, sans-serif"

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Nastaliq+Urdu:wght@400;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: {font_css};
    }}

    .stApp {{
        background: linear-gradient(180deg, #F0FDFA 0%, #F8FAFC 180px, #F8FAFC 100%);
        {direction_css}
    }}

    .block-container {{
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1180px;
    }}

    /* Hero Banner */
    .hero-card {{
        background: linear-gradient(135deg, #0F766E 0%, #115E59 60%, #134E4A 100%);
        color: #FFFFFF;
        padding: 1.6rem 2rem;
        border-radius: 18px;
        box-shadow: 0 10px 25px -8px rgba(15, 118, 110, 0.35);
        margin-bottom: 1.1rem;
    }}
    .hero-title {{
        font-size: 1.95rem;
        font-weight: 700;
        margin: 0 0 0.35rem 0;
        line-height: 1.35;
    }}
    .hero-subtitle {{
        font-size: 0.98rem;
        opacity: 0.92;
        margin: 0;
        line-height: 1.6;
    }}

    /* Demo Safety Banner */
    .demo-banner {{
        background: #FFFBEB;
        border: 1px solid #FCD34D;
        color: #92400E;
        padding: 0.75rem 1.1rem;
        border-radius: 12px;
        font-size: 0.92rem;
        font-weight: 500;
        margin-bottom: 1.3rem;
        line-height: 1.55;
    }}

    /* KPI Metric Cards */
    .kpi-card {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.15rem 1.25rem;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.85rem;
    }}
    .kpi-label {{
        color: #64748B;
        font-size: 0.84rem;
        font-weight: 600;
        margin-bottom: 0.3rem;
    }}
    .kpi-value {{
        color: #0F172A;
        font-size: 1.55rem;
        font-weight: 700;
        line-height: 1.2;
    }}
    .kpi-meta {{
        color: #0F766E;
        font-size: 0.78rem;
        font-weight: 500;
        margin-top: 0.25rem;
    }}

    /* Styled Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 0.45rem;
        background: #FFFFFF;
        padding: 0.4rem;
        border-radius: 14px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
        overflow-x: auto;
    }}
    .stTabs [data-baseweb="tab"] {{
        border-radius: 10px;
        padding: 0.55rem 1rem;
        font-weight: 600;
        color: #334155;
    }}
    .stTabs [aria-selected="true"] {{
        background: #0F766E !important;
        color: #FFFFFF !important;
    }}

    /* Buttons */
    .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{
        border-radius: 10px;
        font-weight: 600;
        padding: 0.55rem 1.25rem;
        border: none;
        background: #0F766E;
        color: #FFFFFF;
        transition: all 0.2s ease;
    }}
    .stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {{
        background: #115E59;
        color: #FFFFFF;
    }}

    /* Forms & Containers */
    div[data-testid="stForm"] {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.3rem;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
    }}

    /* Mobile tweaks */
    @media (max-width: 768px) {{
        .hero-card {{ padding: 1.2rem; }}
        .hero-title {{ font-size: 1.45rem; }}
        .kpi-value {{ font-size: 1.3rem; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Header & Safety Notice
# ---------------------------------------------------------------------------
hero_title = "اردو کرونک کیئر کمپینین" if is_urdu else "Urdu Chronic-Care Companion"
hero_subtitle = (
    "ذیابیطس اور بلڈ پریشر کے مریضوں اور ان کے خاندان کے لیے آسان اور محفوظ ہیلتھ ریکارڈ ساتھی"
    if is_urdu
    else "A simple Urdu-first digital companion to organize blood pressure & glucose records for adults and caregivers."
)
demo_notice = (
    "⚠️ ڈیمو ورژن (مصنوعی ڈیٹا): یہ ایپ صرف ہیلتھ ریکارڈ منظم کرنے اور منظور شدہ تعلیمی معلومات کے لیے ہے۔ یہ تشخیص یا ڈاکٹر کا متبادل نہیں۔"
    if is_urdu
    else "⚠️ DEMO ONLY (Synthetic Data): This app organizes health records and explains approved education. It does NOT diagnose, prescribe, or replace a doctor."
)

st.markdown(
    f"""
    <div class="hero-card">
        <div class="hero-title">🩺 {hero_title}</div>
        <div class="hero-subtitle">{hero_subtitle}</div>
    </div>
    <div class="demo-banner">{demo_notice}</div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Load Data
# ---------------------------------------------------------------------------
readings = repo.get_readings(profile.patient_id)
checkins = repo.get_medication_checkins(profile.patient_id)

bp_readings = [r for r in readings if r.reading_type == ReadingType.BP]
glu_readings = [r for r in readings if r.reading_type == ReadingType.GLUCOSE]

latest_bp = bp_readings[-1] if bp_readings else None
latest_glu = glu_readings[-1] if glu_readings else None

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tabs = st.tabs([
    "📊 ڈیش بورڈ / Dashboard",
    "➕ ریڈنگ درج کریں / Log Reading",
    "💊 ادویات / Meds Check-in",
    "💬 تعلیمی چیٹ بوٹ / Education Bot",
    "📄 پروفائل و رپورٹ / Profile & PDF",
])

# === TAB 1: DASHBOARD ===
with tabs[0]:
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        val = f"{latest_bp.systolic}/{latest_bp.diastolic} mmHg" if latest_bp else "—"
        meta = f"By: {latest_bp.entered_by_role.value.title()}" if latest_bp else "No data"
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Latest BP / تازہ بلڈ پریشر</div>'
            f'<div class="kpi-value">{val}</div><div class="kpi-meta">{meta}</div></div>',
            unsafe_allow_html=True,
        )
    with k2:
        val = f"{latest_glu.glucose_value:g} {latest_glu.unit}" if latest_glu else "—"
        meta = latest_glu.glucose_context.value.replace("_", " ").title() if (latest_glu and latest_glu.glucose_context) else "No data"
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Latest Glucose / تازہ شوگر</div>'
            f'<div class="kpi-value">{val}</div><div class="kpi-meta">{meta}</div></div>',
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Total Readings / کل ریڈنگز</div>'
            f'<div class="kpi-value">{len(readings)}</div><div class="kpi-meta">BP: {len(bp_readings)} · Glucose: {len(glu_readings)}</div></div>',
            unsafe_allow_html=True,
        )
    with k4:
        role_label = "Patient" if recorder_role == RecorderRole.PATIENT else "Caregiver"
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Active Entry Role / درج کنندہ</div>'
            f'<div class="kpi-value">{role_label}</div><div class="kpi-meta">Demo attribution only</div></div>',
            unsafe_allow_html=True,
        )

    days = st.radio(
        "دورانیہ منتخب کریں / View Window",
        [7, 14],
        index=1,
        horizontal=True,
        format_func=lambda d: f"Last {d} Days / پچھلے {d} دن",
    )

    c1, c2 = st.columns(2)
    with c1:
        bp_fig = build_bp_chart(readings, days)
        if bp_fig:
            bp_fig.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC")
            st.plotly_chart(bp_fig, use_container_width=True)
        else:
            st.info("No BP records in this window.")
    with c2:
        glu_fig = build_glucose_chart(readings, days)
        if glu_fig:
            glu_fig.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC")
            st.plotly_chart(glu_fig, use_container_width=True)
        else:
            st.info("No glucose records in this window.")

    st.caption("Missing days are left blank (never invented or interpolated).")

    if readings:
        st.markdown("#### Recent History / حالیہ ریکارڈ")
        rows = []
        for r in reversed(readings[-10:]):
            value_str = (
                f"{r.systolic}/{r.diastolic} {r.unit}"
                if r.reading_type == ReadingType.BP
                else f"{r.glucose_value:g} {r.unit}"
            )
            ctx_str = r.glucose_context.value.replace("_", " ").title() if r.glucose_context else "—"
            rows.append(
                {
                    "Date (UTC)": r.measured_at.strftime("%Y-%m-%d %H:%M"),
                    "Type": "BP" if r.reading_type == ReadingType.BP else "Glucose",
                    "Reading": value_str,
                    "Context": ctx_str,
                    "Entered By": r.entered_by_role.value.title(),
                    "Notes": r.notes or "—",
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# === TAB 2: LOG READING ===
with tabs[1]:
    r_type = st.radio(
        "ریڈنگ کی قسم / Reading Type",
        [ReadingType.BP, ReadingType.GLUCOSE],
        format_func=lambda t: "بلڈ پریشر (Blood Pressure)" if t == ReadingType.BP else "بلڈ شوگر (Blood Glucose)",
        horizontal=True,
    )

    if r_type == ReadingType.BP:
        with st.form("bp_form"):
            st.markdown("#### Log Blood Pressure / بلڈ پریشر درج کریں")
            c1, c2 = st.columns(2)
            systolic = c1.number_input("Systolic (mmHg) — اوپر والا", 40, 320, 128)
            diastolic = c2.number_input("Diastolic (mmHg) — نیچے والا", 20, 220, 82)
            bp_symptoms = st.multiselect(
                "ہنگامی علامات (اگر ہوں) / Emergency Symptoms (if any)",
                ["chest_pain", "shortness_of_breath", "back_pain", "numbness", "weakness", "vision_change", "difficulty_speaking"],
            )
            is_repeat = st.checkbox("یہ دوبارہ لی گئی ریڈنگ ہے / This is a repeat reading after 1+ minute")
            notes = st.text_input("نوٹس (اختیاری) / Optional Note")
            if st.form_submit_button("محفوظ کریں / Save BP Reading"):
                try:
                    rec = ReadingRecord(
                        patient_id=profile.patient_id,
                        reading_type=ReadingType.BP,
                        systolic=int(systolic),
                        diastolic=int(diastolic),
                        unit="mmHg",
                        measured_at=datetime.now(timezone.utc),
                        entered_by_role=recorder_role,
                        symptoms=bp_symptoms,
                        notes=notes or None,
                    )
                    repo.add_reading(rec)
                    res = safety_engine.evaluate(rec, lang_choice, is_repeat_high_bp=is_repeat)
                    if res.safety_event:
                        repo.log_safety_event(res.safety_event)
                    st.success("✅ BP reading saved successfully!")
                    if res.alert_level in (AlertLevel.EMERGENCY, AlertLevel.URGENT):
                        st.error(f"**{res.alert_level.value.upper()}:** {res.message}\n\n{res.disclaimer}")
                    elif res.alert_level == AlertLevel.CAUTION:
                        st.warning(f"**CAUTION:** {res.message}\n\n{res.disclaimer}")
                except ValidationError as e:
                    st.error(str(e))
    else:
        with st.form("glu_form"):
            st.markdown("#### Log Blood Glucose / بلڈ شوگر درج کریں")
            c1, c2, c3 = st.columns(3)
            g_val = c1.number_input("Glucose Value", 1.0, 900.0, 115.0)
            g_unit = c2.selectbox("Unit", [GlucoseUnit.MG_DL.value, GlucoseUnit.MMOL_L.value])
            g_ctx = c3.selectbox(
                "Context",
                list(GlucoseContext),
                format_func=lambda x: x.value.replace("_", " ").title(),
            )
            g_symptoms = st.multiselect(
                "ہنگامی علامات (اگر ہوں) / Emergency Symptoms (if any)",
                ["confusion", "seizure", "unconsciousness", "unable_to_swallow"],
            )
            notes = st.text_input("نوٹس (اختیاری) / Optional Note")
            if st.form_submit_button("محفوظ کریں / Save Glucose Reading"):
                try:
                    rec = ReadingRecord(
                        patient_id=profile.patient_id,
                        reading_type=ReadingType.GLUCOSE,
                        glucose_value=float(g_val),
                        unit=g_unit,
                        glucose_context=g_ctx,
                        measured_at=datetime.now(timezone.utc),
                        entered_by_role=recorder_role,
                        symptoms=g_symptoms,
                        notes=notes or None,
                    )
                    repo.add_reading(rec)
                    res = safety_engine.evaluate(rec, lang_choice)
                    if res.safety_event:
                        repo.log_safety_event(res.safety_event)
                    st.success("✅ Glucose reading saved successfully!")
                    if res.alert_level in (AlertLevel.EMERGENCY, AlertLevel.URGENT):
                        st.error(f"**{res.alert_level.value.upper()}:** {res.message}\n\n{res.disclaimer}")
                    elif res.alert_level == AlertLevel.CAUTION:
                        st.warning(f"**CAUTION:** {res.message}\n\n{res.disclaimer}")
                except ValidationError as e:
                    st.error(str(e))

# === TAB 3: MEDICATION CHECK-IN ===
with tabs[2]:
    st.markdown("#### Daily Medication Check-in / ادویات کا یومیہ چیک ان")
    st.write("Did you take your prescribed medicines as planned today? *(No drug names or doses collected in MVP.)*")
    with st.form("med_form"):
        status = st.radio(
            "Select option",
            list(MedicationStatus),
            format_func=lambda s: s.value.replace("_", " ").title(),
            horizontal=True,
        )
        if st.form_submit_button("محفوظ کریں / Save Daily Check-in"):
            repo.save_medication_checkin(
                MedicationCheckIn(
                    patient_id=profile.patient_id,
                    checkin_date=date.today(),
                    status=status,
                    entered_by_role=recorder_role,
                )
            )
            st.success("✅ Medication check-in saved.")

    st.divider()
    st.markdown("#### Demo Reminder Preference / ڈیمو ریمائنڈر")
    st.caption("Demo-only setting. No live SMS, WhatsApp, or push notifications are sent.")
    c1, c2 = st.columns([2, 1])
    with c1:
        r_time = st.text_input("Preferred BP Reminder Time (HH:MM)", value="08:00")
    with c2:
        st.write("")
        st.write("")
        if st.button("Save Demo Reminder"):
            repo.save_reminder(
                ReminderPreference(
                    patient_id=profile.patient_id,
                    reminder_type=ReminderType.BP,
                    preferred_time=r_time,
                    demo_only=True,
                )
            )
            st.info("Demo reminder preference saved (simulated only).")

# === TAB 4: EDUCATIONAL CHATBOT ===
with tabs[3]:
    st.markdown("#### Approved Health Education Bot / تعلیمی چیٹ بوٹ")
    st.caption("Ask general questions only (e.g., 'What is blood pressure?' or 'What is fasting glucose?'). Do not share personal medical records.")
    user_q = st.text_input("سوال لکھیں / Ask a question")
    if st.button("جواب حاصل کریں / Ask"):
        resp = chatbot.answer(user_q, lang_choice)
        if resp.status == "refused":
            st.warning(resp.answer)
        else:
            st.info(resp.answer)
        if resp.source_title:
            st.caption(f"📚 Source: {resp.source_title} | AI used: {'Yes (Groq)' if resp.used_ai else 'No (Static KB Fallback)'}")

# === TAB 5: PROFILE & PDF ===
with tabs[4]:
    col_p, col_pdf = st.columns([3, 2])
    with col_p:
        with st.form("profile_form"):
            st.markdown("#### Patient Demo Profile / مریض پروفائل")
            age_band = st.selectbox(
                "Age Band",
                list(AgeBand),
                index=list(AgeBand).index(profile.age_band),
                format_func=lambda a: a.value,
            )
            conditions = st.selectbox(
                "Conditions",
                list(ConditionType),
                index=list(ConditionType).index(profile.conditions),
                format_func=lambda c: c.value.replace("_", " ").title(),
            )
            allergy = st.selectbox(
                "Allergy Status",
                list(AllergyStatus),
                index=list(AllergyStatus).index(profile.allergy_status),
                format_func=lambda a: a.value.replace("_", " ").title(),
            )
            consent = st.checkbox("Demo Consent: I understand this uses synthetic data only.", value=profile.demo_consent)
            if st.form_submit_button("پروفائل اپ ڈیٹ کریں / Update Profile"):
                try:
                    repo.save_profile(
                        PatientProfile(
                            patient_id=profile.patient_id,
                            age_band=age_band,
                            conditions=conditions,
                            preferred_language=lang_choice,
                            allergy_status=allergy,
                            demo_consent=consent,
                        )
                    )
                    st.success("✅ Profile updated.")
                except ValidationError as e:
                    st.error(str(e))

    with col_pdf:
        st.markdown(
            """
            <div class="kpi-card">
                <div class="kpi-label">Doctor-Ready Report / ڈاکٹر کے لیے رپورٹ</div>
                <div class="kpi-value">PDF Summary</div>
                <div class="kpi-meta" style="color:#475569;margin-top:0.5rem;">
                    Includes Demo ID, age band, BP &amp; glucose history, units, context, Patient/Caregiver attribution, medication check-ins, and disclaimer.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.download_button(
            "📥 ڈاکٹر کے لیے PDF ڈاؤن لوڈ کریں / Download PDF",
            data=generate_doctor_pdf(profile, readings, checkins, days=14),
            file_name=f"{profile.patient_id}_summary.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
