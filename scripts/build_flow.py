"""Fold a Phase-2 plan into a Hit -> Lead -> PCC flow scheme with, per assay, a "why"
and a deterministic development-difficulty baseline (Claude calibrates afterward).

Consumes plan.json (Phase 2); optionally cards.json (Phase-1 landscape, for reference
counts) and coverage.json (probe_assays hit_count, a literature-volume signal). Emits
flow.json for render_flow.py."""
import argparse, json, os, sys
from collections import OrderedDict
import playbook_common as pc

# system 5 stages -> flow 3 stages
STAGE_GROUP = {
    "Hit Identification": "Hit", "Hit Validation": "Hit",
    "MOA Validation": "Lead", "Lead Optimization": "Lead",
    "PCC": "PCC",
}
GROUP_ORDER = ["Hit", "Lead", "PCC"]

# difficulty baseline weights
COST = {"low": 0, "medium": 1, "high": 2}
TPUT = {"high": 0, "medium": 1, "low": 2}
TIME = {"hours": 0, "days": 0, "weeks": 1, "months": 2}
CELL_LINE = "Cell line / HiBiT knock-in"
IN_VIVO = "In Vivo PK"
MINOR_RESOURCES = ("Assay-ready structure", "Recombinant protein production", "Tool compound / probe")
WELL_REPORTED_HITS = 20   # coverage hit_count at/above this counts as "mature on this target"
WELL_REPORTED_REFS = 3    # or this many landscape cards for the method


def difficulty_score(meta, done, well_reported):
    """Deterministic baseline difficulty. Higher = harder to stand up on this target."""
    s = (COST.get(meta.get("cost"), 1) + TPUT.get(meta.get("throughput"), 1)
         + TIME.get(meta.get("timescale"), 1))
    pr = meta.get("prerequisites", [])
    if CELL_LINE in pr:
        s += 2
    if IN_VIVO in pr:
        s += 2
    for r in MINOR_RESOURCES:
        if r in pr:
            s += 1
    if done:
        s -= 1
    if well_reported:
        s -= 1
    return max(0, s)


def band(score):
    return "Low" if score <= 2 else ("Medium" if score <= 5 else "High")


def _coverage_map(coverage):
    """Return {canonical: full-entry-dict}. Accepts the probe stdout envelope
    ({"coverage": {...}}) or a bare map."""
    if not coverage:
        return {}
    m = coverage.get("coverage", coverage)
    return {k: v for k, v in m.items() if isinstance(v, dict)}


def _norm_confirmed(v):
    """Normalize a hand-edited `confirmed` value to True / False / "uncertain" / None.
    The field is written by an LLM step into JSON, so tolerate string spellings
    ("true"/"false"/"uncertain", any case) as well as genuine booleans; anything else -> None."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, str):
        return {"true": True, "false": False, "uncertain": "uncertain"}.get(v.strip().lower())
    return None


def _lit_signal(cov, ref_count):
    """(lit_count, well_reported) honoring an assay's confirmation state.
    confirmed False -> discard; True -> well-reported; uncertain -> count only;
    null/absent (or no coverage entry) -> legacy threshold on hit_count / ref_count."""
    if cov is None:
        return ref_count, ref_count >= WELL_REPORTED_REFS
    hc = int(cov.get("hit_count", 0))
    confirmed = _norm_confirmed(cov.get("confirmed"))
    if confirmed is False:
        return 0, False
    if confirmed is True:
        return hc, True
    if confirmed == "uncertain":
        return hc, False
    return hc, (hc >= WELL_REPORTED_HITS or ref_count >= WELL_REPORTED_REFS)


def build_flow(plan, db, cards=None, coverage=None):
    cov_map = _coverage_map(coverage)
    ref_counts = {}
    for c in cards or []:
        m = c.get("method") or c.get("tool_name")
        if m:
            ref_counts[m] = ref_counts.get(m, 0) + 1

    groups = OrderedDict((g, {"source_stages": [], "rationales": [], "assays": [], "seen": {}})
                         for g in GROUP_ORDER)
    for st in plan.get("stages", []):
        g = STAGE_GROUP.get(st.get("stage"))
        if not g:
            continue
        grp = groups[g]
        if st["stage"] not in grp["source_stages"]:
            grp["source_stages"].append(st["stage"])
        if st.get("rationale"):
            grp["rationales"].append(st["rationale"])
        for m in st.get("recommended", []):
            name = m["method"]
            is_core = m.get("priority") == "core"
            if name in grp["seen"]:
                if is_core:
                    grp["seen"][name]["is_core"] = True  # core wins on merge
                continue
            meta = db.get(name, {})
            lit, well = _lit_signal(cov_map.get(name), ref_counts.get(name, 0))
            done = bool(m.get("done"))
            score = difficulty_score(meta, done, well)
            a = {"method": name, "category": meta.get("category") or m.get("category"),
                 "wet_dry": m.get("wet_dry") or meta.get("wet_dry"), "is_core": is_core,
                 "done": done, "lit_count": lit,
                 "why": m.get("question") or meta.get("question", ""),
                 "difficulty": band(score), "difficulty_score": score, "difficulty_reason": "",
                 "prerequisites": list(meta.get("prerequisites", []))}
            grp["assays"].append(a)
            grp["seen"][name] = a

    stages, counts = [], {"Low": 0, "Medium": 0, "High": 0}
    for g in GROUP_ORDER:
        grp = groups[g]
        for a in grp["assays"]:
            counts[a["difficulty"]] += 1
        stages.append({"group": g, "source_stages": grp["source_stages"],
                       "rationale": " ".join(grp["rationales"]), "assays": grp["assays"]})
    return {"target": plan.get("target"), "profile": plan.get("profile"),
            "profile_label": plan.get("profile_label"),
            "landscape_used": plan.get("landscape_used", False),
            "stages": stages, "difficulty_counts": counts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--cards")
    ap.add_argument("--coverage")
    ap.add_argument("--out")
    a = ap.parse_args()
    here = os.path.dirname(__file__)
    plan = pc.read_json(a.plan)
    db = pc.read_json(os.path.join(here, "..", "data", "assay_db.json"))
    cards = pc.read_json(a.cards) if a.cards and os.path.exists(a.cards) else None
    coverage = pc.read_json(a.coverage) if a.coverage and os.path.exists(a.coverage) else None
    flow = build_flow(plan, db, cards, coverage)
    print(json.dumps(flow, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(flow, a.out)
    c = flow["difficulty_counts"]
    n = sum(len(s["assays"]) for s in flow["stages"])
    print(f"[build_flow] {n} assays across {len(flow['stages'])} stages; "
          f"difficulty Low={c['Low']} Medium={c['Medium']} High={c['High']}", file=sys.stderr)


if __name__ == "__main__":
    main()
