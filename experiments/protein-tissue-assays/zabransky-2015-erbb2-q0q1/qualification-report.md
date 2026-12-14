# Zabransky 2015 ERBB2 V777L — Q0/Q1 qualification report

## Decision

**Overall qualification: `unqualified`.**

The Q0/Q1 package freezes the identity and integrity of 12 selected public source files, records their provenance and use-rights boundaries, independently maps the declared ERBB2 V777L change to candidate RefSeq references, and inventories 27 experimental-context records. It does **not** establish the complete assayed clone haplotypes, exact clone-to-assay linkage, derivative-model/training rights, or linked replicate-level molecular and longitudinal cellular measurements.

Consequently:

- `exact_reference_control_and_target_gate_passed=false`;
- `eligible_for_activity_fit=false`;
- `eligible_for_cell_rate_fit=false`;
- `patient_genotype_verified=false`;
- no ISPY1 transfer is permitted;
- `clinical_release=false`.

An integrity/validation pass applies only to the checks in `validation-receipt.json`; it does not change this scientific qualification.

## 1. Scope and evidence hierarchy

This report covers **Q0/Q1 only** from the M2 assay-qualification plan:

- Q0: source identity, immutable bytes, provenance, retrieval outcomes, privacy scope, and use rights.
- Q1: candidate reference mapping, declared variant identity, cached-structure sequence reconciliation, and experimental-context inventory.

The primary article is Zabransky et al., “HER2 missense mutations have distinct effects on oncogenic signaling and migration,” DOI `10.1073/pnas.1516853112`, PMID `26508629`, PMCID `PMC4653184`.

Evidence classes remain distinct. The article HTML/PDF and supplement are processed publication narratives, methods, figures, and summary tables—not raw replicate observations. RefSeq FASTA/GenBank records are curated reference sequences and annotations—not sequences recovered from the assayed clones. Europe PMC and repository policy documents support metadata/rights decisions. No figure values were treated as raw measurements.

## 2. Q0 source and provenance freeze

The selected source freeze contains **12 files totaling 7,235,038 bytes**. Each file has a declared local path, source/final URL, retrieval timestamp and method, content type, byte count, SHA-256, evidence class, and human-data scope in `source-ledger.json`. Validation independently recomputed every declared byte count and SHA-256.

| Source ID | Frozen file | Bytes | SHA-256 |
|---|---|---:|---|
| `zabransky_article_html` | `sources/zabransky-2015-pmc4653184.html` | 213,737 | `e5a8bda2c46fa897d8d61242ecd7519700bce3d40a53f44c03b0c3d7550cc56a` |
| `zabransky_article_pdf` | `sources/pnas.201516853.pdf` | 1,795,129 | `85c38d71cee4aa6ded9dc61007cd077514fc4782a0058cd2cfb50eacb2fecd31` |
| `zabransky_supplement` | `sources/pnas.1516853112.sapp.pdf` | 4,995,910 | `c76abc033c9d8442d94e55db287800988593f197cf6b235dcbc9e6afbc11f047` |
| `europepmc_article_metadata` | `sources/europepmc-26508629-metadata.json` | 1,323 | `d8a85ab1b1afa309a3ae7e83ff063c368c6a84c7b26e34b9a3eff0eeab05c6a0` |
| `pmc_copyright` | `sources/pmc-copyright.html` | 85,464 | `1b5e29c635033c388b116733805f95ef6a44af2840261ae6b440da440fbc232b` |
| `ncbi_data_use_policy` | `sources/ncbi-data-use-policies.html` | 38,974 | `c99a36bb9daa8c6d14dc505a11a860a8a9cca7a5c94bf5c3961542decf563dad` |
| `nm_004448_3_fasta` | `sources/NM_004448.3.fasta` | 4,828 | `98ad2f0511f1edf115dbf4797886188ceb467f24b945e333ee2e74e2086196fa` |
| `nm_004448_3_genbank` | `sources/NM_004448.3.gb` | 34,944 | `0f8ecfb7e221739df7a419363c1a45f194ba10a5e7f6f5210b6862acc125919f` |
| `nm_004448_4_fasta` | `sources/NM_004448.4.fasta` | 4,720 | `b084ff72d75e7d55f98a876db14837b6317fb36d1b8660a8fa1244a7459673d6` |
| `nm_004448_4_genbank` | `sources/NM_004448.4.gb` | 38,228 | `8c501b1bc4c3b706ef95933c5bd72eb7e0afe87c0fe0511febcc5a01303bfccc` |
| `np_004439_2_fasta` | `sources/NP_004439.2.fasta` | 1,362 | `a9ac554ecdf4e6388f44855712c5fb2dbf2d5148b7752855e2b71e3b44dfe589` |
| `np_004439_2_genbank` | `sources/NP_004439.2.gb` | 20,419 | `9607cc889e26219f08d024f62a0b9d1ff34c29c7f2ec270e729ca45b8d8e22d5` |

