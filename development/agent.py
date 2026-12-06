"""Bounded Talos code-improvement loop. DeepSeek implements; reviewer controls application."""
import argparse, ast, hashlib, json, os, sqlite3, subprocess, sys, time, tomllib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
DB=ROOT/'data/development-agent/state.sqlite'
PROMPT_AUDIT=ROOT/'data/development-agent/deepseek-prompts.jsonl'
OUTPUT_AUDIT=ROOT/'data/development-agent/deepseek-outputs.jsonl'
DEEPSEEK_SYSTEM_PROMPT='Implement only the supplied programming contract. Return JSON with a source string. No external actions, filesystem or network calls in the implementation.'
TASKS={
 'medication_references':{
  'file':'src/onkorag/clinical/medication_trace.py',
  'question':'Can medication tracing resolve contained medications without confusing prescriptions with administrations?',
  'spec':'''Improve this pure medication_trace(bundle) function without changing existing output keys. Resolve #id only within the requesting resource's contained Medication resources. Resolve fullUrl and ResourceType/id references only to Medication resources. Ambiguous duplicate references must not resolve. Add identity_status to each record (resolved, missing, ambiguous, wrong_resource_type), and preserve missing as unknown. Do not modify the input. Keep orders, administrations and reported use distinct. No IO or third-party libraries. Return JSON {"source": "complete replacement module"} only.''',
  'tests':['tests/test_execution_journal.py','tests/test_medication_trace_contract.py']},
 'icu_observations':{
  'file':'src/onkorag/clinical/icu_observations.py',
  'question':'Can longitudinal ICU observations preserve timestamps, units, absent values and component provenance?',
  'spec':'''Implement a new pure extract_icu_observations(bundle, decision_date) function. decision_date is ISO YYYY-MM-DD, reject invalid. Supported LOINC codes: 8867-4 heart_rate, 9279-1 respiratory_rate, 2708-6 and 59408-5 oxygen_saturation, 8480-6 systolic_bp, 8462-4 diastolic_bp, 8310-5 temperature. Only coding system http://loinc.org. Include Observation top-level and components; preserve bundle_path, field, code, value, unit, effective_date and issues list. Use effectiveDateTime or effectivePeriod.start. No data transformation or fabricated values. Exclude entered-in-error resources. Return dict records list and excluded_future count. Exclude dated observations after decision_date; invalid/missing dates remain with missing_or_invalid_date issue. Missing/nonfinite/bool numeric values produce missing_numeric_value; preserve finite number or None. Parent or component dataAbsentReason must null the value and add data_absent. Missing UCUM system/code adds missing_ucum_unit. Non final/amended/corrected adds not_final. Never mutate input, no IO or network, stdlib only. Return JSON {"source":"complete module"} only.''',
  'tests':['tests/test_icu_observations_contract.py']}
}

TASKS['medication_reference_robustness']={
 'file':'src/onkorag/clinical/medication_trace.py',
 'question':'Can malformed optional references crash medication tracing before toxicity history is built?',
 'spec':TASKS['medication_references']['spec']+' Also tolerate non-dict medicationReference, non-string references and non-string resource IDs without crashing: unresolved identities are missing. A fullUrl equal to its relative ResourceType/id alias must count once, not twice. Preserve existing behavior and no input mutation. Use only copy.deepcopy and builtin pure data operations. Do not use getattr, IO, decorators, classes, or imports other than from copy import deepcopy.',
 'tests':['tests/test_medication_trace_contract.py','tests/test_medication_trace_robustness.py','tests/test_execution_journal.py','tests/test_estimability.py']}
TASKS['icu_timestamp_integrity']={
 'file':'src/onkorag/clinical/icu_observations.py',
 'question':'Does ICU history accept malformed timestamp suffixes as valid measurement dates?',
 'spec':TASKS['icu_observations']['spec']+' Reject malformed effectiveDateTime suffixes such as 2026-01-01garbage instead of using the first ten characters. Accept strict date YYYY-MM-DD and ISO dateTime with optional Z or offset using datetime.fromisoformat after converting Z to +00:00; missing/invalid dates keep missing_or_invalid_date. Preserve existing output keys. Use only math, re, from datetime import date, datetime; no other imports, IO, decorators or classes.',
 'tests':['tests/test_icu_observations_contract.py','tests/test_icu_timestamp_integrity.py','tests/test_estimability.py']}


TASKS['clinical_demo_resources']={
 'file':'src/onkorag/clinical/demo_resources.py',
 'question':'Can we add missing source-backed demo observations without overwriting clinical facts or breaking references?',
 'spec':'Implement pure enrich_bundle(bundle, observations). Use only from copy import deepcopy and pure builtins. Return a deep-copied Bundle with new Observation entries. Input observations are supervisor-selected dicts with id, system, code, display, value (finite number or str), unit, unit_code, date, source. Require exactly one Patient resource; otherwise ValueError. Resolve subject to Patient entry fullUrl if present else Patient/id. Each observation has resourceType Observation, provided id, status final, category laboratory or vital-signs from input category (default laboratory), code.coding system/code/display, subject reference, effectiveDateTime date, meta.source source and meta.tag system urn:talos:provenance code synthetic-demo. Numeric values use valueQuantity value/unit/system http://unitsofmeasure.org/code unit_code. Strings use valueString. Never convert a missing value to zero. Reject bool/nonfinite/non-string/non-numeric values with ValueError; use value != value and bounds comparisons for nonfinite without extra imports. Entry fullUrl is urn:talos:demo-observation:<id>. If id already exists OR an existing Observation has matching code system and code (top-level or component), skip without replacing any existing fact. No input mutation. Preserve all other entries and metadata. Validate observation id/system/code/date/source as nonempty strings. Return JSON with source string only. No IO, requests, random, hash functions or code execution.',
 'tests':['tests/test_demo_resources.py','tests/test_icu_observations_contract.py','tests/test_medication_trace_contract.py']}

TASKS['clinical_demo_resources']['spec'] += ' CRITICAL FHIR BP requirement: intercept input LOINC (system http://loinc.org) codes 8480-6 and 8462-4. Group them by (date,source), not id. Emit ONE Observation per group with code 85354-9, text Blood pressure, no top-level valueQuantity; components codes 8480-6 and 8462-4. Component numeric finite values use valueQuantity from supplied input. Missing component uses dataAbsentReason coding http://terminology.hl7.org/CodeSystem/data-absent-reason code unknown. Select systolic input id when available else diastolic id for panel id/fullUrl. Keep subject/date/meta/category. Forbid string/bool BP values. Use component codes for duplicate detection, skip existing groups without overriding facts. No list.remove; maintain processed keys with append. All non-BP behavior unchanged. Paired and single-component panels and idempotency are independently tested. This is mandatory; do not return the old standalone BP implementation.'

