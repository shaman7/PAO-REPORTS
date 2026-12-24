"""Project Detection Engine: оценка уверенности, UNKNOWN и NEEDS_REVIEW."""

from __future__ import annotations

import fnmatch
import re
from typing import Any

from pao.classifier.rules import KNOWN_PROJECT_NAMES, PROJECT_RULES, known_project_name

WORD = r"[a-zа-яё0-9]"
AUTO_HINT_MIN_CONFIDENCE = 0.6


def _compact(value: str) -> str:
    return re.sub(r"[^a-zа-яё0-9]+", "", value.lower())


def _phrase_present(phrase: str, normalized: str, compact_hay: str) -> bool:
    words = [re.escape(part) for part in re.split(r"[^a-zа-яё0-9]+", phrase.lower()) if part]
    if not words:
        return False
    pattern = r"(?<![" + WORD[1:-1] + r"])" + r"[\s._\-/]*".join(words) + r"(?![" + WORD[1:-1] + r"])"
    try:
        if re.search(pattern, normalized, re.IGNORECASE):
            return True
    except re.error:
        pass
    compact_phrase = _compact(phrase)
    return len(compact_phrase) >= 6 and compact_phrase in compact_hay


def _term_present(term: str, normalized: str) -> bool:
    term = term.lower().strip()
    if not term:
        return False
    pattern = r"(?<![" + WORD[1:-1] + r"])" + re.escape(term) + r"(?![" + WORD[1:-1] + r"])"
    return bool(re.search(pattern, normalized, re.IGNORECASE))


def _auto_project_name(hint: str) -> str | None:
    cleaned = re.sub(r"[^A-Za-zА-Яа-яЁё0-9]+", "_", hint.strip()).strip("_").upper()
    cleaned = cleaned[:40]
    if len(cleaned) < 3:
        return None
    known = known_project_name(cleaned)
    return known or cleaned


