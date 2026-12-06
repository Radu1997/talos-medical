"""Verify the frozen public Tahoe example and its research-only reference evidence."""
import hashlib
import json
from pathlib import Path

import numpy as np

from onkorag.core.artifacts import file_sha256
from onkorag.workflows.cellgemma_decoder_numpy import decode
from onkorag.workflows.cellgemma_feature import mean_absolute_residual


REFERENCE_ID = "tahoe-panobinostat-0.5um-v1"
PROMPT_SHA = "5cb1de4c2b35f8cabef09cd5ca4ad1a730c981d4c3f9739ad567a3e8e3a79b97"
IDS_SHA = "a1daf158e1dbe2c72fe13cb35a8887bd54f92e423c69d4191ff8c6caccdcf4dd"
SNAPSHOT_SHA = "b7c5e31089d58ad4432068c9ed3c42c6c4ee99bf390353fb0a285c3ca467cd98"
TOKEN_LIMIT = 8192
STOP_IDS = [1, 106]
CONDITION = ("Drug name: Panobinostat\nDrug SMILES: Cc1[nH]c2ccccc2c1CCNCc1ccc(/C=C/C(=O)NO)cc1"
             "\nConcentration: 0.5 uM")


def frozen_prompt(directory, tokenizer):
    directory = Path(directory)
    prompt = (directory / "reference-prompt.txt").read_bytes()
    record = json.loads((directory / "reference-prompt-ids.json").read_bytes())
    ids = tokenizer(prompt.decode("utf-8"), add_special_tokens=False)["input_ids"]
    if (hashlib.sha256(prompt).hexdigest() != PROMPT_SHA or record["reference_id"] != REFERENCE_ID
            or hashlib.sha256(json.dumps(ids).encode()).hexdigest() != IDS_SHA or ids != record["ids"]):
        raise ValueError("Frozen reference prompt bytes, saved IDs or runtime tokenizer disagree")
    return prompt.decode("utf-8"), ids


def reference_evidence(receipt_path, controls_path, decoder, *, tokenizer_path=None):
    """Recompute the molecular summary locally, validating the inputs before publication."""
    receipt = json.loads(Path(receipt_path).read_bytes())
    if (receipt.get("clinical_release") is not False or receipt["schema"] != "cellgemma.reference-replay.v1"
            or receipt.get("reference") != "published Tahoe control 0"
            or receipt["snapshot_sha256"] != SNAPSHOT_SHA or receipt["condition"] != CONDITION):
        raise ValueError("Expected the pinned Tahoe control-0 reference receipt")
    files = receipt["files"]
    if hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest() != SNAPSHOT_SHA:
        raise ValueError("Reference snapshot file manifest differs from the pinned snapshot")
    for name in ("config.json", "model.safetensors", "mean_delta_global.json"):
        if file_sha256(decoder / name) != files["decoders/tahoe/" + name]:
            raise ValueError("Unexpected Tahoe decoder asset " + name)
    if file_sha256(controls_path) != files["controls_sample.json"]:
        raise ValueError("Unexpected Tahoe controls")
    control = json.loads(Path(controls_path).read_bytes())["tahoe"]
    genes = [g.upper() for g in control["genes"]]
    if genes != receipt["genes"]:
        raise ValueError("Reference gene axis differs")
    x = np.asarray(control["cells"][0]["expression"], dtype=np.float32)
    prior = {k.upper(): v for k, v in json.loads((decoder / "mean_delta_global.json").read_bytes()).items()}
    baseline = np.maximum(0, x + np.array([prior[g] for g in genes], dtype=np.float32))
    decoded, recognized = decode(receipt["ranked_residuals"], genes, baseline, decoder)
    predicted = np.asarray(receipt["predicted_log_expression"], dtype=np.float32)
    change = np.asarray(receipt["log_expression_change"], dtype=np.float32)
    if (recognized != receipt["recognized_signed_tokens"] or predicted.shape != x.shape or change.shape != x.shape
            or not np.allclose(decoded, predicted, rtol=0, atol=1e-5)
            or not np.allclose(decoded - x, change, rtol=0, atol=1e-5)):
        raise ValueError("Independent Tahoe decoding disagrees with the reference receipt")
    result = {
        "clinical_release": False, "scope": "public Tahoe control 0, modeled cell-line expression",
        "condition": receipt["condition"], "receipt_sha256": file_sha256(receipt_path),
        "executed_prompt_sha256": receipt["prompt_sha256"], "expected_prompt_sha256": PROMPT_SHA,
        "prompt_token_ids_sha256": receipt["prompt_token_ids_sha256"], "reference_id": receipt.get("reference_id"),
        "generated_token_count": receipt["generated_token_count"], "last_token_id": receipt["last_token_id"],
        "stop_reason": receipt["stop_reason"], "status": "incomplete_reference",
        "decoder_max_abs_difference": float(np.max(np.abs(decoded - predicted))),
        "reference_only_mean_absolute_residual": mean_absolute_residual(predicted, baseline),
        "units": "Tahoe log-expression", "gene_count": len(genes),
    }
    if "publisher_generated_ids" in receipt:
        ids = receipt["generated_ids"]
        prompt = receipt["prompt_text"]
        input_ids = receipt["prompt_ids"]
        if (hashlib.sha256(prompt.encode()).hexdigest() != PROMPT_SHA or receipt["prompt_sha256"] != PROMPT_SHA
                or hashlib.sha256(json.dumps(input_ids).encode()).hexdigest() != IDS_SHA
                or receipt["prompt_token_ids_sha256"] != IDS_SHA or input_ids != receipt["publisher_prompt_ids"]
                or receipt["reference_id"] != REFERENCE_ID or receipt["stop_token_ids"] != STOP_IDS
                or receipt["seed"] != 7
                or receipt["generation"] != {"temperature": 0.7, "max_new_tokens": TOKEN_LIMIT, "do_sample": True}
                or not ids or len(ids) != receipt["generated_token_count"] or len(ids) > TOKEN_LIMIT
                or receipt["last_token_id"] != ids[-1] or receipt["terminal_token_ids"] != ids[-16:]
                or receipt["token_limit_reached"] != (len(ids) == TOKEN_LIMIT)):
            raise ValueError("Inconsistent paired reference trace")
        from tokenizers import Tokenizer

        if tokenizer_path is None or file_sha256(tokenizer_path) != files["tokenizer.json"]:
            raise ValueError("The pinned tokenizer is required to verify generated reference IDs")
        tokenizer = Tokenizer.from_file(str(tokenizer_path))
        if (tokenizer.encode(prompt, add_special_tokens=False).ids != input_ids
                or tokenizer.decode(ids, skip_special_tokens=True).strip() != receipt["ranked_residuals"]
                or tokenizer.decode(receipt["publisher_generated_ids"], skip_special_tokens=True).strip()
                != receipt["publisher_decoded_text"]):
            raise ValueError("Generated token IDs do not reconstruct the recorded reference text")
        # Compare tokens before evaluating natural termination, including EOS exactly at the cap.
        if ids != receipt["publisher_generated_ids"] or receipt["ranked_residuals"] != receipt["publisher_decoded_text"]:
            result["status"] = "implementations_disagree"
        elif any(token in STOP_IDS for token in ids[:-1]):
            raise ValueError("Unexpected tokens after reference terminator")
        elif len(ids) == TOKEN_LIMIT:
            result["status"] = "reproducible_capped_reference"
        elif ids[-1] in STOP_IDS and receipt["stop_reason"] == "eos":
            result["status"] = "complete_reference_parity"
    return result
