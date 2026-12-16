import argparse
import json
from pathlib import Path
from time import perf_counter

from labs.benchmark import evaluate_invoices
from labs.invoice_data import cases


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare prompted and PEFT invoice extraction on a held-out split.")
    parser.add_argument("--mode", choices=["base", "base-4bit", "lora", "qlora"], required=True)
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--revision", default="main", help="Pin to a Hugging Face commit SHA to reproduce a run.")
    parser.add_argument("--output", type=Path, required=True, help="New directory for run metrics and any adapter.")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--max-steps", type=int, default=-1)
    parser.add_argument("--limit", type=int, help="Optional held-out sample limit for a smoke test.")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("--output must be a new directory.")
    if args.epochs < 1 or args.limit is not None and args.limit < 1:
        parser.error("--epochs and --limit must be positive.")
    try:
        import torch
        import transformers
        import peft
        from transformers import (
            AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
            DataCollatorForSeq2Seq, Trainer, TrainingArguments, set_seed,
        )
    except ImportError as error:
        parser.error(f"Install labs/requirements.txt in the lab environment. {error}")

    from backend.invoices import EXTRACTION_PROMPT, Invoice

    use_cuda = torch.cuda.is_available()
    use_bf16 = use_cuda and torch.cuda.is_bf16_supported()
    quantized = args.mode in {"base-4bit", "qlora"}
    training = args.mode in {"lora", "qlora"}
    if quantized and not use_cuda:
        parser.error("This lab's 4-bit modes require a CUDA GPU and bitsandbytes.")
    if quantized:
        try:
            import bitsandbytes
        except ImportError:
            parser.error("Install bitsandbytes in the CUDA lab environment.")

    set_seed(args.seed)
    tokenizer = AutoTokenizer.from_pretrained(args.model, revision=args.revision)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    options = {"dtype": torch.bfloat16 if use_bf16 else torch.float32}
    if quantized:
        options.update(
            device_map={"": 0},
            quantization_config=BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.bfloat16 if use_bf16 else torch.float16,
            ),
        )
    if use_cuda:
        torch.cuda.reset_peak_memory_stats()
    model = AutoModelForCausalLM.from_pretrained(args.model, revision=args.revision, **options)
    actual_revision = model.config._commit_hash or args.revision
    model.generation_config.pad_token_id = tokenizer.pad_token_id
    model.generation_config.do_sample = False
    model.generation_config.temperature = None
    model.generation_config.top_p = None
    model.generation_config.top_k = None
    if not training and not quantized:
        device = "cuda" if use_cuda else "mps" if torch.backends.mps.is_available() else "cpu"
        model.to(device)
    train_cases = cases("train")
    test_cases = cases("test")[:args.limit]
    system = EXTRACTION_PROMPT + " Return only one JSON object with these keys: " + ", ".join(Invoice.model_fields) + "."

    def prompt(text, examples=()):
        messages = [{"role": "system", "content": system}]
        for example in examples:
            messages.extend([
                {"role": "user", "content": example.text},
                {"role": "assistant", "content": example.expected.model_dump_json()},
            ])
        messages.append({"role": "user", "content": text})
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    args.output.mkdir(parents=True)
    report = {
        "model": args.model, "revision": actual_revision, "mode": args.mode, "seed": args.seed,
        "torch": torch.__version__, "transformers": transformers.__version__, "peft": peft.__version__,
        "train_cases": len(train_cases) if training else 0, "test_cases": len(test_cases),
    }
    if quantized:
        report["bitsandbytes"] = bitsandbytes.__version__
    if training:
        if quantized:
            model = peft.prepare_model_for_kbit_training(model, use_gradient_checkpointing=False)
        model = peft.get_peft_model(model, peft.LoraConfig(
            task_type="CAUSAL_LM", target_modules="all-linear", r=8, lora_alpha=16, lora_dropout=0.05,
        ))
        model.config.use_cache = False
        trainable, total = model.get_nb_trainable_parameters()
        report.update(trainable_parameters=trainable, total_parameters=total)
        records = []
        for example in train_cases:
            context = tokenizer.encode(prompt(example.text), add_special_tokens=False)
            completion = tokenizer.encode(example.expected.model_dump_json(), add_special_tokens=False)
            completion.append(tokenizer.eos_token_id)
            records.append({
                "input_ids": context + completion,
                "attention_mask": [1] * (len(context) + len(completion)),
                "labels": [-100] * len(context) + completion,
            })
        trainer = Trainer(
            model=model,
            args=TrainingArguments(
                output_dir=str(args.output), num_train_epochs=args.epochs, max_steps=args.max_steps,
                per_device_train_batch_size=2, gradient_accumulation_steps=4, learning_rate=2e-4,
                bf16=use_bf16, gradient_checkpointing=False, report_to=[], seed=args.seed,
                save_strategy="no", logging_strategy="no",
            ),
            train_dataset=records,
            data_collator=DataCollatorForSeq2Seq(tokenizer),
        )
        start = perf_counter()
        result = trainer.train()
        report.update(training_seconds=round(perf_counter() - start, 2), training_steps=result.global_step,
                      training_loss=result.training_loss,
                      load_and_train_peak_cuda_bytes=torch.cuda.max_memory_allocated() if use_cuda else None)
        model.save_pretrained(args.output / "adapter")
        tokenizer.save_pretrained(args.output / "adapter")

    model.eval()

    def predict(text, examples=()):
        inputs = tokenizer(prompt(text, examples), add_special_tokens=False, return_tensors="pt").to(model.device)
        with torch.inference_mode():
            result = model.generate(**inputs, do_sample=False, max_new_tokens=256, use_cache=True)
        answer = tokenizer.decode(result[0, inputs.input_ids.shape[1]:], skip_special_tokens=True)
        return Invoice.model_validate_json(answer)

    report["adapter" if training else "zero_shot"] = evaluate_invoices(predict, test_cases)
    if not training:
        examples = [case for case in train_cases if case.id.endswith("-06")]
        report["few_shot"] = evaluate_invoices(lambda text: predict(text, examples), test_cases)
    destination = args.output / "metrics.json"
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
