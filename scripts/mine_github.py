"""Resolve GitHub repo URLs / tool names to repo metadata via the GitHub REST API."""
import argparse, base64, glob, json, os, sys
import playbook_common as pc


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def _repo_meta(owner, repo):
    d = pc.http_get_json(f"https://api.github.com/repos/{owner}/{repo}", headers=_headers())
    readme = ""
    try:
        rd = pc.http_get_json(f"https://api.github.com/repos/{owner}/{repo}/readme", headers=_headers())
        readme = base64.b64decode(rd.get("content", "")).decode("utf-8", "replace")[:1200]
    except Exception:
        pass
    return {"tool_name": d.get("name"), "github": d.get("html_url"),
            "license": (d.get("license") or {}).get("spdx_id"),
            "language": d.get("language"), "stars": d.get("stargazers_count"),
            "last_updated": (d.get("pushed_at") or "")[:10],
            "topics": d.get("topics", []), "readme_excerpt": pc.clean_text(readme)}


def _search_repo(name):
    d = pc.http_get_json("https://api.github.com/search/repositories",
                         params={"q": name, "per_page": "1", "sort": "stars"}, headers=_headers())
    items = d.get("items", [])
    if not items:
        return None
    return items[0]["owner"]["login"], items[0]["name"]


def _parse_url(u):
    parts = u.rstrip("/").split("github.com/", 1)[-1].split("/")
    return (parts[0], parts[1]) if len(parts) >= 2 else None


def collect_urls_from_snippets(d):
    urls = set()
    for f in glob.glob(os.path.join(d, "*.json")):
        for u in pc.read_json(f).get("github_urls", []):
            urls.add(u)
    return sorted(urls)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos")
    ap.add_argument("--names")
    ap.add_argument("--snippets-dir")
    ap.add_argument("--out")
    a = ap.parse_args()
    targets = []  # list of (owner, repo)
    if a.repos:
        targets += [_parse_url(u) for u in a.repos.split(",") if _parse_url(u)]
    if a.snippets_dir:
        targets += [_parse_url(u) for u in collect_urls_from_snippets(a.snippets_dir) if _parse_url(u)]
    names = a.names.split(",") if a.names else []
    out = []
    for t in {t for t in targets if t}:
        try:
            out.append(_repo_meta(*t))
        except Exception as e:
            print(f"[mine_github] {t} failed: {e}", file=sys.stderr)
    for nm in names:
        hit = _search_repo(nm.strip())
        if hit:
            try:
                m = _repo_meta(*hit)
                m["query_name"] = nm.strip()
                out.append(m)
            except Exception as e:
                print(f"[mine_github] search {nm} failed: {e}", file=sys.stderr)
    print(f"[mine_github] resolved {len(out)} repos", file=sys.stderr)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(out, a.out)


if __name__ == "__main__":
    main()