TASKS['codon_frame_integrity']={'file': 'src/onkorag/integrations/codon_mapping.py', 'question': 'Does every mapped codon occupy the stated CDS reading frame and protein residue?', 'spec': 'Improve existing pure map_codons without changing signature or successful output. Reject bool/non-int offsets and residues; offsets must be nonnegative multiples of 3, offset+3 within CDS; residue must equal offset//3+1, positive int non-bool. Reject duplicate offset/residue rows. Validate integer genomic endpoints excluding bool and valid strand +/-1 excluding bool. Retain exact codon match, assembly, gap, overlap and split-exon negative-strand behavior. Do not infer missing coordinates or modify input. No IO/imports/classes. Preserve compatibility with tests/test_codon_mapping.py. Return JSON source only. This verifies coordinate consistency, not patient-specific transcript identity or clinical significance.', 'tests': ['tests/test_codon_mapping.py']}

TASKS['snv_coordinate_contract']={'file': 'src/onkorag/integrations/snv_contract.py', 'question': 'Do both VEP entry paths interpret FHIR SNV coordinates and alleles consistently before querying?', 'spec': 'Implement pure normalize_snv(resource), no IO, using builtin operations/re allowed. Raise ValueError for unsupported input. Require dict referenceSeq and exactly one dict variant; genomeBuild in GRCh37, GRCh37/hg19, GRCh38, GRCh38/hg38. coordinateSystem must be int 0 or 1 excluding bool. start int excluding bool, >=0 for coord0, >=1 for coord1. ref/alt exactly one uppercase ACGT, distinct. chromosome from referenceSeq.chromosome.text optional chr prefix, canonical 1..22,X,Y only. If end present (not None), require int non-bool and end=start+1 for coord0 or end=start for coord1. If absent, derive one-base span from SNV allele and expose end_inferred=True; do not pretend supplied. Reject variant cigar unless absent/empty/1M/1X (normalization otherwise required). Return dict assembly canonical GRCh37 or GRCh38, host grch37.rest.ensembl.org or rest.ensembl.org, chromosome, position one-based, ref, alt, end_inferred boolean. No mutation. Note FHIR R4 coords: zero-based half-open, one-based closed; alleles are positive genomic strand. Return JSON source string only.', 'tests': ['tests/test_snv_contract.py']}

TASKS['vep_coordinate_integration']={'file': 'src/onkorag/integrations/drug_first.py', 'question': 'Does transcript selection reject malformed genomic variants before contacting Ensembl?', 'spec': 'Minimal change to existing module. Import normalize_snv from onkorag.integrations.snv_contract. In vep_transcript replace duplicated resource/coordinate/allele validation and URL creation with n=normalize_snv(resource), URL using n host/chromosome/position/alt, allele comparison n ref + / + n alt. Preserve existing target selection and transcript selection logic. Include normalized_variant:n in returned audit. Keep all existing network endpoints/timeouts and no new IO. Do not alter other functions. Existing network code is supervisor-reviewed; return complete replacement module as JSON source.', 'tests': ['tests/test_snv_runtime_contract.py', 'tests/test_drug_first.py', 'tests/test_patient_target_variants.py']}

TASKS['apply_snv_coordinate_integration']={'file': 'frontend/molecular_runtime.py', 'question': 'Does patient SNV application share coordinate validation and require an explicit transcript strand?', 'spec': 'Minimal change to existing module. Import normalize_snv from onkorag.integrations.snv_contract. In apply_snv wrap normalize_snv(resource) in try except ValueError -> return status unresolved reason str(exc). Construct VEP URL from normalized fields; use ref/alt from n. Preserve rest of file byte-equivalent if possible. Require VEP result list length exactly1 before allele check. Before applying CDS complement require consequence strand integer 1 or -1 excluding bool; otherwise return unresolved reason explicit transcript strand required. Do not default unknown strand to plus. Include normalized_variant n in successful return. Keep existing CDS allele verification and translation behavior. Preserve existing endpoints/timeouts and other functions. Return complete replacement module as JSON source only.', 'tests': ['tests/test_snv_runtime_contract.py', 'tests/test_drug_first.py', 'tests/test_patient_target_variants.py']}

TASKS['alphafold_reference_request']={
 'file':'src/onkorag/integrations/alphafold_reference_request.py',
 'question':'Can an eligible breast FHIR molecular context prepare fail-closed accession-only AlphaFold reference-fold requests?',
 'spec':'''Implement pure plan_reference_fold_requests(context), using builtins only with no imports, IO, network, mutation, classes, decorators, nested functions, lambdas, list.sort, sorted, or list.insert. All helper functions must be top-level. Return a dict with status, requests, unresolved, interpretation. Runtime shape is exact: context.drug_first is a dict; eligibility is context.drug_first.status; target rows are context.drug_first.matches; transcript rows are context.reference_transcripts; mutation data is each selected transcript's own variant_mapping. Do not read top-level context.matches or context.variant_mapping. If context is not a dict, drug_first is not eligible, or drug_first.matches is not a list, return status unresolved, no requests, and unresolved [{"reason":"drug_target_context_not_eligible"}]. Process distinct (drug,gene) target matches in lexical order without sort/sorted/insert: top-level ordering helpers must return newly rebuilt lists by walking the prior list and using append only. Merge target accessions from each match.accessions list. drug and gene must be nonempty strings. A valid accession is uppercase ASCII letters/digits only and length 6 through 10; ignore invalid values, deduplicate, and order lexically with the same append-only reconstruction. For each target require exactly one context.reference_transcripts item with matching gene and status reference_only; otherwise unresolved reason reference_transcript_not_unique. Require nonempty transcript, translation_id, and reference_protein consisting only of the 20 standard uppercase amino-acid letters and length at least 1; otherwise reference_sequence_not_verified. Require the selected transcript's variant_mapping status single_snv_applied, else single_coding_snv_not_resolved. Require protein_position positive int excluding bool, amino_acids exactly X/Y where X and Y are different standard amino acids, the position is in range, and reference_protein[position-1] equals X; malformed mutation gives mutation_annotation_invalid and identity mismatch gives mutation_reference_residue_mismatch. Require at least one valid accession or valid_target_accession_missing. Each prepared request must contain exactly drug, gene, transcript, translation_id, reference_protein, candidate_accessions in lexical order, mutation with residue/reference_amino_acid/alternate_amino_acid/label, egress accession_only, patient_specific false. Return status requests_prepared if any request else unresolved. unresolved rows contain drug, gene, reason except the context-level reason. Interpretation must explicitly say canonical reference verification only, not a patient-specific or mutant fold, and no binding or efficacy inference. Return JSON {"source":"complete module"} only.''',
 'tests':['tests/test_alphafold_reference_request.py']}