PDF validation established:

- article PDF: 10 pages, 10 extracted pages, valid PDF signature;
- supplement PDF: 22 pages, 22 extracted pages, valid PDF signature.

Eight unsuccessful or non-target retrieval responses are preserved separately in the source ledger. They are excluded from the selected 12-file total and are not used as article-content evidence. These include the two initial 1,817-byte HTML “Preparing to download” responses; the later verified PDF downloads are the files listed above. No supplemental AVI videos were downloaded.

The derived sequence evidence is `derived/sequence-validation.json`, SHA-256 `6c0abe9b2e41e8056c68c3354b0c18c8dc8e3eccda6dcf790785103c932a8ac3`, produced by the frozen `validate_sequences.py` transformation. It is derived evidence, not an additional selected source file.

## 3. Q0 rights, privacy, and permitted use

Rights status is **`unresolved_fail_closed`**, not an open-use approval.

### Article and supplement

- Reading the publicly retrieved article/supplement and extracting factual source, variant, methods, and context metadata for Q0/Q1 is recorded as permitted.
- No explicit open license was found in the retrieved article or supplement.
- Europe PMC records `isOpenAccess="N"`.
- Article/supplement redistribution is classified as restricted.
- Derivative-model rights are unknown; training permission is `unknown_fail_closed`.
- Local qualification copies may be retained under the package contract without claiming redistribution rights.

### NCBI reference records

- Research use is recorded as permitted.
- NCBI states that NCBI itself places no restrictions on molecular-data use/distribution, but also that it cannot grant unrestricted permission concerning all submitted information.
- This receipt therefore does not claim blanket sequence redistribution or derivative rights; redistribution and derivative-model rights remain unknown, with training fail-closed under this receipt.

### Privacy and missing numeric data

- The package uses established cell lines and public reference records, not patient records.
- Donor identifiers are not reported; no restricted data were accessed.
- No raw replicate-level numeric observation file was downloaded or available in the source package.
- No figure digitization was performed, so no numeric-observation rights assessment is claimed.
- Neither authors nor rights holders were contacted; unresolved rights are reported rather than bypassed.

## 4. Q1 reference and V777L mapping

### Reference protein

Independent reconstruction from the frozen FASTA/GenBank records established:

- protein: `NP_004439.2`, 1,255 aa;
- normalized sequence SHA-256: `a5f256fc653515d110f6dd48ad55b8ea21bf6d45af33b7f5c182c6c31455b636`;
- 1-based residues: N427, I767, V777, and Y1248.

### Candidate transcripts

The article does not declare a transcript accession. `NM_004448.3` is a temporally compatible 2015 candidate and `NM_004448.4` is the current candidate; temporal compatibility is not evidence of what the article used.

| Transcript | CDS, 1-based | CDS length | Translation vs. NP_004439.2 | V777 codon | `c.2329G>T` transcript position |
|---|---|---:|---|---|---:|
| `NM_004448.3` | 262..4029 | 3,768 nt | exact match | GTG | 2590 |
| `NM_004448.4` | 176..3943 | 3,768 nt | exact match | GTG | 2504 |

The two coding sequences are identical, while the complete transcript sequences differ. On either candidate CDS, the declared `c.2329G>T` changes GTG to TTG and encodes V777L, giving the candidate protein mapping `NP_004439.2:p.Val777Leu`. Genomic HGVS remains unknown.

This is an exact mapping of the **declared reference-plus-V777L reconstruction only**. It does not prove the complete biological clone haplotype.

## 5. Cached-structure reconciliation and the N427K/K427N issue

Read-only reconstruction against cached structure-audit hashes produced:

