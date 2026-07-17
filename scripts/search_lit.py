"""Search Europe PMC for a target's literature; return a ranked, deduped article list."""
import argparse, json, sys
import playbook_common as pc

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def search(query, retmax=40, oa_only=False):
    q = query + (" AND (OPEN_ACCESS:Y)" if oa_only else "")
    d = pc.http_get_json(EPMC, params={"query": q, "format": "json",
                                       "pageSize": str(min(retmax, 100)), "resultType": "core"})
    found = int(d.get("hitCount", 0))
    articles = []
    for r in d.get("resultList", {}).get("result", []):
        articles.append({
            "id": r.get("pmcid") or r.get("id"),
            "pmid": r.get("pmid"),
            "pmcid": r.get("pmcid"),
            "is_oa": r.get("isOpenAccess") == "Y",
            "title": pc.clean_text(r.get("title", "")),
            "journal": r.get("journalTitle", ""),
            "year": r.get("pubYear", ""),
            "doi": r.get("doi", ""),
            "abstract": pc.clean_text(r.get("abstractText", "")),
        })
    kept = articles[:retmax]
    print(f"[search_lit] found {found} / kept {len(kept)}", file=sys.stderr)
    return {"query": q, "found": found, "kept": len(kept), "articles": kept}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, help="target.json from expand_target")
    ap.add_argument("--retmax", type=int, default=40)
    ap.add_argument("--oa-only", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    query = pc.read_json(a.target)["query"]
    res = search(query, a.retmax, a.oa_only)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(res, a.out)
        print(f"[search_lit] wrote {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
