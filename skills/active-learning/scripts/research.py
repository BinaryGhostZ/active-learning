#!/usr/bin/env python3
"""Find and vet tools, libraries, reference code and papers. Stdlib only.

  research.py repos  "<keywords>" [--lang L] [--min-stars N] [--limit N] [--max-age-months M]
  research.py repo   owner/repo          health verdict: ACTIVE / AGING / COMPLETE / ABANDONED
  research.py tree   owner/repo [--path P] [--depth N]    structure without cloning
  research.py file   owner/repo <path> [--lines A-B]      read one file
  research.py readme owner/repo
  research.py code   "<keywords>" [--lang L]               GitHub code search (needs auth)
  research.py papers "<keywords>" [--limit N]              Semantic Scholar, arXiv fallback
  research.py nuget | npm | crates "<keywords>"           package registries
  research.py pypi   <exact-name>

Freshness (last push): <3 months x1.0, 3-6 x0.8, 6-max_age (default 9) x0.5 AGING.
Older than max_age: COMPLETE only if all five checks pass (maintainer replied <6 months,
widely used, stable, no published advisories, a focused library rather than an engine/framework);
otherwise ABANDONED. Techniques and papers have no age limit: check whether something newer replaced them.
GitHub backends in order: `gh api` (user's login) -> GITHUB_TOKEN/GH_TOKEN -> anonymous.
"""
import argparse, base64, json, math, os, re, shutil, subprocess, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import CFG  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
UA = {"User-Agent": "active-learning-skill (+https://github.com/BinaryGhostZ/active-learning)"}
MONTH = 30.44
PERMISSIVE = {"MIT", "MIT-0", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "Zlib", "Unlicense", "BSL-1.0", "0BSD", "CC0-1.0"}
WEAK = {"MPL-2.0", "LGPL-2.1", "LGPL-3.0", "EPL-2.0"}
DEPRECATED = re.compile(r"\b(deprecated|unmaintained|no longer (?:being )?maintained|not (?:actively )?maintained|archived)\b", re.I)
FRAMEWORK = re.compile(r"\b(engine|framework)\b", re.I)


# ---- http ---------------------------------------------------------------------

def http(url, headers=None, raw=False):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read().decode("utf-8")
    return body if raw else json.loads(body)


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
            sys.exit(f"github {e.code}: {e.read().decode('utf-8', 'replace')[:200]}")
    sys.exit("needs GitHub auth: run `gh auth login` or set GITHUB_TOKEN")


def gh_opt(path):
    try:
        return gh(path)
    except SystemExit:
        return None


