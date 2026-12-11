#!/usr/bin/env python3
"""Active-learning memory CLI. Run with --help. Store location and sync: see store.py."""
import argparse, json, os, sys
import store as S
from store import CFG, now


def write(e, event, note=None):
    for k in S.CONTENT:
        if k in e:
            e[k], n = S.redact(e[k])
            if n:
                print(f"REDACTED {n} secret(s) in {k}")
    e["updated"] = now()
    note = S.redact(note)[0] if note else note
    S.log(e, event, note)
    S.save(e)
    S.sync(force=True)


def hint(e):
    if S.promote_due(e):
        print(f"PROMOTE {e['id']}: uses={e['uses']} evolutions={e['evolutions']} "
              f"-> ask the user whether to turn it into a standalone skill")


def resolve_scope(v):
    if v in (None, "auto"):
        return S.detect_scope()
    return None if v == "all" else v.lower()


def brief(e, score=None):
    k = e.get("kind", "learning")
    s = f"[{e['id']}] {'' if k == 'learning' else k.upper() + ' '}{e['status']} uses={e['uses']} evo={e['evolutions']} scope={e.get('scope', 'global')}"
    if score is not None:
        s += f" score={score}"
    out = [s, f"  {e['title']}", f"  problem: {e['problem']}"]
    out += [f"  !! {f}" for f in S.flags(e)]
    return "\n".join(out)


def full(e):
    out = [brief(e), f"  tags: {', '.join(e.get('tags', [])) or '-'}",
           "  solution:\n    " + (e.get("solution") or "-").replace("\n", "\n    ")]
    if e.get("commands"):
        out.append("  commands:\n" + "\n".join(f"    $ {c}" for c in e["commands"]))
    for k in ("check", "limits", "source", "skill_path"):
        if e.get(k):
            out.append(f"  {k}: {e[k]}")
    if e.get("rejected"):
        out.append("  rejected:\n" + "\n".join(f"    - {x}" for x in e["rejected"]))
    if e.get("errors"):
        out.append("  errors it fixes:\n" + "\n".join(f"    - {x[:160]}" for x in e["errors"]))
    out.append(f"  verified: {e.get('verified_at')}  last used: {e.get('last_used')}")
    return "\n".join(out)


# ---- commands -------------------------------------------------------------

def c_init(a):
    os.makedirs(S.HOME, exist_ok=True)
    p = os.path.join(S.HOME, "config.json")
    cfg = S._read_json(p)
    if a.remote is not None:
        cfg["git_remote"] = a.remote
    S._write(p, json.dumps(cfg, indent=2) + "\n")
    S.CFG.update(S.config())
    S.reindex()
    print(f"HOME {S.HOME}\nREMOTE {S.CFG['git_remote'] or '(none: local only)'}")
    S.sync(force=True)


def c_sync(a):
    S.sync(force=True)


def c_search(a):
    S.sync(quiet=True)
    hits = S.search(a.query, resolve_scope(a.scope), a.limit, kind=a.kind)
    if not hits:
        n = len([e for e in S.load_all() if e["status"] != "forgotten"])
        print(f"NO MATCH ({n} learnings stored" + ("; run `index` and match by meaning)" if n else ")"))
    for score, _, e in hits:
        print(brief(e, score))


def c_index(a):
    S.sync(quiet=True)
    sc = resolve_scope(a.scope)
    for e in S.load_all():
        if e["status"] == "forgotten" or (sc and e.get("scope", "global") not in ("global", sc)):
            continue
        print(f"{e['id']} | {e['title']} | {','.join(e.get('tags', []))} | {e.get('scope', 'global')} | {e['status']}")


def c_show(a):
    print(full(S.get(a.id)))


def c_add(a):
    eid = base = S.slug(a.id or a.title)
    n = 2
    while os.path.exists(os.path.join(S.ENTRIES, eid + ".json")):
        eid, n = f"{base}-{n}", n + 1
    scope = (S.detect_scope() or "global") if a.scope == "project" else a.scope.lower()
    t = now()
    e = {"id": eid, "title": a.title, "problem": a.problem, "solution": a.solution or "", "commands": a.cmd or [],
         "check": a.check or "", "errors": a.error or [], "source": a.source or "",
         "tags": [x.strip() for x in (a.tags or "").split(",") if x.strip()], "limits": a.limits or "",
         "scope": scope, "kind": a.kind, "rejected": a.rejected or [], "status": a.status, "uses": 1 if a.status == "active" else 0, "evolutions": 0,
         "created": t, "updated": t, "last_used": t, "verified_at": t if a.status == "active" else None,
         "skill_path": None, "declined_at_uses": None}
    write(e, {"active": "add", "failed": "add-failed", "proposed": "add-proposed"}[a.status], a.note)
    print(f"ADDED {eid} (scope={scope})")


def c_use(a):
    e = S.get(a.id)
    e["uses"] += 1; e["last_used"] = e["verified_at"] = now()  # a successful reuse is a verification
    write(e, "use", a.note)
    print(f"USED {e['id']} uses={e['uses']}"); hint(e)