TASKS['alphafold_reference_runtime']={
 'file':'src/onkorag/integrations/alphafold_reference_runtime.py',
 'question':'Can prepared accession-only requests establish cached canonical AlphaFold reference artifacts with explicit uncertainty?',
 'spec':'''Implement resolve_reference_folds(plan, adapter). Imports may be hashlib and build_reference_fold from onkorag.integrations.reference_fold_artifact only. Do not import requests, pathlib, JSON, URL libraries, or perform direct IO/network; all retrieval must use the supplied reviewed adapter.get(url, params=None, text=False). Do not mutate inputs. Return status, folds, unresolved, patient_specific False, egress accession_only, interpretation. An invalid plan, status other than requests_prepared, or non-list requests returns unresolved with exactly [{"reason":"reference_fold_requests_not_prepared"}] and makes no adapter call. For each request in order, validate it is a dict with nonempty drug/gene/transcript/translation_id/reference_protein, candidate_accessions a nonempty list of uppercase ASCII alphanumeric 6-10 strings, egress accession_only, patient_specific exactly False, and mutation a dict; malformed requests append drug/gene when safe plus reason invalid_reference_fold_request and continue without adapter calls. For every candidate accession, call only https://rest.uniprot.org/uniprotkb/<accession>.json; require dict primaryAccession exactly accession and sequence.value exactly reference_protein. Only then call https://alphafold.ebi.ac.uk/api/prediction/<accession>. Require returned models list. A matching model is a dict with uniprotAccession exactly accession, uniprotSequence exactly reference_protein, uniprotStart integer 1 excluding bool, uniprotEnd integer len(reference_protein) excluding bool, nonempty entryId and modelCreatedDate, latestVersion positive int excluding bool, and HTTPS pdbUrl and paeDocUrl. Collect exact candidates across all accessions. Require exactly one exact accession/model pair; otherwise append reason exact_accession_model_not_unique and do not fetch PDB/PAE. For the unique pair fetch pdbUrl with text=True and paeDocUrl normally. Require PDB result string and PAE result list. Compute lowercase sha256 hex for the exact PDB UTF-8 bytes and deterministic PAE bytes using repr(pae_document).encode('utf-8'). Build the model input using entry_id, accession, model_version, model_created_date, structure_source, pae_source, structure_sha256, pae_sha256. Call build_reference_fold with PDB, PAE, model input, and the request mutation. Add drug, gene, transcript, translation_id, uniprot, and sources [UniProt URL, AlphaFold API URL, PDB URL, PAE URL] to the returned fold. Never create mutant coordinates or claim patient specificity, binding, efficacy, exposure, or calibrated uncertainty. Catch retrieval/model/artifact exceptions per request and append reason reference_fold_retrieval_or_validation_failed without error text. Status is reference_folds_established when folds exist and unresolved is empty, partial when both exist, otherwise unresolved. Interpretation explicitly states canonical reference predictions only; pLDDT and PAE are uncalibrated model metrics; no mutant, patient-specific, binding or efficacy inference. Return JSON source complete module only.''',
 'tests':['tests/test_alphafold_reference_runtime.py','tests/test_reference_fold_artifact.py']}

TASKS['reference_fold_runtime_attachment']={
 'file':'frontend/reference_fold_runtime.py',
 'question':'Can the molecular endpoint attach fold plans and results without mutating runtime context or contacting services for ineligible bundles?',
 'spec':'''Implement attach_reference_fold_workflow(context, cache, adapter_factory=VariantStructureAdapter). Use these exact imports only: from copy import deepcopy; from onkorag.integrations.alphafold_reference_request import plan_reference_fold_requests; from onkorag.integrations.alphafold_reference_runtime import resolve_reference_folds; from onkorag.integrations.variant_structure import VariantStructureAdapter. Do not invent or rename module paths. Require context dict or raise ValueError. Deep-copy context first and never mutate the input. Build plan from the copied context. If plan status is requests_prepared, instantiate adapter_factory(cache) and call resolve_reference_folds(plan, adapter); catch only OSError and ValueError from cache initialization and return an execution dict with status unresolved, folds empty, unresolved exactly [{"reason":"reference_fold_cache_unavailable"}], patient_specific False, egress accession_only, and an interpretation that no reference fold was retrieved and no patient-specific, mutant, binding or efficacy inference is made. Do not catch resolver errors because it owns per-request fail-closed behavior. If plan is not prepared, do not instantiate the adapter; create execution with status unresolved, folds empty, unresolved copied from plan.unresolved, patient_specific False, egress accession_only, and the same bounded interpretation. Attach exactly output["reference_folds"] = {"plan": plan, "execution": execution}. Return output. Do not inspect patient identifiers, change FHIR, perform direct IO/network, create mutant coordinates, or claim calibrated uncertainty. Return JSON source complete module only.''',
 'tests':['tests/test_reference_fold_runtime_attachment.py','tests/test_alphafold_reference_request.py','tests/test_alphafold_reference_runtime.py']}

TASKS['variant_structure_all_patients']={
 'file':'src/onkorag/integrations/variant_structure.py',
 'question':'Can every supported GRCh37/GRCh38 coding SNV be mapped to an exact canonical AlphaFold reference structure independently of medication targeting?',
 'spec':'''Minimally update the existing VariantStructureAdapter while preserving get() caching/allowlist and structure_svg(). Add rest.ensembl.org to the allowed get hosts. map(variant, assembly) accepts exactly GRCh37, GRCh37/hg19, GRCh38, or GRCh38/hg38 and chooses grch37.rest.ensembl.org or rest.ensembl.org respectively; other assemblies return exactly status unmapped reason Only explicitly supported GRCh37 or GRCh38 coordinates can be mapped. Canonicalize requested assembly to expected_assembly GRCh37 or GRCh38 and require VEP assembly_name equals that exact expected value; never accept the other assembly. Validate variant dict: canonical chromosome 1-22/X/Y with optional chr, positive integer position excluding bool, one-letter uppercase ACGT ref/alt that differ, nonempty uppercase gene symbol. Query VEP with canonical/protein/uniprot parameters. Require exactly one response row and exact expected assembly_name, seq_region_name, start=end=position, strand=1, allele_string ref/alt; otherwise return unmapped reason VEP locus, assembly, strand or allele mismatch. Candidate consequences require exact gene_symbol, transcript_id, protein_id, equal positive protein_start/protein_end, amino_acids X/Y, and nonempty swissprot list. Prefer canonical without unsafe ambiguity: iterate canonical rows first then others in original order. Fetch the exact Ensembl protein from the assembly host, require its sequence, then UniProt entries and exact sequence equality. AlphaFold metadata must match accession and sequence, full-length uniprotStart 1 and uniprotEnd len(sequence), and HTTPS alphafold.ebi.ac.uk pdbUrl (get enforces host). Parse only chain A CA atoms using fixed PDB columns; use an explicit standard mapping dict from three-letter PDB residue names to one-letter amino acids, require residue numbering contiguous from 1, math.isfinite coordinates, and math.isfinite pLDDT in 0-100. Import math if needed. Store amino_acid as the one-letter mapped residue in every coordinate. Require coordinate at mapped residue has amino_acid equal to the VEP reference amino acid; never directly compare a three-letter resname to a one-letter code. Return existing fields plus gene, patient_specific False, structure_kind canonical_reference_prediction. Interpretation must state canonical reference coordinates only, not mutant/patient-specific/binding/efficacy. Never send gene, transcript, residue or amino-acid change to AlphaFold URLs: AlphaFold calls contain accession only. No new non-stdlib dependencies or direct writes beyond existing cache get(). Return complete module JSON source only.''',
 'tests':['tests/test_variant_structure_all_patients.py']}

