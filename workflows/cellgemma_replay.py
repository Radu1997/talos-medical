"""Replay the released CellGemma Tahoe control and intervention example entirely offline."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from onkorag.core.artifacts import file_sha256
from onkorag.research.atomic_io import write_json


def _published_text(card):
    """Read two string literals from the local example without evaluating its Python."""
    preamble = re.search(r"^PREAMBLE\s*=\s*(\(.*?^\))", card, re.MULTILINE | re.DOTALL)
    example = re.search(r'^drug_text,\s*drug_expr,\s*drug_lfc\s*=\s*(predict\(.*?^\))',
                        card, re.MULTILINE | re.DOTALL)
    if not preamble or not example:
        raise ValueError("Pinned README must include the release PREAMBLE and Tahoe prediction example")
    call = ast.parse(example.group(1), mode="eval").body
    if not isinstance(call, ast.Call) or len(call.args) < 2 or ast.literal_eval(call.args[0]) != "tahoe":
        raise ValueError("Unrecognized release example")
    instruction, condition = ast.literal_eval(preamble.group(1)), ast.literal_eval(call.args[1])
    if not isinstance(instruction, str) or not isinstance(condition, str) or not condition.startswith("Drug name: Panobinostat\n"):
        raise ValueError("Expected the published Tahoe reference condition")
    return instruction, condition


def _control(snapshot, specimen=None):
    decoder = snapshot / "decoders/tahoe"
    control = json.loads((snapshot / "controls_sample.json").read_bytes())["tahoe"]
    genes = [g.upper() for g in control["genes"]]
    if specimen is not None:
        if (specimen["genes"] != genes or specimen["scale"] != "tahoe_log_normalized_expression"
                or not specimen["assay_ref"]):
            raise ValueError("A source-linked Tahoe-compatible expression vector on the exact decoder gene axis is required")
    values = control["cells"][0]["expression"] if specimen is None else specimen["expression"]
    expr = np.array(values, dtype=np.float32)
    prior = {k.upper(): v for k, v in json.loads((decoder / "mean_delta_global.json").read_bytes()).items()}
    if len(set(genes)) != len(genes) or expr.shape != (len(genes),) or not np.isfinite(expr).all() or (expr < 0).any():
        raise ValueError("Invalid reference expression axis or values")
    if not set(genes).issubset(prior):
        raise ValueError("Tahoe prior is missing genes from the reference axis")
    baseline = np.maximum(0, expr + np.array([prior[g] for g in genes], dtype=np.float32))
    if not np.isfinite(baseline).all():
        raise ValueError("Nonfinite assay prior")
    return genes, expr, baseline


def _ranking(genes, values):
    indices = np.argsort(values)[::-1]
    return " ".join(genes[i] for i in indices[values[indices] > 0][:1000])


def prompt_binding(genes, ctrl, baseline, condition, preamble):
    """Bind a frozen prompt to the exact numerical inputs and instructions."""
    data = {"genes": genes, "control": np.asarray(ctrl, dtype=np.float32).tolist(),
            "baseline": np.asarray(baseline, dtype=np.float32).tolist(),
            "condition": condition, "preamble": preamble}
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _decode(text, genes, baseline, directory):
    import torch
    from torch import nn
    from safetensors.torch import load_file

    cfg = json.loads((directory / "config.json").read_bytes())
    if cfg["input_dim"] != 12:
        raise ValueError("Unsupported decoder feature schema")
    widths = [13, *cfg["hidden_dims"], 1]
    net = nn.Module()
    net.bn0 = nn.BatchNorm1d(widths[0])
    layers = [net.bn0]
    for i, (n_in, n_out) in enumerate(zip(widths, widths[1:])):
        layers.append(nn.Linear(n_in, n_out))
        if i < len(widths) - 2:
            layers.append(nn.ReLU())
    net.mlp = nn.Sequential(*layers)
    net.load_state_dict(load_file(str(directory / "model.safetensors")), strict=True)
    net.eval()

    axis = {g: i for i, g in enumerate(genes)}
    tokens = text.split()
    by_sign = [[axis[t[1:].upper()] for t in tokens if t.startswith(sign) and t[1:].upper() in axis]
               for sign in ("+", "-")]
    indices = by_sign[0] + by_sign[1]
    if not indices:
        raise ValueError("Reference generation contained no recognized signed gene")
    features = [[up, rank, len(by_sign[0]), len(by_sign[1]), *([0] * 7), 1]
                for up, group in zip((1, 0), by_sign) for rank in range(len(group))]
    ctrl = torch.from_numpy(baseline[indices]).reshape(-1, 1)
    with torch.inference_mode():
        activation = net.mlp(torch.cat([torch.tensor(features, dtype=ctrl.dtype), ctrl], dim=1))
        eps = 1e-6
        scale = torch.where(activation >= 0, ctrl - eps, ctrl + eps)
        curved = scale * torch.expm1((activation / scale).clamp(max=cfg.get("max_exp_arg", 88.0)))
        deltas = torch.where(activation > 0, activation, curved) + eps
    result = baseline.copy()
    result[indices] = baseline[indices] + deltas.flatten().numpy()
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite decoded expression")
    return result, len(indices)


RELEASE = "6212145e0131d3744171739ea5232afc6aaa7c76"


def replay(snapshot, output, seed=7, device="cuda", *, specimen=None, reference_prompt=None, greedy=False,
           max_new_tokens=8192):
    """Generate a reference replay or a separately labeled specimen-conditioned prediction."""
    snapshot = Path(snapshot).resolve()
    if not 1 <= max_new_tokens <= 8192:
        raise ValueError("Generation budget must be between 1 and 8192 tokens")
    if reference_prompt is not None and max_new_tokens != 8192:
        raise ValueError("Paired reference replay requires its frozen 8192-token budget")
    output = Path(output).resolve()
    if output.is_relative_to(snapshot):
        raise ValueError("Place the replay receipt outside the pinned snapshot directory")
    if reference_prompt is not None and (specimen is not None or output.exists()):
        raise ValueError("A paired public reference replay requires a new output and no specimen")
    if reference_prompt is not None and seed != 7:
        raise ValueError("The paired frozen reference specifies seed 7")
    if reference_prompt is not None and greedy:
        raise ValueError("The paired frozen reference is a sampled replay")
    genes, ctrl, baseline = _control(snapshot, specimen)
    preamble, condition = _published_text((snapshot / "README.md").read_text(encoding="utf-8"))
    identity = {"schema": "cellgemma.reference-replay.v1", "reference": "published Tahoe control 0",
                "scope": "reference fixture without patient or spatial registration"}
    if specimen is not None:
        condition = specimen["condition"]
        if not isinstance(condition, str) or not condition.startswith("Drug name: ") or not specimen["intervention_ref"]:
            raise ValueError("Missing source-linked Tahoe drug condition")
        if specimen.get("kind") == "cell_line_control":
            identity = {key: specimen[key] for key in ("study", "control_id", "tumor_system", "assay_ref", "intervention_ref")}
            identity.update(schema="cellgemma.cell-line-response.v1", scope="modeled cell-line perturbation")
        else:
            identity = {key: specimen[key] for key in ("study", "patient", "sample", "assay_ref", "intervention_ref")}
            identity.update(schema="cellgemma.specimen-response.v1", scope="modeled perturbation, Tahoe decoder transfer")
    decoder = snapshot / "decoders/tahoe"
    shards = sorted(snapshot.glob("*.safetensors"))
    if not shards:
        raise ValueError("Local model weights are required")
    files = sorted({*shards, *snapshot.glob("*.json"), *snapshot.glob("*.model"), snapshot / "README.md",
                    decoder / "config.json", decoder / "model.safetensors", decoder / "mean_delta_global.json"})
    hashes = {p.relative_to(snapshot).as_posix(): file_sha256(p) for p in files}
    encoded = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    import torch
    import transformers
    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA unavailable; select CPU explicitly or use a compatible GPU")
    torch.manual_seed(seed)
    tokenizer = transformers.AutoTokenizer.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False)
    prompt = (f"<bos><|turn>user\n{preamble}\n\n{condition}\n\nSource: {_ranking(genes, ctrl)}\n\n"
              f"Mean Global prediction: {_ranking(genes, baseline)}\nTarget: <turn|>\n<|turn>model\n")
    comparison = {}
    frozen = specimen.get("frozen_prompt") if specimen else None
    if frozen:
        if frozen["binding"] != prompt_binding(genes, ctrl, baseline, condition, preamble):
            raise ValueError("Frozen prompt inputs differ from specimen or release")
        prompt = frozen["text"]
        if hashlib.sha256(prompt.encode()).hexdigest() != frozen["sha256"]:
            raise ValueError("Frozen prompt text hash mismatch")
        if file_sha256(snapshot / "tokenizer.json") != frozen["tokenizer_sha256"]:
            raise ValueError("Frozen prompt tokenizer mismatch")
    if reference_prompt is not None:
        from .cellgemma_reference import frozen_prompt, REFERENCE_ID, SNAPSHOT_SHA

        if hashlib.sha256(encoded).hexdigest() != SNAPSHOT_SHA:
            raise ValueError("Unexpected snapshot for the paired reference run")
        # Freeze the audited rankings across hosts with different NumPy tie ordering.
        prompt, locked_ids = frozen_prompt(reference_prompt, tokenizer)
        comparison.update(reference_id=REFERENCE_ID, prompt_text=prompt, prompt_ids=locked_ids)
    prompt_sha256 = hashlib.sha256(prompt.encode()).hexdigest()
    tokenizer_files = sorted({p for p in (snapshot/"tokenizer.json", snapshot/"tokenizer_config.json",
                                          snapshot/"special_tokens_map.json") if p.is_file()})
    tokenizer_sha256 = hashlib.sha256("".join(file_sha256(p) for p in tokenizer_files).encode()).hexdigest()
    inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(device)
    if frozen and inputs["input_ids"][0].tolist() != frozen["ids"]:
        raise ValueError("Remote tokenization differs from frozen input IDs")
    end = tokenizer.convert_tokens_to_ids("<turn|>")
    if end is None or end == tokenizer.unk_token_id:
        raise ValueError("Tokenizer lacks the required turn terminator")
    write_json(output.with_suffix(".input.json"), {
        "prompt_text": prompt, "prompt_ids": inputs["input_ids"][0].tolist(),
        "prompt_sha256": prompt_sha256, "frozen_input_verified": bool(frozen),
        "condition": condition, "numpy": np.__version__, "clinical_release": False})
    if device == "cuda":
        total_memory = torch.cuda.get_device_properties(0).total_memory
        if total_memory < 20 * 1024**3:
            # A single 16GB GPU cannot hold E4B; quantize to 4-bit. If
            # bitsandbytes is unavailable, offload the remainder to CPU RAM.
            try:
                quant = transformers.BitsAndBytesConfig(
                    load_in_4bit=True, bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_compute_dtype=torch.bfloat16,
                )
                model = transformers.AutoModelForCausalLM.from_pretrained(
                    snapshot, local_files_only=True, use_safetensors=True, trust_remote_code=False,
                    quantization_config=quant, device_map="auto",
                ).eval()
            except Exception:
                model = transformers.AutoModelForCausalLM.from_pretrained(
                    snapshot, local_files_only=True, use_safetensors=True, trust_remote_code=False,
                    torch_dtype=torch.bfloat16, device_map="auto",
                    max_memory={0: "14GiB", "cpu": "48GiB"},
                ).eval()
            model_device = next(model.parameters()).device
            inputs = {key: value.to(model_device) for key, value in inputs.items()}
        elif torch.cuda.device_count() > 1:
            # A multi-GPU plan (e.g. 2x A16 16GB) must shard the model; a single
            # device 0 leaves the second GPU unused and OOMs on 16GB.
            model = transformers.AutoModelForCausalLM.from_pretrained(
                snapshot, local_files_only=True, use_safetensors=True, trust_remote_code=False,
                torch_dtype=torch.bfloat16, device_map="auto",
            ).eval()
            model_device = next(model.parameters()).device
            inputs = {key: value.to(model_device) for key, value in inputs.items()}
        else:
            model = transformers.AutoModelForCausalLM.from_pretrained(
                snapshot, local_files_only=True, use_safetensors=True, trust_remote_code=False,
                torch_dtype=torch.bfloat16,
            ).to(device).eval()
    else:
        model = transformers.AutoModelForCausalLM.from_pretrained(
            snapshot, local_files_only=True, use_safetensors=True, trust_remote_code=False,
            torch_dtype=torch.float32,
        ).to(device).eval()
    if reference_prompt is not None:
        if inputs["input_ids"][0].tolist() != locked_ids:
            raise ValueError("Adapter input differs from audited token IDs")
        torch.manual_seed(seed)
    diagnostic_path = output.with_suffix(".diagnostics.jsonl")
    stop_ids = [tokenizer.eos_token_id, end]
    class ProgressLogitsProcessor(transformers.LogitsProcessor):
        def __call__(self, input_ids, scores):
            step = int(input_ids.shape[1] - inputs["input_ids"].shape[1])
            if step % 256 == 0:
                row = scores[0].detach().float()
                normalizer = torch.logsumexp(row, dim=0)
                item = {"generated_tokens": step, "terminators": [
                    {"id": token, "log_probability": float(row[token]-normalizer),
                     "rank": int((row > row[token]).sum())+1} for token in stop_ids]}
                with diagnostic_path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(item, allow_nan=False)+"\n")
                print(json.dumps(item), flush=True)
            return scores
    processors = [ProgressLogitsProcessor()] if frozen else []
    if frozen:
        diagnostic_path.write_text("", encoding="utf-8")
    with torch.inference_mode():
        generation = (dict(do_sample=False, num_beams=1, max_new_tokens=max_new_tokens)
                      if greedy else dict(do_sample=True, temperature=0.7, max_new_tokens=max_new_tokens))
        tokens = model.generate(**inputs, **generation,
                                logits_processor=processors,
                                eos_token_id=[tokenizer.eos_token_id, end], pad_token_id=tokenizer.pad_token_id)
    tail = tokens[0, inputs["input_ids"].shape[1]:]
    tail_ids = [int(value) for value in tail.tolist()]
    prompt_ids = [int(value) for value in inputs["input_ids"][0].tolist()]
    stop_ids = [tokenizer.eos_token_id, end]
    last_id = tail_ids[-1] if tail_ids else None
    stop_reason = ("eos" if last_id in stop_ids else
                   "max_new_tokens" if len(tail_ids) == max_new_tokens else "other")
    text = tokenizer.decode(tail, skip_special_tokens=True).strip()
    write_json(output.with_suffix(".generation.json"), {
        "generated_ids": tail_ids, "prompt_ids": prompt_ids, "ranked_residuals": text,
        "stop_reason": stop_reason, "generation": generation, "clinical_release": False})
    if reference_prompt is not None:
        # Independent invocation of the model-card generate example on the same weights.
        # Reconstruct the card's user/model turn wrapper from the audited user content.
        prefix, suffix = "<bos><|turn>user\n", "<turn|>\n<|turn>model\n"
        if not prompt.startswith(prefix) or not prompt.endswith(suffix):
            raise ValueError("Unexpected publisher turn format")
        user_content = prompt[len(prefix):-len(suffix)]
        published = tokenizer(f"<bos><|turn>user\n{user_content}<turn|>\n<|turn>model\n",
                              add_special_tokens=False, return_tensors="pt").to(model.device)
        torch.manual_seed(seed)
        with torch.no_grad():
            generated = model.generate(**published, max_new_tokens=8192, do_sample=True, temperature=0.7,
                                       pad_token_id=tokenizer.pad_token_id,
                                       eos_token_id=[tokenizer.eos_token_id, tokenizer.convert_tokens_to_ids("<turn|>")])
        published_tail = generated[0, published["input_ids"].shape[1]:]
        comparison.update(generated_ids=tail_ids, publisher_prompt_ids=published["input_ids"][0].tolist(),
                          publisher_generated_ids=published_tail.tolist(),
                          publisher_decoded_text=tokenizer.decode(published_tail, skip_special_tokens=True).strip(),
                          generation_defaults=model.generation_config.to_dict())
    expression, recognized = _decode(text, genes, baseline, decoder)
    write_json(output, {**identity, **comparison,
                        "schema": identity.get("schema", "cellgemma.reference-replay.v1"),
                        "clinical_release": False, "evidence_class": "predicted", "release": RELEASE,
                        "snapshot_sha256": hashlib.sha256(encoded).hexdigest(), "files": hashes,
                        "seed": seed, "device": device, "dtype": "bfloat16" if device == "cuda" else "float32",
                        "transformers": transformers.__version__,
                        "torch": torch.__version__, "condition": condition,
                        "prompt_sha256": prompt_sha256, "tokenizer_sha256": tokenizer_sha256,
                        "decoder_sha256": file_sha256(decoder/"model.safetensors"),
                        "generation": generation,
                        "generation_defaults": model.generation_config.to_dict(),
                        "prompt_text": prompt, "prompt_ids": prompt_ids, "generated_ids": tail_ids,
                        "frozen_input_verified": bool(frozen), "numpy": np.__version__,
                        "control_expression_sha256": hashlib.sha256(ctrl.astype("<f4").tobytes()).hexdigest(),
                        "prompt_token_count": len(prompt_ids),
                        "prompt_token_ids_sha256": hashlib.sha256(json.dumps(prompt_ids).encode()).hexdigest(),
                        "stop_token_ids": stop_ids,
                        "generated_token_count": len(tail_ids),
                        "terminal_token_ids": tail_ids[-16:],
                        "last_token_id": last_id,
                        "stop_reason": stop_reason,
                        "recognized_signed_tokens": recognized,
                        "token_limit_reached": len(tail) == max_new_tokens, "ranked_residuals": text,
                        "genes": genes, "predicted_log_expression": expression.tolist(),
                        "log_expression_change": (expression - ctrl).tolist()})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    parser.add_argument("--reference-prompt", type=Path, help="Audited public prompt directory for paired generation")
    parser.add_argument("--greedy", action="store_true", help="Use deterministic greedy decoding")
    parser.add_argument("--max-new-tokens", type=int, default=8192)
    parser.add_argument("--specimen", type=Path, help="Source-linked cell-line or specimen input JSON")
    args = parser.parse_args(argv)
    specimen = json.loads(args.specimen.read_bytes()) if args.specimen else None
    replay(args.snapshot, args.output, args.seed, args.device, specimen=specimen,
           reference_prompt=args.reference_prompt, greedy=args.greedy, max_new_tokens=args.max_new_tokens)


if __name__ == "__main__":
    main()
