"""Research-only REINFORCE/QLoRA care-plan tuning with reference-based rewards.

This changes local LoRA adapter weights; it does not mutate a hosted API model. Synthetic
CarePlans are accepted only behind --synthetic-prototype and outputs remain research-only.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np

from onkorag.core.config import Config
from onkorag.learning.workflow import load_pairs, patient_input
from onkorag.fhir.parser import parse_bundle
from onkorag.rag.entailment import NLIScorer
from onkorag.rag.corpus import load_jsonl
from onkorag.rag.pubmed import automatic_queries, load_pubmed_xml
from onkorag.rag.retriever import HybridRetriever
from onkorag.learning.similarity import BertSimilarity
from .careplan_reward import CarePlanReward

SYSTEM = (
    'Return {"careplan": <FHIR R4 oncology MTB CarePlan>, "citations": [{"claim": <atomic claim>, "id": <evidence ID>, "exact_passage": <verbatim excerpt>}]} using only the supplied FHIR bundle and '
    "evidence. Preserve codes, units and references. Do not invent findings, therapy, dose, "
    "machine settings or eligibility. Mark missing fields with a reason. Research prototype only."
)


def _decode_plan(text):
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(text[start : end + 1])
        value = value.get("careplan", value)
        return value if value.get("resourceType") == "CarePlan" else None
    except (ValueError, AttributeError):
        return None


def _decode_citations(text):
    try:
        value = json.loads(text[text.find('{') : text.rfind('}') + 1])
        rows = value.get('citations', [])
        return rows if isinstance(rows, list) and all(isinstance(c, dict) for c in rows) else []
    except (ValueError, AttributeError):
        return []


def _reward_metric(cfg):
    semantic = BertSimilarity(cfg.qwen_finetune.reward_bert_model)
    scorer = NLIScorer(cfg.claim_scorer)

    def bert(a, b):
        value, truncated = semantic(a, b)
        if truncated:
            raise ValueError("BERTScore input exceeds model context; refusing silent truncation")
        return value

    def nli(premise, hypothesis):
        result = scorer._infer(premise, hypothesis)
        if result is None:
            raise ValueError("NLI input exceeds model context; refusing silent truncation")
        if set(result) != {"entailment", "neutral", "contradiction"} or any(
            not np.isfinite(v) or not 0 <= v <= 1 for v in result.values()
        ):
            raise ValueError("NLI scorer returned invalid probabilities")
        return result

    return CarePlanReward(bert, nli)


def _prompt(tokenizer, bundle, evidence):
    user = "FHIR Bundle x:\n" + json.dumps(patient_input(bundle), ensure_ascii=False, separators=(",", ":"))
    user += (
        "\n\nRetrieved literature evidence (cite only IDs below; distinguish evidence from patient facts):\n"
    )
    user += json.dumps(evidence, ensure_ascii=False, separators=(",", ":"))
    return tokenizer.apply_chat_template(
        [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
    )


def _sample(model, tokenizer, prompt, *, device, count, max_new_tokens):
    model.eval()
    with __import__("torch").inference_mode():
        outputs = model.generate(
            input_ids=prompt.to(device),
            attention_mask=__import__("torch").ones_like(prompt).to(device),
            do_sample=True,
            temperature=0.8,
            top_p=0.92,
            num_return_sequences=count,
            max_new_tokens=max_new_tokens,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
    model.train()
    n = prompt.shape[1]
    return [(sequence[n:], tokenizer.decode(sequence[n:], skip_special_tokens=True)) for sequence in outputs]


def _sequence_logprob(model, prompt, completion, device):
    import torch

    full = torch.cat([prompt.to(device), completion.to(device)])[None, :]
    prompt_len = prompt.shape[1]
    logits = model(input_ids=full, attention_mask=torch.ones_like(full)).logits
    next_logits = logits[:, prompt_len - 1 : -1, :].float()
    target = full[:, prompt_len:]
    return torch.log_softmax(next_logits, dim=-1).gather(-1, target.unsqueeze(-1)).sum()


def _make_model(args, cfg):
    try:
        import torch
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    except ImportError as exc:
        raise RuntimeError(
            'Install optional training dependencies: pip install -e ".[qwen-training,training,nli]"'
        ) from exc
    if not torch.cuda.is_available():
        raise RuntimeError("Reward QLoRA requires a CUDA GPU; no model weights were changed")
    model_id = args.model or cfg.qwen_finetune.base_model
    token = os.environ.get("HF_TOKEN") or cfg.huggingface.token() or cfg.llm.token() or None
    tokenizer = AutoTokenizer.from_pretrained(model_id, token=token)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=dtype,
    )
    model = AutoModelForCausalLM.from_pretrained(
        model_id, token=token, device_map="auto", quantization_config=quant, torch_dtype=dtype
    )
    model = prepare_model_for_kbit_training(model)
    model = get_peft_model(
        model,
        LoraConfig(
            r=args.rank or cfg.qwen_finetune.rank,
            lora_alpha=2 * (args.rank or cfg.qwen_finetune.rank),
            lora_dropout=0.05,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
            task_type="CAUSAL_LM",
        ),
    )
    return torch, model, tokenizer, model_id


def _evidence(bundle, retriever, k=5):
    case = parse_bundle(patient_input(bundle), "reward-training")
    context = {
        "entity": case.entity,
        "histology": case.icdo3_morphology,
        "stage": case.uicc_stage,
        "biomarker": list(case.biomarkers.values()),
    }
    found = {}
    for query in automatic_queries(case):
        for chunk, score in retriever.search(query, k=k, context=context):
            if chunk.id not in found or score > found[chunk.id]["score"]:
                found[chunk.id] = {
                    "id": chunk.id,
                    "source": chunk.source,
                    "text": chunk.text,
                    "source_type": chunk.source_type,
                    "publication_date": chunk.publication_date,
                    "evidence_level": chunk.evidence_level,
                    "score": float(score),
                }
    return sorted(found.values(), key=lambda item: -item["score"])[:k]


def _evaluate(model, tokenizer, rows, reward, retriever, device, *, max_new_tokens, cases):
    values = []
    for row in rows[:cases]:
        evidence = _evidence(row["bundle"], retriever)
        prompt = _prompt(tokenizer, row["bundle"], evidence)
        sample = _sample(model, tokenizer, prompt, device=device, count=1, max_new_tokens=max_new_tokens)[0]
        plan = _decode_plan(sample[1])
        values.append(
            reward.compare(
                plan,
                row["reference"],
                bundle=row["bundle"],
                evidence=evidence,
                citations=_decode_citations(sample[1]),
            )
            if plan
            else {"total_loss": 1.0, "reward": 0.0, "parseable_json": False}
        )
        values[-1]["parseable_json"] = bool(plan)
    return {
        "field_loss_version": reward.version,
        "mean_field_losses": {
            k: float(np.mean([v.get('field_losses', {}).get(k, 1.0) for v in values])) if values else None
            for k in reward.weights
        },
        "n": len(values),
        "mean_total_loss": float(np.mean([v["total_loss"] for v in values])) if values else None,
        "mean_reward": float(np.mean([v["reward"] for v in values])) if values else None,
        "parseable_json_rate": float(np.mean([v["parseable_json"] for v in values])) if values else None,
        "mean_text_loss": float(np.mean([v.get("text_loss", 1) for v in values])) if values else None,
        "mean_nontext_loss": float(np.mean([v.get("nontext_loss", 1) for v in values])) if values else None,
    }


def train(args):
    pairs_path = Path(args.pairs)
    manifest = json.loads(pairs_path.read_text(encoding="utf-8"))
    if manifest.get("dataset_kind") != "synthetic_test_only" or not args.synthetic_prototype:
        raise ValueError(
            "This reward trainer accepts only dataset_kind=synthetic_test_only with --synthetic-prototype; do not treat synthetic references as clinical truth"
        )
    if manifest.get("clinical_adjudication") is True:
        raise ValueError(
            "This trainer is specifically for synthetic prototype data; use qwen_lora.py for reviewed clinical pairs"
        )
    rows = load_pairs(pairs_path)
    if args.pubmed:
        chunks = load_pubmed_xml(args.pubmed)
    else:
        chunks = load_jsonl(args.literature_jsonl)
    if not chunks:
        raise ValueError("A separate literature corpus is required for RAG-conditioned training")
    retriever = HybridRetriever(chunks)
    train_rows = [r for r in rows if r["split"] == "train"]
    if len({r["donor_hash"] for r in train_rows}) < 5:
        raise ValueError("Need at least five donor-distinct synthetic training pairs")
    # Deterministic donor-disjoint inner validation. Calibration/test remain untouched.
    ordered = sorted(train_rows, key=lambda r: r["donor_hash"])
    validation_n = max(1, int(round(0.1 * len(ordered))))
    validation, training = ordered[:validation_n], ordered[validation_n:]
    cfg = Config.load(args.config)
    output = Path(args.output or cfg.qwen_finetune.output_dir).resolve()
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing adapter directory {output}")
    torch, model, tokenizer, model_id = _make_model(args, cfg)
    scorer = _reward_metric(cfg)
    optimizer = torch.optim.AdamW(
        (p for p in model.parameters() if p.requires_grad),
        lr=args.learning_rate or cfg.qwen_finetune.learning_rate,
        weight_decay=0.01,
    )
    device = model.get_input_embeddings().weight.device
    before = _evaluate(
        model,
        tokenizer,
        validation,
        scorer,
        retriever,
        device,
        max_new_tokens=args.max_new_tokens,
        cases=args.validation_cases,
    )
    updates, skipped = 0, 0
    history = []
    max_episodes = args.max_episodes
    for epoch in range(args.epochs):
        for row in training:
            if updates + skipped >= max_episodes:
                break
            evidence = _evidence(row["bundle"], retriever)
            prompt = _prompt(tokenizer, row["bundle"], evidence)
            candidates = _sample(
                model,
                tokenizer,
                prompt,
                device=device,
                count=args.samples,
                max_new_tokens=args.max_new_tokens,
            )
            rewards, details = [], []
            for _, text in candidates:
                plan = _decode_plan(text)
                result = (
                    scorer.compare(
                        plan,
                        row["reference"],
                        bundle=row["bundle"],
                        evidence=evidence,
                        citations=_decode_citations(text),
                    )
                    if plan
                    else {"reward": 0.0, "total_loss": 1.0}
                )
                rewards.append(float(result["reward"]))
                details.append(result)
            advantages = torch.tensor(rewards, dtype=torch.float32, device=device)
            advantages = advantages - advantages.mean()
            if not torch.isfinite(advantages).all() or torch.allclose(
                advantages, torch.zeros_like(advantages)
            ):
                skipped += 1
                history.append(
                    {
                        "pair_hash": row["donor_hash"],
                        "updated": False,
                        "reason": "no within-prompt reward variation",
                        "rewards": rewards,
                    }
                )
                continue
            optimizer.zero_grad(set_to_none=True)
            logps = [_sequence_logprob(model, prompt, token_ids, device) for token_ids, _ in candidates]
            loss = -(advantages.detach() * torch.stack(logps)).mean()
            if not torch.isfinite(loss):
                raise ValueError("Non-finite REINFORCE loss; stopping before saving adapter")
            loss.backward()
            torch.nn.utils.clip_grad_norm_((p for p in model.parameters() if p.requires_grad), 1.0)
            optimizer.step()
            updates += 1
            history.append(
                {
                    "pair_hash": row["donor_hash"],
                    "updated": True,
                    "reinforce_loss": float(loss.detach().cpu()),
                    "rewards": rewards,
                    "mean_reference_loss": float(np.mean([d["total_loss"] for d in details])),
                    "mean_field_losses": {
                        k: float(np.mean([d.get("field_losses", {}).get(k, 1.0) for d in details]))
                        for k in scorer.weights
                    },
                }
            )
        if updates + skipped >= max_episodes:
            break
    after = _evaluate(
        model,
        tokenizer,
        validation,
        scorer,
        retriever,
        device,
        max_new_tokens=args.max_new_tokens,
        cases=args.validation_cases,
    )
    output.mkdir(parents=True)
    model.save_pretrained(output)
    tokenizer.save_pretrained(output)
    metadata = {
        "base_model": model_id,
        "adapter": "QLoRA",
        "optimizer_objective": "group-relative REINFORCE on sampled care-plan generations; metric rewards are non-differentiable",
        "loss": {
            "version": scorer.version,
            "field_weights": scorer.weights,
            "combined": "Weighted sum of medication, dose, regimen, reference validity, citation support and rationale losses",
            "gradient": "Sequence-level REINFORCE on sampled reward; field scores are non-differentiable",
        },
        "dataset_kind": manifest["dataset_kind"],
        "synthetic_prototype_only": True,
        "training_donors": len(training),
        "internal_validation_donors": len(validation),
        "calibration_test_used_for_updates_or_selection": False,
        "updates": updates,
        "skipped_episodes": skipped,
        "initial_validation": before,
        "final_validation": after,
        "clinical_validation": False,
        "clinical_use": False,
        "limitations": "This optimizes agreement with synthetic reference plans only. It does not establish medical correctness, safety, or applicability, and this adapter must not be used for patient care.",
    }
    (output / "reward-training-metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (output / "reward-training-history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    return metadata


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--literature-jsonl", help="Separate RAG evidence chunks (id/source/text metadata)")
    source.add_argument("--pubmed", help="Frozen PubMed XML snapshot")
    parser.add_argument("--config", default="config/local.toml")
    parser.add_argument("--output")
    parser.add_argument("--model")
    parser.add_argument("--synthetic-prototype", action="store_true")
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--learning-rate", type=float)
    parser.add_argument("--rank", type=int)
    parser.add_argument("--max-episodes", type=int, default=100)
    parser.add_argument("--samples", type=int, default=2)
    parser.add_argument("--max-new-tokens", type=int, default=1024)
    parser.add_argument("--validation-cases", type=int, default=16)
    args = parser.parse_args(argv)
    if args.samples < 2 or args.max_episodes < 1 or args.epochs < 1:
        parser.error("--samples must be >=2 and epochs/max-episodes must be positive")
    print(json.dumps(train(args), indent=2))


if __name__ == "__main__":
    main()
