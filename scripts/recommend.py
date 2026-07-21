"""Modality-aware, stage-based experiment recommendation engine.

Deterministically expands the playbook for a resolved profile, enriches each method
from assay_db, and (optionally) marks methods already reported in an Env1 landscape.
"""
import argparse, json, os, sys
import playbook_common as pc

STAGE_ORDER = ["Hit Identification", "Hit Validation", "MOA Validation", "Lead Optimization", "PCC"]

# profile priority (most specific first) with their trigger keywords.
# Ordered so that e.g. "covalent inhibitor" resolves to covalent, not inhibitor.
_PROFILE_KEYWORDS = [
    ("degrader", ["molecular glue", "degrader", "degradation", "protac", "glue"]),
    ("covalent", ["covalent"]),
    ("allosteric", ["allosteric", "modulator"]),
    ("activator", ["activator", "agonist", "activate"]),
    ("inhibitor", ["inhibitor", "inhibit", "antagonist"]),
]


def resolve_profile(modality, mechanism, profiles):
    text = f"{modality or ''} {mechanism or ''}".lower()
    for prof, kws in _PROFILE_KEYWORDS:
        if prof in profiles and any(kw in text for kw in kws):
            return prof
    print(f"[recommend] no profile match for modality='{modality}' mechanism='{mechanism}'; using _default",
          file=sys.stderr)
    return "_default"


def landscape_methods(cards, alias_index=None):
    """Set of lowercased landscape method names for done-matching. Each card name is
    added raw (no-regression) and, when it resolves through the alias index, also in its
    canonical form — so a card saying "SPR"/"Biacore" credits "Surface Plasmon Resonance"."""
    out = set()
    for c in cards or []:
        m = c.get("method") or c.get("tool_name")
        if not m:
            continue
        out.add(m.strip().lower())
        if alias_index:
            canon = pc.canonicalize(m, alias_index)
            if canon:
                out.add(canon.strip().lower())
    return out


def build_plan(profile_key, playbook, db, target=None, cards=None, alias_index=None):
    prof = playbook["profiles"][profile_key]
    done_set = landscape_methods(cards, alias_index)
    stages, total, done, gaps = [], 0, 0, 0
    for stage in STAGE_ORDER:
        rec = prof["stages"][stage]
        methods = []
        for prio in ("core", "supporting"):
            for m in rec[prio]:
                meta = db.get(m, {})
                is_done = m.strip().lower() in done_set
                total += 1
                done += 1 if is_done else 0
                gaps += 0 if is_done else 1
                methods.append({"method": m, "wet_dry": meta.get("wet_dry"),
                                "question": meta.get("question"), "priority": prio,
                                "done": is_done, "refs": []})
        stages.append({"stage": stage, "rationale": rec["rationale"], "recommended": methods,
                       "gaps": [x["method"] for x in methods if not x["done"]]})
    return {"target": (target or {}).get("gene", "target"), "profile": profile_key,
            "profile_label": prof["label"], "landscape_used": bool(cards), "stages": stages,
            "gap_summary": {"total_recommended": total, "done": done, "gaps": gaps,
                            "highest_value_next": ""}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modality", default="")
    ap.add_argument("--mechanism", default="")
    ap.add_argument("--cards")
    ap.add_argument("--target")
    ap.add_argument("--out")
    a = ap.parse_args()
    here = os.path.dirname(__file__)
    playbook = pc.read_json(os.path.join(here, "..", "data", "playbook.json"))
    db = pc.read_json(os.path.join(here, "..", "data", "assay_db.json"))
    profile = resolve_profile(a.modality, a.mechanism, playbook["profiles"])
    cards = pc.read_json(a.cards) if a.cards and os.path.exists(a.cards) else None
    target = pc.read_json(a.target) if a.target and os.path.exists(a.target) else None
    alias_index = pc.build_alias_index()
    plan = build_plan(profile, playbook, db, target, cards, alias_index)
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(plan, a.out)
    gs = plan["gap_summary"]
    print(f"[recommend] profile={profile} recommended={gs['total_recommended']} "
          f"done={gs['done']} gaps={gs['gaps']}", file=sys.stderr)


if __name__ == "__main__":
    main()
