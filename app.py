from __future__ import annotations

from datetime import date, datetime, timezone
import re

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


def contains_urdu(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text))


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🩺 Care Companion")
    lang_choice = st.radio(
        "زبان / Language",
        options=[Language.URDU, Language.ENGLISH],
        format_func=lambda x: "اردو (Urdu)" if x == Language.URDU else "English",
        index=0 if profile.preferred_language == Language.URDU else 1,
    )
    is_urdu = lang_choice == Language.URDU

    st.divider()
    recorder_role = st.selectbox(
        "ریڈنگ کون درج کر رہا ہے؟" if is_urdu else "Who is entering this reading?",
        options=[RecorderRole.PATIENT, RecorderRole.CAREGIVER],
        format_func=(
            (lambda r: "مریض" if r == RecorderRole.PATIENT else "نگہداشت کنندہ / خاندان")
            if is_urdu
            else (lambda r: "Patient" if r == RecorderRole.PATIENT else "Caregiver / Family")
        ),
    )

    st.divider()
    st.markdown(
        f"""
        <div style="background:#F1F5F9;padding:12px 14px;border-radius:12px;font-size:0.85rem;color:#334155;line-height:1.7;">
            <b>Demo ID:</b> <code>{profile.patient_id}</code><br>
            <b>{'عمر کا گروپ' if is_urdu else 'Age Band'}:</b> {profile.age_band.value}<br>
            <b>{'موڈ' if is_urdu else 'Mode'}:</b> {'مصنوعی ڈیمو ڈیٹا' if is_urdu else 'Synthetic Demo Data'}
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Modern Responsive CSS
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
        background: #F4F7FA;
        {direction_css}
    }}
    .block-container {{
        padding-top: 1.25rem;
        padding-bottom: 2.5rem;
        max-width: 1140px;
    }}

    /* Hero Header */
    .hero {{
        background: linear-gradient(135deg, #0D9488 0%, #0F766E 55%, #115E59 100%);
        color: #FFFFFF;
        padding: 1.7rem 2rem;
        border-radius: 20px;
        box-shadow: 0 12px 28px -10px rgba(13, 148, 136, 0.45);
        margin-bottom: 1rem;
    }}
    .hero h1 {{
        margin: 0 0 0.35rem 0;
        font-size: 1.9rem;
        font-weight: 700;
        color: #FFFFFF;
        line-height: 1.4;
    }}
    .hero p {{
        margin: 0;
        font-size: 0.98rem;
        color: rgba(255,255,255,0.92);
        line-height: 1.65;
    }}

    /* Demo Notice */
    .notice-pill {{
        background: #FEF3C7;
        border: 1px solid #FDE68A;
        color: #92400E;
        padding: 0.65rem 1.1rem;
        border-radius: 12px;
        font-size: 0.88rem;
        font-weight: 500;
        margin-bottom: 1.2rem;
        line-height: 1.6;
    }}

    /* Clean KPI Cards */
    .stat-card {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.15rem 1.25rem;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.9rem;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }}
    .stat-card:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.07);
    }}
    .stat-label {{
        color: #64748B;
        font-size: 0.82rem;
        font-weight: 600;
        margin-bottom: 0.35rem;
    }}
    .stat-value {{
        color: #0F172A;
        font-size: 1.55rem;
        font-weight: 700;
        line-height: 1.25;
    }}
    .stat-sub {{
        color: #0F766E;
        font-size: 0.78rem;
        font-weight: 600;
        margin-top: 0.25rem;
    }}

    /* Section Card */
    .section-title {{
        font-size: 1.18rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0.4rem 0 0.75rem 0;
    }}

    /* Modern Pill Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 0.4rem;
        background: #FFFFFF;
        padding: 0.45rem;
        border-radius: 16px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.5rem;
        overflow-x: auto;
    }}
    .stTabs [data-baseweb="tab"] {{
        border-radius: 12px;
        padding: 0.55rem 1.05rem;
        font-weight: 600;
        font-size: 0.92rem;
        color: #475569;
        border: none;
    }}
    .stTabs [aria-selected="true"] {{
        background: #0F766E !important;
        color: #FFFFFF !important;
        box-shadow: 0 4px 12px rgba(15, 118, 110, 0.28);
    }}

    /* Forms */
    div[data-testid="stForm"] {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 18px;
        padding: 1.4rem;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
    }}

    /* Primary Buttons */
    .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{
        border-radius: 12px;
        font-weight: 600;
        padding: 0.55rem 1.25rem;
        border: none;
        background: #0F766E;
        color: #FFFFFF;
        box-shadow: 0 3px 8px rgba(15, 118, 110, 0.2);
    }}
    .stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {{
        background: #115E59;
        color: #FFFFFF;
    }}

    /* Chat Bubbles */
    .chat-bubble-user {{
        background: #0F766E;
        color: #FFFFFF;
        padding: 0.8rem 1.1rem;
        border-radius: 16px 16px 4px 16px;
        margin: 0.5rem 0;
        max-width: 85%;
        line-height: 1.65;
    }}
    .chat-bubble-bot {{
        background: #FFFFFF;
        color: #0F172A;
        border: 1px solid #E2E8F0;
        padding: 0.9rem 1.2rem;
        border-radius: 16px 16px 16px 4px;
        margin: 0.5rem 0 0.25rem 0;
        max-width: 90%;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        line-height: 1.75;
    }}
    .chat-source {{
        font-size: 0.78rem;
        color: #64748B;
        margin-bottom: 0.9rem;
    }}

    @media (max-width: 768px) {{
        .hero {{ padding: 1.2rem; }}
        .hero h1 {{ font-size: 1.45rem; }}
        .stat-value {{ font-size: 1.3rem; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Hero & Notice
# ---------------------------------------------------------------------------
title_txt = "اردو کرونک کیئر کمپینین" if is_urdu else "Urdu Chronic-Care Companion"
sub_txt = (
    "ذیابیطس اور بلڈ پریشر کے ریکارڈ کو آسانی سے منظم کریں اور ڈاکٹر کے لیے رپورٹ تیار کریں۔"
    if is_urdu
    else "Organize blood pressure & glucose records, spot trends, and prepare a doctor-ready PDF report."
)
notice_txt = (
    "⚠️ صرف ڈیمو (مصنوعی ڈیٹا): یہ ایپ طبی تشخیص، دوا یا علاج کا متبادل نہیں ہے۔"
    if is_urdu
    else "⚠️ DEMO ONLY (Synthetic Data): This app organizes health records and explains approved education. It does NOT diagnose, prescribe, or replace a doctor."
)

st.markdown(
    f"""
    <div class="hero">
        <h1>🩺 {title_txt}</h1>
        <p>{sub_txt}</p>
    </div>
    <div class="notice-pill">{notice_txt}</div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Data Load
# ---------------------------------------------------------------------------
readings = repo.get_readings(profile.patient_id)
checkins = repo.get_medication_checkins(profile.patient_id)
bp_readings = [r for r in readings if r.reading_type == ReadingType.BP]
glu_readings = [r for r in readings if r.reading_type == ReadingType.GLUCOSE]
latest_bp = bp_readings[-1] if bp_readings else None
latest_glu = glu_readings[-1] if glu_readings else None

# ---------------------------------------------------------------------------
# Clean Single-Language Tabs
# ---------------------------------------------------------------------------
tab_labels = (
    ["📊 ڈیش بورڈ", "➕ ریڈنگ درج کریں", "💊 ادویات چیک ان", "💬 تعلیمی چیٹ بوٹ", "📄 پروفائل و رپورٹ"]
    if is_urdu
    else ["📊 Dashboard", "➕ Log Reading", "💊 Meds Check-in", "💬 Education Bot", "📄 Profile & PDF"]
)
tabs = st.tabs(tab_labels)

# === TAB 1: DASHBOARD ===
with tabs[0]:
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        val = f"{latest_bp.systolic}/{latest_bp.diastolic}" if latest_bp else "—"
        sub = "mmHg" if latest_bp else ("ڈیٹا نہیں" if is_urdu else "No data")
        st.markdown(
            f'<div class="stat-card"><div class="stat-label">{"تازہ بلڈ پریشر" if is_urdu else "Latest Blood Pressure"}</div>'
            f'<div class="stat-value">{val}</div><div class="stat-sub">{sub}</div></div>',
            unsafe_allow_html=True,
        )
    with k2:
        val = f"{latest_glu.glucose_value:g} {latest_glu.unit}" if latest_glu else "—"
        sub = (
            latest_glu.glucose_context.value.replace("_", " ").title()
            if (latest_glu and latest_glu.glucose_context)
            else ("ڈیٹا نہیں" if is_urdu else "No data")
        )
        st.markdown(
            f'<div class="stat-card"><div class="stat-label">{"تازہ بلڈ شوگر" if is_urdu else "Latest Glucose"}</div>'
            f'<div class="stat-value">{val}</div><div class="stat-sub">{sub}</div></div>',
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f'<div class="stat-card"><div class="stat-label">{"کل ریڈنگز" if is_urdu else "Total Readings"}</div>'
            f'<div class="stat-value">{len(readings)}</div>'
            f'<div class="stat-sub">BP: {len(bp_readings)} · Glucose: {len(glu_readings)}</div></div>',
            unsafe_allow_html=True,
        )
    with k4:
        role_txt = ("مریض" if recorder_role == RecorderRole.PATIENT else "نگہداشت کنندہ") if is_urdu else recorder_role.value.title()
        st.markdown(
            f'<div class="stat-card"><div class="stat-label">{"درج کنندہ" if is_urdu else "Active Recorder"}</div>'
            f'<div class="stat-value">{role_txt}</div>'
            f'<div class="stat-sub">{"ڈیمو فیلڈ" if is_urdu else "Demo attribution"}</div></div>',
            unsafe_allow_html=True,
        )

    days = st.radio(
        "دورانیہ منتخب کریں" if is_urdu else "View Window",
        [7, 14],
        index=1,
        horizontal=True,
        format_func=(lambda d: f"پچھلے {d} دن") if is_urdu else (lambda d: f"Last {d} Days"),
    )

    c1, c2 = st.columns(2)
    with c1:
        bp_fig = build_bp_chart(readings, days)
        if bp_fig:
            bp_fig.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC")
            st.plotly_chart(bp_fig, use_container_width=True)
        else:
            st.info("اس دورانیے میں بلڈ پریشر کا کوئی ریکارڈ نہیں۔" if is_urdu else "No BP records in this window.")
    with c2:
        glu_fig = build_glucose_chart(readings, days)
        if glu_fig:
            glu_fig.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC")
            st.plotly_chart(glu_fig, use_container_width=True)
        else:
            st.info("اس دورانیے میں بلڈ شوگر کا کوئی ریکارڈ نہیں۔" if is_urdu else "No glucose records in this window.")

    st.caption(
        "غائب دن خالی رکھے گئے ہیں — کوئی ریڈنگ فرضی طور پر شامل نہیں کی گئی۔"
        if is_urdu
        else "Missing days are left blank (never invented or interpolated)."
    )

    if readings:
        st.markdown(f'<div class="section-title">{"حالیہ ریکارڈ" if is_urdu else "Recent History"}</div>', unsafe_allow_html=True)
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
        "ریڈنگ کی قسم" if is_urdu else "Reading Type",
        [ReadingType.BP, ReadingType.GLUCOSE],
        format_func=(
            (lambda t: "بلڈ پریشر (BP)" if t == ReadingType.BP else "بلڈ شوگر (Glucose)")
            if is_urdu
            else (lambda t: "Blood Pressure (BP)" if t == ReadingType.BP else "Blood Glucose")
        ),
        horizontal=True,
    )

    if r_type == ReadingType.BP:
        with st.form("bp_form"):
            st.markdown(f"#### {'بلڈ پریشر درج کریں' if is_urdu else 'Log Blood Pressure'}")
            c1, c2 = st.columns(2)
            systolic = c1.number_input("اوپر والا نمبر (Systolic mmHg)" if is_urdu else "Systolic (mmHg)", 40, 320, 128)
            diastolic = c2.number_input("نیچے والا نمبر (Diastolic mmHg)" if is_urdu else "Diastolic (mmHg)", 20, 220, 82)
            bp_symptoms = st.multiselect(
                "ہنگامی علامات (اگر ہوں)" if is_urdu else "Emergency Symptoms (if any)",
                ["chest_pain", "shortness_of_breath", "back_pain", "numbness", "weakness", "vision_change", "difficulty_speaking"],
            )
            is_repeat = st.checkbox("یہ 1 منٹ بعد دوبارہ لی گئی ریڈنگ ہے" if is_urdu else "This is a repeat reading after 1+ minute")
            notes = st.text_input("نوٹس (اختیاری)" if is_urdu else "Optional Note")
            if st.form_submit_button("محفوظ کریں" if is_urdu else "Save BP Reading"):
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
                    st.success("✅ بلڈ پریشر محفوظ ہو گیا۔" if is_urdu else "✅ BP reading saved successfully!")
                    if res.alert_level in (AlertLevel.EMERGENCY, AlertLevel.URGENT):
                        st.error(f"**{res.alert_level.value.upper()}:** {res.message}\n\n{res.disclaimer}")
                    elif res.alert_level == AlertLevel.CAUTION:
                        st.warning(f"**CAUTION:** {res.message}\n\n{res.disclaimer}")
                except ValidationError as e:
                    st.error(str(e))
    else:
        with st.form("glu_form"):
            st.markdown(f"#### {'بلڈ شوگر درج کریں' if is_urdu else 'Log Blood Glucose'}")
            c1, c2, c3 = st.columns(3)
            g_val = c1.number_input("شوگر کی مقدار" if is_urdu else "Glucose Value", 1.0, 900.0, 115.0)
            g_unit = c2.selectbox("اکائی" if is_urdu else "Unit", [GlucoseUnit.MG_DL.value, GlucoseUnit.MMOL_L.value])
            g_ctx = c3.selectbox(
                "حالت" if is_urdu else "Context",
                list(GlucoseContext),
                format_func=lambda x: x.value.replace("_", " ").title(),
            )
            g_symptoms = st.multiselect(
                "ہنگامی علامات (اگر ہوں)" if is_urdu else "Emergency Symptoms (if any)",
                ["confusion", "seizure", "unconsciousness", "unable_to_swallow"],
            )
            notes = st.text_input("نوٹس (اختیاری)" if is_urdu else "Optional Note")
            if st.form_submit_button("محفوظ کریں" if is_urdu else "Save Glucose Reading"):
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
                    st.success("✅ بلڈ شوگر محفوظ ہو گئی۔" if is_urdu else "✅ Glucose reading saved successfully!")
                    if res.alert_level in (AlertLevel.EMERGENCY, AlertLevel.URGENT):
                        st.error(f"**{res.alert_level.value.upper()}:** {res.message}\n\n{res.disclaimer}")
                    elif res.alert_level == AlertLevel.CAUTION:
                        st.warning(f"**CAUTION:** {res.message}\n\n{res.disclaimer}")
                except ValidationError as e:
                    st.error(str(e))

