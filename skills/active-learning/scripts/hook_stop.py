#!/usr/bin/env python3
"""Stop hook: the session struggled (tool failures) but nothing was saved since the last failure ->
ask Claude, once, to persist what it learned before stopping. Never fails."""
import hashlib, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SAVED = re.compile(r"memory\.py\W+(?:add|use|evolve|fail)\b|learning_(?:add|use|evolve|fail)\b")
FAILED = re.compile(r'"is_error"\s*:\s*true')


def main():
    data = json.load(sys.stdin)
    if data.get("stop_hook_active"):
        return
    import store as S
    sid = hashlib.sha1((data.get("session_id") or "x").encode()).hexdigest()[:12]
    path = os.path.join(S.STATE, f"fail-{sid}.json")
    st = S._read_json(path)
    total = st.get("total", 0)
    nudged = st.get("stop_nudged_at")
    if total < 2 or (nudged and total < nudged + 4):
        return
    try:
        with open(data.get("transcript_path") or "", encoding="utf-8", errors="replace") as f:
            t = f.read()
        last_fail = max((m.start() for m in FAILED.finditer(t)), default=-1)
        last_save = max((m.start() for m in SAVED.finditer(t)), default=-1)
        if last_save > last_fail:
            return
    except OSError:
        pass
    st["stop_nudged_at"] = total
    S._write(path, json.dumps(st))
    mem = os.path.join(S.SKILL_DIR, "scripts", "memory.py")
    print(json.dumps({"decision": "block", "reason":
        f"active-learning: this session hit {total} tool failures and nothing was saved since. "
        f"If you solved something non-trivial, store it now with python3 \"{mem}\" add ... --error \"<key error line>\" "
        "--check \"<proof command>\" (or use/evolve if it came from memory; add --status failed for dead ends). "
        "If nothing reusable was learned, just finish."}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