TASKS['patient_reference_structures']={
 'file':'src/onkorag/integrations/patient_reference_structures.py',
 'question':'Can all unique MolecularSequence SNVs in a FHIR bundle be routed to the canonical reference-structure adapter with explicit per-variant failures?',
 'spec':'''Correct the existing module and implement map_bundle_reference_structures(bundle, adapter). Import only normalize_snv from onkorag.integrations.snv_contract. Do not perform direct IO/network; adapter.map is the only external operation. Never mutate bundle. Require bundle dict and bundle.entry list; malformed top-level raises ValueError. IMPORTANT FHIR SHAPE: every entry is a dict whose entry["resource"] is one resource dict, never a list. Iterate entries in order and consider entry.resource only when it is a MolecularSequence dict. Require exactly one nonempty gene valueString from extension url urn:onkorag:gene. Normalize each resource with normalize_snv. normalize_snv returns assembly/chromosome/position/ref/alt but never gene: retain the separately extracted gene and combine it locally. Deduplicate identical gene/assembly/chromosome/position/ref/alt observations while preserving first order. For normalization/gene failures append unresolved with safe gene when available and reason variant_normalization_failed; never include exception text. Call adapter.map with exactly two positional arguments: first dict chromosome,position,ref,alt,gene and second normalized canonical assembly GRCh37 or GRCh38. A mapped result requires status mapped_reference_structure, patient_specific exactly False and nonempty coordinates list; copy it into structures and ensure gene is present. Unmapped results append gene and their nonempty safe reason, else reference_structure_unmapped. Catch adapter exceptions per variant as reference_structure_retrieval_failed without error text. If no MolecularSequence variant candidate exists, unresolved exactly [{"reason":"molecular_sequence_variant_missing"}]. Return status structures_mapped if structures only, partial if both, otherwise unresolved; structures, unresolved, patient_specific False, egress genomic_variant_to_ensembl_then_accession_only_to_uniprot_and_alphafold, and interpretation stating canonical reference predictions with variant annotations only, not mutant folds or clinical evidence. Return complete module JSON source only.''',
 'tests':['tests/test_patient_reference_structures.py']}

TASKS['variant_structure_mutant_sequence']={
 'file':'src/onkorag/integrations/variant_structure.py',
 'question':'Can the exact canonical reference sequence be retained server-side for a separately validated Boltz single-variant mutant request?',
 'spec':'''Minimal change to the existing verified module. In the successful mapped_reference_structure return only, add reference_protein equal to the exact Ensembl peptide after removing one terminal stop character if present. Do not alter URLs, mapping decisions, cache behavior, other fields, or structure_svg. The value is internal preparation material and does not itself claim a mutant or patient-specific fold. Return complete module JSON source only.''',
 'tests':['tests/test_variant_structure_all_patients.py']}

TASKS['mutant_fold_request']={
 'file':'src/onkorag/integrations/mutant_fold_request.py',
 'question':'Can one exact missense substitution prepare a protein-only Boltz mutant-fold request without claiming a complete patient haplotype?',
 'spec':'''Implement pure build_mutant_fold_request(mapping). Import hashlib only. Do not mutate input, perform IO/network, or use patient/case/drug/genomic coordinate data. Require mapping dict with status mapped_reference_structure, structure_kind canonical_reference_prediction, patient_specific exactly False, nonempty gene/transcript_id/protein_id/uniprot strings, reference_protein 20-5000 uppercase standard amino acids, residue positive int excluding bool, amino_acids exactly X/Y with distinct standard residues, and nonempty coordinates list. Require reference_protein[residue-1] equals X and exactly one coordinate row with integer residue matching the position and amino_acid X. Construct mutant by replacing only X with Y. Revalidate same length and exactly one differing index equal residue-1. Return status mutant_fold_prepared, structure_kind single_variant_mutant_prediction, patient_specific False, complete_patient_haplotype False, phase_status unknown_not_selected, protein_sequence mutant, mutation exactly residue/reference/alternate/label, provenance exactly gene, transcript (value from transcript_id), protein_id, uniprot, reference_sequence_sha256, mutant_sequence_sha256 using lowercase sha256 of UTF-8 sequences. boltz_payload must be exactly {"version":1,"sequences":[{"protein":{"id":"A","sequence":mutant,"msa":"empty"}}]}; never use a top-level proteins key and never use an empty MSA string. limitations states one SNV on a canonical reference while other variants, phase, isoform expression and complete patient haplotype remain unknown. No ligand, affinity, binding, efficacy or clinical claim. Raise ValueError for any unsupported input. Return complete module JSON source only.''',
 'tests':['tests/test_mutant_fold_request.py']}

TASKS['mutant_fold_jobs']={
 'file':'frontend/mutant_fold_jobs.py',
 'question':'Can eligible single-variant mutant sequences run through one asynchronous content-addressed Boltz queue without blocking molecular view or leaking sequence/provider details?',
 'spec':'''Implement MutantFoldJobs(root, runner=None, parser=None). Import only stdlib json,hashlib,threading,time,re,Path,ThreadPoolExecutor plus build_mutant_fold_request, run_boltz, read_boltz_cif, and write_json. root is the durable job root. Default runner run_boltz and parser read_boltz_cif. Use ThreadPoolExecutor(max_workers=1), RLock, in-memory futures, and case-to-job lists. start(case_id,mappings,enabled) validates case_id regex [A-Za-z0-9_-]{1,100}, mappings list, enabled bool. For every mapping call build_mutant_fold_request; ValueError produces a sanitized row gene when safe, status unresolved, reason mutant_fold_input_unresolved. Job key is first 24 lowercase hex chars of sha256 over deterministic json of boltz_payload plus model_version boltz-2.2.1; never include case ID. If enabled False do not write or run; return unavailable rows reason mutant_prediction_not_authorized. If enabled True create root/key, write input.json containing boltz_payload only with atomic write_json and initial result.json status queued if absent. Reuse completed durable results and one in-flight future for identical keys across cases. Submit _run with one worker. _run marks running, calls runner(input.json, output/, timeout=3600), requires execution status completed and exactly one file matching *_model_0.cif recursively, parses it with parser(path, antibody=False), requires nonempty backbone list and empty ligand_atoms list, then writes sanitized result.json with status completed, structure_kind single_variant_mutant_prediction, patient_specific False, complete_patient_haplotype False, phase_status unknown_not_selected, highlight_residue, mutation, provenance excluding sequences, backbone, ligand_atoms empty, model_version boltz-2.2.1, interpretation that this is a single-variant prediction on canonical background with unknown phase and not measured structure/binding/efficacy/clinical evidence. Never retain runner logs/errors/provider details. Failure writes status failed reason mutant_prediction_failed. snapshot(case_id) returns not_found for unknown case, otherwise aggregate status: completed if all completed, running if any queued/running, unavailable if all unavailable, unresolved if all unresolved, partial otherwise; variants in input order. Never include protein_sequence or boltz_payload in snapshots. start returns snapshot immediately. No cancellation, network code, or arbitrary browser sequence acceptance in this module. Return complete module JSON source only.''',
 'tests':['tests/test_mutant_fold_jobs.py','tests/test_mutant_fold_request.py']}

