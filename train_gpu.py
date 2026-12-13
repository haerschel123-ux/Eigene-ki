#!/usr/bin/env python3
"""Train Brigarde AI LoRA weights on a separate GPU machine (NOT PebbleHost).

Requires Python 3.10+, NVIDIA CUDA GPU, and packages from requirements-gpu.txt.
Training examples must be from models permitting distillation or from owned data.
This script does not copy or download proprietary teacher-model weights.
"""
import argparse
import json
from pathlib import Path


def load_examples(path):
    examples = []
    with Path(path).open("r", encoding="utf-8") as file:
        for index, line in enumerate(file, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            meta = record.get("meta", {})
            source = meta.get("source")
            allowed_teacher = source == "openrouter_distillable_text" and meta.get("enforced") is True
            documented_sources = {
                "python_docs_psf": "PSF-2.0",
                "typescript_docs_apache": "Apache-2.0",
                "go_docs_bsd": "BSD-3-Clause",
            }
            allowed_docs = (
                source in documented_sources
                and meta.get("license") == documented_sources[source]
                and meta.get("public_documentation") is True
            )
            if not (allowed_teacher or allowed_docs):
                raise ValueError("Line {}: source not eligible for training.".format(index))
            messages = record.get("messages", [])
            if (len(messages) != 2 or messages[0].get("role") != "user"
                    or messages[1].get("role") != "assistant"):
                raise ValueError("Line {}: invalid messages.".format(index))
            prompt, completion = messages[0].get("content", ""), messages[1].get("content", "")
            if not isinstance(prompt, str) or not isinstance(completion, str):
                raise ValueError("Line {}: invalid content.".format(index))
            if len(prompt) < 15 or len(completion) < 50:
                continue
            examples.append((prompt, completion))
    return examples


def main():
    parser = argparse.ArgumentParser(description="Brigarde AI LoRA fine-tuning on an NVIDIA GPU")
    parser.add_argument("--dataset", required=True, help="Local private JSONL exported from Brigarde AI")
    parser.add_argument("--output", default="./brigarde-lora", help="Adapter output directory")
    parser.add_argument("--base-model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--max-length", type=int, default=1536)
    args = parser.parse_args()

    import torch
    if not torch.cuda.is_available():
        raise SystemExit("Training requires an NVIDIA GPU. PebbleHost shared hosting is not suitable.")
    from datasets import Dataset
    from peft import LoraConfig, get_peft_model
    from transformers import (
        AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq,
        Trainer, TrainingArguments,
    )

    pairs = load_examples(args.dataset)
    if len(pairs) < 5:
        raise SystemExit("At least five eligible examples are required before training.")
    print("Examples:", len(pairs), flush=True)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    bf16 = torch.cuda.is_bf16_supported()
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        torch_dtype=torch.bfloat16 if bf16 else torch.float16,
    )
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(
        r=8, lora_alpha=16, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    ))
    model.print_trainable_parameters()

    encoded = []
    for user, assistant in pairs:
        prefix = tokenizer.apply_chat_template(
            [{"role": "user", "content": user}],
            tokenize=False, add_generation_prompt=True,
        )
        suffix = assistant + (tokenizer.eos_token or "")
        prompt_ids = tokenizer(prefix, add_special_tokens=False)["input_ids"]
        completion_ids = tokenizer(suffix, add_special_tokens=False)["input_ids"]
        budget = min(max(args.max_length, 256), 4096)
        if len(prompt_ids) >= budget - 64:
            prompt_ids = prompt_ids[:budget - 64]
        remaining = budget - len(prompt_ids)
        completion_ids = completion_ids[:remaining]
        ids = prompt_ids + completion_ids
        labels = [-100] * len(prompt_ids) + completion_ids
        if not completion_ids:
            continue
        encoded.append({
            "input_ids": ids,
            "attention_mask": [1] * len(ids),
            "labels": labels,
        })
    dataset = Dataset.from_list(encoded)
    settings = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        bf16=bf16,
        fp16=not bf16,
        gradient_checkpointing=True,
        logging_steps=2,
        save_strategy="no",
        report_to="none",
        remove_unused_columns=False,
    )
    trainer = Trainer(
        model=model,
        args=settings,
        train_dataset=dataset,
        data_collator=DataCollatorForSeq2Seq(
            tokenizer=tokenizer, model=model, label_pad_token_id=-100,
            padding=True,
        ),
        processing_class=tokenizer,
    )
    print("Training on separate GPU started.", flush=True)
    trainer.train()
    Path(args.output).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.output)
    tokenizer.save_pretrained(args.output)
    print("Saved trained LoRA adapter at:", Path(args.output).resolve(), flush=True)
    print("This is an ADAPTER. The base model is needed for inference.", flush=True)


if __name__ == "__main__":
    main()