# === TAB 3: MEDICATION CHECK-IN ===
with tabs[2]:
    st.markdown(f'<div class="section-title">{"ادویات کا یومیہ چیک ان" if is_urdu else "Daily Medication Check-in"}</div>', unsafe_allow_html=True)
    st.write(
        "کیا آپ نے آج اپنی تجویز کردہ دوائیاں وقت پر لیں؟"
        if is_urdu
        else "Did you take your prescribed medicines as planned today? (No drug names or doses collected in MVP.)"
    )
    with st.form("med_form"):
        status = st.radio(
            "جواب منتخب کریں" if is_urdu else "Select option",
            list(MedicationStatus),
            format_func=lambda s: s.value.replace("_", " ").title(),
            horizontal=True,
        )
        if st.form_submit_button("محفوظ کریں" if is_urdu else "Save Daily Check-in"):
            repo.save_medication_checkin(
                MedicationCheckIn(
                    patient_id=profile.patient_id,
                    checkin_date=date.today(),
                    status=status,
                    entered_by_role=recorder_role,
                )
            )
            st.success("✅ چیک ان محفوظ ہو گیا۔" if is_urdu else "✅ Medication check-in saved.")

    st.divider()
    st.markdown(f'<div class="section-title">{"ڈیمو ریمائنڈر" if is_urdu else "Demo Reminder Preference"}</div>', unsafe_allow_html=True)
    c1, c2 = st.columns([2, 1])
    with c1:
        r_time = st.text_input("وقت (HH:MM)" if is_urdu else "Preferred BP Reminder Time (HH:MM)", value="08:00")
    with c2:
        st.write("")
        st.write("")
        if st.button("محفوظ کریں" if is_urdu else "Save Demo Reminder"):
            repo.save_reminder(
                ReminderPreference(
                    patient_id=profile.patient_id,
                    reminder_type=ReminderType.BP,
                    preferred_time=r_time,
                    demo_only=True,
                )
            )
            st.info("ڈیمو ریمائنڈر محفوظ ہو گیا۔" if is_urdu else "Demo reminder saved (simulated only).")

