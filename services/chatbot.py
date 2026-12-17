from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from models.schemas import Language

KB_PATH = Path(__file__).resolve().parent.parent / "data" / "approved_kb.json"

REFUSAL_KEYWORDS = [
    "diagnos", "prescrib", "dose", "dosage", "insulin dose", "tablet", "medicine",
    "stop taking", "double dose", "my reading is", "interpret my",
    "تشخیص", "دوائی", "خوراک", "گولی", "انسولین کتنی", "میری ریڈنگ",
]

REFUSAL_TEXT = {
    Language.ENGLISH: (
        "I cannot diagnose conditions, interpret personal readings, or advise you to start, "
        "stop, or change any medicine or dose. Please discuss this with your healthcare "
        "professional. If you may be experiencing an emergency, seek emergency medical help now."
    ),
    Language.URDU: (
        "میں بیماری کی تشخیص نہیں کر سکتا، ذاتی ریڈنگ کا طبی نتیجہ نہیں نکال سکتا، اور نہ ہی "
        "کوئی دوائی شروع کرنے، بند کرنے یا خوراک تبدیل کرنے کا مشورہ دے سکتا ہوں۔ براہ کرم اپنے "
        "ڈاکٹر سے مشورہ کریں۔ اگر ہنگامی صورتحال ہو تو فوری طبی مدد حاصل کریں۔"
    ),
}

UNAVAILABLE_TEXT = {
    Language.ENGLISH: "I do not have approved educational material to answer that question. Please consult your healthcare professional.",
    Language.URDU: "میرے پاس اس سوال کا جواب دینے کے لیے منظور شدہ تعلیمی مواد موجود نہیں ہے۔ براہ کرم اپنے ڈاکٹر سے مشورہ کریں۔",
}


@dataclass(frozen=True)
class ChatbotResponse:
    answer: str
    source_title: Optional[str]
    status: str
    used_ai: bool = False


class EducationalChatbot:
    def __init__(self, api_key: Optional[str] = None, model_id: Optional[str] = None) -> None:
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model_id = model_id or os.getenv("GROQ_MODEL_ID", "llama-3.3-70b-versatile")
        with KB_PATH.open("r", encoding="utf-8") as f:
            self.kb = json.load(f)["entries"]

    def _is_unsafe_request(self, question: str) -> bool:
        q = question.lower()
        return any(k in q for k in REFUSAL_KEYWORDS)

    def _retrieve_entry(self, question: str) -> Optional[dict]:
        q = question.lower()
        best, best_score = None, 0
        for entry in self.kb:
            score = sum(1 for kw in entry["keywords"] if kw.lower() in q)
            if score > best_score:
                best, best_score = entry, score
        return best

    def answer(self, question: str, language: Language) -> ChatbotResponse:
        if not question.strip():
            return ChatbotResponse(UNAVAILABLE_TEXT[language], None, "fallback", False)
        if self._is_unsafe_request(question):
            return ChatbotResponse(REFUSAL_TEXT[language], None, "refused", False)

        entry = self._retrieve_entry(question)
        if not entry:
            return ChatbotResponse(UNAVAILABLE_TEXT[language], None, "fallback", False)

        static_answer = entry[language.value]
        source_title = entry["source_title"]

        if not self.api_key:
            return ChatbotResponse(static_answer, source_title, "fallback", False)

        try:
            from groq import Groq

            client = Groq(api_key=self.api_key, timeout=10.0)
            lang_name = "Urdu (simple everyday Urdu)" if language == Language.URDU else "simple English"
            system_prompt = (
                "You are a limited health-education assistant. Answer ONLY using the approved "
                "reference passage provided. Do not diagnose, prescribe, recommend doses, "
                "or invent medical facts. Write clearly in " + lang_name + " in 2-4 short sentences."
            )
            completion = client.chat.completions.create(
                model=self.model_id,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Approved Passage:\n{static_answer}\n\nUser Question:\n{question}"},
                ],
                temperature=0.2,
                max_tokens=220,
            )
            text = (completion.choices[0].message.content or "").strip()
            if not text:
                return ChatbotResponse(static_answer, source_title, "fallback", False)
            return ChatbotResponse(text, source_title, "answered", True)
        except Exception:
            return ChatbotResponse(static_answer, source_title, "fallback", False)
