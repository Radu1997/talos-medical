"""MII canonical profile URLs, keyed by role.

Matching is by URL *suffix* so package-version differences in the base path do not break parsing.
VERIFY these against the IG versions loaded on your Blaze server
(e.g. de.medizininformatikinitiative.kerndatensatz.onkologie 2026.x, .mtb 2026.0.x, .patho).
"""
ONKO = "https://www.medizininformatik-initiative.de/fhir/ext/modul-onko/StructureDefinition/"
MTB = "https://www.medizininformatik-initiative.de/fhir/ext/modul-mtb/StructureDefinition/"
PATHO = "https://www.medizininformatik-initiative.de/fhir/ext/modul-patho/StructureDefinition/"

PROFILE_ROLES: dict[str, str] = {
    "mii-pr-onko-diagnose-primaertumor": "primary_tumor",
    "mii-pr-mtb-diagnose-primaertumor": "primary_tumor",
    "mii-pr-onko-tnm-klassifikation": "tnm",
    "mii-pr-onko-grading": "grading",
    "mii-pr-onko-histologie-icdo3": "histology",
    "mii-pr-onko-operation": "therapy_op",
    "mii-pr-onko-strahlentherapie": "therapy_st",
    "mii-pr-onko-systemische-therapie": "therapy_sys",
    "mii-pr-mtb-systemische-vortherapie": "therapy_sys",
    "mii-pr-onko-tumorkonferenz": "tumor_board",
    "mii-pr-mtb-molekularer-biomarker": "biomarker",
    "mii-pr-mtb-mutationslast": "biomarker",
    "mii-pr-mtb-brcaness": "biomarker",
    "mii-pr-mtb-immunohistochemistry": "biomarker",
    "mii-pr-mtb-variante": "variant",
    "mii-pr-patho-finding": "patho_finding",
    "mii-pr-patho-report": "patho_report",
    "onkorag-protein-abundance": "protein",
}

# LOINC codes used as a fallback when profile URLs differ.
LOINC = {
    "cT": "21905-5", "cN": "21906-3", "cM": "21907-1",
    "pT": "21899-0", "pN": "21900-6", "pM": "21901-4",
    "variant": "69548-6",
    "gene": "48018-6", "hgvs_c": "48004-6", "hgvs_p": "48005-3",
    "chrom": "48001-2", "start": "81254-5", "ref": "69547-8", "alt": "69551-0",
    "vaf": "81258-6",
}

ICD10_SYSTEM_SUFFIX = ("icd-10-gm", "icd-10")             # BfArM ICD-10-GM or WHO ICD-10
ICDO3_SYSTEM_SUFFIX = ("icd-o-3", "2.16.840.1.113883.6.43.1")  # MII uses the ICD-O-3 OID

# Not an MII profile: protein abundance has no MII representation (see docs/RESEARCH.md §4).
ONKORAG = "urn:onkorag:StructureDefinition/"


def role_of(resource: dict) -> str | None:
    for p in resource.get("meta", {}).get("profile", []):
        tail = p.split("|")[0].rstrip("/").rsplit("/", 1)[-1]
        if tail in PROFILE_ROLES:
            return PROFILE_ROLES[tail]
    return None
