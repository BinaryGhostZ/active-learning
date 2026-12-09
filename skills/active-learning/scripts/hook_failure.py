#!/usr/bin/env python3
"""PostToolUseFailure hook.
1. Error matches a stored learning -> tell Claude the known fix (or that it's a known dead end).
2. Same failure twice, or 4/8/12 failures in a session -> nudge Claude into the active-learning loop.
Never blocks, never fails."""
import hashlib, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    data = json.load(sys.stdin)
    if data.get("is_interrupt"):
        return
    import store as S
    err = (data.get("error") or "")[:4000]
    etoks = S.err_tokens(err)
    out = []

    for e in S.load_all():
        if e["status"] == "forgotten" or not any(S.err_match(x, etoks) for x in e.get("errors", [])):
            continue
        if e["status"] == "failed":
            out.append(f"- [{e['id']}] this error matches a known dead end ({e['title']}). Don't retry that approach.")
        else:
            sol = (e.get("solution") or "").strip().splitlines()
            out.append(f"- [{e['id']}] seen this error before: {e['title']}" + (f" -> {sol[0][:200]}" if sol else ""))
        if len(out) >= 2:
            break

    os.makedirs(S.STATE, exist_ok=True)
    for n in os.listdir(S.STATE):  # drop counters from old sessions
        p = os.path.join(S.STATE, n)
        if n.startswith("fail-") and time.time() - os.path.getmtime(p) > 2 * 86400:
            os.remove(p)
    sid = hashlib.sha1((data.get("session_id") or "x").encode()).hexdigest()[:12]
    path = os.path.join(S.STATE, f"fail-{sid}.json")
    st = S._read_json(path) or {"sigs": {}, "total": 0}
    sig = hashlib.sha1((data.get("tool_name", "") + " ".join(sorted(etoks))).encode()).hexdigest()[:12]
    st["sigs"][sig] = st["sigs"].get(sig, 0) + 1
    st["total"] += 1
    S._write(path, json.dumps(st))

    if st["sigs"][sig] == 2 or st["total"] in (4, 8, 12):
        why = "the same failure happened twice" if st["sigs"][sig] == 2 else f"{st['total']} tool failures this session"
        out.append(f"- Stuck signal: {why}. Stop retrying blind: use the active-learning skill "
                   "(recall -> research -> propose and wait for approval before installing anything).")
    if out:
        mem = os.path.join(S.SKILL_DIR, "scripts", "memory.py")
        out.insert(0, "active-learning:")
        out.append(f'When you find what fixes this error, store it with: python3 "{mem}" add ... --error "<key error line>"')
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUseFailure",
                                                 "additionalContext": "\n".join(out)}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
