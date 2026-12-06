"""End-to-end orchestration. See docs/ARCHITECTURE.md for the sequence diagram."""
from __future__ import annotations

from datetime import date

import numpy as np

from onkorag.core.config import Config
from onkorag.conformal.claims import ConformalClaimFilter
from onkorag.conformal.split import SplitConformal
from onkorag.core.domain import PatientCase
from onkorag.encoders.genomics import ActionabilityRule, match
from onkorag.fhir.parser import parse_bundle
from onkorag.model.classifier import TreatmentClassifier
from onkorag.model.features import Featurizer
from onkorag.reporting.models import KeptClaim, Report
from onkorag.privacy.audit import AuditLog
from onkorag.privacy.consent import ConsentGate
from onkorag.privacy.pseudonym import Pseudonymizer
from onkorag.rag.generator import RationaleGenerator


def build_secondary_use_cases(records: list[tuple[str, dict, list[dict]]], gate: ConsentGate,
                              pseudo: Pseudonymizer, today: date | None = None) -> list[PatientCase]:
    """records: (patient_id, bundle, consents). Drops every patient without valid broad consent."""
    out = []
    for pid, bundle, consents in records:
        if gate.allows_secondary_use(consents, today):
            out.append(parse_bundle(bundle, pseudo(pid)))
    return out


class OncoPipeline:
    def __init__(self, cfg: Config, featurizer: Featurizer, generator: RationaleGenerator,
                 rules: list[ActionabilityRule], audit: AuditLog):
        self.cfg, self.feat, self.gen, self.rules, self.audit = cfg, featurizer, generator, rules, audit
        self.clf = TreatmentClassifier()
        c = cfg.conformal
        self.cp = SplitConformal(c.alpha_treatment, c.score, c.mondrian_min_n)
        self.claim_filter = ConformalClaimFilter(c.alpha_claims)

    # ---- training (secondary use, consented data only) -------------------------------------
    def fit(self, cases: list[PatientCase]) -> "OncoPipeline":
        cases = [c for c in cases if c.board_label]
        self.feat.fit(cases)
        self.clf.fit(self.feat.transform(cases), [c.board_label for c in cases])
        return self

    def calibrate(self, cases: list[PatientCase]) -> "OncoPipeline":
        cases = [c for c in cases if c.board_label]
        P = self.clf.predict_proba(self.feat.transform(cases))
        y = self.clf.index([c.board_label for c in cases])
        groups = [c.entity for c in cases] if self.cfg.conformal.mondrian_by_entity else None
        self.cp.calibrate(P, y, groups)
        return self

    def calibrate_claims(self, annotated: list[tuple[np.ndarray, np.ndarray]]) -> "OncoPipeline":
        self.claim_filter.calibrate(annotated)
        return self

    # ---- inference (primary use) -------------------------------------------------------------
    def predict_set(self, case: PatientCase) -> tuple[list[str], dict[str, float], bool]:
        p = self.clf.predict_proba(self.feat.transform([case]))[0]
        group = case.entity if self.cfg.conformal.mondrian_by_entity else None
        idx = self.cp.predict_sets(p[None, :], None if group is None else [group])[0]
        _, cond = self.cp.threshold(group)
        labels = [self.clf.classes_[i] for i in sorted(idx, key=lambda i: -p[i])]
        probs = {self.clf.classes_[i]: float(p[i]) for i in np.argsort(-p)}
        return labels, probs, cond

    def research_hypotheses(self, case: PatientCase) -> list[str]:
        out = []
        for v in case.variants:
            hits = match(self.rules, v, case.entity)
            if hits:
                for h in hits:
                    out.append(f"{v.gene} {v.hgvs_p}: curated evidence level {h.level} for {h.drug_class} "
                               f"({h.therapy_code}) - check trial eligibility / MTB")
            else:
                out.append(f"{v.gene} {v.hgvs_p}: no curated evidence - candidate for variant-effect "
                           f"scoring (AlphaGenome/Evo 2/ESM) and trial matching")
        return out

    def run(self, case: PatientCase) -> Report:
        c = self.cfg.conformal
        labels, probs, cond = self.predict_set(case)
        status, reason = "suggest", None
        if len(labels) == 0:
            status, reason = "defer", "empty conformal set (case unlike calibration data)"
        elif len(labels) > c.max_set_size:
            status, reason = "defer", f"set size {len(labels)} > {c.max_set_size} (high uncertainty)"

        kept, dropped = [], 0
        if status == "suggest":
            claims = self.gen.run(case, labels)
            mask = self.claim_filter.keep(self.gen.scores(claims)) if claims else np.array([], bool)
            kept = [KeptClaim(cl.therapy, cl.text, cl.citations, round(cl.score, 3))
                    for cl, k in zip(claims, mask) if k]
            dropped = int((~mask).sum()) if claims else 0

        report = Report(pseudonym=case.pseudonym, entity=case.entity, status=status, defer_reason=reason,
                        alpha_treatment=c.alpha_treatment, prediction_set=labels, probabilities=probs,
                        group_conditional=cond, alpha_claims=c.alpha_claims,
                        claim_threshold=float(self.claim_filter.tau), claims=kept, claims_dropped=dropped,
                        research_hypotheses=self.research_hypotheses(case))
        self.audit.write("recommendation_draft", case.pseudonym, report.to_dict(),
                         model_version=report.model_version, set_size=len(labels), status=status)
        return report