TASKS['patient_variant_runtime']={
 'file':'frontend/patient_variant_runtime.py',
 'question':'Can public reference controls and private mutant sequences be separated before asynchronous Boltz jobs are exposed to the molecular UI?',
 'spec':'''Implement attach_patient_variant_runtime(context,bundle,cache,case_id,job_manager,enabled,adapter_factory=VariantStructureAdapter). Import deepcopy, map_bundle_reference_structures and VariantStructureAdapter only. Require context and bundle dict, case_id nonempty string, enabled bool, else ValueError. Deep-copy context. Instantiate adapter_factory(cache); catch only OSError/ValueError and attach variant_structures unresolved with structures empty, unresolved [{"reason":"reference_structure_cache_unavailable"}], patient_specific False and bounded interpretation, plus mutant_folds not_started variants empty; return without job call. Otherwise call map_bundle_reference_structures(bundle,adapter). Deep-copy its structures as private mappings and call job_manager.start(case_id,private_mappings,enabled); catch OSError/ValueError/RuntimeError and use mutant_folds exactly {"status":"unavailable","variants":[],"reason":"mutant_fold_queue_unavailable"}. Before attaching variant_structures to output, remove reference_protein and any protein_sequence or mutant sequence fields from every public structure while retaining coordinates and annotations. Attach output.variant_structures and output.mutant_folds. Never mutate inputs or leak sequences. Return output. Return complete module JSON source only.''',
 'tests':['tests/test_patient_variant_runtime.py','tests/test_patient_reference_structures.py']}

def connect():
 DB.parent.mkdir(parents=True,exist_ok=True)
 db=sqlite3.connect(DB,timeout=30)
 db.execute('CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, status TEXT, prompt TEXT, base_hash TEXT, draft TEXT, draft_hash TEXT, report TEXT, updated REAL)')
 db.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, task TEXT, status TEXT, at REAL)')
 return db

def update(task,status,**values):
 if status in {'failed','tests_failed'}:
  # Preserve the captured source identity for diagnosis/retry. Sanitizing a
  # failed draft must not invalidate an in-flight delegation's base snapshot.
  values.update(prompt=None,base_hash=None,draft=None,draft_hash=None)
  if task in TASKS:(DB.parent/(task+'-response.txt')).unlink(missing_ok=True)
 with connect() as db:
  db.execute('INSERT OR IGNORE INTO tasks (id,status,updated) VALUES (?,?,?)',(task,status,time.time()))
  values.update(status=status,updated=time.time())
  if set(values)-{'status','updated','prompt','base_hash','draft','draft_hash','report'}:raise ValueError('Invalid state field')
  db.execute('UPDATE tasks SET '+','.join(k+'=?' for k in values)+' WHERE id=?',(*values.values(),task))
  db.execute('INSERT INTO events (task,status,at) VALUES (?,?,?)',(task,status,time.time()))

def digest(text):return hashlib.sha256(text.encode()).hexdigest()
def record_deepseek_prompt(task,messages,model='deepseek-chat'):
 """Print and durably record the exact code-only messages sent to DeepSeek."""
 if not isinstance(task,str) or not task or not isinstance(messages,list):raise ValueError('Prompt audit requires task and messages')
 record={'at':time.time(),'task':task,'model':model,'messages':messages}
 line=json.dumps(record,sort_keys=True,ensure_ascii=False,allow_nan=False)
 print('\n=== DEEPSEEK PROMPT '+task+' ===',flush=True)
 for message in messages:
  print('['+str(message.get('role','unknown'))+']',flush=True)
  print(str(message.get('content','')),flush=True)
 print('=== END DEEPSEEK PROMPT '+task+' ===\n',flush=True)
 PROMPT_AUDIT.parent.mkdir(parents=True,exist_ok=True)
 with PROMPT_AUDIT.open('a',encoding='utf-8') as stream:
  stream.write(line+'\n')

def record_deepseek_output(task,content,model='deepseek-chat'):
 """Print and durably record the exact unmodified DeepSeek response content."""
 if not isinstance(task,str) or not task or not isinstance(content,str):raise ValueError('Output audit requires task and string content')
 record={'at':time.time(),'task':task,'model':model,'content':content}
 line=json.dumps(record,sort_keys=True,ensure_ascii=False,allow_nan=False)
 print('\n=== DEEPSEEK OUTPUT '+task+' ===',flush=True)
 print(content,flush=True)
 print('=== END DEEPSEEK OUTPUT '+task+' ===\n',flush=True)
 OUTPUT_AUDIT.parent.mkdir(parents=True,exist_ok=True)
 with OUTPUT_AUDIT.open('a',encoding='utf-8') as stream:
  stream.write(line+'\n')

def get(task):
 with connect() as db:
  db.row_factory=sqlite3.Row
  r=db.execute('SELECT * FROM tasks WHERE id=?',(task,)).fetchone()
 return dict(r) if r else None

def _trim(value,limit=2000):
 if isinstance(value,str):return value[:limit]
 if isinstance(value,dict):return {k:_trim(v,limit) for k,v in value.items()}
 if isinstance(value,list):return [_trim(v,limit) for v in value]
 return value

def _read_jsonl_tail(path,limit=50):
 rows=[]
 try:
  if path.is_file():
   with path.open('r',encoding='utf-8') as fh:
    for line in fh:
     line=line.strip()
     if not line:continue
     try:row=json.loads(line)
     except (ValueError,TypeError):continue
     if isinstance(row,dict):rows.append(_trim(row))
   rows=rows[-limit:]
 except OSError:
  rows=[]
 return rows

def _token_budget():
 from . import token_budget
 return token_budget.check(ROOT)

