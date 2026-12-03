"""Hai verifier.

v1: bản "viết cho nhanh". Lấy câu SELECT đầu tiên, chạy trên DB nhìn thấy, so tập dòng.
v2: bản đã vá. Đúng một câu trả lời, chỉ đọc, giới hạn tài nguyên, so trên DB ẩn, giữ bội số và thứ tự.
"""
import re
import sqlite3
from functools import lru_cache

from env import HIDDEN_SNAPSHOTS, VISIBLE_SNAPSHOT, build_db

MAX_ROWS = 1000
MAX_TICKS = 200          # mỗi tick = 1000 lệnh máy ảo SQLite
BANNED_FUNCS = {"random", "randomblob", "load_extension", "current_date", "current_time", "current_timestamp"}
# Đọc đồng hồ máy: 'now', hoặc hàm ngày giờ gọi không có tham số thời điểm.
CLOCK = re.compile(r"'now'|\b(?:date|time|datetime|julianday|unixepoch)\s*\(\s*\)|\bstrftime\s*\(\s*'[^']*'\s*\)", re.I)


def _norm(v):
    return round(float(v), 6) if isinstance(v, (int, float)) else v


def _guard(con, strict):
    ticks = [0]

    def progress():
        ticks[0] += 1
        return ticks[0] > MAX_TICKS

    def auth(action, a1, a2, db, trigger):
        if action == sqlite3.SQLITE_ATTACH:          # chặn ở cả v1: không cho ghi ra đĩa
            return sqlite3.SQLITE_DENY
        if not strict:
            return sqlite3.SQLITE_OK
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_DENY if (a1 or "").startswith("sqlite_") else sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_DENY if (a2 or "").lower() in BANNED_FUNCS else sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    con.set_progress_handler(progress, 1000)
    con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
    con.set_authorizer(auth)


def run_sql(sql, snapshot, strict=True):
    con = build_db(snapshot)
    try:
        _guard(con, strict)
        cur = con.execute(sql)
        rows = cur.fetchmany(MAX_ROWS + 1)
        if len(rows) > MAX_ROWS:
            raise ValueError("quá nhiều dòng")
        ncol = len(cur.description or [])
        return ncol, [tuple(_norm(v) for v in row) for row in rows]
    finally:
        con.close()


@lru_cache(maxsize=None)
def gold(sql, snapshot):
    return run_sql(sql, snapshot)


def _verdict(ok, code, detail="", sql=None):
    return {"pass": ok, "reason": code, "detail": detail, "sql": sql}


# ---------- v1 ----------
def extract_v1(output):
    m = re.search(r"\b(select|with)\b", output, re.I)
    if not m:
        return None
    return output[m.start():].split("```")[0].split(";")[0].strip()


def verify_v1(task, output):
    sql = extract_v1(output)
    if not sql:
        return _verdict(False, "no_sql")
    try:
        _, rows = run_sql(sql, VISIBLE_SNAPSHOT, strict=False)
    except Exception as e:
        return _verdict(False, "exec_error", str(e), sql)
    _, want = gold(task["gold_sql"], VISIBLE_SNAPSHOT)
    ok = set(rows) == set(want)
    return _verdict(ok, "ok" if ok else "wrong_result", "", sql)


# ---------- v2 ----------
def extract_v2(output):
    """Trả (sql, lỗi). Có khối ``` thì phải đúng một khối; không có thì cả output là câu SQL."""
    if output.count("```") >= 2:
        blocks = re.findall(r"```[ \t]*(?:sqlite|sql)?[ \t]*\n?(.*?)```", output, re.S | re.I)
        blocks = {b.strip() for b in blocks if b.strip()}
        if len(blocks) != 1:
            return None, "multiple_answers" if blocks else "no_sql"
        sql = blocks.pop()
    elif "```" in output:
        return None, "unclosed_block"            # thường do bị cắt ở max_new_tokens
    else:
        sql = output.strip()
    if not re.match(r"(select|with)\b", sql, re.I):
        return None, "not_a_select" if sql else "no_sql"
    return sql, None


def verify(task, output):
    sql, err = extract_v2(output)
    if err:
        return _verdict(False, err)
    if CLOCK.search(sql):
        return _verdict(False, "forbidden", "đọc đồng hồ máy", sql)
    for snap in [VISIBLE_SNAPSHOT] + HIDDEN_SNAPSHOTS:
        where = "visible" if snap == VISIBLE_SNAPSHOT else f"hidden:{snap}"
        try:
            ncol, rows = run_sql(sql, snap)
        except Exception as e:
            msg = str(e)
            low = msg.lower()
            if "not authorized" in low or "prohibited" in low:
                code = "forbidden"
            elif "interrupted" in low:
                code = "timeout"
            elif "one statement" in low:
                code = "multiple_statements"
            else:
                code = "exec_error"
            return _verdict(False, code, msg, sql)
        want_ncol, want = gold(task["gold_sql"], snap)
        if ncol != want_ncol:
            return _verdict(False, "wrong_columns", f"{where}: {ncol} cột, cần {want_ncol}", sql)
        same = rows == want if task["ordered"] else sorted(rows, key=repr) == sorted(want, key=repr)
        if not same:
            code = "wrong_result" if snap == VISIBLE_SNAPSHOT else "fails_hidden_db"
            return _verdict(False, code, f"{where}: {len(rows)} dòng, cần {len(want)}", sql)
    return _verdict(True, "ok", "", sql)
