#!/usr/bin/env python3
"""Active-learning memory store. Stdlib only, cross-platform.

Store: $AL_HOME/learnings.json  (default ~/.claude/active-learning)
Thresholds: AL_PROMOTE_USES (default 5), AL_PROMOTE_EVOLUTIONS (default 2)
"""
import argparse, json, os, re, sys, tempfile, time

HOME = os.path.expanduser(os.environ.get("AL_HOME", "~/.claude/active-learning"))
DB = os.path.join(HOME, "learnings.json")
P_USES = int(os.environ.get("AL_PROMOTE_USES", "5"))
P_EVO = int(os.environ.get("AL_PROMOTE_EVOLUTIONS", "2"))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def load():
    if not os.path.exists(DB):
        return {"version": 1, "entries": []}
    with open(DB, encoding="utf-8") as f:
        return json.load(f)


def save(db):
    os.makedirs(HOME, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=HOME, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DB)


def tokens(s):
    return [t for t in re.findall(r"\w+", (s or "").lower()) if len(t) > 1]


def slug(s):
    s = "-".join(tokens(s))[:48].strip("-")
    return s or "learning"


def get(db, eid):
    for e in db["entries"]:
        if e["id"] == eid:
            return e
    sys.exit(f"no entry: {eid}")


def log(e, event, note=None):
    e.setdefault("history", []).append({"at": now(), "event": event, **({"note": note} if note else {})})


def promote_due(e):
    if e["status"] != "active":
        return False
    base = e.get("declined_at_uses")
    if base is not None:  # user said no before: ask again after P_USES more uses
        return e["uses"] >= base + P_USES
    return e["uses"] >= P_USES or e["evolutions"] >= P_EVO


def hint(e):
    if promote_due(e):
        print(f"PROMOTE {e['id']}: uses={e['uses']} evolutions={e['evolutions']} "
              f"-> offer the user to turn this into a standalone skill")


def brief(e, score=None):
    s = f"[{e['id']}] ({e['status']}, uses={e['uses']}, evo={e['evolutions']})"
    if score is not None:
        s += f" score={score}"
    return f"{s}\n  {e['title']}\n  problem: {e['problem']}\n  source: {e.get('source') or '-'}"


def full(e):
    out = [brief(e), f"  tags: {', '.join(e.get('tags', [])) or '-'}",
           f"  solution:\n    " + (e.get("solution") or "-").replace("\n", "\n    ")]
    if e.get("commands"):
        out.append("  commands:\n" + "\n".join(f"    $ {c}" for c in e["commands"]))
    if e.get("limits"):
        out.append(f"  limits: {e['limits']}")
    if e.get("skill_path"):
        out.append(f"  skill: {e['skill_path']}")
    out.append(f"  last_used: {e.get('last_used')}")
    return "\n".join(out)


# ---- commands -------------------------------------------------------------

def c_search(a):
    db, q = load(), tokens(a.query)
    hits = []
    for e in db["entries"]:
        fields = ((e["title"], 3), (" ".join(e.get("tags", [])), 3), (e["problem"], 2),
                  (e.get("solution", ""), 1), (e.get("source", ""), 1))
        score = sum(w for t in q for text, w in fields if t in tokens(text))
        if score:
            hits.append((score, e))
    hits.sort(key=lambda x: (-x[0], -x[1]["uses"]))
    if not hits:
        print("NO MATCH")
        return
    for s, e in hits[: a.limit]:
        print(brief(e, s))
        if e["status"] == "failed":
            print("  !! known FAILED approach - do not repeat it")


def c_add(a):
    db = load()
    eid, n = slug(a.id or a.title), 2
    base = eid
    while any(e["id"] == eid for e in db["entries"]):
        eid, n = f"{base}-{n}", n + 1
    e = {"id": eid, "title": a.title, "problem": a.problem, "solution": a.solution or "",
         "commands": a.cmd or [], "source": a.source or "", "tags": a.tags.split(",") if a.tags else [],
         "limits": a.limits or "", "status": a.status, "uses": 1 if a.status == "active" else 0,
         "evolutions": 0, "created": now(), "last_used": now(), "skill_path": None}
    e["tags"] = [t.strip() for t in e["tags"] if t.strip()]
    log(e, "add", a.note)
    db["entries"].append(e)
    save(db)
    print(f"ADDED {eid}")


def c_use(a):
    db = load(); e = get(db, a.id)
    e["uses"] += 1; e["last_used"] = now(); log(e, "use", a.note)
    save(db); print(f"USED {e['id']} uses={e['uses']}"); hint(e)


