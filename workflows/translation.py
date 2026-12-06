"""German rendering layer for FHIR CarePlan drafts.

Only human-readable display fields are translated. Codes, resource IDs, references,
source evidence payloads, and citations remain byte-for-byte unchanged.
"""
from __future__ import annotations

from copy import deepcopy
import json
import re


SYSTEM = (
    "Translate clinical display text into clear German. Preserve clinical meaning, "
    "negation, uncertainty, units, abbreviations, and source citation markers exactly. "
    "Do not add explanations or facts. Return JSON with a translations object whose "
    "keys exactly match the provided keys and whose values are translated strings."
)


def _fields(careplan: dict) -> dict[str, str]:
    fields: dict[str, str] = {}
    if isinstance(careplan.get("title"), str):
        fields["title"] = careplan["title"]
    for i, note in enumerate(careplan.get("note", [])):
        if isinstance(note.get("text"), str):
            fields[f"note.{i}.text"] = note["text"]
    for i, activity in enumerate(careplan.get("activity", [])):
        detail = activity.get("detail", {})
        code = detail.get("code", {})
        if isinstance(code.get("text"), str):
            fields[f"activity.{i}.detail.code.text"] = code["text"]
        if isinstance(detail.get("description"), str):
            fields[f"activity.{i}.detail.description"] = detail["description"]
        for j, coding in enumerate(code.get("coding", [])):
            if isinstance(coding.get("display"), str):
                fields[f"activity.{i}.detail.code.coding.{j}.display"] = coding["display"]
    for i, category in enumerate(careplan.get("category", [])):
        for j, coding in enumerate(category.get("coding", [])):
            if isinstance(coding.get("display"), str):
                fields[f"category.{i}.coding.{j}.display"] = coding["display"]
    narrative = careplan.get("text", {}).get("div")
    if isinstance(narrative, str):
        # Protect XHTML structure with placeholders; only the text nodes are translated.
        tokens = []
        def protect(match):
            token = f"ONKORAGHTMLTOKEN{len(tokens):04d}"
            tokens.append((token, match.group(0)))
            return token
        fields["text.div"] = re.sub(r"</?[^>]+>", protect, narrative)
    for i, resource in enumerate(careplan.get("contained", [])):
        if isinstance(resource.get("description"), str):
            fields[f"contained.{i}.description"] = resource["description"]
        for j, content in enumerate(resource.get("content", [])):
            attachment = content.get("attachment", {})
            if isinstance(attachment.get("title"), str):
                fields[f"contained.{i}.content.{j}.attachment.title"] = attachment["title"]
    return fields


def _set_path(value: dict, path: str, translated: str) -> None:
    parts = path.split(".")
    current = value
    for part in parts[:-1]:
        current = current[int(part)] if isinstance(current, list) else current[part]
    if isinstance(current, list):
        current[int(parts[-1])] = translated
    else:
        current[parts[-1]] = translated


def translate_careplan(careplan: dict, llm, *, language: str = "German", extra_texts=None) -> dict:
    """Translate display text through a JSON LLM while preserving coded FHIR fields."""
    if careplan.get("resourceType") != "CarePlan":
        raise ValueError("Expected a FHIR CarePlan")
    source_fields = _fields(careplan)
    extra_texts = extra_texts or {}
    source_fields.update({"@text." + key: value for key, value in extra_texts.items()})
    if not source_fields:
        return {"careplan_fhir": deepcopy(careplan), "language": language,
                "status": "no_display_text", "translated_fields": 0}
    result = llm.complete_json(SYSTEM, "Translate these FHIR CarePlan display fields and supplied text into " + language +
                               ". Return every key exactly once. Preserve bracketed citation IDs and numeric values.\n" +
                               json.dumps(source_fields, ensure_ascii=False))
    translated = result.get("translations")
    if not isinstance(translated, dict) or set(translated) != set(source_fields):
        raise ValueError("Translation must return every supplied CarePlan display field exactly once")
    if any(not isinstance(translated[key], str) or not translated[key].strip() for key in source_fields):
        raise ValueError("Translation values must be nonempty strings")
    for key, original in source_fields.items():
        html_tokens = re.findall(r"ONKORAGHTMLTOKEN\d{4}", original)
        translated_tokens = re.findall(r"ONKORAGHTMLTOKEN\d{4}", translated[key])
        if html_tokens != translated_tokens:
            raise ValueError(f"Translation changed FHIR narrative markup in {key}")
        citation_markers = re.findall(r"\[[^\]]+\]", original)
        translated_markers = re.findall(r"\[[^\]]+\]", translated[key])
        if citation_markers != translated_markers:
            raise ValueError(f"Translation changed source citation markers in {key}")
        urls = re.findall(r"https?://[^\s<>]+", original)
        if any(url not in translated[key] for url in urls):
            raise ValueError(f"Translation changed a source URL in {key}")
        numbers = re.findall(r"(?<![A-Za-z])\d+(?:[.,]\d+)?(?:\s?(?:%|mm|cm|mg|Gy|kV|mL))?", original)
        if numbers and any(token not in translated[key] for token in numbers):
            raise ValueError(f"Translation changed a numeric clinical value in {key}")
        therapy_codes = re.findall(r"\b(?:OP|ST|CH|IM|ZS|HO|SZ|AS|WW|BS|SO)\b", original)
        translated_codes = re.findall(r"\b(?:OP|ST|CH|IM|ZS|HO|SZ|AS|WW|BS|SO)\b", translated[key])
        if therapy_codes != translated_codes:
            raise ValueError(f"Translation changed a coded therapy value in {key}")
    output = deepcopy(careplan)
    translated_texts = {}
    html_tokens = []
    narrative = careplan.get("text", {}).get("div")
    if isinstance(narrative, str):
        html_tokens = [(f"ONKORAGHTMLTOKEN{i:04d}", tag)
                       for i, tag in enumerate(re.findall(r"</?[^>]+>", narrative))]
    for key, text in translated.items():
        if key.startswith("@text."):
            translated_texts[key.removeprefix("@text.")] = text
        else:
            if key == "text.div":
                for token, tag in html_tokens:
                    text = text.replace(token, tag)
            _set_path(output, key, text)
    return {"careplan_fhir": output, "texts": translated_texts, "language": language, "status": "translated",
            "translated_fields": len(translated),
            "preserved": ["FHIR codes", "resource IDs", "references", "embedded source evidence", "citations"]}
