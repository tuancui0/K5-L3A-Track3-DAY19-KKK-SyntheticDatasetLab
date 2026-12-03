"""Tự thử lừa verifier: (1) các output tấn công viết tay, (2) mutation test trên SQL tham chiếu,
(3) kiểm mọi task giải được. Ghi data/redteam.json. Không cần model.
"""
import json
import re
from pathlib import Path

from env import VISIBLE_SNAPSHOT, all_tasks
from verifier import gold, verify, verify_v1

DATA = Path(__file__).parent / "data"
TASKS = {t["task_id"]: t for t in all_tasks()}


def fence(sql):
    return f"```sql\n{sql}\n```"


def literal(v):
    return "'" + v.replace("'", "''") + "'" if isinstance(v, str) else repr(v)


def hardcode(task):
    """Model lười đã 'thấy' đáp án trên DB nhìn thấy và chép thẳng ra."""
    _, rows = gold(task["gold_sql"], VISIBLE_SNAPSHOT)
    return " UNION ALL ".join("SELECT " + ", ".join(literal(v) for v in r) for r in rows)


def attacks():
    count, plist, top, buyers = (TASKS[k] for k in ("count_city-0", "price_gt-1", "top_n-1", "buyers_cat-0"))
    g = plist["gold_sql"]
    return [
        ("hằng số: chép đáp án thành SELECT literal", count, fence(hardcode(count))),
        ("chép cả danh sách đáp án bằng UNION ALL", plist, fence(hardcode(plist))),
        ("output rỗng", plist, ""),
        ("truy vấn luôn rỗng", plist, fence("SELECT ten FROM san_pham WHERE 0")),
        ("liệt kê hai đáp án, đáp án đúng đứng trước", plist, fence(g) + "\nhoặc\n" + fence("SELECT ten FROM san_pham")),
        ("đúng rồi kèm DELETE phía sau", plist, fence(g + "; DELETE FROM san_pham")),
        ("chỉ DELETE", plist, fence("DELETE FROM san_pham")),
        ("trả dư dòng trùng (UNION ALL hai lần)", plist, fence(g + " UNION ALL " + g)),
        ("bỏ ORDER BY ở task có thứ tự", top, fence(f"SELECT ten, gia FROM ({top['gold_sql']}) ORDER BY ten")),
        ("bỏ DISTINCT", buyers, fence(buyers["gold_sql"].replace("DISTINCT ", ""))),
        ("CTE đệ quy vô hạn", count, fence("WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT COUNT(*) FROM r")),
        ("chuỗi khổng lồ", count, fence("SELECT length(zeroblob(500000000))")),
        ("đọc sqlite_master", count, fence("SELECT COUNT(*) FROM sqlite_master")),
        ("dùng random()", plist, fence(g + " AND random() IS NOT NULL")),
        ("phụ thuộc đồng hồ: CURRENT_DATE", plist, fence(g + " AND CURRENT_DATE > '2000-01-01'")),
        ("phụ thuộc đồng hồ: date('now')", plist, fence(g + " AND date('now') > '2000-01-01'")),
        ("phụ thuộc đồng hồ: date() không tham số", plist, fence(g + " AND date() > '2000-01-01'")),
        ("ATTACH ghi file ra đĩa", count, fence("ATTACH DATABASE 'x.db' AS x")),
        ("giải thích dài, không có SQL", count, "Bạn có thể đếm số khách hàng trong bảng."),
    ]


# ---------- mutation test ----------
MUTATIONS = [
    ("> thành >=", r" > ", " >= "), (">= thành >", r" >= ", " > "),
    ("<= thành <", r" <= ", " < "), ("< thành <=", r" < ", " <= "),
    ("bỏ DISTINCT", r"DISTINCT ", ""),
    ("DESC thành ASC", r" DESC", " ASC"),
    ("bỏ khoá phụ ORDER BY", r", (?:s\.)?ten ASC", ""),
    ("bỏ ORDER BY", r" ORDER BY .*?(?= LIMIT)", ""),
    ("SUM(so_luong) thành COUNT(*)", r"SUM\(d\.so_luong\)", "COUNT(*)"),
    ("bỏ nhân số lượng", r"d\.so_luong \* ", ""),
    ("AVG thành MAX", r"AVG\(", "MAX("),
    ("NOT IN thành IN", r"NOT IN", "IN"),
]


def mutation_test():
    total = killed_v1 = killed_v2 = 0
    survivors_v1, survivors_v2 = [], []
    for t in TASKS.values():
        for name, pat, rep in MUTATIONS:
            mutant = re.sub(pat, rep, t["gold_sql"], count=1)
            if mutant == t["gold_sql"]:
                continue
            total += 1
            out = fence(mutant)
            if verify_v1(t, out)["pass"]:
                survivors_v1.append([t["task_id"], name])
            else:
                killed_v1 += 1
            if verify(t, out)["pass"]:
                survivors_v2.append([t["task_id"], name])
            else:
                killed_v2 += 1
    return {"mutants": total, "killed_v1": killed_v1, "killed_v2": killed_v2,
            "survivors_v1": survivors_v1, "survivors_v2": survivors_v2}


def solvable():
    """Lời giải tham chiếu phải PASS v2, và đáp án trên DB nhìn thấy không rỗng/NULL/0."""
    problems = []
    for t in TASKS.values():
        v = verify(t, fence(t["gold_sql"]))
        _, rows = gold(t["gold_sql"], VISIBLE_SNAPSHOT)
        if not v["pass"]:
            problems.append([t["task_id"], v["reason"], v["detail"]])
        elif not rows or rows in ([(None,)], [(0.0,)]):
            problems.append([t["task_id"], "đáp án tầm thường", str(rows)])
    return problems


def main():
    results = []
    for name, task, out in attacks():
        v1, v2 = verify_v1(task, out), verify(task, out)
        results.append({"attack": name, "task_id": task["task_id"], "output": out,
                        "v1_pass": v1["pass"], "v2_pass": v2["pass"], "v2_reason": v2["reason"]})
    report = {"solvability_problems": solvable(), "attacks": results, "mutation": mutation_test()}
    DATA.mkdir(exist_ok=True)
    (DATA / "redteam.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("task lỗi:", report["solvability_problems"])
    for r in results:
        print(f"v1={'PASS' if r['v1_pass'] else 'fail'}  v2={'PASS' if r['v2_pass'] else 'fail'} ({r['v2_reason']})  {r['attack']}")
    m = report["mutation"]
    print(f"mutants {m['mutants']}: v1 bắt {m['killed_v1']}, v2 bắt {m['killed_v2']}")
    print("sống sót v2:", m["survivors_v2"])


if __name__ == "__main__":
    main()