# === TAB 4: EDUCATIONAL CHATBOT ===
with tabs[3]:
    st.markdown(
        f'<div class="section-title">{"منظور شدہ تعلیمی چیٹ بوٹ" if is_urdu else "Approved Health Education Bot"}</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "صرف عام تعلیمی سوالات پوچھیں۔ ذاتی میڈیکل ریکارڈ یا علامات یہاں درج نہ کریں۔"
        if is_urdu
        else "Ask general health-education questions only. Do not enter personal medical records."
    )

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Quick-tap starter questions
    starters = (
        ["بلڈ پریشر کیا ہے؟", "نہار منہ شوگر کیا ہے؟", "ریکارڈ کیوں رکھیں؟"]
        if is_urdu
        else ["What is blood pressure?", "What is fasting glucose?", "Why should I record my readings?"]
    )
    q_cols = st.columns(len(starters))
    selected_starter = None
    for idx, text in enumerate(starters):
        if q_cols[idx].button(text, key=f"starter_{idx}", use_container_width=True):
            selected_starter = text

    user_q = st.text_input(
        "اپنا سوال لکھیں" if is_urdu else "Ask a question",
        placeholder="مثلاً: بلڈ پریشر کیا ہے؟" if is_urdu else "e.g., What is fasting glucose?",
    )
    ask_clicked = st.button("جواب حاصل کریں" if is_urdu else "Ask Question")

    active_question = selected_starter or (user_q if ask_clicked else None)
    if active_question and active_question.strip():
        # Force Urdu reply if user typed Urdu script OR selected Urdu toggle
        reply_lang = Language.URDU if (is_urdu or contains_urdu(active_question)) else Language.ENGLISH
        resp = chatbot.answer(active_question, reply_lang)
        st.session_state.chat_history.append(
            {
                "q": active_question,
                "a": resp.answer,
                "source": resp.source_title,
                "ai": resp.used_ai,
                "status": resp.status,
            }
        )

    for item in reversed(st.session_state.chat_history):
        st.markdown(f'<div class="chat-bubble-user">{item["q"]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="chat-bubble-bot">{item["a"]}</div>', unsafe_allow_html=True)
        if item["source"]:
            mode_lbl = "Groq AI" if item["ai"] else "Approved KB"
            st.markdown(f'<div class="chat-source">📚 {item["source"]} · {mode_lbl}</div>', unsafe_allow_html=True)