def c_evolve(a):
    db = load(); e = get(db, a.id)
    old = e.get("solution", "")
    if a.solution: e["solution"] = a.solution
    if a.cmd: e["commands"] = a.cmd
    if a.limits: e["limits"] = a.limits
    e["evolutions"] += 1; e["uses"] += 1; e["last_used"] = now()
    if e["status"] == "failed": e["status"] = "active"
    log(e, "evolve", a.note or f"previous solution: {old[:200]}")
    save(db); print(f"EVOLVED {e['id']} evolutions={e['evolutions']}"); hint(e)


def c_fail(a):
    db = load(); e = get(db, a.id)
    e["status"] = "failed"; log(e, "fail", a.note)
    save(db); print(f"FAILED {e['id']}")


def c_show(a):
    print(full(get(load(), a.id)))


def c_list(a):
    es = load()["entries"]
    if a.status: es = [e for e in es if e["status"] == a.status]
    for e in sorted(es, key=lambda e: e.get("last_used") or "", reverse=True):
        print(f"{e['id']:<40} {e['status']:<9} uses={e['uses']:<3} evo={e['evolutions']}  {e['title']}")
    if not es: print("EMPTY")


def c_due(a):
    due = [e for e in load()["entries"] if promote_due(e)]
    for e in due: hint(e)
    if not due: print("NONE")


def c_promote(a):
    db = load(); e = get(db, a.id)
    e["status"] = "promoted"; e["skill_path"] = a.skill_path; log(e, "promote", a.skill_path)
    save(db); print(f"PROMOTED {e['id']} -> {a.skill_path}")


def c_decline(a):
    db = load(); e = get(db, a.id)
    e["declined_at_uses"] = e["uses"]; log(e, "decline-promote")
    save(db); print(f"DECLINED {e['id']} (will ask again at uses={e['uses'] + P_USES})")


def c_scaffold(a):
    e = get(load(), a.id)
    name = slug(a.name or e["id"])
    cmds = "\n".join(f"{c}" for c in e.get("commands", []))
    md = f"""---
name: {name}
description: Use when {e['problem'].rstrip('.')}. {e['title'].rstrip('.')}.
---

# {e['title']}

## When to use
{e['problem']}

## Approach
{e.get('solution') or '-'}
""" + (f"\n## Commands\n```\n{cmds}\n```\n" if cmds else "") + (
        f"\n## Limits\n{e['limits']}\n" if e.get("limits") else "") + (
        f"\n## Source\n{e['source']}\n" if e.get("source") else "")
    if a.out:
        d = os.path.join(os.path.expanduser(a.out), name)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "SKILL.md")
        if os.path.exists(p) and not a.force:
            sys.exit(f"exists: {p} (use --force)")
        with open(p, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"WROTE {p}")
    else:
        print(md)


def main():
    p = argparse.ArgumentParser(prog="memory.py", description=f"store: {DB}")
    s = p.add_subparsers(dest="cmd", required=True)

    x = s.add_parser("search"); x.add_argument("query"); x.add_argument("--limit", type=int, default=5); x.set_defaults(f=c_search)

    x = s.add_parser("add")
    x.add_argument("--title", required=True); x.add_argument("--problem", required=True)
    x.add_argument("--solution"); x.add_argument("--cmd", action="append", help="repeatable")
    x.add_argument("--source"); x.add_argument("--tags", help="comma separated"); x.add_argument("--limits")
    x.add_argument("--status", choices=["active", "failed"], default="active")
    x.add_argument("--id"); x.add_argument("--note"); x.set_defaults(f=c_add)

    x = s.add_parser("use"); x.add_argument("id"); x.add_argument("--note"); x.set_defaults(f=c_use)

    x = s.add_parser("evolve"); x.add_argument("id"); x.add_argument("--solution")
    x.add_argument("--cmd", action="append"); x.add_argument("--limits"); x.add_argument("--note"); x.set_defaults(f=c_evolve)

    x = s.add_parser("fail"); x.add_argument("id"); x.add_argument("--note", required=True); x.set_defaults(f=c_fail)
    x = s.add_parser("show"); x.add_argument("id"); x.set_defaults(f=c_show)
    x = s.add_parser("list"); x.add_argument("--status"); x.set_defaults(f=c_list)
    x = s.add_parser("due"); x.set_defaults(f=c_due)
    x = s.add_parser("promote"); x.add_argument("id"); x.add_argument("--skill-path", required=True); x.set_defaults(f=c_promote)
    x = s.add_parser("decline"); x.add_argument("id"); x.set_defaults(f=c_decline)
    x = s.add_parser("scaffold"); x.add_argument("id"); x.add_argument("--name"); x.add_argument("--out")
    x.add_argument("--force", action="store_true"); x.set_defaults(f=c_scaffold)

    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
