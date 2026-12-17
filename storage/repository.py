from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from models.schemas import (
    AgeBand,
    AlertLevel,
    AllergyStatus,
    ConditionType,
    GlucoseContext,
    Language,
    MedicationCheckIn,
    MedicationStatus,
    PatientProfile,
    ReadingRecord,
    ReadingRevision,
    ReadingType,
    RecorderRole,
    ReminderPreference,
    ReminderType,
    SafetyEvent,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "demo_data.db"


class DemoRepository:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS patient_profiles (
                    patient_id TEXT PRIMARY KEY,
                    age_band TEXT NOT NULL,
                    conditions TEXT NOT NULL,
                    preferred_language TEXT NOT NULL,
                    allergy_status TEXT NOT NULL,
                    allergy_details TEXT,
                    demo_consent INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS readings (
                    reading_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    reading_type TEXT NOT NULL,
                    systolic INTEGER,
                    diastolic INTEGER,
                    glucose_value REAL,
                    glucose_context TEXT,
                    unit TEXT NOT NULL,
                    measured_at TEXT NOT NULL,
                    entered_at TEXT NOT NULL,
                    entered_by_role TEXT NOT NULL,
                    symptoms_json TEXT NOT NULL,
                    notes TEXT,
                    linked_reading_id TEXT
                );
                CREATE TABLE IF NOT EXISTS reading_revisions (
                    revision_id TEXT PRIMARY KEY,
                    reading_id TEXT NOT NULL,
                    old_value_json TEXT NOT NULL,
                    new_value_json TEXT NOT NULL,
                    changed_by_role TEXT NOT NULL,
                    changed_at TEXT NOT NULL,
                    reason TEXT
                );
                CREATE TABLE IF NOT EXISTS medication_checkins (
                    checkin_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    checkin_date TEXT NOT NULL,
                    status TEXT NOT NULL,
                    entered_by_role TEXT NOT NULL,
                    entered_at TEXT NOT NULL,
                    UNIQUE(patient_id, checkin_date)
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    reminder_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    reminder_type TEXT NOT NULL,
                    preferred_time TEXT NOT NULL,
                    enabled INTEGER NOT NULL,
                    demo_only INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS safety_events (
                    event_id TEXT PRIMARY KEY,
                    reading_id TEXT NOT NULL,
                    rule_id TEXT NOT NULL,
                    rule_version TEXT NOT NULL,
                    alert_level TEXT NOT NULL,
                    message_version TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def save_profile(self, profile: PatientProfile) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO patient_profiles
                (patient_id, age_band, conditions, preferred_language, allergy_status,
                 allergy_details, demo_consent, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile.patient_id,
                    profile.age_band.value,
                    profile.conditions.value,
                    profile.preferred_language.value,
                    profile.allergy_status.value,
                    profile.allergy_details,
                    int(profile.demo_consent),
                    profile.created_at.isoformat(),
                ),
            )

    def get_latest_profile(self) -> Optional[PatientProfile]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM patient_profiles ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
        if not row:
            return None
        return PatientProfile(
            patient_id=row["patient_id"],
            age_band=AgeBand(row["age_band"]),
            conditions=ConditionType(row["conditions"]),
            preferred_language=Language(row["preferred_language"]),
            allergy_status=AllergyStatus(row["allergy_status"]),
            allergy_details=row["allergy_details"],
            demo_consent=bool(row["demo_consent"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def add_reading(self, reading: ReadingRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO readings
                (reading_id, patient_id, reading_type, systolic, diastolic, glucose_value,
                 glucose_context, unit, measured_at, entered_at, entered_by_role,
                 symptoms_json, notes, linked_reading_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reading.reading_id,
                    reading.patient_id,
                    reading.reading_type.value,
                    reading.systolic,
                    reading.diastolic,
                    reading.glucose_value,
                    reading.glucose_context.value if reading.glucose_context else None,
                    reading.unit,
                    reading.measured_at.isoformat(),
                    reading.entered_at.isoformat(),
                    reading.entered_by_role.value,
                    json.dumps(reading.symptoms),
                    reading.notes,
                    reading.linked_reading_id,
                ),
            )

    def get_readings(self, patient_id: str) -> List[ReadingRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM readings WHERE patient_id=? ORDER BY measured_at ASC",
                (patient_id,),
            ).fetchall()
        return [
            ReadingRecord(
                reading_id=r["reading_id"],
                patient_id=r["patient_id"],
                reading_type=ReadingType(r["reading_type"]),
                systolic=r["systolic"],
                diastolic=r["diastolic"],
                glucose_value=r["glucose_value"],
                glucose_context=GlucoseContext(r["glucose_context"]) if r["glucose_context"] else None,
                unit=r["unit"],
                measured_at=datetime.fromisoformat(r["measured_at"]),
                entered_at=datetime.fromisoformat(r["entered_at"]),
                entered_by_role=RecorderRole(r["entered_by_role"]),
                symptoms=json.loads(r["symptoms_json"]),
                notes=r["notes"],
                linked_reading_id=r["linked_reading_id"],
            )
            for r in rows
        ]

    def save_medication_checkin(self, checkin: MedicationCheckIn) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO medication_checkins
                (checkin_id, patient_id, checkin_date, status, entered_by_role, entered_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(patient_id, checkin_date) DO UPDATE SET
                    status=excluded.status,
                    entered_by_role=excluded.entered_by_role,
                    entered_at=excluded.entered_at
                """,
                (
                    checkin.checkin_id,
                    checkin.patient_id,
                    checkin.checkin_date.isoformat(),
                    checkin.status.value,
                    checkin.entered_by_role.value,
                    checkin.entered_at.isoformat(),
                ),
            )

    def get_medication_checkins(self, patient_id: str) -> List[MedicationCheckIn]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM medication_checkins WHERE patient_id=? ORDER BY checkin_date ASC",
                (patient_id,),
            ).fetchall()
        return [
            MedicationCheckIn(
                checkin_id=r["checkin_id"],
                patient_id=r["patient_id"],
                checkin_date=date.fromisoformat(r["checkin_date"]),
                status=MedicationStatus(r["status"]),
                entered_by_role=RecorderRole(r["entered_by_role"]),
                entered_at=datetime.fromisoformat(r["entered_at"]),
            )
            for r in rows
        ]

    def save_reminder(self, reminder: ReminderPreference) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO reminders
                (reminder_id, patient_id, reminder_type, preferred_time, enabled, demo_only)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    reminder.reminder_id,
                    reminder.patient_id,
                    reminder.reminder_type.value,
                    reminder.preferred_time,
                    int(reminder.enabled),
                    int(reminder.demo_only),
                ),
            )

    def log_safety_event(self, event: SafetyEvent) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO safety_events
                (event_id, reading_id, rule_id, rule_version, alert_level, message_version, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.reading_id,
                    event.rule_id,
                    event.rule_version,
                    event.alert_level.value,
                    event.message_version,
                    event.created_at.isoformat(),
                ),
            )
