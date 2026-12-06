"""Toxicity data layer: FAERS crawl and FHIR AdverseEvent mapping."""
from .faers import ToxicityReport, fetch_reports, parse_report
from .fhir import adverse_event, adverse_event_bundle

__all__ = ["ToxicityReport", "fetch_reports", "parse_report", "adverse_event", "adverse_event_bundle"]
