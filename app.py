from __future__ import annotations

from datetime import date, datetime, timezone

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

st.set_page_config(page_title="Urdu Chronic-Care Companion", layout="wide")

repo = DemoRepository()
safety_engine = SafetyEngine()
profile = seed_if_empty(repo)

groq_key = st.secrets.get("GROQ_API_KEY", None) if hasattr(st, "secrets") else None
groq_model = st.secrets.get("GROQ_MODEL_ID", "llama-3.3-70b-versatile") if hasattr(st, "secrets") else "llama-3.3-70b-versatile"
chatbot = EducationalChatbot(api_key=groq_key, model_id=groq_model)

lang_choice = st.sidebar.radio(
    "زبان منتخب کریں / Language",
    options=[Language.URDU, Language.ENGLISH],
    format_func=lambda x: "اردو (Urdu)" if x == Language.URDU else "English",
    index=0 if profile.preferred_language == Language.URDU else 1,
)
is_urdu = lang_choice == Language.URDU

if is_urdu:
    st.markdown("<style>.stApp { direction: rtl; text-align: right; }</style>", unsafe_allow_html=True)

st.title("اردو کرونک کیئر کمپینین" if is_urdu else "Urdu Chronic-Care Companion")
st.warning(
    "یہ صرف ایک ڈیمو (مصنوعی ڈیٹا) ایپ ہے، طبی تشخیص یا علاج کا متبادل نہیں۔"
    if is_urdu
    else "DEMO ONLY (synthetic data). This app organizes health records and explains approved education; it does NOT diagnose or replace a doctor."
)

recorder_role = st.sidebar.selectbox(
    "ریڈنگ کون درج کر رہا ہے؟ / Who is entering this reading?",
    options=[RecorderRole.PATIENT, RecorderRole.CAREGIVER],
    format_func=lambda r: "مریض / Patient" if r == RecorderRole.PATIENT else "نگہداشت کنندہ / Caregiver",
)

tabs = st.tabs([
    "ڈیش بورڈ / Dashboard",
    "ریڈنگ درج کریں / Log Reading",
    "ادویات چیک ان / Meds Check-in",
    "تعلیمی چیٹ بوٹ / Education Bot",
    "پروفائل اور رپورٹ / Profile & PDF",
])

readings = repo.get_readings(profile.patient_id)
checkins = repo.get_medication_checkins(profile.patient_id)

with tabs[0]:
    days = st.radio("دورانیہ / View Window", [7, 14], index=1, horizontal=True)
    c1, c2 = st.columns(2)
    with c1:
        bp_fig = build_bp_chart(readings, days)
        if bp_fig:
            st.plotly_chart(bp_fig, use_container_width=True)
        else:
            st.info("No BP records in this window.")
    with c2:
        glu_fig = build_glucose_chart(readings, days)
        if glu_fig:
            st.plotly_chart(glu_fig, use_container_width=True)
        else:
            st.info("No glucose records in this window.")

with tabs[1]:
    r_type = st.radio(
        "ریڈنگ کی قسم / Reading Type",
        [ReadingType.BP, ReadingType.GLUCOSE],
        format_func=lambda t: "بلڈ پریشر (BP)" if t == ReadingType.BP else "بلڈ شوگر (Glucose)",
        horizontal=True,
    )
    if r_type == ReadingType.BP:
        with st.form("bp_form"):
            c1, c2 = st.columns(2)
            systolic = c1.number_input("Systolic (mmHg)", 40, 320, 128)
            diastolic = c2.number_input("Diastolic (mmHg)", 20, 220, 82)
            bp_symptoms = st.multiselect(
                "ہنگامی علامات (اگر ہوں) / Emergency Symptoms",
                ["chest_pain", "shortness_of_breath", "back_pain", "numbness", "weakness", "vision_change", "difficulty_speaking"],
            )
            is_repeat = st.checkbox("یہ دوبارہ لی گئی ریڈنگ ہے / Repeat reading after 1+ minute")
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
                    st.success("BP reading saved.")
                    if res.alert_level in (AlertLevel.EMERGENCY, AlertLevel.URGENT):
                        st.error(f"{res.alert_level.value.upper()}: {res.message}\n\n{res.disclaimer}")
                    elif res.alert_level == AlertLevel.CAUTION:
                        st.warning(f"CAUTION: {res.message}\n\n{res.disclaimer}")
                except ValidationError as e:
                    st.error(str(e))
    else:
        with st.form("glu_form"):
            c1, c2, c3 = st.columns(3)
            g_val = c1.number_input("Glucose Value", 1.0, 900.0, 115.0)
            g_unit = c2.selectbox("Unit", [GlucoseUnit.MG_DL.value, GlucoseUnit.MMOL_L.value])
            g_ctx = c3.selectbox(
                "Context",
                list(GlucoseContext),
                format_func=lambda x: x.value.replace("_", " ").title(),
            )
            g_symptoms = st.multiselect(
                "ہنگامی علامات (اگر ہوں) / Emergency Symptoms",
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
                    st.success("Glucose reading saved.")
                    if res.alert_level in (AlertLevel.EMERGENCY, AlertLevel.URGENT):
                        st.error(f"{res.alert_level.value.upper()}: {res.message}\n\n{res.disclaimer}")
                    elif res.alert_level == AlertLevel.CAUTION:
                        st.warning(f"CAUTION: {res.message}\n\n{res.disclaimer}")
                except ValidationError as e:
                    st.error(str(e))

with tabs[2]:
    st.subheader("Did you take your prescribed medicines as planned today?")
    with st.form("med_form"):
        status = st.radio(
            "Select option",
            list(MedicationStatus),
            format_func=lambda s: s.value.replace("_", " ").title(),
            horizontal=True,
        )
        if st.form_submit_button("Save Daily Check-in"):
            repo.save_medication_checkin(
                MedicationCheckIn(
                    patient_id=profile.patient_id,
                    checkin_date=date.today(),
                    status=status,
                    entered_by_role=recorder_role,
                )
            )
            st.success("Medication check-in saved.")
    st.divider()
    r_time = st.text_input("Demo Reminder Time (HH:MM)", value="08:00")
    if st.button("Save Demo Reminder"):
        repo.save_reminder(
            ReminderPreference(
                patient_id=profile.patient_id,
                reminder_type=ReminderType.BP,
                preferred_time=r_time,
                demo_only=True,
            )
        )
        st.info("Demo reminder saved (simulated only).")

with tabs[3]:
    user_q = st.text_input("سوال لکھیں / Ask a question (e.g., What is blood pressure?)")
    if st.button("جواب حاصل کریں / Ask"):
        resp = chatbot.answer(user_q, lang_choice)
        if resp.status == "refused":
            st.warning(resp.answer)
        else:
            st.info(resp.answer)
        if resp.source_title:
            st.caption(f"Source: {resp.source_title} | AI used: {resp.used_ai}")

with tabs[4]:
    with st.form("profile_form"):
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
        consent = st.checkbox("Demo Consent: Synthetic data only.", value=profile.demo_consent)
        if st.form_submit_button("Update Profile"):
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
                st.success("Profile updated.")
            except ValidationError as e:
                st.error(str(e))
    st.divider()
    st.download_button(
        "ڈاکٹر کے لیے PDF ڈاؤن لوڈ کریں / Download Doctor-Ready PDF",
        data=generate_doctor_pdf(profile, readings, checkins, days=14),
        file_name=f"{profile.patient_id}_summary.pdf",
        mime="application/pdf",
    )
