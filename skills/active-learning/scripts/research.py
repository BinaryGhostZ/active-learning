#!/usr/bin/env python3
"""Find tools, libraries and reference code. Stdlib only.

  research.py repos  "<keywords>" [--lang L] [--min-stars N] [--limit N]
  research.py code   "<keywords>" [--lang L]        GitHub code search (needs gh login or GITHUB_TOKEN)
  research.py repo   owner/repo                     health check before proposing it
  research.py readme owner/repo
  research.py nuget  "<keywords>"                   .NET
  research.py npm    "<keywords>"                   JS/TS
  research.py crates "<keywords>"                   Rust
  research.py pypi   <exact-package-name>           Python (PyPI has no search API)

GitHub backends in order: `gh api` (user's login) -> GITHUB_TOKEN/GH_TOKEN -> anonymous.
Flags on results: NO-LICENSE, NEW (<90d old), STALE (no push >2y), FEW-STARS (<10), ARCHIVED.
"""
import argparse, base64, json, math, os, shutil, subprocess, sys, urllib.parse, urllib.request
from datetime import datetime, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
UA = {"User-Agent": "active-learning-skill (+https://github.com/BinaryGhostZ/active-learning)"}


def http(url, headers=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def gh(path, need_auth=False):
    if shutil.which("gh"):
        r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github+json", path],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0 and r.stdout:
            return json.loads(r.stdout)
    hdr = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    for t in ([token] if token else []) + ([] if need_auth else [None]):
        try:
            return http("https://api.github.com/" + path, {**hdr, **({"Authorization": f"Bearer {t}"} if t else {})})
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and t:
                continue
            body = e.read().decode("utf-8", "replace")[:200]
            sys.exit(f"github {e.code}: {body}")
    sys.exit("needs GitHub auth: run `gh auth login` or set GITHUB_TOKEN")


def days(iso):
    if not iso:
        return 10 ** 5
    return (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days


def repo_flags(r):
    f = []
    if not r.get("license"): f.append("NO-LICENSE")
    if days(r.get("created_at")) < 90: f.append("NEW")
    if days(r.get("pushed_at")) > 730: f.append("STALE")
    if r.get("stargazers_count", 0) < 10: f.append("FEW-STARS")
    if r.get("archived"): f.append("ARCHIVED")
    return f


def score(r):
    d = days(r["pushed_at"])
    return round(math.log10(r["stargazers_count"] + 1) * (1.0 if d < 180 else 0.6 if d < 730 else 0.25), 2)


def fmt_repo(r):
    lic = (r.get("license") or {}).get("spdx_id") or "-"
    fl = " ".join(repo_flags(r))
    return (f"{r['full_name']}  ★{r['stargazers_count']}  pushed {days(r['pushed_at'])}d ago  {lic}  "
            f"{r.get('language') or '-'}  issues={r['open_issues_count']}  score={score(r)}" + (f"  [{fl}]" if fl else "")
            + f"\n  {(r.get('description') or '').replace(chr(10), ' ')[:150]}\n  {r['html_url']}")


def c_repos(a):
    q = a.query + (f" language:{a.lang}" if a.lang else "") + (f" stars:>={a.min_stars}" if a.min_stars else "")
    q += " archived:false fork:false"
    items = gh("search/repositories?" + urllib.parse.urlencode({"q": q, "per_page": 30})).get("items", [])
    items.sort(key=score, reverse=True)
    print("\n".join(fmt_repo(r) for r in items[: a.limit]) or "NO RESULTS - try fewer or different keywords")


def c_code(a):
    q = a.query + (f" language:{a.lang}" if a.lang else "")
    items = gh("search/code?" + urllib.parse.urlencode({"q": q, "per_page": a.limit}), need_auth=True).get("items", [])
    for i in items:
        print(f"{i['repository']['full_name']}  {i['path']}\n  {i['html_url']}")
    if not items: print("NO RESULTS")


def c_repo(a):
    r = gh(f"repos/{a.target}")
    print(fmt_repo(r))
    print(f"  created {days(r['created_at'])}d ago  forks={r['forks_count']}  default={r['default_branch']}  "
          f"topics={','.join(r.get('topics', [])) or '-'}")
    try:
        rel = gh(f"repos/{a.target}/releases/latest")
        print(f"  latest release: {rel.get('tag_name')} ({days(rel.get('published_at'))}d ago)")
    except SystemExit:
        print("  latest release: none")


def c_readme(a):
    text = base64.b64decode(gh(f"repos/{a.target}/readme")["content"]).decode("utf-8", "replace").splitlines()
    print("\n".join(text[:200]) + (f"\n... ({len(text) - 200} more lines)" if len(text) > 200 else ""))


def c_nuget(a):
    idx = http("https://api.nuget.org/v3/index.json")
    base = next(r["@id"] for r in idx["resources"] if r["@type"].startswith("SearchQueryService"))
    data = http(base + "?" + urllib.parse.urlencode({"q": a.query, "take": a.limit, "prerelease": "false"}))["data"]
    for p in data:
        print(f"{p['id']} {p['version']}  downloads={p.get('totalDownloads', 0):,}"
              + ("  verified" if p.get("verified") else "") + f"\n  {(p.get('description') or '')[:150]}"
              + f"\n  {p.get('projectUrl') or 'https://www.nuget.org/packages/' + p['id']}")
    if not data: print("NO RESULTS")


def c_npm(a):
    objs = http("https://registry.npmjs.org/-/v1/search?" + urllib.parse.urlencode({"text": a.query, "size": a.limit}))["objects"]
    for o in objs:
        p = o["package"]
        dl = (o.get("downloads") or {}).get("weekly")
        print(f"{p['name']} {p['version']}  published {days(p.get('date'))}d ago" + (f"  weekly={dl:,}" if dl else "")
              + f"\n  {(p.get('description') or '')[:150]}\n  {(p.get('links') or {}).get('repository') or (p.get('links') or {}).get('npm')}")
    if not objs: print("NO RESULTS")


def c_crates(a):
    cs = http("https://crates.io/api/v1/crates?" + urllib.parse.urlencode({"q": a.query, "per_page": a.limit}))["crates"]
    for c in cs:
        print(f"{c['name']} {c['max_version']}  downloads={c['downloads']:,} recent={c.get('recent_downloads') or 0:,}  "
              f"updated {days(c['updated_at'])}d ago\n  {(c.get('description') or '').strip()[:150]}\n  {c.get('repository') or ''}")
    if not cs: print("NO RESULTS")


def c_pypi(a):
    try:
        d = http(f"https://pypi.org/pypi/{a.target}/json")
    except urllib.error.HTTPError as e:
        sys.exit(f"pypi {e.code}: no package named {a.target!r} (PyPI has no search API; find names via repos/web)")
    i = d["info"]
    up = (d.get("urls") or [{}])[0].get("upload_time_iso_8601")
    cls = [c.split("::")[-1].strip() for c in i.get("classifiers", []) if c.startswith("License ::")]
    lic = ((i.get("license_expression") or i.get("license") or "").strip().splitlines() or cls or ["-"])[0][:40]
    print(f"{i['name']} {i['version']}  released {days(up)}d ago  license={lic}  python={i.get('requires_python') or '-'}"
          f"\n  {i.get('summary') or ''}\n  {(i.get('project_urls') or {}).get('Source') or i.get('home_page') or i['package_url']}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    for name, f, arg in (("repos", c_repos, "query"), ("code", c_code, "query"), ("repo", c_repo, "target"),
                         ("readme", c_readme, "target"), ("nuget", c_nuget, "query"), ("npm", c_npm, "query"),
                         ("crates", c_crates, "query"), ("pypi", c_pypi, "target")):
        x = s.add_parser(name); x.add_argument(arg); x.set_defaults(f=f)
        x.add_argument("--lang"); x.add_argument("--min-stars", type=int, default=0); x.add_argument("--limit", type=int, default=8)
    a = p.parse_args()
    try:
        a.f(a)
    except urllib.error.URLError as e:
        sys.exit(f"network error: {e.reason}")


if __name__ == "__main__":
    main()
