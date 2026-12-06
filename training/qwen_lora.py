"""Donor-disjoint QLoRA fine-tuning for FHIR Bundle (x) -> MTB CarePlan (y).

This deliberately refuses synthetic/test-only or treatment-proxy datasets. A generated
CarePlan is never accepted as its own training target. It needs a clinician-adjudicated
paired MTB CarePlan dataset with donor-disjoint folds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from onkorag.core.config import Config
from onkorag.learning.workflow import load_pairs, patient_input


SYSTEM = (
    "Create a draft FHIR R4 CarePlan for an oncology molecular tumor board. "
    "Use only facts and evidence supplied in the input. Preserve all clinical codes, "
    "units, and citations exactly. Mark missing information as unknown; do not invent "
    "doses, machine settings, or treatment eligibility. Output one JSON CarePlan only."
)


def _chat(tokenizer, bundle, reference):
    user = "FHIR Bundle x:\n" + json.dumps(patient_input(bundle), ensure_ascii=False, separators=(",", ":"))
    assistant = json.dumps(reference, ensure_ascii=False, separators=(",", ":"))
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user},
            {"role": "assistant", "content": assistant}]


def _require_clinical_pairs(path):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if manifest.get("dataset_kind") != "paired_mtb" or manifest.get("clinical_adjudication") is not True:
        raise ValueError("Fine-tuning requires dataset_kind='paired_mtb' and clinical_adjudication=true in the pairs manifest")
    if manifest.get("synthetic_test_only") or manifest.get("generated_targets"):
        raise ValueError("Synthetic or model-generated CarePlans cannot be used as ground truth")
    rows = load_pairs(path)
    if not any(r["split"] == "train" for r in rows) or not any(r["split"] == "test" for r in rows):
        raise ValueError("Donor-disjoint train and test folds are required; test remains untouched")
    return rows


def train(args):
    rows = _require_clinical_pairs(args.pairs)
    cfg = Config.load(args.config)
    args.model = args.model or cfg.qwen_finetune.base_model
    args.output = args.output or Path(cfg.qwen_finetune.output_dir)
    args.epochs = args.epochs or cfg.qwen_finetune.epochs
    args.learning_rate = args.learning_rate or cfg.qwen_finetune.learning_rate
    args.rank = args.rank or cfg.qwen_finetune.rank
    args.max_length = args.max_length or cfg.qwen_finetune.max_length
    hf_token = os.environ.get("HF_TOKEN") or cfg.huggingface.token() or cfg.llm.token() or None
    try:
        import torch
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
        from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
                                  Trainer, TrainingArguments)
    except ImportError as exc:
        raise RuntimeError("Install the optional training extra before starting QLoRA") from exc
    if not torch.cuda.is_available():
        raise RuntimeError("QLoRA needs a CUDA GPU; no weights were changed. Use a CUDA workstation or GPU runner.")
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite adapter output: {args.output}")

    class PairDataset(torch.utils.data.Dataset):
        def __init__(self, selected):
            self.items = []
            for row in selected:
                messages = _chat(tokenizer, row["bundle"], row["reference"])
                prompt = tokenizer.apply_chat_template(messages[:2], tokenize=True, add_generation_prompt=True)
                full = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=False)
                if len(full) > args.max_length:
                    raise ValueError(f"CarePlan pair {row['id']} exceeds --max-length; no truncation is allowed")
                labels = list(full)
                labels[:len(prompt)] = [-100] * len(prompt)
                self.items.append({"input_ids": torch.tensor(full), "attention_mask": torch.ones(len(full), dtype=torch.long),
                                   "labels": torch.tensor(labels)})

        def __len__(self):
            return len(self.items)

        def __getitem__(self, index):
            return self.items[index]

    tokenizer = AutoTokenizer.from_pretrained(args.model, token=hf_token)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    compute_dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=compute_dtype)
    model = AutoModelForCausalLM.from_pretrained(args.model, token=hf_token,
        device_map="auto", quantization_config=quant, torch_dtype=compute_dtype)
    model = prepare_model_for_kbit_training(model)
    model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=2 * args.rank,
        lora_dropout=0.05, target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        task_type="CAUSAL_LM"))

    class PadCollator:
        def __call__(self, rows):
            length = max(len(row["input_ids"]) for row in rows)
            ids = torch.full((len(rows), length), tokenizer.pad_token_id, dtype=torch.long)
            mask = torch.zeros((len(rows), length), dtype=torch.long)
            labels = torch.full((len(rows), length), -100, dtype=torch.long)
            for i, row in enumerate(rows):
                n = len(row["input_ids"])
                ids[i, :n], mask[i, :n], labels[i, :n] = row["input_ids"], row["attention_mask"], row["labels"]
            return {"input_ids": ids, "attention_mask": mask, "labels": labels}

    train_rows = sorted((r for r in rows if r["split"] == "train"),
                        key=lambda r: hashlib.sha256((args.seed + r["donor_hash"]).encode()).hexdigest())
    if len(train_rows) < 4:
        raise ValueError("At least four adjudicated training donors are required for an internal train/validation split")
    validation_n = max(1, round(len(train_rows) * 0.1))
    validation = PairDataset(train_rows[:validation_n])
    training = PairDataset(train_rows[validation_n:])
    if len(training) < 1 or len(validation) < 1:
        raise ValueError("Need training and held-out validation pairs")
    options = TrainingArguments(output_dir=str(args.output) + ".checkpoints",
        num_train_epochs=args.epochs, learning_rate=args.learning_rate,
        per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=args.gradient_accumulation, gradient_checkpointing=True,
        eval_strategy="epoch", save_strategy="epoch", load_best_model_at_end=True,
        metric_for_best_model="eval_loss", greater_is_better=False,
        logging_steps=5, report_to="none", bf16=torch.cuda.is_bf16_supported(), fp16=not torch.cuda.is_bf16_supported())
    trainer = Trainer(model=model, args=options, train_dataset=training, eval_dataset=validation,
                      data_collator=PadCollator())
    trainer.train()
    args.output.mkdir(parents=True)
    model.save_pretrained(args.output)
    tokenizer.save_pretrained(args.output)
    metadata = {"base_model": args.model, "objective": "FHIR Bundle x -> clinician-adjudicated FHIR CarePlan y",
        "dataset_kind": "paired_mtb", "train_pairs": len(training), "internal_train_validation_pairs": len(validation),
        "calibration_and_test_folds_used_for_training_or_model_selection": False,
        "output": str(args.output), "method": "4-bit QLoRA", "clinical_validation": False,
        "limitations": "A held-out loss is not clinical safety or efficacy validation."}
    (args.output / "training-metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=Path, required=True)
    parser.add_argument("--model")
    parser.add_argument("--config", type=Path, default=Path("config/local.toml"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--epochs", type=float)
    parser.add_argument("--learning-rate", type=float)
    parser.add_argument("--rank", type=int)
    parser.add_argument("--gradient-accumulation", type=int, default=16)
    parser.add_argument("--max-length", type=int)
    parser.add_argument("--seed", type=str, default="onkorag-qwen-split-v1")
    args = parser.parse_args(argv)
    print(json.dumps(train(args), indent=2))


if __name__ == "__main__":
    main()