def c_evolve(a):
    e = S.get(a.id)
    for k in ("solution", "check", "limits", "source"):
        if getattr(a, k):
            e[k] = getattr(a, k)
    if a.cmd: e["commands"] = a.cmd
    if a.error: e["errors"] = list(dict.fromkeys(e.get("errors", []) + a.error))
    if a.rejected: e["rejected"] = list(dict.fromkeys(e.get("rejected", []) + a.rejected))
    if a.tags: e["tags"] = list(dict.fromkeys(e.get("tags", []) + [x.strip() for x in a.tags.split(",") if x.strip()]))
    e["evolutions"] += 1; e["uses"] += 1; e["last_used"] = e["verified_at"] = now()
    if e["status"] in ("failed", "proposed"): e["status"] = "active"
    write(e, "evolve", a.note)
    print(f"EVOLVED {e['id']} evolutions={e['evolutions']}"); hint(e)


def c_fail(a):
    e = S.get(a.id)
    e["status"] = "failed"
    if a.error: e["errors"] = list(dict.fromkeys(e.get("errors", []) + a.error))
    write(e, "fail", a.note)
    print(f"FAILED {e['id']}")


def c_verify(a):
    e = S.get(a.id)
    if a.broken:
        e["status"] = "failed"
    else:
        e["verified_at"] = now()
        if e["status"] in ("failed", "proposed"): e["status"] = "active"
    write(e, "verify-broken" if a.broken else "verify", a.note)
    print(f"VERIFIED {e['id']} -> {e['status']}")


def c_forget(a):
    e = S.get(a.id)
    e["status"] = "forgotten"
    for k in S.CONTENT:
        e[k] = [] if isinstance(e.get(k), list) else ""
    e["history"] = []
    write(e, "forget")
    print(f"FORGOTTEN {e['id']} (content erased; tombstone kept so sync doesn't bring it back)")


def c_list(a):
    S.sync(quiet=True)
    sc = resolve_scope(a.scope) if a.scope else None
    es = [e for e in S.load_all() if e["status"] != "forgotten" and (not a.kind or e.get("kind", "learning") == a.kind)
          and (not a.status or e["status"] == a.status) and (not sc or e.get("scope") in ("global", sc))]
    for e in sorted(es, key=lambda e: e.get("last_used") or "", reverse=True):
        print(f"{e['id']:<40} {e.get('kind', 'learning'):<9} {e['status']:<9} uses={e['uses']:<3} evo={e['evolutions']} "
              f"{e.get('scope', 'global'):<12} {e['title']}")
    if not es: print("EMPTY")


def c_due(a):
    due = [e for e in S.load_all() if S.promote_due(e)]
    for e in due: hint(e)
    if not due: print("NONE")


def c_stats(a):
    es = [e for e in S.load_all() if e["status"] != "forgotten"]
    by = {}
    for e in es: by[e["status"]] = by.get(e["status"], 0) + 1
    stale = sum(1 for e in es if any(f.startswith("STALE") for f in S.flags(e)))
    src = {"discovered": " (found automatically)", "disabled": " (disabled)"}.get(CFG.get("remote_source"), "")
    print(f"home: {S.HOME}\nremote: {CFG['git_remote'] or '(none)'}{src}\ntotal: {len(es)}  "
          + "  ".join(f"{k}={v}" for k, v in sorted(by.items())) + f"  stale={stale}  "
          f"promote_due={sum(map(S.promote_due, es))}")
    for e in sorted(es, key=lambda e: -e["uses"])[:5]:
        print(f"  top: {e['id']} uses={e['uses']}")


def c_promote(a):
    e = S.get(a.id)
    e["status"] = "promoted"; e["skill_path"] = a.skill_path
    write(e, "promote", a.skill_path)
    print(f"PROMOTED {e['id']} -> {a.skill_path}")


def c_decline(a):
    e = S.get(a.id)
    e["declined_at_uses"] = e["uses"]
    write(e, "decline-promote")
    print(f"DECLINED {e['id']} (asks again at uses={e['uses'] + CFG['promote_uses']})")


def c_scaffold(a):
    e = S.get(a.id)
    name = S.slug(a.name or e["id"])
    trig = ", ".join(e.get("tags", []))
    errs = "; ".join(x.splitlines()[0][:80] for x in e.get("errors", []))
    desc = f"Use when {e['problem'].rstrip('.')}." + (f" Triggers: {trig}." if trig else "") + \
           (f" Also on errors like: {errs}." if errs else "")
    parts = [f"---\nname: {name}\ndescription: {desc}\n---\n", f"# {e['title']}\n",
             f"## When to use\n{e['problem']}\n", f"## Steps\n{e.get('solution') or '-'}\n"]
    if e.get("commands"):
        parts.append("## Commands\n```\n" + "\n".join(e["commands"]) + "\n```\n")
    if e.get("check"):
        parts.append(f"## Verify\nRun this and confirm it succeeds before reporting done:\n```\n{e['check']}\n```\n")
    if e.get("limits"):
        parts.append(f"## Limits\n{e['limits']}\n")
    if e.get("source"):
        parts.append(f"## Source\n{e['source']}\n")
    md = "\n".join(parts)
    if not a.out:
        print(md); return
    d = os.path.join(os.path.expanduser(a.out), name)
    p = os.path.join(d, "SKILL.md")
    if os.path.exists(p) and not a.force:
        sys.exit(f"exists: {p} (use --force)")
    S._write(p, md)
    print(f"WROTE {p}")


