from __future__ import annotations

from datetime import datetime, timedelta, timezone

from models.schemas import (
    AgeBand,
    AllergyStatus,
    ConditionType,
    GlucoseContext,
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
from storage.repository import DemoRepository


def seed_if_empty(repo: DemoRepository) -> PatientProfile:
    existing = repo.get_latest_profile()
    if existing:
        return existing

    profile = PatientProfile(
        patient_id="DEMO_PK_001",
        age_band=AgeBand.AGE_55_64,
        conditions=ConditionType.BOTH,
        preferred_language=Language.URDU,
        allergy_status=AllergyStatus.NO_KNOWN,
        demo_consent=True,
    )
    repo.save_profile(profile)
    now = datetime.now(timezone.utc)

    bp_samples = [
        (13, 134, 84, RecorderRole.PATIENT, "Morning seated"),
        (12, 138, 86, RecorderRole.CAREGIVER, "Checked by son"),
        (11, 132, 82, RecorderRole.PATIENT, None),
        (10, 142, 88, RecorderRole.PATIENT, "After walk"),
        (8, 136, 84, RecorderRole.CAREGIVER, None),
        (7, 130, 80, RecorderRole.PATIENT, None),
        (5, 140, 88, RecorderRole.PATIENT, "Felt slightly tired"),
        (4, 135, 85, RecorderRole.CAREGIVER, None),
        (2, 129, 81, RecorderRole.PATIENT, None),
        (1, 133, 83, RecorderRole.PATIENT, "Morning check"),
    ]
    for days_ago, sys_v, dia_v, role, note in bp_samples:
        repo.add_reading(
            ReadingRecord(
                patient_id=profile.patient_id,
                reading_type=ReadingType.BP,
                systolic=sys_v,
                diastolic=dia_v,
                unit="mmHg",
                measured_at=now - timedelta(days=days_ago, hours=2),
                entered_by_role=role,
                notes=note,
            )
        )

    glu_samples = [
        (13, 118.0, GlucoseContext.FASTING, RecorderRole.PATIENT, None),
        (12, 148.0, GlucoseContext.AFTER_MEAL, RecorderRole.CAREGIVER, "2 hrs after lunch"),
        (10, 112.0, GlucoseContext.FASTING, RecorderRole.PATIENT, None),
        (8, 155.0, GlucoseContext.AFTER_MEAL, RecorderRole.PATIENT, None),
        (7, 108.0, GlucoseContext.FASTING, RecorderRole.CAREGIVER, None),
        (5, 126.0, GlucoseContext.BEFORE_MEAL, RecorderRole.PATIENT, None),
        (4, 142.0, GlucoseContext.AFTER_MEAL, RecorderRole.CAREGIVER, None),
        (2, 115.0, GlucoseContext.FASTING, RecorderRole.PATIENT, None),
        (1, 122.0, GlucoseContext.BEDTIME, RecorderRole.PATIENT, None),
    ]
    for days_ago, val, ctx, role, note in glu_samples:
        repo.add_reading(
            ReadingRecord(
                patient_id=profile.patient_id,
                reading_type=ReadingType.GLUCOSE,
                glucose_value=val,
                unit="mg/dL",
                glucose_context=ctx,
                measured_at=now - timedelta(days=days_ago, hours=1),
                entered_by_role=role,
                notes=note,
            )
        )

    for days_ago, status in [(1, MedicationStatus.YES), (2, MedicationStatus.YES), (4, MedicationStatus.NOT_SURE)]:
        repo.save_medication_checkin(
            MedicationCheckIn(
                patient_id=profile.patient_id,
                checkin_date=(now - timedelta(days=days_ago)).date(),
                status=status,
                entered_by_role=RecorderRole.PATIENT,
            )
        )

    repo.save_reminder(
        ReminderPreference(
            patient_id=profile.patient_id,
            reminder_type=ReminderType.BP,
            preferred_time="08:00",
            enabled=True,
            demo_only=True,
        )
    )
    return profile
