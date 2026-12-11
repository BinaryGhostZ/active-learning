#!/usr/bin/env python3
"""UserPromptSubmit hook: inject stored learnings that match the prompt. Never blocks, never fails."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    data = json.load(sys.stdin)
    import store as S
    prompt = S.strip_reminders(data.get("prompt") or "")[:2000]
    if len(prompt.strip()) < 12 or prompt.lstrip().startswith("/"):
        return
    if not os.path.isdir(S.ENTRIES) and not S.CFG["git_remote"]:
        return
    S.sync(quiet=True)  # rate-limited by sync_interval_min
    hits = [h for h in S.search(prompt, S.detect_scope(data.get("cwd")), 3) if h[0] >= 6 and h[1] >= 2]
    if not hits:
        return
    mem = os.path.join(S.SKILL_DIR, "scripts", "memory.py")
    lines = ["active-learning: stored learnings that may apply (check they fit before using):"]
    for _, _, e in hits:
        sol = (e.get("solution") or "").strip().splitlines()
        fl = "; ".join(S.flags(e))
        k = e.get("kind", "learning")
        lines.append(f"- [{e['id']}] {'' if k == 'learning' else k.upper() + ': '}{e['title']}" + (f" -> {sol[0][:160]}" if sol else "") + (f"  ({fl})" if fl else ""))
    lines.append(f'Details: python3 "{mem}" show <id>. If you apply one, record it with `use <id>` (or `evolve <id>` if you changed it).')
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                             "additionalContext": "\n".join(lines)}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
