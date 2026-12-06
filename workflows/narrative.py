"""Evidence-attributed free-text rendering of a CarePlan draft."""
import re

from onkorag.agent.plan import careplan_to_text


def render_narrative(careplan: dict, uncertainty: dict, *, language: str = "en") -> dict:
    """Render only content already present in the CarePlan, plus explicit uncertainty limits."""
    if language != "en":
        raise ValueError("Narrative renderer currently consumes the English source CarePlan")
    text = careplan_to_text(careplan).rstrip()
    treatment = uncertainty.get("treatment", {})
    lines = [text, "", "Uncertainty and interpretation"]
    prediction_set = treatment.get("prediction_set", [])
    lines.append("Conformal treatment set: " + (", ".join(prediction_set) if prediction_set else "no treatment set issued"))
    lines.append("Coverage target: " + str(treatment.get("target_coverage", "not reported")) +
                 "; calibration n=" + str(treatment.get("n_calibration", "unknown")) + ".")
    lines.append("This set concerns inclusion of the observed treatment label under exchangeability; it does not establish benefit or optimal treatment.")
    lines.append("Reasoning is limited to the cited evidence and observed bundle facts above. No hidden chain-of-thought is generated or presented.")
    citations = {citation for activity in careplan.get("activity", [])
                 for citation in re.findall(r"\[([^\]]+)\]", activity.get("detail", {}).get("description", ""))}
    return {"text": "\n".join(lines) + "\n", "language": language,
            "citations": sorted(citations), "source": "FHIR CarePlan and separate conformal report"}