def days(iso):
    if not iso:
        return 10 ** 5
    return (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days


# ---- judgement (pure, unit-tested) -----------------------------------------------

def freshness(d, max_age_months=None):
    """(weight, tier) from days since last push."""
    max_d = (max_age_months or CFG.get("max_age_months", 9)) * MONTH
    if d <= 3 * MONTH: return 1.0, "ACTIVE"
    if d <= 6 * MONTH: return 0.8, "ACTIVE"
    if d <= max_d: return 0.5, "AGING"
    return 0.0, "IDLE"


def license_class(spdx):
    if not spdx or spdx in ("NOASSERTION", "-"):
        return "NONE: read only, don't copy"
    if spdx in PERMISSIVE:
        return f"{spdx}: can reuse code"
    if spdx in WEAK:
        return f"{spdx}: weak copyleft, use as a library, don't paste code"
    if "GPL" in spdx:
        return f"{spdx}: copyleft, learn from it only"
    return f"{spdx}: check terms"


def verdict(i, max_age_months=None):
    """i: archived, push_days, reply_days, release, deprecated, advisories (int|None), stars, forks,
    contributors, created_days, text (description+topics). Returns (VERDICT, weight, notes)."""
    if i.get("archived"):
        return "ABANDONED", 0.0, ["archived"]
    w, tier = freshness(i["push_days"], max_age_months)
    notes = []
    if i.get("stars", 0) >= 1000 and 0 < i.get("contributors", 99) <= 2:
        notes.append("HYPE? many stars, 1-2 contributors")
    if tier != "IDLE":
        return tier, w, notes
    m = re.search(r"(\d+)\.", i.get("release") or "")
    checks = {
        "maintainer replied <6 months": i.get("reply_days", 10 ** 5) <= 6 * MONTH,
        "widely used (>=500 stars or >=100 forks)": i.get("stars", 0) >= 500 or i.get("forks", 0) >= 100,
        "stable (release >=1.0 or 3+ years old, not deprecated)": not i.get("deprecated") and (
            bool(m and int(m.group(1)) >= 1) or i.get("created_days", 0) >= 3 * 365),
        "no published security advisories": not i.get("advisories"),
        "focused library, not an engine/framework": not FRAMEWORK.search(i.get("text", "")),
    }
    if i.get("advisories") is None:
        notes.append("advisories: unknown, check manually before depending on it")
    failed = [k for k, ok in checks.items() if not ok]
    idle = f"idle {int(i['push_days'] / MONTH)} months"
    if failed:
        return "ABANDONED", 0.0, notes + [f"{idle}; failed: " + "; ".join(failed)]
    return "COMPLETE", 0.7, notes + [f"{idle} but passes all COMPLETE checks"]


def score(stars, weight):
    return round(math.log10(stars + 1) * weight, 2)


# ---- commands -----------------------------------------------------------------

def lic(r):
    return ((r.get("license") or {}).get("spdx_id")) or "-"


def c_repos(a):
    q = a.query + (f" language:{a.lang}" if a.lang else "") + (f" stars:>={a.min_stars}" if a.min_stars else "")
    items = gh("search/repositories?" + urllib.parse.urlencode({"q": q + " archived:false fork:false", "per_page": 40})).get("items", [])
    live, idle = [], []
    for r in items:
        w, tier = freshness(days(r["pushed_at"]), a.max_age_months)
        (idle if tier == "IDLE" else live).append((score(r["stargazers_count"], w), tier, r))
    live.sort(key=lambda x: -x[0])
    for s, tier, r in live[: a.limit]:
        fl = [f for f, c in (("NO-LICENSE", lic(r) == "-"), ("NEW", days(r["created_at"]) < 90),
                             ("FEW-STARS", r["stargazers_count"] < 10)) if c]
        print(f"{r['full_name']}  {tier}  ★{r['stargazers_count']}  pushed {days(r['pushed_at'])}d ago  "
              f"{license_class(lic(r))}  {r.get('language') or '-'}  score={s}" + (f"  [{' '.join(fl)}]" if fl else "")
              + f"\n  {(r.get('description') or '').replace(chr(10), ' ')[:150]}\n  {r['html_url']}")
    if not live:
        print("NO ACTIVE RESULTS - try fewer or different keywords")
    idle.sort(key=lambda x: -x[2]["stargazers_count"])
    if idle[:5]:
        print("\nIDLE (no push in > max age). Run `repo owner/name` for the COMPLETE test before using any:")
        for _, _, r in idle[:5]:
            print(f"  {r['full_name']}  ★{r['stargazers_count']}  pushed {int(days(r['pushed_at']) / MONTH)} months ago  {lic(r)}")


def repo_info(name):
    r = gh(f"repos/{name}")
    contrib = gh_opt(f"repos/{name}/contributors?per_page=100&anon=1") or []
    rel = gh_opt(f"repos/{name}/releases/latest") or {}
    comments = gh_opt(f"repos/{name}/issues/comments?sort=updated&direction=desc&per_page=50") or []
    reply = next((c["updated_at"] for c in comments if c.get("author_association") in ("OWNER", "MEMBER", "COLLABORATOR")), None)
    adv = gh_opt(f"repos/{name}/security-advisories?state=published&per_page=100")
    readme = gh_opt(f"repos/{name}/readme")
    head = base64.b64decode(readme["content"]).decode("utf-8", "replace").splitlines()[:60] if readme else []
    return r, {
        "archived": r.get("archived"), "push_days": days(r["pushed_at"]), "reply_days": days(reply),
        "release": rel.get("tag_name"), "deprecated": bool(DEPRECATED.search("\n".join(head))),
        "advisories": len(adv) if isinstance(adv, list) else None, "stars": r["stargazers_count"],
        "forks": r["forks_count"], "contributors": len(contrib), "created_days": days(r["created_at"]),
        "text": " ".join([r.get("description") or ""] + r.get("topics", [])),
    }


def c_repo(a):
    r, i = repo_info(a.target)
    v, w, notes = verdict(i, a.max_age_months)
    seen = i["reply_days"] < 10 ** 5
    print(f"{r['full_name']}  {v}  ★{i['stars']}  forks={i['forks']}  contributors={i['contributors']}"
          f"{'+' if i['contributors'] >= 100 else ''}  {r.get('language') or '-'}  score={score(i['stars'], w)}")
    print(f"  license: {license_class(lic(r))}")
    print(f"  last push {i['push_days']}d ago  maintainer reply {str(i['reply_days']) + 'd ago' if seen else 'none seen'}"
          f"  latest release {i['release'] or 'none'}  created {i['created_days'] // 365}y ago")
    print(f"  published advisories: {'unknown' if i['advisories'] is None else i['advisories']}"
          f"{'  README says deprecated/unmaintained' if i['deprecated'] else ''}")
    for n in notes:
        print(f"  !! {n}")
    print(f"  {(r.get('description') or '')[:150]}\n  {r['html_url']}")


def c_tree(a):
    r = gh(f"repos/{a.target}")
    t = gh(f"repos/{a.target}/git/trees/{urllib.parse.quote(r['default_branch'])}?recursive=1")
    base = a.path.strip("/") + "/" if a.path else ""
    blobs = [e["path"][len(base):] for e in t.get("tree", []) if e["type"] == "blob" and e["path"].startswith(base)]
    dirs = sorted({"/".join(p.split("/")[:k]) for p in blobs for k in range(1, min(p.count("/"), a.depth) + 1)})
    count = lambda d: sum(1 for p in blobs if p.startswith(d + "/"))
    print(f"{a.target}:/{base}  ({r['default_branch']}, {len(blobs)} files{', truncated by GitHub' if t.get('truncated') else ''})")
    lines = [f"  {p}" for p in sorted(p for p in blobs if "/" not in p)[:25]]
    lines += [f"{'  ' * (d.count('/') + 1)}{d.split('/')[-1]}/  ({count(d)} files)" for d in dirs]
    print("\n".join(lines[:200]) + (f"\n  ... {len(lines) - 200} more" if len(lines) > 200 else ""))


def c_file(a):
    d = gh(f"repos/{a.target}/contents/{urllib.parse.quote(a.path)}")
    if isinstance(d, list):
        print("\n".join(("dir  " if x["type"] == "dir" else "     ") + x["name"] for x in d)); return
    text = base64.b64decode(d["content"]).decode("utf-8", "replace").splitlines()
    lo, hi = 1, 300
    if a.lines:
        x, _, y = a.lines.partition("-"); lo, hi = int(x), int(y or x)
    for n in range(lo, min(hi, len(text)) + 1):
        print(f"{n:>5}  {text[n - 1]}")
    if hi < len(text):
        print(f"... {len(text) - hi} more lines (--lines {hi + 1}-{hi + 300})")


def c_readme(a):
    text = base64.b64decode(gh(f"repos/{a.target}/readme")["content"]).decode("utf-8", "replace").splitlines()
    print("\n".join(text[:200]) + (f"\n... ({len(text) - 200} more lines)" if len(text) > 200 else ""))


def c_code(a):
    q = a.query + (f" language:{a.lang}" if a.lang else "")
    items = gh("search/code?" + urllib.parse.urlencode({"q": q, "per_page": a.limit}), need_auth=True).get("items", [])
    for i in items:
        print(f"{i['repository']['full_name']}  {i['path']}\n  {i['html_url']}")
    if not items: print("NO RESULTS")


def c_papers(a):
    try:
        url = "https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode(
            {"query": a.query, "limit": a.limit, "fields": "title,year,citationCount,venue,url,openAccessPdf"})
        data = http(url).get("data") or []
        for p in data:
            pdf = (p.get("openAccessPdf") or {}).get("url")
            print(f"{p['title']}  ({p.get('year') or '?'})  citations={p.get('citationCount', 0)}  {p.get('venue') or ''}"
                  f"\n  {p.get('url')}" + (f"\n  pdf: {pdf}" if pdf else ""))
        if data:
            return
    except Exception:
        pass  # rate limited or unreachable -> arXiv
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": "all:" + a.query, "max_results": a.limit, "sortBy": "relevance"})
    ns = {"a": "http://www.w3.org/2005/Atom"}
    try:
        entries = ET.fromstring(http(url, raw=True)).findall("a:entry", ns)
    except Exception as e:
        print(f"PAPERS UNAVAILABLE (Semantic Scholar and arXiv did not answer: {e}). Use web search for papers instead.")
        return
    for e in entries:
        print(f"{' '.join(e.findtext('a:title', '', ns).split())}  ({e.findtext('a:published', '', ns)[:4]})  arXiv"
              f"\n  {e.findtext('a:id', '', ns)}")
    if not entries:
        print("NO RESULTS (also try a web search for GDC talks, GPU Gems, Real-Time Rendering chapters)")


