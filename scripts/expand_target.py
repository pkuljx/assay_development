"""Normalize a target name -> official gene/UniProt names + synonyms + a literature query."""
import argparse, json, sys
import playbook_common as pc


def expand(name, organism="9606"):
    d = pc.http_get_json(
        "https://rest.uniprot.org/uniprotkb/search",
        params={"query": f'(gene:{name} OR protein_name:{name}) AND organism_id:{organism} AND reviewed:true',
                "fields": "accession,gene_names,protein_name", "format": "json", "size": "1"},
    )
    results = d.get("results", [])
    gene, acc, organism_name = name, None, None
    protein_names, synonyms = [], {name}
    if results:
        r = results[0]
        acc = r.get("primaryAccession")
        organism_name = "Homo sapiens" if organism == "9606" else organism
        genes = r.get("genes", [])
        if genes:
            gv = genes[0]
            gene = gv.get("geneName", {}).get("value", name)
            synonyms.add(gene)
            for syn in gv.get("synonyms", []):
                synonyms.add(syn.get("value", ""))
        desc = r.get("proteinDescription", {})
        rec = desc.get("recommendedName", {})
        full = rec.get("fullName", {}).get("value")
        if full:
            protein_names.append(full)
            synonyms.add(full)
        for alt in desc.get("alternativeNames", []):
            v = alt.get("fullName", {}).get("value")
            if v:
                protein_names.append(v)
                synonyms.add(v)
    synonyms = sorted({s for s in synonyms if s})
    query = "(" + " OR ".join(f'"{s}"' for s in synonyms) + ")"
    return {"input": name, "gene": gene, "uniprot": acc, "organism": organism_name,
            "protein_names": protein_names, "synonyms": synonyms, "query": query}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", required=True)
    ap.add_argument("--organism", default="9606")
    ap.add_argument("--out")
    a = ap.parse_args()
    res = expand(a.query, a.organism)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(res, a.out)
        print(f"[expand_target] wrote {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