# === TAB 5: PROFILE & PDF ===
with tabs[4]:
    col_p, col_pdf = st.columns([3, 2])
    with col_p:
        with st.form("profile_form"):
            st.markdown(f"#### {'مریض ڈیمو پروفائل' if is_urdu else 'Patient Demo Profile'}")
            age_band = st.selectbox(
                "عمر کا گروپ" if is_urdu else "Age Band",
                list(AgeBand),
                index=list(AgeBand).index(profile.age_band),
                format_func=lambda a: a.value,
            )
            conditions = st.selectbox(
                "موجودہ بیماریاں" if is_urdu else "Conditions",
                list(ConditionType),
                index=list(ConditionType).index(profile.conditions),
                format_func=lambda c: c.value.replace("_", " ").title(),
            )
            allergy = st.selectbox(
                "الرجی کی صورتحال" if is_urdu else "Allergy Status",
                list(AllergyStatus),
                index=list(AllergyStatus).index(profile.allergy_status),
                format_func=lambda a: a.value.replace("_", " ").title(),
            )
            consent = st.checkbox(
                "ڈیمو رضامندی: میں سمجھتا ہوں کہ یہ صرف مصنوعی ڈیٹا ہے۔"
                if is_urdu
                else "Demo Consent: I understand this uses synthetic data only.",
                value=profile.demo_consent,
            )
            if st.form_submit_button("پروفائل اپ ڈیٹ کریں" if is_urdu else "Update Profile"):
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
                    st.success("✅ پروفائل اپ ڈیٹ ہو گیا۔" if is_urdu else "✅ Profile updated.")
                except ValidationError as e:
                    st.error(str(e))

    with col_pdf:
        st.markdown(
            f"""
            <div class="stat-card">
                <div class="stat-label">{'ڈاکٹر کے لیے رپورٹ' if is_urdu else 'Doctor-Ready Report'}</div>
                <div class="stat-value">PDF Summary</div>
                <div class="stat-sub" style="color:#475569;margin-top:0.5rem;font-weight:400;">
                    {'اس میں ڈیمو آئی ڈی، عمر کا گروپ، بلڈ پریشر اور شوگر کا مکمل ریکارڈ اور ادویات چیک ان شامل ہیں۔'
                    if is_urdu
                    else 'Includes Demo ID, age band, BP & glucose history, units, context, Patient/Caregiver attribution, medication check-ins, and disclaimer.'}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.download_button(
            "📥 ڈاکٹر کے لیے PDF ڈاؤن لوڈ کریں" if is_urdu else "📥 Download Doctor-Ready PDF",
            data=generate_doctor_pdf(profile, readings, checkins, days=14),
            file_name=f"{profile.patient_id}_summary.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