def c_nuget(a):
    idx = http("https://api.nuget.org/v3/index.json")
    base = next(r["@id"] for r in idx["resources"] if r["@type"].startswith("SearchQueryService"))
    data = http(base + "?" + urllib.parse.urlencode({"q": a.query, "take": a.limit, "prerelease": "false"}))["data"]
    for p in data:
        print(f"{p['id']} {p['version']}  downloads={p.get('totalDownloads', 0):,}" + ("  verified" if p.get("verified") else "")
              + f"\n  {(p.get('description') or '')[:150]}\n  {p.get('projectUrl') or 'https://www.nuget.org/packages/' + p['id']}")
    if not data: print("NO RESULTS")


def c_npm(a):
    objs = http("https://registry.npmjs.org/-/v1/search?" + urllib.parse.urlencode({"text": a.query, "size": a.limit}))["objects"]
    for o in objs:
        p = o["package"]; dl = (o.get("downloads") or {}).get("weekly")
        print(f"{p['name']} {p['version']}  {freshness(days(p.get('date')), a.max_age_months)[1]}  published {days(p.get('date'))}d ago"
              + (f"  weekly={dl:,}" if dl else "")
              + f"\n  {(p.get('description') or '')[:150]}\n  {(p.get('links') or {}).get('repository') or (p.get('links') or {}).get('npm')}")
    if not objs: print("NO RESULTS")


