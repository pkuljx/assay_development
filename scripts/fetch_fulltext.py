"""For OA articles, download Europe PMC fullTextXML and split into sections -> corpus/<id>.json."""
import argparse, json, os, sys
import playbook_common as pc


def fetch_one(article, workdir):
    aid = article["id"]
    out_path = os.path.join(workdir, "corpus", f"{aid}.json")
    if os.path.exists(out_path):
        return "skipped"
    entry = {"id": aid, "pmid": article.get("pmid"), "pmcid": article.get("pmcid"),
             "source": "europepmc", "doi": article.get("doi", ""),
             "reference": f'{article.get("journal", "")} {article.get("year", "")}; PMID:{article.get("pmid")}'.strip(),
             "fulltext": False, "sections": {}}
    if article.get("pmcid") and article.get("is_oa"):
        url = f'https://www.ebi.ac.uk/europepmc/webservices/rest/{article["pmcid"]}/fullTextXML'
        try:
            xml = pc.http_get(url)
            secs = pc.sections_from_jats(xml)
            if secs:
                entry["sections"] = secs
                entry["fulltext"] = True
        except Exception as e:
            print(f"[fetch_fulltext] {aid} fulltext failed: {e}", file=sys.stderr)
    if not entry["fulltext"] and article.get("abstract"):
        entry["sections"] = {"abstract": article["abstract"]}
    pc.write_json(entry, out_path)
    return "fulltext" if entry["fulltext"] else "abstract_only"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--limit", type=int, default=40)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.workdir, "corpus"), exist_ok=True)
    arts = pc.read_json(a.search)["articles"][:a.limit]
    counts = {"fulltext": 0, "abstract_only": 0, "skipped": 0}
    for art in arts:
        counts[fetch_one(art, a.workdir)] += 1
    print(f"[fetch_fulltext] {counts}", file=sys.stderr)
    print(json.dumps({"fetched": len(arts), **counts}, indent=2))


if __name__ == "__main__":
    main()
