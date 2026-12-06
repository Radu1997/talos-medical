"""Adaptive-policy conformal uncertainty summary and display heatmap data."""
from __future__ import annotations

import html


def uncertainty_heatmap(report: dict, *, language: str = "en") -> dict:
    """Build a small HTML/JSON view of conformal inclusion and calibration support.

    Raw classifier scores and claim support scores are deliberately not colored as
    calibrated confidence. The colors encode set inclusion and whether a calibrated
    policy applies, which are the quantities supported by the current pipeline.
    """
    tr = report.get("treatment", {})
    included = set(tr.get("prediction_set", []))
    scores = tr.get("probabilities", {})
    conditional = bool(tr.get("group_conditional"))
    n_group = int(tr.get("entity_calibration_n") or 0)
    policy = "mondrian_entity" if conditional else "marginal_fallback"
    cells = []
    for label in sorted(set(scores) | included):
        cells.append({"label": label, "in_prediction_set": label in included,
                      "raw_model_score": scores.get(label),
                      "score_interpretation": "uncalibrated ranking score; not probability of benefit",
                      "policy": policy,
                      "calibration_n": n_group if conditional else tr.get("n_calibration", 0),
                      "color": "#f2b84b" if label in included else "#d9e1e8"})
    claims = report.get("claims", {})
    claim_calibrated = bool(claims.get("coverage_established"))
    rows = [{"name": "Treatment options", "status": policy, "cells": cells},
            {"name": "Evidence claims", "status": "calibrated" if claim_calibrated else "uncalibrated",
             "cells": [{"label": "Claim support", "in_prediction_set": claim_calibrated,
                        "raw_model_score": None, "score_interpretation": claims.get("note", "No claim calibration"),
                        "policy": "claim_conformal" if claim_calibrated else "abstain_until_calibrated",
                        "calibration_n": claims.get("n_calibration", 0),
                        "color": "#62a889" if claim_calibrated else "#c8cdd2"}]}]
    labels = {"en": ("Conformal prediction heatmap", "Included by conformal set", "Not included", "Uncalibrated"),
              "de": ("Heatmap der konformen Vorhersage", "Im konformen Set enthalten", "Nicht enthalten", "Nicht kalibriert")}
    title, yes, no, unknown = labels.get(language, labels["en"])
    html_rows = []
    for row in rows:
        cells_html = "".join(
            f'<td style="background:{cell["color"]}" title="{html.escape(cell["score_interpretation"])}">'
            f'{html.escape(cell["label"])}<br>{yes if cell["in_prediction_set"] else no}</td>'
            for cell in row["cells"])
        html_rows.append(f"<tr><th>{html.escape(row['name'])}</th>{cells_html or '<td>—</td>'}</tr>")
    fragment = (f'<section class="onkorag-uncertainty"><h3>{title}</h3><table><tbody>' +
                "".join(html_rows) + f'</tbody></table><p>{unknown}: raw scores are uncalibrated; '
                "conformal inclusion is not a probability of benefit. A clinical accuracy guarantee has not been established.</p></section>")
    return {"kind": "adaptive_split_conformal_display", "rows": rows, "html": fragment,
            "policy": policy, "alpha": tr.get("alpha"), "target_coverage": tr.get("target_coverage"),
            "epistemic_scope": "Predictive set uncertainty under exchangeability; pure epistemic uncertainty is not separately identified.",
            "clinical_coverage_established": False}
