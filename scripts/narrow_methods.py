"""Reduce corpus articles to ontology-matched context snippets + detected GitHub URLs."""
import argparse, glob, json, os, re, sys
import playbook_common as pc

_GH = re.compile(r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", re.IGNORECASE)

# sections worth scanning for method mentions
_SCAN = ["methods", "materials_and_methods", "supplementary", "abstract",
         "code_availability", "data_availability", "other"]


def extract_github_urls(text):
    urls = []
    for m in _GH.finditer(text or ""):
        u = m.group(0).rstrip(".,);:]")
        if u not in urls:
            urls.append(u)
    # also catch bare "github.com/x/y" not preceded by a slash (i.e. not part of a full URL)
    for m in re.finditer(r"(?<!/)github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", text or "", re.IGNORECASE):
        u = "https://" + m.group(0).rstrip(".,);:]")
        if u not in urls:
            urls.append(u)
    return urls


def narrow_one(entry, ontology):
    hits, seen = [], set()
    joined = " ".join(entry["sections"].get(k, "") for k in _SCAN)
    for sec in _SCAN:
        text = entry["sections"].get(sec, "")
        if not text:
            continue
        for h in pc.match_terms(text, ontology):
            if h["canonical"] in seen:
                continue
            seen.add(h["canonical"])
            h["section"] = sec
            hits.append(h)
    return {"id": entry["id"], "reference": entry.get("reference", ""),
            "fulltext": entry.get("fulltext", False), "hits": hits,
            "github_urls": extract_github_urls(joined)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    a = ap.parse_args()
    ontology = pc.load_ontology()
    os.makedirs(os.path.join(a.workdir, "snippets"), exist_ok=True)
    n_hits = 0
    for f in sorted(glob.glob(os.path.join(a.workdir, "corpus", "*.json"))):
        entry = pc.read_json(f)
        snip = narrow_one(entry, ontology)
        n_hits += len(snip["hits"])
        pc.write_json(snip, os.path.join(a.workdir, "snippets", entry["id"] + ".json"))
    print(f"[narrow_methods] total hits across corpus: {n_hits}", file=sys.stderr)
    print(json.dumps({"total_hits": n_hits}, indent=2))


if __name__ == "__main__":
    main()