def c_export(a):
    keep = ("id", "kind") + S.CONTENT
    es = [{k: e.get(k) for k in keep} for e in S.load_all() if e["status"] in ("active", "promoted")
          and (not a.tag or a.tag in e.get("tags", [])) and (not a.scope or e.get("scope") == a.scope)]
    text = json.dumps({"active_learning_pack": 1, "exported": now(), "entries": es}, ensure_ascii=False, indent=2)
    if a.out:
        S._write(os.path.abspath(a.out), text + "\n"); print(f"EXPORTED {len(es)} -> {a.out}")
    else:
        print(text)


def c_import(a):
    if a.file.startswith(("http://", "https://")):
        import urllib.request
        with urllib.request.urlopen(a.file, timeout=20) as r:
            pack = json.loads(r.read().decode("utf-8"))
    else:
        pack = S._read_json(a.file)
    n = 0
    for x in pack.get("entries", []):
        p = os.path.join(S.ENTRIES, x["id"] + ".json")
        if os.path.exists(p) and not a.force:
            continue
        t = now()
        e = {**{k: x.get(k) or ([] if k in ("commands", "tags", "errors", "rejected") else "") for k in S.CONTENT},
             "id": x["id"], "kind": x.get("kind") or "learning", "scope": x.get("scope") or "global", "status": "active", "uses": 0, "evolutions": 0,
             "created": t, "updated": t, "last_used": None, "verified_at": None, "skill_path": None,
             "declined_at_uses": None, "history": []}
        S.log(e, "import", os.path.basename(a.file))
        S.save(e, index=False); n += 1
    S.reindex(); S.sync(force=True)
    print(f"IMPORTED {n} (unverified until first successful use)")


def main():
    p = argparse.ArgumentParser(prog="memory.py", description=f"store: {S.HOME}")
    s = p.add_subparsers(dest="cmd", required=True)

    def sub(name, f, *args):
        x = s.add_parser(name); x.set_defaults(f=f)
        for a in args:
            x.add_argument(a)
        return x

    x = sub("init", c_init); x.add_argument("--remote", help="owner/repo or git URL; '' for local only")
    sub("sync", c_sync)
    x = sub("search", c_search, "query"); x.add_argument("--scope", default="auto"); x.add_argument("--limit", type=int, default=5)
    x.add_argument("--kind", choices=S.KINDS)
    x = sub("index", c_index); x.add_argument("--scope", default="auto")
    sub("show", c_show, "id")

    for name, f in (("add", c_add), ("evolve", c_evolve)):
        x = sub(name, f)
        if name == "add":
            x.add_argument("--title", required=True); x.add_argument("--problem", required=True)
            x.add_argument("--scope", default="global", help="global | project | <name>")
            x.add_argument("--status", choices=["active", "failed", "proposed"], default="active",
                           help="proposed: researched but not yet measured/approved"); x.add_argument("--id")
            x.add_argument("--kind", choices=S.KINDS, default="learning",
                           help="learning: what worked; technique: an approach/paper/book insight; decision: an architecture choice")
        else:
            x.add_argument("id")
        x.add_argument("--solution"); x.add_argument("--cmd", action="append")
        x.add_argument("--check", help="command that proves it works")
        x.add_argument("--error", action="append", help="error text this fixes / caused")
        x.add_argument("--rejected", action="append", help="alternative considered and why it lost (repeatable)")
        x.add_argument("--source"); x.add_argument("--tags"); x.add_argument("--limits"); x.add_argument("--note")

    x = sub("use", c_use, "id"); x.add_argument("--note")
    x = sub("fail", c_fail, "id"); x.add_argument("--note", required=True); x.add_argument("--error", action="append")
    x = sub("verify", c_verify, "id"); x.add_argument("--broken", action="store_true"); x.add_argument("--note")
    sub("forget", c_forget, "id")
    x = sub("list", c_list); x.add_argument("--status"); x.add_argument("--scope"); x.add_argument("--kind", choices=S.KINDS)
    sub("due", c_due); sub("stats", c_stats)
    x = sub("promote", c_promote, "id"); x.add_argument("--skill-path", required=True)
    sub("decline", c_decline, "id")
    x = sub("scaffold", c_scaffold, "id"); x.add_argument("--name"); x.add_argument("--out"); x.add_argument("--force", action="store_true")
    x = sub("export", c_export); x.add_argument("--tag"); x.add_argument("--scope"); x.add_argument("--out")
    x = sub("import", c_import, "file"); x.add_argument("--force", action="store_true")

    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
