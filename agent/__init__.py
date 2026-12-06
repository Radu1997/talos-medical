"""Recursive RAG agent: FHIR Bundle in -> conformal-validated treatment-plan draft out.

Research prototype. Not a medical device. The plan is a draft for a tumour board.
"""
from onkorag.agent.core import AgentBudget, RecursiveAgent  # noqa: F401
from onkorag.agent.plan import TreatmentPlan  # noqa: F401
