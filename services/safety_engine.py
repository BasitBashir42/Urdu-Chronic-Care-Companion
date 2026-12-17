from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from models.schemas import (
    AlertLevel,
    GlucoseUnit,
    Language,
    ReadingRecord,
    ReadingType,
    SafetyEvent,
)

DEFAULT_RULES_PATH = Path(__file__).resolve().parent.parent / "config" / "safety_rules.json"


@dataclass(frozen=True)
class SafetyEvaluationResult:
    alert_level: AlertLevel
    rule_id: Optional[str]
    message: str
    disclaimer: str
    requires_repeat_bp: bool = False
    safety_event: Optional[SafetyEvent] = None


class SafetyEngine:
    def __init__(self, rules_path: Path = DEFAULT_RULES_PATH) -> None:
        with rules_path.open("r", encoding="utf-8") as f:
            self.config = json.load(f)
        meta = self.config["metadata"]
        self.rule_version: str = meta["rule_version"]
        self.message_version: str = meta["message_version"]

    def normalize_glucose_to_mgdl(self, value: float, unit: str) -> float:
        if unit == GlucoseUnit.MG_DL.value:
            return value
        if unit == GlucoseUnit.MMOL_L.value:
            factor = float(self.config["glucose_rules"]["conversion_factor_mmol_to_mgdl"])
            return round(value * factor, 2)
        raise ValueError(f"Unsupported glucose unit: {unit}")

    def _msg(self, key: str, lang: Language) -> str:
        return self.config["messages"][key][lang.value]

    def _build_result(
        self,
        reading: ReadingRecord,
        alert_level: AlertLevel,
        rule_id: str,
        lang: Language,
        requires_repeat_bp: bool = False,
    ) -> SafetyEvaluationResult:
        event = SafetyEvent(
            reading_id=reading.reading_id,
            rule_id=rule_id,
            rule_version=self.rule_version,
            alert_level=alert_level,
            message_version=self.message_version,
        )
        return SafetyEvaluationResult(
            alert_level=alert_level,
            rule_id=rule_id,
            message=self._msg(rule_id, lang),
            disclaimer=self._msg("not_a_diagnosis_note", lang),
            requires_repeat_bp=requires_repeat_bp,
            safety_event=event,
        )

    def evaluate(
        self,
        reading: ReadingRecord,
        language: Language = Language.ENGLISH,
        is_repeat_high_bp: bool = False,
    ) -> SafetyEvaluationResult:
        if reading.reading_type == ReadingType.GLUCOSE:
            return self._evaluate_glucose(reading, language)
        return self._evaluate_bp(reading, language, is_repeat_high_bp)

    def _evaluate_glucose(self, reading: ReadingRecord, lang: Language) -> SafetyEvaluationResult:
        g_rules = self.config["glucose_rules"]
        if set(reading.symptoms) & set(g_rules["emergency_symptoms"]):
            return self._build_result(reading, AlertLevel.EMERGENCY, "GLU_EMERGENCY_SYMPTOMS", lang)

        mgdl = self.normalize_glucose_to_mgdl(reading.glucose_value, reading.unit)
        if mgdl < float(g_rules["very_low_urgent_mgdl"]):
            return self._build_result(reading, AlertLevel.URGENT, "GLU_VERY_LOW", lang)
        if mgdl < float(g_rules["low_caution_upper_mgdl"]):
            return self._build_result(reading, AlertLevel.CAUTION, "GLU_LOW_CAUTION", lang)

        return SafetyEvaluationResult(AlertLevel.NONE, None, "", self._msg("not_a_diagnosis_note", lang))

    def _evaluate_bp(self, reading: ReadingRecord, lang: Language, is_repeat_high_bp: bool) -> SafetyEvaluationResult:
        bp_rules = self.config["bp_rules"]
        if set(reading.symptoms) & set(bp_rules["emergency_symptoms"]):
            return self._build_result(reading, AlertLevel.EMERGENCY, "BP_EMERGENCY_SYMPTOMS", lang)

        if reading.systolic > int(bp_rules["high_systolic_threshold"]) or reading.diastolic > int(bp_rules["high_diastolic_threshold"]):
            if is_repeat_high_bp:
                return self._build_result(reading, AlertLevel.URGENT, "BP_HIGH_PERSISTENT", lang)
            return self._build_result(reading, AlertLevel.CAUTION, "BP_HIGH_REPEAT", lang, requires_repeat_bp=True)

        return SafetyEvaluationResult(AlertLevel.NONE, None, "", self._msg("not_a_diagnosis_note", lang))