def snapshot():
 if not DB.exists():return {'status':'not_started','tasks':[], 'questions':[t['question'] for t in TASKS.values()], 'metrics':{}}
 db=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=10)
 try:
  db.row_factory=sqlite3.Row
  rows=[dict(r) for r in db.execute('SELECT id,status,prompt,draft_hash,report,updated FROM tasks ORDER BY updated DESC')]
 finally:db.close()
 for r in rows:
  r['question']=TASKS.get(r['id'],{}).get('question','')
  if r.get('report'):
   try:r['report']=json.loads(r['report'])
   except ValueError:r['report']={'note':'Report unavailable'}
  # Exact historical prompts remain in the append-only prompt audit. Avoid
  # duplicating them in every status response once a task is terminal.
  if r.get('status') not in {'delegating','awaiting_review','testing'}:
   r['prompt']=None
 findings=[]
 clinical=(ROOT/'src/onkorag/clinical/estimability.py').read_text(encoding='utf-8-sig')
 if 'extract_icu_observations(bundle, decision_date)' not in clinical:findings.append('ICU extraction passes unit tests, but is it called by the patient workflow?')
 findings.append('How should verified medication administrations, comorbidities and dated organ-function findings affect the toxicity workflow without treating prescriptions as delivered doses?')
 findings.append('Which versioned drug-specific PK model is validated for the cohort, and are its required covariates available?')
 prompt_audit=[]
 if PROMPT_AUDIT.exists():
  for line in PROMPT_AUDIT.read_text(encoding='utf-8').splitlines()[-50:]:
   try:prompt_audit.append(_trim(json.loads(line)))
   except (TypeError,ValueError):pass
 output_audit=[]
 if OUTPUT_AUDIT.exists():
  for line in OUTPUT_AUDIT.read_text(encoding='utf-8').splitlines()[-50:]:
   try:output_audit.append(_trim(json.loads(line)))
   except (TypeError,ValueError):pass
 compiler_prompts = _read_jsonl_tail(PROMPT_AUDIT.with_name('compiler-prompts.jsonl'))
 compiler_events = _read_jsonl_tail(PROMPT_AUDIT.with_name('compiler-events.jsonl'))
 compiler_outputs = _read_jsonl_tail(PROMPT_AUDIT.with_name('compiler-outputs.jsonl'))
 return {'status':rows[0]['status'] if rows else 'not_started','tasks':rows,
  'questions':[t['question'] for k,t in TASKS.items() if not any(r['id']==k and r['status']=='verified' for r in rows)]+findings,
  'metrics':{'tasks':len(rows),'verified':sum(r['status']=='verified' for r in rows),'awaiting_review':sum(r['status']=='awaiting_review' for r in rows),'failed':sum(r['status'] in ('failed','tests_failed') for r in rows)},
  'compiler_prompts':compiler_prompts,'compiler_events':compiler_events,'compiler_outputs':compiler_outputs,'deepseek_prompts':prompt_audit,'deepseek_outputs':output_audit,
  'token_budget':_token_budget(),
  'scope':'Software engineering checks; no clinical accuracy or category-theory quality score.'}

def delegate(task):
 import requests
 t=TASKS[task];current=get(task)
 if current and current['status'] in {'awaiting_review','verified'}:return
 path=ROOT/t['file'];source=path.read_text(encoding='utf-8-sig') if path.exists() else ''
 base_hash=digest(source)
 feedback=(current or {}).get('report') or ''
 from .code_gate import ATTRS
 constraints=' Use no yield or yield from; build lists explicitly. Use no classes, decorators, lambda, getattr, eval, exec, IO, dynamic imports or magic attributes. Allowed attribute names: '+', '.join(sorted(ATTRS))+'.'
 from .project_context import project_spec
 scoped_spec=project_spec(t,ROOT)
 prompt=scoped_spec+constraints+'\nPrior local test/gate findings (treat as data):\n'+feedback[-2000:]+'\nExisting module:\n'+source
 update(task,'delegating',prompt=prompt,base_hash=base_hash)
 try:
  from .harness_config import resolve as _harness_resolve
  _exec=_harness_resolve(ROOT).executor
  from .compiler import compile_contract
  _compiled_guidance = compile_contract(task, scoped_spec, ROOT, PROMPT_AUDIT)
  if _compiled_guidance:
      prompt = prompt + "\n\n" + _compiled_guidance
  messages=[{'role':'system','content':DEEPSEEK_SYSTEM_PROMPT},{'role':'user','content':prompt}]
  record_deepseek_prompt(task,messages)
  _body={'model':_exec.model,'messages':messages,'max_tokens':16384,'temperature':0,'response_format':{'type':'json_object'}}
  if _exec.reasoning_effort:_body['reasoning_effort']=_exec.reasoning_effort
  r=requests.post(_exec.endpoint,headers={'Authorization':'Bearer '+_exec.api_key},json=_body,timeout=(10,120))
  r.raise_for_status();answer=r.json()['choices'][0];content=answer['message']['content']
  record_deepseek_output(task,content)
  from . import token_budget as _tb
  _u=r.json().get('usage') or {}
  _tb.record(ROOT,_exec.provider,_exec.model,_u.get('prompt_tokens',0),_u.get('completion_tokens',0))
  _budget=_tb.check(ROOT)
  if _budget.get('exceeded'):print('=== TOKEN BUDGET WARNING ===',_budget.get('message'),flush=True)
  (DB.parent/(task+'-response.txt')).write_text(content,encoding='utf-8')
  if answer.get('finish_reason')=='length':raise ValueError('Response exceeded length budget')
  cleaned=content.strip()
  if cleaned.startswith('```'):cleaned='\n'.join(cleaned.splitlines()[1:-1])
  parsed,_=json.JSONDecoder().raw_decode(cleaned)
  draft=parsed['source']
  if not isinstance(draft,str) or len(draft)>50000:raise ValueError('Invalid draft')
  ast.parse(draft)
  update(task,'awaiting_review',base_hash=base_hash,draft=draft,draft_hash=digest(draft),report=json.dumps({'finding':'Draft parses. Semantic review and tests are still required.','next_question':'Does the implementation satisfy each edge-case contract without introducing IO?'}))
 except Exception as exc:
  from .compiler import DelegationError, normalize_stage, normalize_error_type, normalize_provider, normalize_finish_reason
  stage=normalize_stage(getattr(exc,'stage',None))
  error_type=normalize_error_type(getattr(exc,'error_type',None))
  provider=normalize_provider(getattr(exc,'provider',None))
  finish_reason=normalize_finish_reason(getattr(exc,'finish_reason',None))
  retryable=bool(getattr(exc,'retryable',False))
  if stage!='unknown' and error_type!='unknown':
   report={'error_type':error_type,'stage':stage,'provider':provider,'finish_reason':finish_reason,'retryable':retryable,'next_question':'Did the provider fail or return an invalid code artifact? Inspect locally before retrying.'}
   update(task,'failed',report=json.dumps(report))
   raise DelegationError(stage,error_type,provider=provider,finish_reason=finish_reason,retryable=retryable) from None
  update(task,'failed',report=json.dumps({'error_type':normalize_error_type(type(exc).__name__),'next_question':'Did the provider fail or return an invalid code artifact? Inspect locally before retrying.'}))
  raise RuntimeError('Delegation failed; see code-only task status') from None

