from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


class Language(str, Enum):
    URDU = "ur"
    ENGLISH = "en"


class AgeBand(str, Enum):
    AGE_35_44 = "35-44"
    AGE_45_54 = "45-54"
    AGE_55_64 = "55-64"
    AGE_65_PLUS = "65+"


class ConditionType(str, Enum):
    DIABETES = "diabetes"
    HYPERTENSION = "hypertension"
    BOTH = "both"
    DEMO_UNKNOWN = "demo_unknown"


class AllergyStatus(str, Enum):
    NO_KNOWN = "no_known_allergies"
    KNOWN = "known_allergy"
    UNKNOWN = "unknown"


class RecorderRole(str, Enum):
    PATIENT = "patient"
    CAREGIVER = "caregiver"


class ReadingType(str, Enum):
    BP = "bp"
    GLUCOSE = "glucose"


class GlucoseUnit(str, Enum):
    MG_DL = "mg/dL"
    MMOL_L = "mmol/L"


class GlucoseContext(str, Enum):
    FASTING = "fasting"
    BEFORE_MEAL = "before_meal"
    AFTER_MEAL = "after_meal"
    BEDTIME = "bedtime"
    OTHER_UNKNOWN = "other_unknown"


class MedicationStatus(str, Enum):
    YES = "yes"
    NO = "no"
    NOT_SURE = "not_sure"
    NOT_APPLICABLE = "not_applicable"


class AlertLevel(str, Enum):
    NONE = "none"
    CAUTION = "caution"
    URGENT = "urgent"
    EMERGENCY = "emergency"


class ReminderType(str, Enum):
    BP = "bp"
    GLUCOSE = "glucose"
    MEDICATION = "medication"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


class PatientProfile(BaseModel):
    patient_id: str = Field(default_factory=lambda: generate_id("DEMO"))
    age_band: AgeBand
    conditions: ConditionType = ConditionType.DEMO_UNKNOWN
    preferred_language: Language = Language.URDU
    allergy_status: AllergyStatus = AllergyStatus.UNKNOWN
    allergy_details: Optional[str] = Field(default=None, max_length=200)
    demo_consent: bool = False
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("demo_consent")
    @classmethod
    def require_demo_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Demo consent must be accepted before proceeding.")
        return v


class ReadingRecord(BaseModel):
    reading_id: str = Field(default_factory=lambda: generate_id("RDG"))
    patient_id: str
    reading_type: ReadingType
    systolic: Optional[int] = Field(default=None, ge=40, le=320)
    diastolic: Optional[int] = Field(default=None, ge=20, le=220)
    glucose_value: Optional[float] = Field(default=None, gt=0, le=1000)
    glucose_context: Optional[GlucoseContext] = None
    unit: str
    measured_at: datetime
    entered_at: datetime = Field(default_factory=utc_now)
    entered_by_role: RecorderRole
    symptoms: List[str] = Field(default_factory=list)
    notes: Optional[str] = Field(default=None, max_length=300)
    linked_reading_id: Optional[str] = None

    @model_validator(mode="after")
    def validate_reading_fields(self) -> "ReadingRecord":
        if self.reading_type == ReadingType.BP:
            if self.systolic is None or self.diastolic is None:
                raise ValueError("Both systolic and diastolic values are required for blood pressure.")
            if self.unit != "mmHg":
                raise ValueError("Blood pressure unit must be 'mmHg'.")
            if self.systolic <= self.diastolic:
                raise ValueError("Systolic pressure must be greater than diastolic pressure.")
        elif self.reading_type == ReadingType.GLUCOSE:
            if self.glucose_value is None:
                raise ValueError("Glucose value is required.")
            if self.unit not in {GlucoseUnit.MG_DL.value, GlucoseUnit.MMOL_L.value}:
                raise ValueError("Glucose unit must be 'mg/dL' or 'mmol/L'.")
            if self.glucose_context is None:
                raise ValueError("Glucose measurement context is required.")
            if self.unit == GlucoseUnit.MMOL_L.value and self.glucose_value > 60:
                raise ValueError("Value looks too high for mmol/L. Did you mean mg/dL?")
        return self


class ReadingRevision(BaseModel):
    revision_id: str = Field(default_factory=lambda: generate_id("REV"))
    reading_id: str
    old_value_json: str
    new_value_json: str
    changed_by_role: RecorderRole
    changed_at: datetime = Field(default_factory=utc_now)
    reason: Optional[str] = Field(default=None, max_length=200)


class MedicationCheckIn(BaseModel):
    checkin_id: str = Field(default_factory=lambda: generate_id("MED"))
    patient_id: str
    checkin_date: date
    status: MedicationStatus
    entered_by_role: RecorderRole
    entered_at: datetime = Field(default_factory=utc_now)


class ReminderPreference(BaseModel):
    reminder_id: str = Field(default_factory=lambda: generate_id("REM"))
    patient_id: str
    reminder_type: ReminderType
    preferred_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    enabled: bool = True
    demo_only: bool = True


class SafetyEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: generate_id("SAF"))
    reading_id: str
    rule_id: str
    rule_version: str
    alert_level: AlertLevel
    message_version: str
    created_at: datetime = Field(default_factory=utc_now)