| Cached job | Difference(s) from NP_004439.2 | Reconstructed normalized sequence SHA-256 | Interpretation |
|---|---|---|---|
| `0bab4e98f16890d9d7e56494` | p.N427K | `2ff7f7cd287950e4eb1dc6b791e24cf51e446774dfa26dc94aa1e727d9b1b73c` | Not the reference and not a V777L-only candidate |
| `36d5340d6c4e2c12896d9bf7` | p.V777L only | `c89a2c1ddbc5d0434c1135e6267164e48dff68415a355e71f82204c9ff15dfab` | Exact declared reference-plus-V777L sequence match; complete assayed clone match unknown |
| `8aaacc2b03e5d8d7520d3e06` | p.I767M only | `b0f6e0fb0a4f09de4d3a76410e13d1d5139fe7498197272f6d432c11eb5be8cc` | Different variant; not a V777L structure |

The earlier apparent **K427N** mismatch was relative to the first cached K427-containing sequence. Against the actual `NP_004439.2` reference, that cached sequence instead carries **p.N427K**, while the V777L candidate differs only by V777L.

The provenance of K427 in the first cached sequence remains **unknown**. It must not be labeled benign, germline, engineered, canonical, or an isoform without evidence. No new fold was performed.

Complete assayed transcript/protein sequences, broader background alleles, phasing outside the targeted region, tags/truncations, exact post-Cre sequence, and complete clone sequence hashes remain unknown. Reference-plus-variant reconstruction is therefore insufficient for exact structure reuse or biological-haplotype qualification.

## 6. Engineering and assay inventory

The article/supplement report three recombinant AAV targeting vectors, with V777L on Vector 2, neomycin-selected clones, and Cre-mediated selection-cassette removal. Targeted-region genomic DNA and cDNA Sanger sequencing support the reported expressed single-copy knock-in. At least two clones were isolated per mutation and parental background, and parental STR authentication is reported.

These data do not supply exact clone-to-assay mapping, complete assayed haplotypes, derivative STR reports, or mycoplasma status.

The preferred context is:

- MCF-10A HER2 V777L, heterozygous endogenous knock-in;
- 2D assay medium with 1% charcoal/dextran-stripped FBS and **0.2 ng/mL EGF**;
- parental MCF-10A and Targeted WT 1/2/3 retained as separate controls;
- molecular endpoint pHER2 Tyr1248 normalized to total HER2;
- cellular endpoint based on Beckman Coulter counts normalized to each line’s average first-time-point measurement.

The preferred context remains `partial`: displayed blots and summary proliferation results exist, but raw normalized replicate ratios and raw longitudinal counts do not. Nominal cell-line/condition agreement does not establish sister-well or time linkage.

Known molecular methods include pHER2 Tyr1248 antibody Millipore 06-229, total-HER2 antibody Cell Signaling Technology 2242, and GAPDH 5174; antibody lots, raw band intensities, exposure/linear-range evidence, and replicate-level uncertainty are unknown. White lines in several figures denote removed/cropped lanes whose identities are not supplied.

The cellular methods report 20,000 cells per well in six-well dishes, medium changes every third day, and main-figure days 1, 3, 5, and 7. Figure 2B reports `n >= 6` per cell line and two independent experiments; Supplementary Fig. S2C reports `n >= 5`, two experiments, and a day-7 summary. Plate/batch/well hierarchy and technical-replicate relationships are unresolved. No separate apoptosis/death time course is reported, so separate proliferation and death rates are not identifiable from the available summaries.

## 7. All 27 context records and distinctions

These are source-reported cell-line/condition contexts, **not** 27 resolved plates, wells, clones, or biological replicates. Every record retains explicit unknown fields and `clinical_release=false`.