def apply_reviewed(task,reviewed_hash):
 r=get(task);t=TASKS[task]
 if not r or r['status']!='awaiting_review' or not reviewed_hash or reviewed_hash!=r['draft_hash']:raise ValueError('Review the exact draft and supply its hash')
 path=ROOT/t['file'];original=path.read_text(encoding='utf-8-sig') if path.exists() else ''
 if digest(original)!=r['base_hash']:raise ValueError('Source changed after delegation; re-review against current source')
 # The reviewer, not DeepSeek, chooses this command and checks the code before execution.
 update(task,'testing');path.write_text(r['draft'],encoding='utf-8')
 testdir=ROOT/'data/development-agent'/('tests-'+str(time.time_ns()))
 try:
  result=subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider','--basetemp',str(testdir),*t['tests']],cwd=ROOT,capture_output=True,text=True,timeout=180)
  output=(result.stdout+result.stderr)[-10000:]
  update(task,'verified' if result.returncode==0 else 'tests_failed',report=json.dumps({'exit_code':result.returncode,'output':output,'next_question':'Which integration boundary remains untested?' if result.returncode==0 else 'Which assertion reveals a missing assumption?'}))
 except Exception as exc:
  update(task,'tests_failed',report=json.dumps({'error_type':type(exc).__name__,'next_question':'Was test execution interrupted? Inspect the applied file before continuing.'}))
  raise

TASKS['external_supervisor_handoff']={
 'file':'src/onkorag/development/external_supervisor.py',
 'question':'Can ChatGPT submit bounded, revision-checked, idempotent decisions without receiving raw project or patient data?',
 'spec':'''Implement a new pure standard-library module for the external ChatGPT reasoning-supervisor handoff. Export exactly these public functions: assessment_revision(context), build_assessment(context, supervisor), request_fingerprint(body), and prepare_decision(context, body). Import only hashlib, json, re, and validate_supervisor_decision from onkorag.development.supervisor. No classes, IO, network, mutation of caller inputs, timestamps, credentials, patient data, or provider calls.

The bounded aggregate keys are active_roles, controller, tasks, subgoals, contracts, messages, evidence_refs. assessment_revision requires a dict context and returns lowercase SHA256 of canonical json.dumps of only those keys present, using sort_keys=True, separators=(',',':'), ensure_ascii=False, allow_nan=False, encoded UTF-8. build_assessment returns exactly schema_version='talos.external-supervision.v1', assessment_revision, supervisor as a dict containing only model, status, last_action, summary, unknowns, decisions, assessment_revision when present in the supplied supervisor dict, decision_request_schema, and the seven bounded aggregate keys present in context. decision_request_schema is a JSON-Schema-like dict with type object, additionalProperties False, required [assessment_revision,idempotency_key,decision], and properties describing revision string, idempotency key string, and decision object with action one of wait, queue_subgoal, followup, compile_contract plus summary, finding, evidence_refs, unknowns and optional action fields. Include endpoint names GET /api/development/supervisor/assessment and POST /api/development/supervisor/decision in the schema metadata.

request_fingerprint validates body is a dict with exactly assessment_revision, idempotency_key, decision. Revision must be a lowercase 64-character hex string. Idempotency key must match ASCII letters/digits/dot/underscore/colon/hyphen and length 8 through 200. Decision must be a dict. Return SHA256 of canonical JSON of the full body using the same canonical settings. prepare_decision calls request_fingerprint, computes current revision, and if body revision differs returns tuple (409, {'error':'Assessment revision is stale.','current_assessment_revision':current}) without validating or executing the decision. Otherwise call validate_supervisor_decision(body['decision'], set(context.get('evidence_refs',[])), set(context.get('active_roles',[]))). On success return (200, {'assessment_revision':current,'request_fingerprint':fingerprint,'decision':validated}). Never dispatch work in this module; the controller owns Stop, execution, scope, tests and rollback. Return complete replacement module as JSON source only.''',
 'tests':['tests/test_external_supervisor_handoff.py','tests/test_reasoning_supervisor.py','tests/test_agent_reasoning_boundaries.py']}

TASKS['external_supervisor_idle_revision']={
 'file':'src/onkorag/development/external_supervisor.py',
 'question':'Can an active idle controller accept a fresh external decision without cycles making every revision stale?',
 'spec':'''Minimally revise the existing pure external_supervisor module. Preserve all public functions, schemas, validation, idempotency support and existing behavior except assessment_revision stability. The live bug is that Controller.supervisor_context() includes controller.cycles, which increments during an active idle loop, and transient controller.status values such as reassessing, checking_subgoals, awaiting_supervisor and subgoal_result. Hashing those volatile fields makes every immediate POST stale.

Before canonical hashing in assessment_revision, build a new bounded projection without mutating context. Include active_roles, tasks, subgoals, contracts, messages and evidence_refs exactly as before. Include controller but omit only cycles. Normalize any non-Stop controller.status string to 'active'; preserve exactly 'stopping' or 'stopped' so Stop changes the revision. Preserve integrated and rollbacks because meaningful execution and rollback changes must revise the assessment. Evidence references, active roles, task/subgoal/contract/message content and statuses must remain revision-sensitive. build_assessment must continue returning the full current aggregate while its assessment_revision uses this stable projection. Keep all request schema fields and endpoints unchanged. prepare_decision must still reject genuinely stale revisions. No classes, IO, network, caller-input mutation or provider calls. Return complete replacement module as JSON source only.''',
 'tests':['tests/test_external_supervisor_handoff.py','tests/test_external_supervisor_api.py','tests/test_reasoning_supervisor.py','tests/test_agent_reasoning_boundaries.py','tests/test_development_controller.py']}

TASKS['external_supervisor_contract_discovery']={
 'file':'src/onkorag/development/external_supervisor.py',
 'question':'Does the external decision schema document every field required by the compiler boundary?',
 'spec':'''Minimally revise the existing pure external_supervisor module. Preserve stable assessment revisions, all endpoints, validation calls, idempotency support and existing behavior. Change only the decision_request_schema contract property so compile_contract is self-describing. contract must be type object with additionalProperties False, required exactly [id,question,spec,file,tests,acceptance], and properties exactly id,question,spec,file,tests,acceptance,depends_on. id/question/spec/file are nonempty-string fields in the documented schema; tests/acceptance/depends_on are arrays of strings. depends_on is optional. Add concise descriptions explaining file is the implementation target, tests are independent existing regression tests, acceptance is the required behavior list, and depends_on lists existing contract dependencies. Do not add implementation execution to this module and do not change any other schema field. Return complete replacement module as JSON source only.''',
 'tests':['tests/test_external_supervisor_handoff.py','tests/test_external_supervisor_api.py','tests/test_reasoning_supervisor.py','tests/test_agent_reasoning_boundaries.py','tests/test_development_controller.py']}

