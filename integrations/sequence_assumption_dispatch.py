from copy import deepcopy
from onkorag.integrations.research_sequence_patch import build_sequence_field_patch


def prepare_sequence_assumption_patches(messages):
    if not isinstance(messages, list):
        raise ValueError("messages must be a list")
    for message in messages:
        if not isinstance(message, dict):
            raise ValueError("each message must be a dict")
        payload = message.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("each message payload must be a dict")

    patches = []
    skipped = []

    for index in range(len(messages)):
        message = messages[index]
        payload = message.get("payload")
        requirements = payload.get("scientific_requirements")
        relevant = False
        if isinstance(requirements, list):
            for requirement in requirements:
                if isinstance(requirement, dict):
                    if requirement.get("allow_simulation_assumption") is True:
                        relevant = True
                        break
        if not relevant:
            continue

        gene = payload.get("gene")
        transcript_id = payload.get("transcript_id")

        gene_absent = gene is None
        transcript_absent = transcript_id is None

        if gene_absent and transcript_absent:
            skipped.append({"index": index, "reason": "missing_target"})
            continue

        if gene_absent or transcript_absent:
            skipped.append({"index": index, "reason": "incomplete_target"})
            continue

        gene_valid = isinstance(gene, str) and gene.strip() != "" and gene == gene.strip()
        transcript_valid = (
            isinstance(transcript_id, str)
            and transcript_id.strip() != ""
            and transcript_id == transcript_id.strip()
        )

        if not gene_valid or not transcript_valid:
            skipped.append({"index": index, "reason": "incomplete_target"})
            continue

        patch = build_sequence_field_patch(deepcopy(payload))
        patches.append(patch)

    return {"patches": patches, "skipped": skipped}
