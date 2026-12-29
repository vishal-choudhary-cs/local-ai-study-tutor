"""
Module 4: Local LLM / Offline Quiz & Grading Engine (tutor.py)

Supports a local Ollama server (http://localhost:11434) using Python's
standard library urllib (zero pip dependencies), with an automatic offline
heuristic fallback so the tutor always runs reliably even without Ollama.
"""

from dataclasses import dataclass
import json
import urllib.error
import urllib.request

from store import tokenize


@dataclass
class GradeResult:
    quality: int  # 0 to 5 (SM-2 scale)
    feedback: str
    backend: str  # "ollama" or "offline-heuristic"


class LocalTutor:
    def __init__(self, ollama_model: str = "llama3.2", ollama_url: str = "http://localhost:11434"):
        self.ollama_model = ollama_model
        self.ollama_url = ollama_url.rstrip("/")

    def _call_ollama(self, prompt: str, timeout: float = 8.0) -> str | None:
        payload = json.dumps(
            {"model": self.ollama_model, "prompt": prompt, "stream": False}
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.ollama_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return (data.get("response") or "").strip()
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            return None

    def generate_question(self, topic: str, subtopic: str, content: str, use_llm: bool = True) -> str:
        """Generate a focused study question from a topic chunk."""
        if use_llm:
            prompt = (
                "You are a concise university computer science tutor.\n"
                f"Topic: {topic} > {subtopic}\n"
                f"Notes:\n{content}\n\n"
                "Write ONE clear exam-style question testing understanding of these notes. "
                "Return only the question."
            )
            llm_q = self._call_ollama(prompt)
            if llm_q:
                return llm_q

        # Deterministic offline fallback
        return (
            f"Explain the core concept and key details of '{subtopic}' "
            f"(under {topic}) in your own words."
        )

    def grade_answer(
        self,
        question: str,
        reference_content: str,
        user_answer: str,
        use_llm: bool = True,
    ) -> GradeResult:
        """Grade the student's answer on the SM-2 0-5 scale with feedback."""
        cleaned = user_answer.strip()
        if not cleaned:
            return GradeResult(0, "No answer provided. Review the notes and try again.", "offline-heuristic")

        if use_llm:
            prompt = (
                "Grade this student's answer on a 0-5 integer scale "
                "(0=blank/wrong, 3=partially correct, 5=complete and accurate).\n"
                f"Question: {question}\n"
                f"Reference Notes: {reference_content}\n"
                f"Student Answer: {cleaned}\n\n"
                'Respond strictly as JSON: {"quality": <0-5>, "feedback": "<1-2 concise sentences>"}'
            )
            raw = self._call_ollama(prompt)
            if raw:
                try:
                    start = raw.find("{")
                    end = raw.rfind("}") + 1
                    parsed = json.loads(raw[start:end])
                    quality = max(0, min(5, int(parsed["quality"])))
                    feedback = str(parsed.get("feedback", "")).strip() or "Graded by local LLM."
                    return GradeResult(quality, feedback, "ollama")
                except (ValueError, KeyError, json.JSONDecodeError):
                    pass

        # Offline keyword-coverage grader
        ref_tokens = set(tokenize(reference_content))
        ans_tokens = set(tokenize(cleaned))
        if not ref_tokens:
            return GradeResult(3, "Answer recorded.", "offline-heuristic")

        overlap = ref_tokens & ans_tokens
        ratio = len(overlap) / max(1, min(len(ref_tokens), 12))

        if ratio >= 0.65:
            quality = 5
            fb = f"Strong recall! Covered key concepts ({', '.join(sorted(list(overlap))[:5])})."
        elif ratio >= 0.45:
            quality = 4
            fb = f"Good answer. Covered: {', '.join(sorted(list(overlap))[:4])}."
        elif ratio >= 0.25:
            quality = 3
            fb = "Partially correct, but missing several key terms from your notes."
        elif ratio > 0.0:
            quality = 2
            fb = "Incomplete recall. Re-read the reference notes before the next review."
        else:
            quality = 1
            fb = "Off-topic or missing core concepts. Scheduled for immediate re-review."

        return GradeResult(quality, fb, "offline-heuristic")