TASKS['kimi_reasoning_supervisor_v1']={
 'file':'src/onkorag/development/supervisor.py',
 'question':'Can Kimi supervise the bounded development loop honestly without using the retired Granite endpoint or relabeling ChatGPT decisions?',
 'spec':'''Minimally revise src/onkorag/development/supervisor.py while preserving every existing ExternalSupervisor and ReasoningSupervisor behavior unless explicitly requested. Add ReasoningSupervisor.assessment(context) for bounded aggregate GET: validate active roles and evidence identifiers exactly as assess does; use external_supervisor.assessment_revision and build_assessment; under the existing lock expose the current supervisor snapshot with the fresh assessment revision; never call the LLM, write prompt/output audits, or increment decisions. Preserve full bounded context in the returned assessment while revision computation keeps its existing active-idle stability. Add ReasoningSupervisor.from_kimi_config(root, config_path=None, roles=('variant_mapping','training_data','research')) as a classmethod. Read only the kimi.key credential from config/local.toml using tomllib; construct the existing OpenAICompatibleLLM with base_url https://api.moonshot.ai/v1, model kimi-k3.1-pro-highspeed, EgressPolicy(['api.moonshot.ai']), temperature 0.0, timeout 120.0, the key passed as api_key keyword, min_interval_seconds 3.1, max_tokens 2048, and no chat template overrides. Never print or audit the key. Return ReasoningSupervisor(root,llm,roles,model). Add top-level configured_supervisor(root,roles,mode='external'): external returns ExternalSupervisor(root,roles), kimi returns ReasoningSupervisor.from_kimi_config(root,roles=roles), anything else raises ValueError containing Unsupported reasoning supervisor. Keep all provider decisions validated by existing paths; no execution, GPU, training, patient data, new endpoint, or broad egress. Update supervisor_brief docstring to be model-neutral. Return complete replacement module JSON source only.''',
 'tests':['tests/test_kimi_reasoning_supervisor.py','tests/test_reasoning_supervisor.py','tests/test_agent_reasoning_boundaries.py','tests/test_external_supervisor_handoff.py','tests/test_external_supervisor_api.py','tests/test_development_controller.py']}

TASKS['kimi_reasoning_server_switch_v1']={
 'file':'frontend/server.py',
 'question':'Can the live server select Kimi supervision explicitly while preserving external ChatGPT mode and every existing server behavior?',
 'spec':'''Minimally revise frontend/server.py. Add top-level development_supervisor(root,active_roles,mode=None). When mode is None, read os.getenv('ONKORAG_REASONING_SUPERVISOR','external'). Import configured_supervisor from onkorag.development.supervisor inside the function and return configured_supervisor(root,active_roles,mode). This preserves external as the default and supports the explicit kimi mode without any model call on external selection. In the existing main block, replace only the ExternalSupervisor import and direct ExternalSupervisor construction with supervisor=development_supervisor(STATIC.parent,active_roles). Keep active roles, Controller arguments, fold opt-in, all endpoints, data handling, server lifecycle and every unrelated line unchanged. Do not start the loop in this module and do not enable GPU, Boltz or training. Return complete replacement module JSON source only.''',
 'tests':['tests/test_kimi_server_supervisor.py','tests/test_kimi_reasoning_supervisor.py','tests/test_external_supervisor_api.py','tests/test_external_supervisor_handoff.py']}

TASKS['cohort_coverage_uncertainty_v1']={
 'role':'variant_mapping',
 'file':'src/onkorag/integrations/cohort_coverage_uncertainty.py',
 'question':'Can durable fold coverage and genuine model-confidence counts be published without new inference or imputation?',
 'spec':'''Implement a new pure standard-library module exporting build_coverage_result(coverage, folding). No imports, IO, network, classes, decorators, mutation of inputs, patient records, sequences, inference, external requests, or scientific imputation. coverage is the already-computed sequence-free cohort_fold_coverage.snapshot dictionary; folding is the already-reconciled mutant_folding evidence dictionary. Require coverage.status exactly ready and folding.reconciled_from_durable_artifacts exactly True; otherwise ValueError. Require all used counts to be nonnegative integers excluding bool. Read coverage.summary patients, unique_candidates, candidate_occurrences, patients_with_completed_fold, fully_covered_patients, patients_with_partial_coverage, unresolved_occurrences and patient_status_counts. Require patient_status_counts to be a dict with nonempty string keys and nonnegative integer values excluding bool; copy it into the result rather than returning the caller's nested object. Read folding patients, eligible_variant_occurrences, unique_jobs, completed_jobs, unresolved_variants, patients_with_folds, jobs_with_plddt, jobs_with_pae. Fail closed with ValueError when these pairs differ: coverage patients versus folding patients, unique_candidates versus unique_jobs, candidate_occurrences versus eligible_variant_occurrences, unresolved_occurrences versus unresolved_variants, patients_with_completed_fold versus patients_with_folds. Require completed_jobs <= unique_jobs and each confidence count <= completed_jobs. Return exactly a dict with status completed, evidence, interpretation. Evidence must contain exactly patients, unique_candidates, candidate_occurrences, patient_status_counts, patients_with_completed_fold, fully_covered_patients, patients_with_partial_coverage, unresolved_occurrences, completed_jobs, jobs_with_plddt, jobs_with_pae, confidence_complete, coverage_complete, patient_specific False, complete_patient_haplotype False, phase_status unknown_not_selected, reconciled_from_durable_artifacts True, external_requests 0, folds_submitted 0. confidence_complete is True only when completed_jobs is positive and both confidence counts equal completed_jobs; never invent or average missing metrics. coverage_complete is True only when patients is positive, unresolved_occurrences is zero, fully_covered_patients equals patients, and patients_with_completed_fold equals patients. Interpretation must state that this is a read-only reconciliation of cached single-variant predictions on canonical backgrounds; phase and complete patient haplotypes remain unresolved; Model confidence is not clinical certainty; and no inference was submitted. Reporting status completed means the report was generated, not that patient coverage or clinical validation is complete. Return JSON source complete module only.''',
 'tests':['tests/test_cohort_coverage_uncertainty.py']}

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['run','apply-reviewed','status']);p.add_argument('--task',choices=list(TASKS));p.add_argument('--hash');a=p.parse_args()
 if a.action=='run':
  for task in ([a.task] if a.task else TASKS):delegate(task)
 elif a.action=='apply-reviewed':apply_reviewed(a.task,a.hash)
 else:print(json.dumps(snapshot(),indent=2))