def c_crates(a):
    cs = http("https://crates.io/api/v1/crates?" + urllib.parse.urlencode({"q": a.query, "per_page": a.limit}))["crates"]
    for c in cs:
        print(f"{c['name']} {c['max_version']}  {freshness(days(c['updated_at']), a.max_age_months)[1]}  downloads={c['downloads']:,} "
              f"recent={c.get('recent_downloads') or 0:,}  updated {days(c['updated_at'])}d ago"
              f"\n  {(c.get('description') or '').strip()[:150]}\n  {c.get('repository') or ''}")
    if not cs: print("NO RESULTS")


def c_pypi(a):
    try:
        d = http(f"https://pypi.org/pypi/{a.target}/json")
    except urllib.error.HTTPError as e:
        sys.exit(f"pypi {e.code}: no package named {a.target!r} (PyPI has no search API; find names via repos/web)")
    i = d["info"]
    up = (d.get("urls") or [{}])[0].get("upload_time_iso_8601")
    cls = [c.split("::")[-1].strip() for c in i.get("classifiers", []) if c.startswith("License ::")]
    lic_ = ((i.get("license_expression") or i.get("license") or "").strip().splitlines() or cls or ["-"])[0][:40]
    print(f"{i['name']} {i['version']}  {freshness(days(up), a.max_age_months)[1]}  released {days(up)}d ago  license={lic_}  "
          f"python={i.get('requires_python') or '-'}"
          f"\n  {i.get('summary') or ''}\n  {(i.get('project_urls') or {}).get('Source') or i.get('home_page') or i['package_url']}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    specs = (("repos", c_repos, ["query"]), ("repo", c_repo, ["target"]), ("tree", c_tree, ["target"]),
             ("file", c_file, ["target", "path"]), ("readme", c_readme, ["target"]), ("code", c_code, ["query"]),
             ("papers", c_papers, ["query"]), ("nuget", c_nuget, ["query"]), ("npm", c_npm, ["query"]),
             ("crates", c_crates, ["query"]), ("pypi", c_pypi, ["target"]))
    for name, f, args in specs:
        x = s.add_parser(name); x.set_defaults(f=f)
        for arg in args:
            x.add_argument(arg)
        x.add_argument("--lang"); x.add_argument("--min-stars", type=int, default=0); x.add_argument("--limit", type=int, default=8)
        x.add_argument("--max-age-months", type=float, default=None)
        if name == "tree":
            x.add_argument("--path", default=""); x.add_argument("--depth", type=int, default=2)
        if name == "file":
            x.add_argument("--lines", help="A-B, default 1-300")
    a = p.parse_args()
    try:
        a.f(a)
    except urllib.error.URLError as e:
        sys.exit(f"network error: {e.reason}")


if __name__ == "__main__":
    main()
