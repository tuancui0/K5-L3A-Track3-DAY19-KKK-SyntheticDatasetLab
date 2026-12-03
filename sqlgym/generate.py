"""Cho model chạy trong SQLGym, lưu NGUYÊN VĂN output vào data/runs.jsonl (chạy tiếp được nếu ngắt).

Không chấm ở đây: chấm nằm ở build_dataset.py, nên chấm lại không cần model.
"""
import argparse
import json
import time
from collections import Counter
from pathlib import Path

from env import all_tasks, messages

OUT = Path(__file__).parent / "data" / "runs.jsonl"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--top-p", type=float, default=0.9)
    ap.add_argument("--max-new-tokens", type=int, default=128)
    ap.add_argument("--seed", type=int, default=19)
    ap.add_argument("--repetition-penalty", type=float, default=None, help="mặc định: theo model (Qwen: 1.1)")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    out_path = args.out

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float32).eval()
    revision = getattr(model.config, "_commit_hash", None)
    if args.repetition_penalty is not None:
        model.generation_config.repetition_penalty = args.repetition_penalty

    out_path.parent.mkdir(exist_ok=True)
    done = Counter()
    if out_path.exists():
        done = Counter(json.loads(l)["task_id"] for l in out_path.read_text(encoding="utf-8").splitlines())

    tasks = all_tasks()
    for i, task in enumerate(tasks):
        have = done[task["task_id"]]
        need = args.k - have        # task thiếu lượt thì sinh bù, với torch seed khác
        if need <= 0:
            continue
        torch_seed = args.seed * 1000 + i + 100_000 * have
        text = tok.apply_chat_template(messages(task), tokenize=False, add_generation_prompt=True)
        x = tok(text, return_tensors="pt")
        torch.manual_seed(torch_seed)
        t0 = time.time()
        out = model.generate(**x, do_sample=True, temperature=args.temperature, top_p=args.top_p,
                             top_k=0, num_return_sequences=need,
                             max_new_tokens=args.max_new_tokens, pad_token_id=tok.eos_token_id)
        secs = time.time() - t0
        lines = []
        for j, seq in enumerate(out):
            lines.append(json.dumps({
                "task_id": task["task_id"], "sample": have + j, "batch_size": need,
                "output": tok.decode(seq[x.input_ids.shape[1]:], skip_special_tokens=True),
                "model": args.model, "revision": revision, "temperature": args.temperature,
                "top_p": args.top_p, "max_new_tokens": args.max_new_tokens,
                "repetition_penalty": model.generation_config.repetition_penalty,
                "torch_seed": torch_seed, "transformers": transformers.__version__,
            }, ensure_ascii=False))
        with out_path.open("a", encoding="utf-8") as f:      # ghi trọn một task mỗi lần
            f.write("\n".join(lines) + "\n")
        print(f"[{i + 1}/{len(tasks)}] {task['task_id']} {secs:.0f}s", flush=True)


if __name__ == "__main__":
    main()