| # | Context ID | State | Distinction retained |
|---:|---|---|---|
| 1 | `mcf10a-parental-egf0.2` | partial | Parental MCF-10A control; endogenous HER2; 0.2 ng/mL EGF; separate from targeted-WT clones |
| 2 | `mcf10a-targeted-wt1-egf0.2` | partial | Targeted WT 1 control; 0.2 ng/mL EGF; exact complete control haplotype unknown |
| 3 | `mcf10a-targeted-wt2-egf0.2` | partial | Targeted WT 2 control; 0.2 ng/mL EGF; not pooled with WT 1 or WT 3 |
| 4 | `mcf10a-targeted-wt3-egf0.2` | partial | Targeted WT 3 control; 0.2 ng/mL EGF; not pooled with other controls |
| 5 | `mcf10a-v777l-single-ki-egf0.2` | partial | **Preferred** endogenous heterozygous V777L single-KI; 0.2 ng/mL EGF; Fig. 2A/2B and S2C; raw linked replicates absent |
| 6 | `mcf10a-v777l-single-ki-egf0` | partial | Same nominal V777L line but EGF-free; Fig. S2 signaling/growth; not interchangeable with 0.2 ng/mL EGF |
| 7 | `mcf10a-v777l-single-ki-egf20` | partial | V777L single-KI at 20 ng/mL EGF; S2C growth summary; no preferred untreated molecular observation inventoried |
| 8 | `mcf10a-pik3ca-e545k-control-egf0.2` | partial | Separate PIK3CA E545K control without ERBB2 V777L; 0.2 ng/mL EGF; Fig. 5 molecular summary only |
| 9 | `mcf10a-v777l-pik3ca-e545k-dki-egf0.2` | partial | V777L plus PIK3CA E545K double-KI; 0.2 ng/mL EGF; not a substitute for single V777L KI |
| 10 | `mcf10a-pik3ca-e545k-control-egf0` | partial | Separate PIK3CA E545K control; EGF-free; Fig. 5/S5A; raw counts unavailable |
| 11 | `mcf10a-v777l-pik3ca-e545k-dki-egf0` | partial | V777L/PIK3CA E545K double-KI; EGF-free; distinct genetic and ligand context |
| 12 | `mcf7-parental-serum-starved` | partial | MCF7 parental; 0.5% charcoal/dextran-stripped FBS; parental PIK3CA background; signaling context |
| 13 | `mcf7-parental-serum-supplemented` | partial | MCF7 parental; DMEM plus 5% FBS; distinct from serum-starved signaling |
| 14 | `mcf7-targeted-wt1-serum-starved` | partial | MCF7 Targeted WT 1; serum-starved; targeted-WT control retained separately |
| 15 | `mcf7-targeted-wt1-serum-supplemented` | partial | MCF7 Targeted WT 1; serum-supplemented; distinct growth/assay condition |
| 16 | `mcf7-targeted-wt2-serum-starved` | partial | MCF7 Targeted WT 2; serum-starved; not merged with WT 1 |
| 17 | `mcf7-targeted-wt2-serum-supplemented` | partial | MCF7 Targeted WT 2; serum-supplemented; not merged with WT 1 or starved condition |
| 18 | `mcf7-v777l-serum-starved` | partial | MCF7 endogenous V777L KI; serum-starved; parental PIK3CA E545K background remains explicit |
| 19 | `mcf7-v777l-serum-supplemented` | partial | MCF7 endogenous V777L KI; serum-supplemented; not interchangeable with starved signaling |
| 20 | `mcf7-corrected-serum-starved` | ambiguous | MCF7-corrected; serum-starved; conflicting PIK3CA allele descriptions retained |
| 21 | `mcf7-corrected-serum-supplemented` | ambiguous | MCF7-corrected; serum-supplemented; conflicting PIK3CA allele descriptions retained |
| 22 | `mcf7-corrected-v777l-serum-starved` | ambiguous | MCF7-corrected plus V777L; serum-starved; corrected-background ambiguity persists |
| 23 | `mcf7-corrected-v777l-serum-supplemented` | ambiguous | MCF7-corrected plus V777L; serum-supplemented; corrected-background ambiguity persists |
| 24 | `mcf10a-wt-overexpression-signaling-egf0.2` | mismatched | Exogenous WT HER2 cDNA overexpression; 2D Fig. 2A signaling; not endogenous KI |
| 25 | `mcf10a-wt-overexpression-3d-matrigel` | mismatched | Exogenous WT HER2 overexpression; 3D growth-factor-reduced Matrigel morphology; EGF unknown for this endpoint |
| 26 | `mcf10a-v777l-overexpression-signaling-egf0.2` | mismatched | Exogenous V777L HER2 cDNA overexpression; 2D signaling; not the preferred endogenous context |
| 27 | `mcf10a-v777l-overexpression-3d-matrigel` | mismatched | Exogenous V777L overexpression; 3D Matrigel morphology; separate endpoint with EGF unknown |

For MCF-10A 2D records, the assay medium is DMEM/F12 1:1 with 1% charcoal/dextran-stripped FBS and the stated EGF condition. MCF7 serum-starved and serum-supplemented contexts remain distinct; no unreported EGF value is imputed. MCF7 records also differ from MCF-10A in parental background and PIK3CA state.

