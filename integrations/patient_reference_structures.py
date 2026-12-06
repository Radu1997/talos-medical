"""Map bundle evidence to canonical protein reference structures."""
from onkorag.integrations.snv_contract import normalize_snv


def map_bundle_reference_structures(bundle, adapter, sequence_only=False):
    if not isinstance(bundle, dict):
        raise ValueError("bundle must be a dict")

    entries = bundle.get("entry")
    if not isinstance(entries, list):
        raise ValueError("bundle entry must be a list")

    candidates = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        resource = entry.get("resource")
        if not isinstance(resource, dict):
            continue
        if resource.get("resourceType") != "MolecularSequence":
            continue
        variants = resource.get("variant")
        if isinstance(variants, list) and len(variants) > 1:
            for variant in variants:
                candidates.append({**resource, "variant": [variant]})
        else:
            candidates.append(resource)

    structures = []
    unresolved = []
    seen = set()

    for resource in candidates:
        gene = None
        gene_count = 0
        extensions = resource.get("extension")
        if isinstance(extensions, list):
            for extension in extensions:
                if not isinstance(extension, dict):
                    continue
                if extension.get("url") != "urn:onkorag:gene":
                    continue
                value = extension.get("valueString")
                if isinstance(value, str) and value.strip() != "":
                    gene_count = gene_count + 1
                    if gene is None:
                        gene = value.strip()

        if gene is None or gene_count != 1:
            if gene is not None:
                unresolved.append({"gene": gene, "reason": "variant_normalization_failed"})
            else:
                unresolved.append({"reason": "variant_normalization_failed"})
            continue

        try:
            normalized = normalize_snv(resource)
        except Exception:
            unresolved.append({"gene": gene, "reason": "variant_normalization_failed"})
            continue

        if not isinstance(normalized, dict):
            unresolved.append({"gene": gene, "reason": "variant_normalization_failed"})
            continue

        assembly = normalized.get("assembly")
        chromosome = normalized.get("chromosome")
        position = normalized.get("position")
        ref = normalized.get("ref")
        alt = normalized.get("alt")

        if assembly not in ("GRCh37", "GRCh38"):
            unresolved.append({"gene": gene, "reason": "variant_normalization_failed"})
            continue
        if chromosome is None or position is None or ref is None or alt is None:
            unresolved.append({"gene": gene, "reason": "variant_normalization_failed"})
            continue

        key = (gene, assembly, chromosome, position, ref, alt)
        if key in seen:
            continue
        seen.add(key)

        request = {
            "chromosome": chromosome,
            "position": position,
            "ref": ref,
            "alt": alt,
            "gene": gene,
        }

        try:
            mapper = getattr(adapter, "map_sequence", adapter.map) if sequence_only else adapter.map
            mapped = mapper(request, assembly)
        except Exception:
            unresolved.append({"gene": gene, "reason": "reference_structure_retrieval_failed"})
            continue

        if not isinstance(mapped, dict):
            unresolved.append({"gene": gene, "reason": "reference_structure_unmapped"})
            continue

        status = mapped.get("status")
        patient_specific = mapped.get("patient_specific")
        coordinates = mapped.get("coordinates")

        sequence_mapped = (sequence_only and status == "mapped_reference_sequence"
                           and mapped.get("sequence_verified") is True
                           and isinstance(mapped.get("reference_protein"), str))
        if sequence_mapped or (
            status == "mapped_reference_structure"
            and patient_specific is False
            and isinstance(coordinates, list)
            and len(coordinates) > 0
        ):
            structure = dict(mapped)
            structure["gene"] = gene
            structures.append(structure)
            continue

        reason = mapped.get("reason")
        if isinstance(reason, str) and reason.strip() != "":
            unresolved.append({"gene": gene, "reason": reason.strip()})
        else:
            unresolved.append({"gene": gene, "reason": "reference_structure_unmapped"})

    if len(candidates) == 0:
        unresolved = [{"reason": "molecular_sequence_variant_missing"}]

    if len(structures) > 0 and len(unresolved) == 0:
        status = "structures_mapped"
    elif len(structures) > 0 and len(unresolved) > 0:
        status = "partial"
    else:
        status = "unresolved"

    return {
        "status": status,
        "structures": structures,
        "unresolved": unresolved,
        "patient_specific": False,
        "egress": "genomic_variant_to_ensembl_then_accession_only_to_uniprot_and_alphafold",
        "interpretation": (
            "Canonical reference predictions with variant annotations only; "
            "not mutant folds or clinical evidence."
        ),
    }
