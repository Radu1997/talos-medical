from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parents[2]
SOURCES = ROOT / "sources"
NOW = datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(name: str, value: dict) -> None:
    (ROOT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


article_receipt = load_json(SOURCES / "article-download-receipt.json")
download_receipts = {item["source_id"]: item for item in load_json(SOURCES / "download-receipts.json")}
alternate_receipts = {item["source_id"]: item for item in load_json(SOURCES / "alternate-download-receipts.json")}
article_doi = "10.1073/pnas.1516853112"
article_title = "HER2 missense mutations have distinct effects on oncogenic signaling and migration"
article_ids = {"doi": article_doi, "pmid": "26508629", "pmcid": "PMC4653184"}
source_specs = [
    ("zabransky_article_html", "zabransky-2015-pmc4653184.html", article_receipt, "article", "processed_publication_narrative_and_figures", article_title, "Proceedings of the National Academy of Sciences / PubMed Central", article_ids, "online publication 2015-10-27; issue 2015-11-10", "established_cell_lines_no_patient_records"),
    ("zabransky_article_pdf", "pnas.201516853.pdf", download_receipts["zabransky_article_pdf"], "article_pdf", "processed_publication_narrative_and_figures", article_title, "Proceedings of the National Academy of Sciences / PubMed Central", article_ids, "online publication 2015-10-27; issue 2015-11-10", "established_cell_lines_no_patient_records"),
    ("zabransky_supplement", "pnas.1516853112.sapp.pdf", download_receipts["zabransky_supplement"], "supplement_of_zabransky_article", "processed_methods_figures_and_summary_tables_not_raw_observations", "Supplemental Data for " + article_title, "Proceedings of the National Academy of Sciences / PubMed Central", article_ids, "publisher supplement linked from the 2015 article; no separate version stated", "established_cell_lines_no_patient_records"),
    ("europepmc_article_metadata", "europepmc-26508629-metadata.json", alternate_receipts["europepmc_article_metadata"], "repository_article_metadata", "curated_repository_metadata", "Europe PMC metadata for PMID 26508629", "Europe PMC", article_ids, "REST API version 6.9 response", "metadata_only"),
    ("pmc_copyright", "pmc-copyright.html", download_receipts["pmc_copyright"], "rights_policy", "repository_policy", "PMC Copyright Notice", "National Library of Medicine / PubMed Central", {}, "page modified 2025-09-09T19:37:57Z", "not_applicable"),
    ("ncbi_data_use_policy", "ncbi-data-use-policies.html", download_receipts["ncbi_policies"], "rights_policy", "repository_policy", "NCBI Website and Data Usage Policies and Disclaimers", "National Center for Biotechnology Information", {}, "retrieved current page; no document release version asserted", "not_applicable"),
    ("nm_004448_3_fasta", "NM_004448.3.fasta", download_receipts["nm_004448_3_fasta"], "reference_transcript_sequence", "curated_reference_sequence_not_assay_raw_sequence", "ERBB2 transcript variant 1 FASTA, NM_004448.3", "NCBI RefSeq", {"accession_version": "NM_004448.3"}, "replaced by NM_004448.4 on 2020-05-18; archived version retrieved", "reference_human_sequence_not_a_patient_sample"),
    ("nm_004448_3_genbank", "NM_004448.3.gb", download_receipts["nm_004448_3_genbank"], "reference_transcript_annotation", "curated_reference_annotation_not_assay_raw_sequence", "ERBB2 transcript variant 1 GenBank record, NM_004448.3", "NCBI RefSeq", {"accession_version": "NM_004448.3"}, "LOCUS modification date 03-MAY-2020; CDS 262..4029", "reference_human_sequence_not_a_patient_sample"),
    ("nm_004448_4_fasta", "NM_004448.4.fasta", download_receipts["nm_004448_4_fasta"], "reference_transcript_sequence", "curated_reference_sequence_not_assay_raw_sequence", "ERBB2 transcript variant 1 FASTA, NM_004448.4", "NCBI RefSeq", {"accession_version": "NM_004448.4"}, "current MANE Select record; LOCUS modification date 11-MAR-2025", "reference_human_sequence_not_a_patient_sample"),
    ("nm_004448_4_genbank", "NM_004448.4.gb", download_receipts["nm_004448_4_genbank"], "reference_transcript_annotation", "curated_reference_annotation_not_assay_raw_sequence", "ERBB2 transcript variant 1 GenBank record, NM_004448.4", "NCBI RefSeq", {"accession_version": "NM_004448.4"}, "LOCUS modification date 11-MAR-2025; CDS 176..3943", "reference_human_sequence_not_a_patient_sample"),
    ("np_004439_2_fasta", "NP_004439.2.fasta", download_receipts["np_004439_2_fasta"], "reference_protein_sequence", "curated_reference_sequence_not_assay_raw_sequence", "HER2 isoform a precursor FASTA, NP_004439.2", "NCBI RefSeq", {"accession_version": "NP_004439.2"}, "1255 aa; current record linked to NM_004448.4", "reference_human_sequence_not_a_patient_sample"),
    ("np_004439_2_genbank", "NP_004439.2.gb", download_receipts["np_004439_2_genbank"], "reference_protein_annotation", "curated_reference_annotation_not_assay_raw_sequence", "HER2 isoform a precursor GenBank record, NP_004439.2", "NCBI RefSeq", {"accession_version": "NP_004439.2"}, "LOCUS modification date 11-MAR-2025; DBSOURCE NM_004448.4", "reference_human_sequence_not_a_patient_sample"),
]
source_entries = []
for source_id, filename, receipt, relationship, evidence_class, title, publisher, identifiers, release, human_data in source_specs:
    path = SOURCES / filename
    payload = path.read_bytes()
    is_browser_pdf = source_id in {"zabransky_article_pdf", "zabransky_supplement"}
    retrieved_at = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat() if is_browser_pdf else receipt["retrieved_at"]
    source_entries.append({
        "source_id": source_id,
        "title": title,
        "publisher_or_repository": publisher,
        "identifiers": identifiers,
        "version_or_release": release,
        "source_relationship": relationship,
        "evidence_class": evidence_class,
        "url": receipt["url"],
        "final_url": receipt["final_url"],
        "retrieved_at": retrieved_at,
        "retrieval_timestamp_basis": "workspace_copy_mtime_after_verified_public_browser_download" if is_browser_pdf else "acquisition_script_utc_timestamp",
        "retrieval_method": "public_browser_download_with_pdf_signature_and_size_verified" if is_browser_pdf else "direct_public_https_download",
        "http_status": 200 if is_browser_pdf else receipt["http_status"],
        "content_type": "application/pdf" if is_browser_pdf else receipt["content_type"],
        "local_path": f"sources/{filename}",
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "pdf_magic_verified": payload.startswith(b"%PDF-") if is_browser_pdf else None,
        "immutability_policy": "immutable_by_contract_verify_sha256_before_use",
        "human_data_scope": human_data,
        "donor_or_patient_identifiers": "none_in_source_package" if human_data != "not_applicable" else "not_applicable",
        "consent_restrictions": "not_reported_for_established_cell_lines" if human_data == "established_cell_lines_no_patient_records" else "not_applicable",
    })
source_ledger = {
    "schema_version": "talos.q0q1.source-ledger.v1",
    "created_at": NOW,
    "scope": "Q0/Q1 source identity and context inventory only; no assay observations fitted or promoted",
    "selected_primary_article": article_ids,
    "source_count": len(source_entries),
    "source_bytes_total": sum(item["bytes"] for item in source_entries),
    "sources": source_entries,
    "derived_sequence_evidence": {
        "path": "derived/sequence-validation.json",
        "sha256": sha256(ROOT / "derived/sequence-validation.json"),
        "transformation_code": "validate_sequences.py",
        "transformation_code_sha256": sha256(ROOT / "validate_sequences.py"),
    },
    "retrieval_failures_not_used_as_article_evidence": [
        {
            "target": "PMC supplementary PDF initial direct request",
            "http_status": 200,
            "observed_content": "HTML Preparing to download challenge, not PDF",
            "bytes": 1817,
            "sha256": "5d1e04fd1c5abd7e9bf4fbf72f72e8467d0a0b38f0af090216328542b5ab32b5",
            "preserved_response": "sources/supplement-response.html",
            "resolution": "subsequent public browser download produced the verified 4,995,910-byte PDF",
        },
        {
            "target": "PMC article PDF initial direct request",
            "http_status": 200,
            "observed_content": "HTML Preparing to download challenge, not PDF",
            "bytes": 1817,
            "sha256": "c82d5b7fa58a7a797badcb4cf96d2c04204d5c8c306254dd5b66d0c71e9ac6f7",
            "preserved_response": "sources/article-pdf-response.html",
            "resolution": "subsequent public browser download produced the verified 1,795,129-byte PDF",
        },
        *[
            {
                "target": item["source_id"],
                "url": item["url"],
                "http_status": item["http_status"],
                "content_type": item["content_type"],
                "bytes": item["bytes"],
                "sha256": item["sha256"],
                "preserved_response": item["path"].replace("\\", "/"),
                "evidence_use": "retrieval_outcome_only_not_article_content",
            }
            for item in [
                download_receipts["pmc_oa_lookup"],
                download_receipts["pmc_oa_lookup_legacy"],
                download_receipts["pnas_article"],
                alternate_receipts["europepmc_full_text_xml"],
                alternate_receipts["europepmc_supplement"],
                alternate_receipts["europepmc_article_pdf"],
            ]
        ],
    ],
    "excluded_downloads": [
        {"file": "Supplemental Movie 1 (AVI)", "reason": "unrelated to the scoped V777L phosphorylation/context inventory"},
        {"file": "Supplemental Movie 2 (AVI)", "reason": "unrelated to the scoped V777L phosphorylation/context inventory"},
    ],
    "author_or_rights_holder_contact": {"performed": False, "reason": "not authorized in the Q0/Q1 scope"},
    "qualification_status": "source_identity_complete_for_listed_files; rights_and_exact_biological_haplotype_unresolved",
}
write_json("source-ledger.json", source_ledger)

rights_receipt = {
    "schema_version": "talos.q0q1.rights-receipt.v1",
    "created_at": NOW,
    "overall_status": "unresolved_fail_closed",
    "allowed_current_use": [
        "read the publicly retrieved article and supplement",
        "extract factual source, variant, methods, and context metadata for Q0/Q1",
        "retain local qualification copies with immutable hashes; no redistribution claim",
    ],
    "blocked_uses": [
        "redistribute article or supplement bytes as an open dataset",
        "treat article, supplement, figures, or numeric content as explicitly licensed derivative-model training data",
        "claim unrestricted sequence redistribution or derivative rights beyond the NCBI policy statement",
        "proceed to model fitting or training under this Q0/Q1 authorization",
    ],
    "rights_classes": ["permitted", "restricted", "unknown"],
    "article_and_supplement": {
        "source_ids": ["zabransky_article_html", "zabransky_article_pdf", "zabransky_supplement"],
        "article_license": "not_stated_in_retrieved_article_or_supplement",
        "europepmc_isOpenAccess": "N",
        "research_reading_and_factual_metadata_extraction": "permitted",
        "redistribution": "restricted",
        "derivative_model_rights": "unknown",
        "training_permission": "unknown_fail_closed",
        "reason": "No explicit open license was found. Europe PMC marks the record not open access; PMC says standard copyright applies in the absence of a contrary statement.",
        "evidence": [
            {
                "source_id": "europepmc_article_metadata",
                "locator": "resultList.result[0].isOpenAccess",
                "verbatim": "N",
            },
            {
                "source_id": "pmc_copyright",
                "locator": "PMC Copyright Notice, opening paragraphs",
                "verbatim": "In the absence of a copyright statement, users should assume that standard copyright protection applies, unless the article contains an explicit statement to the contrary.",
            },
            {
                "source_id": "pmc_copyright",
                "locator": "PMC Copyright Notice, reuse paragraph",
                "verbatim": "Transmission, reproduction, or reuse of protected material, beyond the license terms or those allowed by the fair use principles of the copyright laws, requires the written permission of the copyright owners.",
            },
        ],
    },
    "ncbi_sequence_records": {
        "source_ids": ["nm_004448_3_fasta", "nm_004448_3_genbank", "nm_004448_4_fasta", "nm_004448_4_genbank", "np_004439_2_fasta", "np_004439_2_genbank"],
        "research_use": "permitted",
        "redistribution": "unknown",
        "derivative_model_rights": "unknown",
        "training_permission": "unknown_fail_closed_under_this_receipt",
        "reason": "NCBI itself places no restrictions on molecular-data use or distribution, but expressly cannot grant unrestricted rights for submitter claims. This receipt does not convert that policy into blanket permission.",
        "evidence": [
            {
                "source_id": "ncbi_data_use_policy",
                "locator": "Molecular Data Usage",
                "verbatim": "NCBI itself places no restrictions on the use or distribution of the data contained therein.",
            },
            {
                "source_id": "ncbi_data_use_policy",
                "locator": "Molecular Data Usage",
                "verbatim": "NCBI cannot provide comment or unrestricted permission concerning the use, copying, or distribution of the information contained in the molecular databases.",
            },
        ],
    },
    "numeric_observation_files": {
        "status": "not_available_in_source_package",
        "raw_replicate_level_data_downloaded": False,
        "figure_digitization_performed": False,
        "rights_assessment": "not_applicable_until_a_real_numeric_file_is_acquired",
    },
    "privacy_and_consent": {
        "patient_records_used": False,
        "established_cell_lines_only": True,
        "donor_identifiers": "not_reported",
        "restricted_data_accessed": False,
    },
    "contact_receipt": {
        "author_contact_performed": False,
        "rights_holder_contact_performed": False,
        "reason": "contact was not authorized; unresolved rights are reported rather than bypassed",
    },
    "decision": "metadata_and_context_inventory_only; no training, redistribution, or derivative-model permission is claimed",
}
write_json("rights-receipt.json", rights_receipt)

sequence_validation = load_json(ROOT / "derived" / "sequence-validation.json")
source_by_id = {item["source_id"]: item for item in source_entries}
ARTICLE_LOCATOR = "article PDF p. 2 (E6206), Results and Fig. 1"
SUPPLEMENT_METHODS = "supplement PDF pp. 17-20, Supplemental Materials and Methods"


def evidence(source_id: str, locator: str) -> dict:
    return {
        "source_id": source_id,
        "source_sha256": source_by_id[source_id]["sha256"],
        "locator": locator,
    }


def replicate_identity() -> dict:
    return {
        "status": "unknown",
        "biological_batch_id": "unknown",
        "biological_replicate_id": "unknown",
        "technical_replicate_id": "unknown",
        "plate_id": "unknown",
        "well_id": "unknown",
        "sister_well_group_id": "unknown",
        "control_group_id": "unknown",
        "molecular_to_cellular_sister_well_linkage": "not_reported",
        "raw_replicate_values_available": False,
    }


def culture_identity(line: str, condition: str) -> dict:
    if line == "MCF-10A":
        culture = {
            "maintenance_medium": {
                "base": "DMEM/F12 1:1",
                "horse_serum": "5%",
                "egf": "20 ng/mL, except PIK3CA E545K derivatives maintained without EGF",
                "insulin": "10 ug/mL",
                "hydrocortisone": "0.5 ug/mL",
                "cholera_toxin": "0.1 ug/mL",
                "penicillin_streptomycin": "1%",
            },
            "assay_medium": {
                "base": "DMEM/F12 1:1",
                "serum": "1% charcoal/dextran-stripped FBS",
                "insulin": "present; assay concentration not stated",
                "hydrocortisone": "present; assay concentration not stated",
                "cholera_toxin": "present; assay concentration not stated",
                "egf": condition,
            },
        }
    else:
        culture = {
            "maintenance_medium": {
                "base": "DMEM",
                "fbs": "5%",
                "penicillin_streptomycin": "1%",
            },
            "assay_medium": {
                "serum_starved": "DMEM/F12 1:1 without phenol red plus 0.5% charcoal/dextran-stripped FBS",
                "serum_supplemented": "DMEM plus 5% FBS",
                "selected_condition": condition,
            },
        }
    culture.update({
        "culture_dimension": "2D unless a separately identified 3D Matrigel endpoint is specified",
        "matrix": "not_reported_for_standard_2D_assays; growth-factor-reduced Matrigel for the separately identified 3D endpoint",
        "oxygen_or_hypoxia": "unknown",
        "confluence": "unknown_for_scoped_signaling_and_count_assays",
        "passage_number": "unknown",
        "treatment": "none for the scoped untreated signaling/count contexts; inhibitor, migration, soft-agar and xenograft treatments excluded",
        "source": evidence("zabransky_supplement", "supplement PDF p. 17, Cell culture"),
    })
    return culture


def cell_context(
    context_id: str,
    line: str,
    reported_label: str,
    condition: str,
    erbb2_engineering: dict,
    background: dict,
    expression: dict,
    endpoints: dict,
    locators: list[dict],
    *,
    clone_id: str = "unknown",
    identity_state: str = "partial",
    culture_dimension: str = "2D",
    preferred: bool = False,
) -> dict:
    return {
        "context_id": context_id,
        "record_meaning": "source-reported cell-line/condition context, not a resolved plate, well, or biological replicate",
        "identity_state": identity_state,
        "preferred_q1_context": preferred,
        "cell_line": {
            "parental_line": line,
            "reported_label": reported_label,
            "supplier": "ATCC, Manassas, VA, for the parental line",
            "parental_authentication": "STR profiling at Johns Hopkins Genetic Resources Core Facility",
            "derivative_authentication": "targeted-region genomic DNA and cDNA Sanger sequencing where applicable; no separate derivative STR report",
            "mycoplasma_status": "unknown",
            "donor_identifier": "not_reported",
            "patient_record_used": False,
        },
        "clone": {
            "clone_id": clone_id,
            "clone_resolution": "partial" if clone_id != "unknown" else "unknown",
            "clone_to_assay_mapping": "unknown" if "V777L" in reported_label or "DKI" in reported_label else "reported_label_only",
            "clone_pooling": "targeted WT and HER2-mutant proliferation results represent two or more clones unless otherwise indicated; at least two clones were isolated per HER2 mutation and parental background" if "AAV" in erbb2_engineering["method"] or "wild-type HER2 construct" in erbb2_engineering["method"] else "not_reported_for_this_non_HER2_AAV_context",
        },
        "transcript_accession_version": "unknown_in_article; NM_004448.3 and NM_004448.4 are reference-mapping candidates only",
        "protein_accession_version": "NP_004439.2 used for reference reconstruction; not declared as the complete assayed clone sequence",
        "assayed_full_sequence_sha256": "unknown",
        "candidate_declared_reference_plus_v777l_sha256": sequence_validation["candidate_structure_reconstruction"]["36d5340d6c4e2c12896d9bf7"]["derived_normalized_sequence_sha256"] if "V777L" in reported_label else "not_applicable",
        "erbb2_engineering": erbb2_engineering,
        "background_alterations": background,
        "expression_and_copy_state": expression,
        "erbb2_measurements": {
            "amplification": "panel reported as HER2-nonamplified; clone-level copy-number values not supplied",
            "total_her2": "Western blot reported; raw replicate intensities and linear-range evidence not supplied",
            "surface_her2": "flow cytometry shown for parental MCF-10A/MCF7 in Supplementary Fig. S1A; no replicate-level measurements supplied",
            "measurement_status": "partial",
        },
        "partner_context": {
            "egfr": "expression/phosphorylation blots reported in selected figures; exact quantitative abundance per context unknown",
            "her3": "greater basal expression reported in MCF7 than MCF-10A; exact quantitative abundance per clone unknown",
            "other_partner_expression": "unknown",
            "dimer_or_partner_state": "not_established_by_an_isolated_monomeric_sequence_or_structure",
        },
        "culture": culture_identity(line, condition) | {"culture_dimension": culture_dimension},
        "replicate_and_linkage": replicate_identity(),
        "endpoint_inventory": endpoints,
        "unmeasured_fields_explicitly_unknown": [
            "complete assayed ERBB2 transcript and protein sequence outside the targeted region",
            "full phased haplotype and broader engineered/off-target background",
            "tags, truncations, and exact post-Cre residual sequence where applicable",
            "clone-level copy number, passage, confluence, oxygen, and mycoplasma status",
            "plate/batch/well identifiers and molecular-to-cellular sister-well linkage",
            "raw replicate measurements, exposure/linear-range evidence, and measurement uncertainty",
        ],
        "source_evidence": locators,
        "pooling_rule": "do_not_pool_with_other_egf_serum_genotype_expression_or_endpoint_contexts",
        "clinical_release": False,
    }


def knockin(label: str, *, double: bool = False, corrected: bool = False, targeted_wt: bool = False) -> dict:
    if targeted_wt:
        return {
            "method": "recombinant AAV targeting with wild-type HER2 construct; Cre-mediated neomycin-cassette removal",
            "targeting_vector": "wild-type control corresponding to the targeting locus; exact vector/clone sequence not supplied",
            "reported_locus_state": "wild-type vector knock-in control",
            "zygosity": "unknown_complete_locus_state",
            "phasing": "unknown",
            "full_haplotype": "unknown",
            "transgene_or_copy_number": "unknown beyond reported targeting control",
            "exact_complete_post_cre_sequence": "unknown",
        }
    state = {
        "method": "recombinant AAV homologous targeting; Vector 2 for V777L; Cre-mediated neomycin-cassette removal",
        "targeting_vector": "Vector 2",
        "reported_change": {"cdna": "c.2329G>T", "protein": "p.V777L", "reference_codon": "GTG"},
        "reported_alleles": "one wild-type and one V777L ERBB2 allele" if not double else "heterozygous ERBB2 V777L plus separately introduced heterozygous PIK3CA E545K",
        "zygosity": "heterozygous_at_targeted_ERBB2_locus",
        "phasing": "unknown_across_loci_and_outside_targeted_region",
        "full_haplotype": "unknown",
        "transgene_or_copy_number": "single expressed targeted copy supported by targeted-region PCR/RT-PCR/Sanger; full clone sequence unavailable",
        "exact_complete_post_cre_sequence": "unknown",
    }
    if corrected:
        state["method"] = "HER2 V777L AAV targeting in previously PIK3CA-corrected MCF7"
        state["reported_alleles"] = "heterozygous HER2 V777L in the MCF7-corrected background"
    return state


NONAMPLIFIED = {
    "state": "endogenous_HER2_context_reported_as_nonoverexpressing; ERBB2 engineering is recorded separately",
    "erbb2_overexpression": "not_reported_for_the_endogenous_HER2_panel",
    "expression_vector": "not_applicable_to_endogenous_ERBB2",
    "tags_or_truncations": "unknown",
}
PARENTAL_MCF10A_BACKGROUND = {
    "PIK3CA": "no engineered PIK3CA E545K reported for parental or HER2-only MCF-10A contexts; complete genotype not supplied",
    "other_relevant_alterations": "unknown",
    "complete_background_status": "unknown",
}
PARENTAL_MCF7_BACKGROUND = {
    "PIK3CA": "two E545K alleles and one wild-type allele reported for parental MCF7; derivative clone-level confirmation not supplied",
    "other_relevant_alterations": "unknown",
    "complete_background_status": "unknown",
}
PIK3CA_CONTROL_BACKGROUND = {
    "PIK3CA": "single PIK3CA E545K knock-in allele reported in Table S1; derived in a previous study; no ERBB2 V777L knock-in reported",
    "other_relevant_alterations": "unknown",
    "complete_background_status": "unknown",
}
DKI_BACKGROUND = {
    "PIK3CA": "heterozygous E545K introduced into the V777L line per the main text; Table S1 instead says HER2 E545K, and that wording discrepancy is retained",
    "other_relevant_alterations": "unknown",
    "complete_background_status": "unknown",
}
CORRECTED_BACKGROUND = {
    "PIK3CA": "ambiguous: main text says three wild-type alleles; Table S1 says two PIK3CA E545E knock-in alleles; phasing not reported",
    "other_relevant_alterations": "unknown",
    "complete_background_status": "ambiguous",
}

contexts = []
for suffix, label in [
    ("parental", "MCF-10A Parental"),
    ("targeted-wt1", "MCF-10A Targeted WT 1"),
    ("targeted-wt2", "MCF-10A Targeted WT 2"),
    ("targeted-wt3", "MCF-10A Targeted WT 3"),
]:
    is_parental = suffix == "parental"
    contexts.append(cell_context(
        f"mcf10a-{suffix}-egf0.2",
        "MCF-10A",
        label,
        "0.2 ng/mL EGF",
        {"method": "none_reported_for_parental", "reported_locus_state": "parental ERBB2; full sequence/haplotype unknown", "zygosity": "unknown", "phasing": "unknown", "full_haplotype": "unknown"} if is_parental else knockin(label, targeted_wt=True),
        PARENTAL_MCF10A_BACKGROUND,
        NONAMPLIFIED,
        {
            "molecular": "parental or targeted-WT Western blot control in Fig. 2A; raw pY1248/total-HER2 observations unavailable",
            "cellular": "count-based proliferation control in Fig. 2B and Supplementary Fig. S2C; raw observations unavailable",
            "preferred_control_resolution": "partial_not_exact_complete_haplotype_or_clone_replicate",
        },
        [evidence("zabransky_article_pdf", ARTICLE_LOCATOR), evidence("zabransky_supplement", "supplement PDF p. 12 Table S1; pp. 17-19 methods")],
        clone_id="not_applicable_parental_line" if is_parental else label,
    ))

for condition_id, condition in [("egf0.2", "0.2 ng/mL EGF"), ("egf0", "0 ng/mL EGF"), ("egf20", "20 ng/mL EGF")]:
    molecular = {
        "egf0.2": "Fig. 2A single-knock-in Western blot including pHER2 Tyr1248 and total HER2; displayed bands only, no replicate-level ratio observations",
        "egf0": "Supplementary Fig. S2A single-knock-in Western blot; displayed bands only, no replicate-level ratio observations",
        "egf20": "no preferred untreated single-knock-in pY1248/total-HER2 observation inventory established for this context",
    }[condition_id]
    cellular = {
        "egf0.2": "Fig. 2B count-based proliferation and Supplementary Fig. S2C day-7 summary under 0.2 ng/mL EGF; no raw counts or separate death time course",
        "egf0": "Supplementary Fig. S2 assesses EGF-free growth, including day-6 crystal violet; no raw longitudinal viable counts or separate death time course for this context",
        "egf20": "Supplementary Fig. S2C day-7 count-based proliferation summary under 20 ng/mL EGF; no raw counts or separate death time course",
    }[condition_id]
    contexts.append(cell_context(
        f"mcf10a-v777l-single-ki-{condition_id}",
        "MCF-10A",
        "MCF-10A HER2 V777L",
        condition,
        knockin("MCF-10A HER2 V777L"),
        PARENTAL_MCF10A_BACKGROUND,
        NONAMPLIFIED,
        {
            "molecular": molecular,
            "cellular": cellular,
            "preferred_pairing": "molecular and cellular assays share cell-line and nominal condition but sister-well/time linkage is unknown" if condition_id != "egf20" else "not_established_for_20_ng_per_mL_because_no_preferred_untreated_molecular_observation_is_inventoried",
        },
        [evidence("zabransky_article_pdf", "article PDF pp. 2-3 (E6206-E6207), Fig. 2"), evidence("zabransky_supplement", "supplement PDF pp. 2, 12, 17-20")],
        preferred=condition_id == "egf0.2",
    ))

for condition_id, condition in [("egf0.2", "0.2 ng/mL EGF"), ("egf0", "0 ng/mL EGF")]:
    for suffix, label, engineering, background in [
        ("pik3ca-e545k-control", "MCF-10A + E545K", {
            "method": "PIK3CA E545K knock-in generated in a previous study; no ERBB2 V777L knock-in",
            "reported_locus_state": "parental ERBB2 in this derivative; full ERBB2 haplotype unknown",
            "zygosity": "heterozygous_PIK3CA_E545K_reported",
            "phasing": "unknown",
            "full_haplotype": "unknown",
        }, PIK3CA_CONTROL_BACKGROUND),
        ("v777l-pik3ca-e545k-dki", "MCF-10A V777L DKI", knockin("MCF-10A V777L DKI", double=True), DKI_BACKGROUND),
    ]:
        contexts.append(cell_context(
            f"mcf10a-{suffix}-{condition_id}",
            "MCF-10A",
            label,
            condition,
            engineering,
            background,
            NONAMPLIFIED,
            {
                "molecular": "Fig. 5A/C for 0.2 ng/mL or Fig. 5B/C for EGF-free: pHER2/total-HER2 ImageJ ratios relative to parental cells are displayed as summary bars; raw values and replicate linkage unavailable",
                "cellular": "Supplementary Fig. S5A provides EGF-free count-based proliferation; raw counts and separate apoptosis/death time course unavailable" if condition_id == "egf0" else "no preferred 0.2 ng/mL count-based proliferation observation is inventoried for this DKI comparison; no separate apoptosis/death time course",
                "exclusion": "separate_PIK3CA_background_not_a_substitute_for_single_ERBB2_V777L_context",
            },
            [evidence("zabransky_article_pdf", "article PDF pp. 4-5 (E6208-E6209), Fig. 5"), evidence("zabransky_supplement", "supplement PDF pp. 5-6, 12, 17-20")],
        ))

for variant in ["parental", "targeted-wt1", "targeted-wt2", "v777l", "corrected", "corrected-v777l"]:
    labels = {
        "parental": "MCF7 Parental",
        "targeted-wt1": "MCF7 Targeted WT 1",
        "targeted-wt2": "MCF7 Targeted WT 2",
        "v777l": "MCF7 HER2 V777L",
        "corrected": "MCF7 Corrected",
        "corrected-v777l": "MCF7 Corrected + V777L",
    }
    label = labels[variant]
    if variant == "parental":
        engineering = {"method": "none_reported_for_parental", "reported_locus_state": "parental ERBB2; full sequence/haplotype unknown", "zygosity": "unknown", "phasing": "unknown", "full_haplotype": "unknown"}
        background = PARENTAL_MCF7_BACKGROUND
    elif variant.startswith("targeted"):
        engineering = knockin(label, targeted_wt=True)
        background = PARENTAL_MCF7_BACKGROUND
    elif variant == "v777l":
        engineering = knockin(label)
        background = PARENTAL_MCF7_BACKGROUND
    elif variant == "corrected":
        engineering = {"method": "previous PIK3CA correction; no HER2 V777L knock-in", "reported_locus_state": "parental ERBB2 in corrected derivative; full ERBB2 haplotype unknown", "zygosity": "unknown", "phasing": "unknown", "full_haplotype": "unknown"}
        background = CORRECTED_BACKGROUND
    else:
        engineering = knockin(label, corrected=True)
        background = CORRECTED_BACKGROUND
    for serum in ["serum-starved", "serum-supplemented"]:
        contexts.append(cell_context(
            f"mcf7-{variant}-{serum}",
            "MCF7",
            label,
            serum,
            engineering,
            background,
            NONAMPLIFIED,
            {
                "molecular": "MCF7 Western blot contexts are reported under serum-starved conditions in Fig. 3A/C and under serum-supplemented conditions in Supplementary Fig. S3A; raw ratios unavailable",
                "cellular": "count-based proliferation is reported under serum-supplemented conditions in Fig. 3B/D and under serum-starved conditions in Supplementary Fig. S3B/C; raw counts and death time course unavailable",
                "context_warning": "do_not_substitute_serum_starved_signaling_for_serum_supplemented_growth_or_vice_versa",
            },
            [evidence("zabransky_article_pdf", "article PDF pp. 3-4 (E6207-E6208), Fig. 3"), evidence("zabransky_supplement", "supplement PDF pp. 3, 12, 17-20")],
            clone_id="not_applicable_parental_line" if variant == "parental" else (label if variant.startswith("targeted") else "unknown"),
            identity_state="ambiguous" if variant in {"corrected", "corrected-v777l"} else "partial",
        ))

for variant in ["wt", "v777l"]:
    label = "MCF-10A HER2 WT O/E" if variant == "wt" else "MCF-10A HER2 V777L O/E"
    engineering = {
        "method": "stable HER2 cDNA overexpression generated in the previous Bose et al. study",
        "reported_locus_state": "exogenous wild-type HER2 cDNA" if variant == "wt" else "exogenous V777L HER2 cDNA",
        "zygosity": "not_applicable_to_transgene_but_endogenous_background_unknown",
        "phasing": "unknown",
        "full_haplotype": "unknown_for_endogenous_and_exogenous_sequences",
        "expression_vector": "not_stated_for_the_stable_MCF10A_lines_in_this_article",
        "copy_number": "unknown",
        "tags_or_truncations": "unknown",
    }
    for endpoint_kind in ["signaling-egf0.2", "3d-matrigel"]:
        is_3d = endpoint_kind == "3d-matrigel"
        contexts.append(cell_context(
            f"mcf10a-{variant}-overexpression-{endpoint_kind}",
            "MCF-10A",
            label,
            "0.2 ng/mL EGF for Fig. 2A" if not is_3d else "unknown_for_3D_Matrigel_endpoint",
            engineering,
            PARENTAL_MCF10A_BACKGROUND,
            {
                "state": "exogenous_cDNA_overexpression",
                "erbb2_overexpression": "reported",
                "expression_vector": "unknown_for_stable_line_in_this_source",
                "tags_or_truncations": "unknown",
            },
            {
                "molecular": "Fig. 2A overexpression Western blot context" if not is_3d else "not_the_scoped_2D_signaling_endpoint",
                "cellular": "not_a_matched_viable_cell_time_course",
                "morphology": "Fig. 2D 3D Matrigel acinar morphology, photographed day 12; separate endpoint" if is_3d else "not_applicable",
                "exclusion": "overexpression_and_3D_morphology_mismatched_to_preferred_endogenous_2D_signaling_count_context",
            },
            [evidence("zabransky_article_pdf", "article PDF p. 3 (E6207), Fig. 2A/D"), evidence("zabransky_supplement", "supplement PDF pp. 12 and 17")],
            identity_state="mismatched",
            culture_dimension="3D_growth_factor_reduced_Matrigel" if is_3d else "2D",
        ))

variant_context_ledger = {
    "schema_version": "talos.q0q1.variant-context-ledger.v1",
    "created_at": NOW,
    "scope": "Q0/Q1 exact V777L reference mapping and experimental-context inventory only; no observation extraction, digitization, fitting, splitting, or model qualification",
    "state_vocabulary": {
        "exact": "byte-, residue-, or declared-field identity established for the explicitly bounded comparison only",
        "partial": "some required fields are directly reported but clone, haplotype, context, or replicate fields remain incomplete",
        "ambiguous": "two source statements or possible interpretations remain unresolved",
        "mismatched": "the compared construct/context differs materially from the preferred endogenous single-knock-in context or reference",
        "unknown": "not reported or not recoverable from the retrieved source package; no normal/default value imputed",
    },
    "selected_article": article_ids,
    "source_snapshot": {
        "source_ledger": "source-ledger.json",
        "rights_receipt": "rights-receipt.json",
        "article_sha256": source_by_id["zabransky_article_pdf"]["sha256"],
        "supplement_sha256": source_by_id["zabransky_supplement"]["sha256"],
        "sequence_validation": "derived/sequence-validation.json",
        "sequence_validation_sha256": sha256(ROOT / "derived" / "sequence-validation.json"),
    },
    "reference_and_variant_identity": {
        "reference_protein": {
            "accession_version": "NP_004439.2",
            "length_aa": 1255,
            "normalized_sequence_sha256": sequence_validation["reference"]["fasta"]["normalized_sequence_sha256"],
            "residues_1_based": sequence_validation["reference"]["residues_1_based"],
            "reference_match_state": "exact",
        },
        "transcript_declaration": {
            "article_declares_accession": False,
            "state": "unknown",
            "temporally_compatible_2015_candidate": "NM_004448.3",
            "current_candidate": "NM_004448.4",
            "candidate_warning": "temporal compatibility is not evidence that the article declared or used this accession",
            "coding_sequences_identical": sequence_validation["coding_sequences_identical_between_nm_004448_3_and_4"],
            "full_transcript_sequences_identical": sequence_validation["full_transcript_sequences_identical_between_nm_004448_3_and_4"],
        },
        "v777l_mapping": {
            "article_cdna_hgvs": "c.2329G>T",
            "article_protein_change": "V777L",
            "article_genomic_hgvs": "unknown",
            "mapped_reference_codon": "GTG",
            "mapped_alternate_codon": "TTG",
            "protein_hgvs_on_candidate_reference": "NP_004439.2:p.Val777Leu",
            "mapping_state": "exact_on_both_candidate_transcript_coding_sequences",
            "per_transcript_mapping": [
                {
                    "accession_version": transcript["accession_version"],
                    "cds_start_1_based": transcript["cds_start_1_based"],
                    "cds_end_1_based": transcript["cds_end_1_based"],
                    "c.2329_transcript_coordinate_1_based": transcript["paper_v777l_c_2329g_t"]["transcript_coordinate_1_based"],
                    "reference_base": transcript["paper_v777l_c_2329g_t"]["reference_base"],
                    "reference_codon_at_777": transcript["codons"]["777"]["coding_dna"],
                    "translation_matches_reference_protein": transcript["genbank_translation_matches_np_004439_2"],
                }
                for transcript in sequence_validation["transcripts"]
            ],
            "source": evidence("zabransky_article_pdf", ARTICLE_LOCATOR),
        },
        "complete_assayed_clone_identity": {
            "state": "unknown",
            "full_transcript_sequence": "unknown",
            "full_protein_sequence": "unknown",
            "full_sequence_hash": "unknown",
            "other_background_alleles": "unknown",
            "phasing_outside_targeted_region": "unknown",
            "tags_or_truncations": "unknown",
            "exact_post_cre_sequence": "unknown",
            "consequence": "reference-plus-declared-variant reconstruction is not proof of the complete biological clone haplotype",
        },
    },
    "cached_structure_sequence_reconciliation": {
        "comparison_basis": "normalized full-length NP_004439.2 sequence with only the listed substitutions; read-only reconstruction against cached audit hashes",
        "reference_residue_427": "N",
        "first_cached_sequence_residue_427": "K",
        "first_cached_difference_from_reference": {
            "substitution": "p.N427K",
            "state": "mismatched",
            "job_id": "0bab4e98f16890d9d7e56494",
            "normalized_sequence_sha256": sequence_validation["candidate_structure_reconstruction"]["0bab4e98f16890d9d7e56494"]["derived_normalized_sequence_sha256"],
            "k427_provenance": "unknown",
            "prohibited_unsupported_labels": ["benign", "germline", "engineered", "canonical", "isoform"],
        },
        "v777l_cached_sequence": {
            "job_id": "36d5340d6c4e2c12896d9bf7",
            "substitutions_from_reference": ["p.V777L"],
            "normalized_sequence_sha256": sequence_validation["candidate_structure_reconstruction"]["36d5340d6c4e2c12896d9bf7"]["derived_normalized_sequence_sha256"],
            "declared_reference_plus_variant_match": "exact",
            "complete_assayed_clone_match": "unknown",
            "exact_structure_reuse_for_assay": "blocked_by_unresolved_clone_haplotype_and_cellular_context",
        },
        "i767m_cached_sequence": {
            "job_id": "8aaacc2b03e5d8d7520d3e06",
            "substitutions_from_reference": ["p.I767M"],
            "normalized_sequence_sha256": sequence_validation["candidate_structure_reconstruction"]["8aaacc2b03e5d8d7520d3e06"]["derived_normalized_sequence_sha256"],
            "declared_reference_plus_variant_match": "exact",
            "relevance_to_v777l_assay": "mismatched_variant_not_a_V777L_structure",
        },
        "k427n_reconciliation": "The earlier apparent K427N difference was relative to the first cached K427-containing sequence. Against NP_004439.2, the first cached sequence has N427K, while the V777L candidate has V777L only. K427 provenance in the first cached sequence remains unknown.",
        "new_fold_performed": False,
    },
    "engineering_and_authentication": {
        "method": "three recombinant AAV targeting vectors; V777L uses Vector 2; neomycin-selected clones; Cre removes the selection cassette",
        "verification": "genomic DNA and cDNA Sanger sequencing confirmed the targeted region and expressed single-copy knock-in",
        "clones": "at least two clones isolated per mutation in each parental background",
        "parental_str_authentication": "reported",
        "mycoplasma_status": "unknown",
        "exact_clone_to_assay_mapping": "unknown",
        "complete_assayed_sequences_or_broader_haplotypes": "not_supplied",
        "source": evidence("zabransky_supplement", "supplement PDF p. 18, Gene targeting"),
    },
    "preferred_context": {
        "context_id": "mcf10a-v777l-single-ki-egf0.2",
        "description": "MCF10A heterozygous endogenous ERBB2 V777L knock-in under 0.2 ng/mL EGF, with parental and Targeted WT 1/2/3 controls kept distinct",
        "identity_state": "partial",
        "molecular_endpoint": "pHER2 Tyr1248 normalized to total HER2; antibody and displayed-blot methods known, but raw normalized replicate observations are unavailable",
        "cellular_endpoint": "Beckman Coulter cell counts normalized to each line's average first-time-point measurement; raw longitudinal counts unavailable",
        "same_context_linkage": "partial_nominal_cell_line_and_condition_only",
        "sister_well_linkage": "unknown",
        "qualification": "unqualified",
    },
    "molecular_assay_protocol": {
        "phosphosite": "HER2 Tyr1248; NP_004439.2 residue 1248 verified as Y",
        "pher2_antibody": {"target": "phospho-ErbB-2/HER2 Tyr1248", "supplier": "Millipore", "catalog": "06-229", "host": "rabbit", "lot": "unknown"},
        "total_her2_antibody": {"supplier": "Cell Signaling Technology", "catalog": "2242", "host": "rabbit", "lot": "unknown"},
        "loading_control": {"target": "GAPDH", "supplier": "Cell Signaling Technology", "catalog": "5174", "host": "rabbit", "lot": "unknown"},
        "lysate_harvest": "48 h after cells were washed and seeded in indicated media",
        "normalization": "Fig. 5C reports ImageJ pHER2/total-HER2 ratios relative to MCF-10A parental cells for DKI contexts; no equivalent raw replicate ratio table for preferred single-knock-in Fig. 2A",
        "figure_lane_exclusions": "white lines explicitly denote removed/cropped lanes in Figs. 2A, 3C, 5 and Supplementary Fig. S8G; identities of removed lanes not supplied",
        "raw_band_intensities": "unknown",
        "exposure_and_linear_range": "unknown",
        "replicate_level_measurement_uncertainty": "unknown",
        "source": evidence("zabransky_supplement", "supplement PDF pp. 19-20, Immunoblotting"),
    },
    "cellular_assay_protocol": {
        "starting_count": 20000,
        "starting_count_units": "cells per well",
        "plate_format": "six-well tissue-culture dishes",
        "day_of_seeding": 0,
        "counter": "Beckman Coulter counter",
        "medium_change": "every third day",
        "normalization": "relative to each cell line's average first-time-point measurement; Supplementary Fig. S2C additionally summarizes day-7 proliferation relative to MCF-10A parental cells",
        "main_figure_time_points_days": [1, 3, 5, 7],
        "figure_2b_replication": "n >= 6 per cell line; two independent experiments",
        "figure_s2c_replication": "n >= 5; two independent experiments; day-7 summary",
        "raw_counts": "unknown",
        "plate_batch_and_well_hierarchy": "unknown",
        "technical_replicate_relationship": "unknown",
        "separate_apoptosis_or_death_time_course": "not_reported",
        "rate_identifiability": "separate_proliferation_and_death_rates_not_identifiable_from_the_available_summary",
        "source": evidence("zabransky_supplement", "supplement PDF pp. 2 and 18, Cell proliferation assays"),
    },
    "contexts": contexts,
    "source_discrepancies": [
        {
            "discrepancy_id": "drug-assay-egf-units",
            "state": "ambiguous",
            "main_methods": "20 ng/uL EGF in the main drug-inhibitor methods",
            "supplement_and_drug_figures": "20 ng/mL EGF",
            "resolution": "unresolved; not silently converted or reconciled",
            "scope": "drug assay, not the preferred untreated 0.2 ng/mL EGF context",
            "evidence": [evidence("zabransky_article_pdf", "article PDF p. 9 (E6213), Drug Inhibitor Assays"), evidence("zabransky_supplement", "supplement PDF p. 10 Fig. S8A and p. 17 Cell culture")],
        },
        {
            "discrepancy_id": "dki-gene-label",
            "state": "ambiguous",
            "table_s1_wording": "MCF-10A V777L DKI with single HER2 E545K knock-in allele",
            "main_text_and_methods": "PIK3CA E545K",
            "resolution": "recorded as a table wording discrepancy; not treated as an additional HER2 E545K edit",
            "evidence": [evidence("zabransky_supplement", "supplement PDF p. 12 Table S1"), evidence("zabransky_article_pdf", "article PDF p. 4 (E6208), Cooperativity Between HER2 and PIK3CA")],
        },
        {
            "discrepancy_id": "mcf7-corrected-allele-description",
            "state": "ambiguous",
            "parental_mcf7": "two PIK3CA E545K alleles and one wild-type allele",
            "main_text_corrected": "three wild-type PIK3CA alleles",
            "table_s1_corrected": "two PIK3CA E545E knock-in alleles",
            "resolution": "both descriptions retained; no unreported phasing inferred",
            "evidence": [evidence("zabransky_article_pdf", "article PDF p. 3 (E6207), HER2 V777L and L755S Mutations"), evidence("zabransky_supplement", "supplement PDF p. 12 Table S1")],
        },
    ],
    "context_exclusions": [
        {"contexts": ["all MCF7 records"], "state": "mismatched", "reason": "different parental background and PIK3CA allele state; serum conditions remain separate"},
        {"contexts": ["mcf10a-v777l-pik3ca-e545k-dki-egf0.2", "mcf10a-v777l-pik3ca-e545k-dki-egf0"], "state": "mismatched", "reason": "double knock-in cannot substitute for the single ERBB2 V777L knock-in"},
        {"contexts": ["all WT/V777L overexpression and 3D Matrigel records"], "state": "mismatched", "reason": "exogenous overexpression and morphology endpoints are not endogenous 2D phosphorylation/count observations"},
        {"contexts": ["Alamar Blue drug assays", "soft agar", "migration", "xenografts", "HEK293T immunoprecipitation"], "state": "mismatched", "reason": "different treatment, cellular system, endpoint, or in-vivo context; not pooled into the preferred assay"},
        {"contexts": ["0, 0.2, and 20 ng/mL EGF"], "state": "mismatched", "reason": "ligand conditions are not interchangeable"},
        {"contexts": ["parental MCF-10A", "Targeted WT 1", "Targeted WT 2", "Targeted WT 3"], "state": "partial", "reason": "distinct controls retained; none supplies a complete exact clone haplotype"},
    ],
    "qualification": {
        "overall_status": "unqualified",
        "metadata_and_context_inventory": "partial",
        "q0_source_identity": "exact_for_the_12_listed_source_files",
        "q0_rights": "unknown_fail_closed_for_derivative_model_or_training_use",
        "q1_reference_variant_mapping": "exact_for_declared_reference_plus_V777L_only",
        "q1_biological_haplotype_and_clone_linkage": "partial",
        "exact_reference_control_and_target_gate_passed": False,
        "q2_measurement_qualification": "not_started_and_blocked_by_missing_raw_replicate_measurements",
        "q3_cell_rate_qualification": "not_started_and_blocked_by_missing_linked_longitudinal_observations_and_death_readout",
        "q4_splits": "not_started",
        "eligible_for_activity_fit": False,
        "eligible_for_cell_rate_fit": False,
        "m1_integration_or_promotion": "not_performed",
        "blockers": [
            "complete biological clone haplotypes and exact clone-to-assay mapping are unavailable",
            "article/supplement derivative-model and training rights are unresolved and fail closed",
            "replicate-level linked phosphorylation and longitudinal count measurements are unavailable",
            "plate/batch/well hierarchy and molecular-to-cellular sister-well linkage are unavailable",
            "separate proliferation and death rates are not identifiable from the available summaries",
        ],
    },
    "patient_and_clinical_boundaries": {
        "patient_genotype_verified": False,
        "ISPY1_1002_erbb2_genotype": "unknown",
        "ISPY1_transfer": "prohibited_no_verified_patient_ERBB2_genotype_or_assay_to_patient_linkage",
        "synthetic_ST_or_MRI_used_as_assay_truth": False,
        "clinical_release": False,
        "patient_specific_effect_claimed": False,
        "tissue_prediction_validated": False,
    },
    "prohibited_next_actions_under_this_scope": [
        "fit an activity or cell-rate model",
        "digitize figures or create observation CSV files",
        "create splits, run SBC, train, fold, use GPUs, or deploy",
        "promote or alter the sealed M0/M1 artifact",
        "contact authors, access restricted data, or commit to Git",
    ],
}
write_json("variant-context-ledger.json", variant_context_ledger)

print(json.dumps({
    "source_ledger": str(ROOT / "source-ledger.json"),
    "rights_receipt": str(ROOT / "rights-receipt.json"),
    "variant_context_ledger": str(ROOT / "variant-context-ledger.json"),
    "source_count": len(source_entries),
    "context_count": len(contexts),
    "qualification": variant_context_ledger["qualification"]["overall_status"],
}, indent=2))
