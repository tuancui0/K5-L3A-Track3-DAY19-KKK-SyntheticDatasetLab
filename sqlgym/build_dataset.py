"""Chấm data/runs.jsonl bằng v1 và v2, lọc, ghi dataset và data/stats.json. Không cần model."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from env import all_tasks, messages
from verifier import verify, verify_v1

DATA = Path(__file__).parent / "data"
MAX_PAIRS_PER_TASK = 2


def norm_sql(sql):
    """Khoá dedupe: gộp khoảng trắng, bỏ ';' cuối, không phân biệt hoa thường ngoài chuỗi."""
    parts = re.split(r"('(?:[^']|'')*')", sql.strip().rstrip(";").strip())
    return "".join(p if i % 2 else re.sub(r"\s+", " ", p.lower()) for i, p in enumerate(parts))


def write(name, rows):
    with (DATA / name).open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    tasks = {t["task_id"]: t for t in all_tasks()}
    runs = [json.loads(l) for l in (DATA / "runs.jsonl").read_text(encoding="utf-8").splitlines()]

    graded = []
    for r in runs:
        t = tasks[r["task_id"]]
        v2, v1 = verify(t, r["output"]), verify_v1(t, r["output"])
        graded.append({**r, "v1_pass": v1["pass"], "v1_reason": v1["reason"], "v2_pass": v2["pass"],
                       "v2_reason": v2["reason"], "v2_detail": v2["detail"], "sql": v2["sql"]})

    by_task = defaultdict(list)
    for g in graded:
        by_task[g["task_id"]].append(g)

    sft, dpo, rejected, duplicates = [], [], [], 0
    for tid, rows in by_task.items():
        t = tasks[tid]
        prompt = messages(t)
        seen, good, bad = set(), [], []
        for g in rows:
            if not g["v2_pass"]:
                rejected.append({"task_id": tid, "sample": g["sample"], "question": t["question"],
                                 "output": g["output"], "reason": g["v2_reason"],
                                 "detail": g["v2_detail"], "v1_pass": g["v1_pass"]})
            key = norm_sql(g["sql"]) if g["sql"] else g["output"].strip()
            if key in seen:
                duplicates += g["v2_pass"]
                continue
            seen.add(key)
            (good if g["v2_pass"] else bad).append(g)
        for g in good:
            sft.append({"task_id": tid, "level": t["level"], "sample": g["sample"],
                        "messages": prompt + [{"role": "assistant", "content": f"```sql\n{g['sql']}\n```"}]})
        for p, n in list(zip(good, bad))[:MAX_PAIRS_PER_TASK]:
            dpo.append({"task_id": tid, "prompt": prompt,
                        "chosen": [{"role": "assistant", "content": p["output"]}],
                        "rejected": [{"role": "assistant", "content": n["output"]}],
                        "rejected_reason": n["v2_reason"]})

    n_pass = sum(g["v2_pass"] for g in graded)
    per_task = {tid: sum(g["v2_pass"] for g in rows) for tid, rows in by_task.items()}
    levels = {}
    for lv in ("dễ", "vừa", "khó"):
        sel = [g for g in graded if tasks[g["task_id"]]["level"] == lv]
        levels[lv] = {"runs": len(sel), "pass": sum(g["v2_pass"] for g in sel)}
    templates = {}
    for g in graded:
        d = templates.setdefault(tasks[g["task_id"]]["template"], {"runs": 0, "pass": 0})
        d["runs"] += 1
        d["pass"] += g["v2_pass"]

    stats = {
        "tasks": len(by_task), "runs": len(graded),
        "samples_per_task": sorted({len(v) for v in by_task.values()}),
        "model": sorted({g["model"] for g in graded}),
        "v1_pass": sum(g["v1_pass"] for g in graded), "v2_pass": n_pass,
        "v1_pass_v2_fail": sum(g["v1_pass"] and not g["v2_pass"] for g in graded),
        "v1_pass_v2_fail_reasons": dict(Counter(g["v2_reason"] for g in graded if g["v1_pass"] and not g["v2_pass"])),
        "v1_fail_v2_pass": sum(g["v2_pass"] and not g["v1_pass"] for g in graded),
        "tasks_no_pass": sum(c == 0 for c in per_task.values()),
        "tasks_all_pass": sum(c == len(by_task[k]) for k, c in per_task.items()),
        "tasks_mixed": sum(0 < c < len(by_task[k]) for k, c in per_task.items()),
        "reject_reasons": dict(Counter(g["v2_reason"] for g in graded if not g["v2_pass"]).most_common()),
        "pass_duplicates_removed": duplicates, "sft_rows": len(sft), "dpo_pairs": len(dpo),
        "dpo_tasks": len({d["task_id"] for d in dpo}), "sft_tasks": len({s["task_id"] for s in sft}),
        "rejected_rows": len(rejected), "by_level": levels, "by_template": templates,
    }
    write("graded.jsonl", graded)
    write("sft.jsonl", sft)
    write("dpo.jsonl", dpo)
    write("rejected.jsonl", rejected)
    (DATA / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
