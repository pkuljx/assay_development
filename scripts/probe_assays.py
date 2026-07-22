"""Assay-coverage recall booster.

Relevance-ranked target search buries papers that used rarer assays. This script
issues one targeted Europe PMC search per ontology assay term
(`(<target synonyms>) AND "<assay>"`, OA-focused so full text is retrievable) and
merges the hits into search.json, so downstream fetch_fulltext/narrow_methods can
surface the full assay landscape. Also prints a per-assay coverage table.
"""
import argparse, json, os, re, sys
import playbook_common as pc

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def _clean_target_terms(target):
    """Target terms safe for Europe PMC phrase queries.

    Synonyms containing '/' or '-' (e.g. 'Serine/threonine-protein kinase Nek7')
    are tokenized by Europe PMC into common words (kinase, protein, ...), which
    massively inflates AND counts. Keep only purely alphanumeric, specific terms.
    """
    out = []
    for s in [target.get("gene"), target.get("input")] + target.get("synonyms", []):
        if s and re.fullmatch(r"[A-Za-z0-9 ]+", s) and len(s) >= 3 and s not in out:
            out.append(s)
    return out or [target.get("gene") or target.get("input")]


def _count_phrase(term):
    """Pick ONE specific, EPMC-safe phrase per assay for the query.

    Europe PMC's analyzer splits hyphens/slashes even inside quotes, so a phrase
    like "affinity-selection mass spectrometry" degrades into common tokens and
    over-matches. Prefer the longest alias that is purely alphanumeric+spaces,
    contains a word of length >= 4, and has no hyphen/slash.
    """
    def ok(a):
        return re.fullmatch(r"[A-Za-z0-9 ]+", a) and any(len(w) >= 4 for w in a.split())

    # Prefer the canonical name; then the first clean alias in declared order
    # (aliases are listed most-standard-first). This avoids picking an obscure
    # long alias over the common technique name.
    for cand in [term["canonical"]] + list(term["aliases"]):
        if ok(cand):
            return cand
    return re.sub(r"[^A-Za-z0-9 ]", " ", term["canonical"]).strip()


def _article(r):
    return {"id": r.get("pmcid") or r.get("id"), "pmid": r.get("pmid"), "pmcid": r.get("pmcid"),
            "is_oa": r.get("isOpenAccess") == "Y", "title": pc.clean_text(r.get("title", "")),
            "journal": r.get("journalTitle", ""), "year": r.get("pubYear", ""),
            "doi": r.get("doi", ""), "abstract": pc.clean_text(r.get("abstractText", ""))}


def _build_query(syns, phrase, section="methods", oa_only=True):
    """Europe PMC query. In 'methods' mode the assay phrase is scoped to the Methods
    section (`METHODS:"..."`), so a hit means the assay was very likely *run*, not just
    named in intro/discussion. 'any' mode is the legacy anywhere match."""
    field = 'METHODS:' if section == "methods" else ''
    q = f'({syns}) AND {field}"{phrase}"'
    if oa_only:
        q += " AND (OPEN_ACCESS:Y) AND (IN_EPMC:Y)"
    return q


def _gather_evidence(hits, phrase, limit):
    return []  # implemented in Task 2


def probe(target, ontology, categories, per_term=3, oa_only=True,
          section="methods", evidence_per_assay=1, with_evidence=True):
    syns = " OR ".join(f'"{s}"' for s in _clean_target_terms(target))
    coverage, articles = {}, {}
    for term in ontology:
        if categories and term["category"] not in categories:
            continue
        phrase = _count_phrase(term)
        q = _build_query(syns, phrase, section, oa_only)
        try:
            d = pc.http_get_json(EPMC, params={"query": q, "format": "json",
                                               "pageSize": str(per_term), "resultType": "core"})
        except Exception as e:
            print(f"[probe_assays] '{term['canonical']}' query failed: {e}", file=sys.stderr)
            continue
        hits = d.get("resultList", {}).get("result", [])
        entry = {"category": term["category"], "hit_count": int(d.get("hitCount", 0)),
                 "fetched": len(hits)}
        if section == "methods":
            try:
                d2 = pc.http_get_json(EPMC, params={
                    "query": _build_query(syns, phrase, "any", oa_only),
                    "format": "json", "pageSize": "1", "resultType": "idlist"})
                entry["hit_count_any"] = int(d2.get("hitCount", 0))
            except Exception as e:
                print(f"[probe_assays] '{term['canonical']}' anywhere count failed: {e}", file=sys.stderr)
                entry["hit_count_any"] = None
            entry["evidence"] = []
            entry["confirmed"] = None
            entry["confirm_reason"] = ""
            if with_evidence and entry["hit_count"] > 0:
                entry["evidence"] = _gather_evidence(hits, phrase, evidence_per_assay)
            if entry["hit_count"] == 0:
                entry["confirmed"] = False
                entry["confirm_reason"] = "no Methods-section co-occurrence in OA full text"
        coverage[term["canonical"]] = entry
        for r in hits:
            a = _article(r)
            if a["id"]:
                articles[a["id"]] = a
    return coverage, list(articles.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--search", help="existing search.json to merge into (created if absent)")
    ap.add_argument("--categories", default="", help="comma-separated categories to probe; empty = all")
    ap.add_argument("--per-term", type=int, default=3)
    ap.add_argument("--no-oa-only", action="store_true")
    ap.add_argument("--out", help="write merged search.json here (defaults to --search path)")
    ap.add_argument("--coverage-out", help="write the per-assay coverage map (hit_count) here "
                    "for reuse as a literature signal in build_flow")
    a = ap.parse_args()

    target = pc.read_json(a.target)
    ontology = pc.load_ontology()
    cats = [c.strip() for c in a.categories.split(",") if c.strip()]
    coverage, probed = probe(target, ontology, cats, a.per_term, not a.no_oa_only)

    existing = {}
    if a.search and os.path.exists(a.search):
        for art in pc.read_json(a.search).get("articles", []):
            existing[art["id"]] = art
    before = len(existing)
    for art in probed:
        existing.setdefault(art["id"], art)
    merged = {"query": f'assay-coverage probe for {target.get("gene")}',
              "found": len(existing), "kept": len(existing), "articles": list(existing.values())}

    out_path = a.out or a.search
    if out_path:
        pc.write_json(merged, out_path)
    if a.coverage_out:
        pc.write_json({"coverage": coverage}, a.coverage_out)
    covered = [k for k, v in coverage.items() if v["fetched"] > 0]
    print(f"[probe_assays] probed {len(coverage)} assays; {len(covered)} with OA papers; "
          f"corpus {before} -> {len(existing)} articles", file=sys.stderr)
    print(json.dumps({"coverage": coverage, "articles_added": len(existing) - before}, indent=2))


if __name__ == "__main__":
    main()
