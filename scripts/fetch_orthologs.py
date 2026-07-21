"""Fetch a target's orthologs from UniProt and compute cross-species % identity to human,
to back in-vivo species recommendations with real sequence data."""
import argparse, json, os, sys
import playbook_common as pc

UNIPROT = "https://rest.uniprot.org/uniprotkb/search"
# each species: display name + ordered taxid candidates (monkey falls back cyno -> rhesus)
SPECIES = [("mouse", [10090]), ("rat", [10116]), ("dog", [9615]), ("monkey", [9541, 9544])]


def _fetch_seq(gene, taxids):
    """Best UniProt sequence for a gene across ordered organism taxids (reviewed preferred)."""
    for organism_id in taxids:
        for extra in (" AND reviewed:true", ""):
            q = f"(gene:{gene}) AND (organism_id:{organism_id}){extra}"
            try:
                d = pc.http_get_json(UNIPROT, params={"query": q, "format": "json",
                                                      "fields": "accession,sequence,organism_name", "size": "1"})
            except Exception as e:
                print(f"[fetch_orthologs] query failed ({organism_id}): {e}", file=sys.stderr)
                continue
            res = d.get("results") or []
            if res:
                r = res[0]
                return {"accession": r.get("primaryAccession"),
                        "organism": (r.get("organism") or {}).get("scientificName", ""),
                        "seq": (r.get("sequence") or {}).get("value", "")}
    return None


def _identity(a, b):
    """Global pairwise % identity (identical aligned residues / shorter length)."""
    from Bio.Align import PairwiseAligner, substitution_matrices
    aligner = PairwiseAligner()
    aligner.mode = "global"
    aligner.substitution_matrix = substitution_matrices.load("BLOSUM62")
    aligner.open_gap_score = -10
    aligner.extend_gap_score = -0.5
    aln = aligner.align(a, b)[0]
    # count identical positions over the aligned coordinate blocks
    ident = 0
    for (s1, e1), (s2, e2) in zip(aln.aligned[0], aln.aligned[1]):
        for i, j in zip(range(s1, e1), range(s2, e2)):
            if a[i] == b[j]:
                ident += 1
    return round(100.0 * ident / min(len(a), len(b)), 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, help="target.json (uses gene + uniprot)")
    ap.add_argument("--out")
    a = ap.parse_args()
    target = pc.read_json(a.target)
    gene = target.get("gene")
    human = _fetch_seq(gene, [9606])
    if not human or not human["seq"]:
        print(f"[fetch_orthologs] no human sequence for {gene}", file=sys.stderr)
        sys.exit(1)
    out = {"gene": gene, "human_accession": human["accession"], "human_len": len(human["seq"]),
           "identity": {}, "accessions": {"human": human["accession"]}, "lengths": {"human": len(human["seq"])}}
    for name, taxids in SPECIES:
        o = _fetch_seq(gene, taxids)
        if o and o["seq"]:
            out["identity"][name] = _identity(human["seq"], o["seq"])
            out["accessions"][name] = o["accession"]
            out["lengths"][name] = len(o["seq"])
        else:
            out["identity"][name] = None
            out["accessions"][name] = None
            print(f"[fetch_orthologs] no {name} ortholog for {gene}", file=sys.stderr)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(out, a.out)
    ids = ", ".join(f"{k}={v}%" for k, v in out["identity"].items())
    print(f"[fetch_orthologs] {gene} human={human['accession']}; identity vs human: {ids}", file=sys.stderr)


if __name__ == "__main__":
    main()
