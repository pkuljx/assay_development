"""Assemble the candidate pool for the cross-validation selection view: per validation domain,
all assay_db methods in scope (with cost/wet-dry/done), plus in-vivo arms and cross-species
identity. Deterministic; Claude then picks 2 orthogonal assays per domain and a species per arm."""
import argparse, json, os, sys
import playbook_common as pc

# in-vitro validation domains -> assay_db categories that populate them
DOMAINS = [
    ("Biophysics", ["Biophysics"]),
    ("Biochemistry / functional activity", ["Biochemistry"]),
    ("Cellular / functional", ["Cell-Functional", "Cell-Mechanistic"]),
    ("Structure / binding-mode (MOA)", ["Structure"]),
]
# in-vivo arms -> category
INVIVO = [("PK", "PK"), ("Efficacy", "Efficacy"), ("Toxicity", "Safety")]


def _done_set(cards, idx):
    out = set()
    for c in cards or []:
        m = c.get("method") or c.get("tool_name")
        if not m:
            continue
        out.add(m.strip())
        canon = pc.canonicalize(m, idx)
        if canon:
            out.add(canon)
    return out


def _cand(method, meta, done_set):
    return {"method": method, "category": meta.get("category"), "wet_dry": meta.get("wet_dry"),
            "cost": meta.get("cost"), "throughput": meta.get("throughput"), "timescale": meta.get("timescale"),
            "done": method in done_set, "question": meta.get("question", ""),
            "prerequisites": list(meta.get("prerequisites", []))}


def build_candidates(db, target=None, cards=None, species=None):
    idx = pc.build_alias_index()
    done = _done_set(cards, idx)
    by_cat = {}
    for m, meta in db.items():
        by_cat.setdefault(meta.get("category"), []).append(m)
    domains = []
    for name, cats in DOMAINS:
        cand = []
        for cat in cats:
            for m in sorted(by_cat.get(cat, [])):
                cand.append(_cand(m, db[m], done))
        domains.append({"domain": name, "categories": cats, "candidates": cand})
    invivo = []
    for purpose, cat in INVIVO:
        cand = [_cand(m, db[m], done) for m in sorted(by_cat.get(cat, []))]
        invivo.append({"purpose": purpose, "category": cat, "candidates": cand})
    return {"target": (target or {}).get("gene", "target"),
            "target_context": "",
            "species": species or {},
            "domains": domains, "invivo": invivo}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target")
    ap.add_argument("--cards")
    ap.add_argument("--species")
    ap.add_argument("--out")
    a = ap.parse_args()
    here = os.path.dirname(__file__)
    db = pc.read_json(os.path.join(here, "..", "data", "assay_db.json"))
    target = pc.read_json(a.target) if a.target and os.path.exists(a.target) else None
    cards = pc.read_json(a.cards) if a.cards and os.path.exists(a.cards) else None
    species = pc.read_json(a.species) if a.species and os.path.exists(a.species) else None
    out = build_candidates(db, target, cards, species)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(out, a.out)
    nd = sum(len(d["candidates"]) for d in out["domains"])
    print(f"[build_validation] {len(out['domains'])} in-vitro domains ({nd} candidates), "
          f"{len(out['invivo'])} in-vivo arms; species={list((species or {}).get('identity', {}).keys())}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
