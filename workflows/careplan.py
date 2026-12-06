"""Top-level composition of independent patient, RAG, translation and uncertainty workflows."""
from copy import deepcopy

from onkorag.agent.plan import careplan_to_text
from onkorag.workflows.narrative import render_narrative
from onkorag.workflows.translation import translate_careplan
from onkorag.workflows.uncertainty import uncertainty_heatmap


def finalize_careplan(careplan: dict, uncertainty: dict, *, llm=None, mock=False) -> dict:
    """Create English/German narrative, translated FHIR display, and uncertainty visualization."""
    english = render_narrative(careplan, uncertainty)
    heatmap = uncertainty_heatmap(uncertainty, language="de")
    if mock or llm is None:
        translation = {"careplan_fhir": deepcopy(careplan), "texts": {}, "language": "de",
                       "status": "mock_skipped" if mock else "disabled", "translated_fields": 0}
        german_text = None
    else:
        translation = translate_careplan(careplan, llm, language="German",
                                         extra_texts={"narrative": english["text"]})
        german_text = translation["texts"].get("narrative")
        if not german_text:
            raise ValueError("German narrative translation is missing")
    german_careplan = translation["careplan_fhir"] if translation["status"] == "translated" else None
    return {"careplan_fhir": careplan, "careplan_text": careplan_to_text(careplan),
            "careplan_fhir_de": german_careplan,
            "careplan_text_de": careplan_to_text(german_careplan) if german_careplan else None,
            "translation": {key: value for key, value in translation.items() if key not in {"careplan_fhir", "texts"}},
            "narrative_en": english, "narrative_de": german_text,
            "uncertainty_heatmap": heatmap}