Additional exclusions preserve Alamar Blue drug assays, soft agar, migration, xenografts, and HEK293T immunoprecipitation as different treatment/system/endpoint contexts. They are not pooled into the preferred untreated 2D phosphorylation/count context.

## 8. Three unresolved source discrepancies

1. **Drug-assay EGF units — ambiguous.** The main drug-inhibitor methods state **20 ng/µL** EGF, whereas the supplement and drug figures state **20 ng/mL**. No silent conversion or reconciliation was made. This discrepancy concerns the drug assay, not the preferred untreated 0.2 ng/mL EGF context.
2. **Double-knock-in gene label — ambiguous.** Table S1 describes the V777L DKI as having a single “HER2 E545K” knock-in allele, while the main text and methods describe PIK3CA E545K. The wording conflict is retained and is not treated as evidence for an additional HER2 E545K edit.
3. **MCF7-corrected PIK3CA allele description — ambiguous.** Parental MCF7 is described as having two PIK3CA E545K alleles and one wild-type allele. The main text describes MCF7-corrected cells as having three wild-type PIK3CA alleles, whereas Table S1 describes two PIK3CA E545E knock-in alleles. Both descriptions are retained; no unreported phasing is inferred.

## 9. Qualification gates and blockers

| Gate/component | Outcome |
|---|---|
| Q0 source identity | Exact for the 12 listed frozen files |
| Q0 intended derivative-model/training rights | Unknown; fail closed |
| Q1 declared reference-plus-V777L mapping | Exact on both candidate transcript CDSs |
| Q1 complete biological haplotype and clone linkage | Partial/unresolved |
| Exact reference/control and target gate | **Failed** |
| Q2 phosphorylation measurement qualification | Not started; blocked by missing raw replicate measurements and exact context/linkage |
| Q3 cell-rate qualification | Not started; blocked by missing linked longitudinal observations and death readout |
| Q4 partitions | Not started |
| M1 integration or promotion | Not performed |

The decisive blockers are:

- complete biological clone haplotypes and exact clone-to-assay mapping are unavailable;
- article/supplement derivative-model and training rights are unresolved and fail closed;
- replicate-level linked phosphorylation and longitudinal count measurements are unavailable;
- plate/batch/well hierarchy and molecular-to-cellular sister-well linkage are unavailable;
- separate proliferation and death rates are not identifiable from the available summaries.

The result therefore remains **`unqualified`**, rather than `qualified_activity_endpoint_only` or `qualified_activity_and_cell_rate_component`.

## 10. Patient, M0/M1, and scope boundaries

`ISPY1_1002` has no verified ERBB2 genotype or assay-to-patient linkage. No patient-specific effect, ISPY1 transfer, validated tissue prediction, synthetic-ST/MRI assay truth, or clinical release is claimed.

Read-only dependency validation verified the declared M0/M1 and synthetic-ST seals and dependencies. The observed scientific mode remains `assumed_scenario`, with `eligible_for_training=false`, unavailable functional assay receipt, `patient_genotype_verified=false`, and `clinical_release=false`. The historical M0/M1 test suite was **not rerun**, and this package claims no historical test-pass total.

**No Q2/Q3 work was performed.** Specifically, this Q0/Q1 task included no activity/cell-rate fitting, figure digitization, observation CSV creation, data splits, SBC, training, folding, GPU work, deployment, or provider calls. It included no restricted-data access, author/rights-holder contact, source-data modification, M0/M1 alteration or M1 promotion, or Git commit. Validation performed no new downloads.

## 11. Validation interpretation

The accompanying `validation-receipt.json` is the authoritative record of final observed check totals. Its scope is JSON parsing, source/PDF/sequence integrity, evidence links, Q0/Q1 fail-closed boundaries, read-only M0/M1 dependency integrity, and before/after input immutability.

The first completed validation observed 91/91 checks passing in 8/8 groups, including 12/12 selected source files and 7,235,038 source bytes verified, 27 context records checked, 16 M0 artifacts and 3 ST artifacts verified, and 66 protected input files unchanged. These are package-integrity results only; they neither rerun the historical M0/M1 suite nor satisfy the failed biological, measurement, or rights gates.

A future acquisition effort requires separate authorization. The useful target is matched replicate-level MCF-10A V777L/control evidence containing pY1248, total HER2, viable-cell time courses, and—if separate death rates are desired—an apoptosis/death readout in the same declared context. Preparing a specification for such acquisition does not itself start Q2/Q3.