class ProjectClassifier:
    """Считает баллы по словарю; расширения не требуют правок ядра."""

    def __init__(self, rules: list[dict] | None = None) -> None:
        self.rules = [rule for rule in (rules if rules is not None else PROJECT_RULES) if rule.get("name") != "UNKNOWN"]

    def _haystacks(self, rel_path: str, name: str, texts: list[str], project_hints: list[str]) -> tuple[str, str, str]:
        raw_parts = [rel_path.replace("\\", "/"), name, " ".join(project_hints)] + [t[:16000] for t in texts[:24]]
        normalized = re.sub(r"[\s._\-/\\]+", " ", " ".join(raw_parts).lower())
        path_normalized = re.sub(r"[\s._\-/\\]+", " ", f"{rel_path} {name}".lower())
        compact_hay = _compact(" ".join([rel_path, name, " ".join(project_hints)] + [t[:8000] for t in texts[:12]]))
        return normalized, path_normalized, compact_hay

    def all_scores(self, rel_path: str, name: str, texts: list[str] | None = None,
                   libraries: list[str] | None = None, project_hints: list[str] | None = None) -> list[dict[str, Any]]:
        texts = texts or []
        libraries_set = {lib.lower() for lib in (libraries or [])}
        hints = project_hints or []
        normalized, path_normalized, compact_hay = self._haystacks(rel_path, name, texts, hints)
        lower_path = path_normalized
        results: list[dict[str, Any]] = []
        for rule in self.rules:
            score = 0
            evidence: list[str] = []
            for phrase in rule.get("strong", []):
                if _phrase_present(phrase, normalized, compact_hay):
                    score += 8
                    evidence.append(f"признак «{phrase}» (+8)")
            for term, weight in rule.get("terms", {}).items():
                if _term_present(term, normalized):
                    score += int(weight)
                    evidence.append(f"токен «{term}» (+{weight})")
            for phrase in rule.get("content", []):
                if _phrase_present(phrase, normalized, compact_hay):
                    score += 2
                    evidence.append(f"контекст «{phrase}» (+2)")
            for combo in rule.get("combos", []):
                if all(_term_present(term, normalized) or _phrase_present(term, normalized, compact_hay) for term in combo):
                    score += 3
                    evidence.append(f"сочетание {', '.join(combo)} (+3)")
            for lib in rule.get("libraries", []):
                if lib.lower() in libraries_set:
                    score += 1
                    evidence.append(f"библиотека «{lib}» (+1)")
            for pattern in rule.get("patterns", []):
                if fnmatch.fnmatch(lower_path, pattern):
                    score += 2
                    evidence.append(f"шаблон пути «{pattern}» (+2)")
            if score > 0:
                results.append({"project": rule["name"], "score": score, "evidence": evidence})
        results.sort(key=lambda item: (-item["score"], item["project"]))
        return results

    @staticmethod
    def _confidence(top: int, second: int) -> float:
        return round(top / (top + second * 0.75 + 2.0), 3)

    def classify(self, rel_path: str, name: str, texts: list[str] | None = None,
                 libraries: list[str] | None = None, project_hints: list[str] | None = None,
                 manual_override: str | None = None) -> dict[str, Any]:
        if manual_override:
            return {
                "project": manual_override, "confidence": 1.0, "needs_review": False,
                "source": "manual", "evidence": ["Принадлежность установлена вручную; исправление сохранено."],
                "scores": [{"project": manual_override, "score": 999, "evidence": ["manual override"]}],
            }
        scores = self.all_scores(rel_path, name, texts, libraries, project_hints)
        top = scores[0] if scores else None
        second_score = scores[1]["score"] if len(scores) > 1 else 0
        if top and top["score"] >= 3:
            confidence = self._confidence(top["score"], second_score)
            margin = top["score"] - second_score
            needs_review = confidence < 0.68 or margin < 3 or top["score"] < 6 or len(scores) > 1 and scores[1]["score"] >= top["score"] * 0.75
            evidence = top["evidence"][:8]
            if needs_review:
                reason = "низкая уверенность" if confidence < 0.68 else "близкие конкурирующие признаки" if margin < 3 else "недостаточно признаков"
                evidence.append(f"Требуется проверка: {reason}.")
            return {
                "project": top["project"], "confidence": confidence, "needs_review": needs_review,
                "source": "automatic", "evidence": evidence, "scores": scores[:6],
            }
        # Автоподсказка из package.json/README/platformio — только если известные правила не сработали.
        for hint in project_hints or []:
            auto_name = _auto_project_name(hint)
            if auto_name:
                return {
                    "project": auto_name, "confidence": 0.55, "needs_review": True, "source": "auto_hint",
                    "evidence": [f"Проект «{hint}» предложен по метаданным (package.json / README / platformio.ini)."], "scores": scores[:6],
                }
        return {
            "project": "UNKNOWN", "confidence": 0.0, "needs_review": True, "source": "automatic",
            "evidence": ["Надёжных признаков известных проектов не найдено."], "scores": scores[:6],
        }

    def detect_projects(self, rel_path: str, name: str, texts: list[str] | None = None,
                        libraries: list[str] | None = None, project_hints: list[str] | None = None) -> list[str]:
        """Ищет несколько проектов внутри одного архива/набора."""
        scores = self.all_scores(rel_path, name, texts, libraries, project_hints)
        found = [item["project"] for item in scores if item["score"] >= 4][:6]
        if not found:
            for hint in project_hints or []:
                auto_name = _auto_project_name(hint)
                if auto_name:
                    found.append(auto_name)
                    break
        return found

    @staticmethod
    def valid_project_value(project: str) -> bool:
        return project == "UNKNOWN" or project in KNOWN_PROJECT_NAMES or bool(re.fullmatch(r"[A-ZА-ЯЁ0-9][A-ZА-ЯЁ0-9_\- ]{1,39}", project))
