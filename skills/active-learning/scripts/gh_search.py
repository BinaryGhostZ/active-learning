#!/usr/bin/env python3
"""Search GitHub for repos that solve a problem, ranked for an agent. Stdlib only.

Backends, in order: `gh api` (uses the user's gh login) -> REST with
GITHUB_TOKEN/GH_TOKEN -> anonymous REST (10 searches/min).
Also: `gh_search.py --readme owner/repo` prints the README (first 200 lines).
"""
import argparse, base64, json, math, os, shutil, subprocess, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

API = "https://api.github.com/"


def via_gh(path):
    if not shutil.which("gh"):
        return None
    r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github+json", path],
                       capture_output=True, text=True, encoding="utf-8")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout else None


def via_http(path, token):
    req = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "active-learning-skill",
        **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403) and token:
            return None  # bad/limited token -> caller falls back to anonymous
        sys.exit(f"github http {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")


def api(path):
    data = via_gh(path)
    if data is not None:
        return data
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        data = via_http(path, token)
        if data is not None:
            return data
    return via_http(path, None)


def age_days(iso):
    t = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - t).days


def rank(r):
    days = age_days(r["pushed_at"])
    fresh = 1.0 if days < 180 else 0.6 if days < 730 else 0.25
    return round(math.log10(r["stargazers_count"] + 1) * fresh, 2)


def search(a):
    q = a.query
    if a.lang: q += f" language:{a.lang}"
    if a.min_stars: q += f" stars:>={a.min_stars}"
    q += " archived:false fork:false"
    path = "search/repositories?" + urllib.parse.urlencode({"q": q, "sort": "best-match", "per_page": 30})
    items = api(path).get("items", [])
    items.sort(key=rank, reverse=True)
    if not items:
        print("NO RESULTS - try fewer/other keywords")
        return
    for r in items[: a.limit]:
        days = age_days(r["pushed_at"])
        lic = (r.get("license") or {}).get("spdx_id") or "NO-LICENSE"
        desc = (r.get("description") or "").replace("\n", " ")[:140]
        print(f"{r['full_name']}  ★{r['stargazers_count']}  pushed {days}d ago  {lic}  "
              f"{r.get('language') or '-'}  issues={r['open_issues_count']}  score={rank(r)}\n"
              f"  {desc}\n  {r['html_url']}")


def readme(repo):
    data = api(f"repos/{repo}/readme")
    text = base64.b64decode(data["content"]).decode("utf-8", "replace")
    lines = text.splitlines()
    print("\n".join(lines[:200]))
    if len(lines) > 200:
        print(f"... ({len(lines) - 200} more lines)")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("query", nargs="?")
    p.add_argument("--lang")
    p.add_argument("--min-stars", type=int, default=0)
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--readme", metavar="OWNER/REPO")
    a = p.parse_args()
    if a.readme:
        readme(a.readme)
    elif a.query:
        search(a)
    else:
        p.error("query or --readme required")


if __name__ == "__main__":
    main()
