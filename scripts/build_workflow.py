"""Phase 5 — build a fixed 4-stage development-workflow scaffold (Hit ID -> Hit to Lead ->
Lead Optimization -> Candidate Selection -> PCC) from the earlier phases' outputs.

The 4 stages and their box headers are fixed (the reference chart's grammar). Rows are either
built-in (target-agnostic ADMET/Tox/PK plumbing), seeded from validation/plan/flow, or a
`⟨specify ...⟩` placeholder that Claude fills with the cell line / animal model. Emits
workflow.json for Claude to enrich, then render_workflow.py."""
import argparse, json, os, sys
import playbook_common as pc

FILL = "⟨specify cell line / model⟩"
FAM = "⟨target-family⟩"


def _reported(flow, coverage):
    rep = set()
    for s in (flow or {}).get("stages", []):
        for a in s.get("assays", []):
            if a.get("done"):
                rep.add(a["method"])
    cov = (coverage or {}).get("coverage", coverage or {})
    for k, v in (cov or {}).items():
        if isinstance(v, dict) and v.get("confirmed") is True:
            rep.add(k)
    return rep


def _row(text, opt=False, reported=None, method=None):
    if reported and method and method in reported:
        text = "✓ " + text
    return {"t": text, "opt": bool(opt)}


def _val_domain(validation, *keys):
    for d in (validation or {}).get("invitro_domains", []):
        lab = d.get("domain", "").lower()
        if any(k in lab for k in keys):
            return d
    return None


def _domain_rows(validation, rep, *keys, fill=False):
    """Two orthogonal selected assays -> [solid, dashed]; append cell placeholder when fill."""
    d = _val_domain(validation, *keys)
    if not d or not d.get("selected"):
        return None
    out = []
    for i, m in enumerate(d["selected"][:2]):
        principle = m.get("principle", "")
        t = m["method"] + (f" — {principle}" if principle else "")
        if fill:
            t += f" · {FILL}"
        out.append(_row(t, opt=(i == 1), reported=rep, method=m["method"]))
    return out


def _invivo(validation, key):
    for iv in (validation or {}).get("invivo_species", []):
        if key in iv.get("purpose", "").lower():
            return iv.get("recommended")
    return None


def _plan_methods(plan, stage):
    for s in plan.get("stages", []):
        if s.get("stage") == stage:
            return [m["method"] for m in s.get("recommended", [])]
    return []


def build_workflow(plan, validation=None, flow=None, coverage=None, target=None):
    rep = _reported(flow, coverage)
    target = target or {}
    tgt = plan.get("target") or target.get("gene") or "target"
    pk = _invivo(validation, "pharmacokinet") or "Mouse / Rat"
    eff = _invivo(validation, "efficacy") or "Mouse"
    tox = _invivo(validation, "tox") or "Dog / Monkey"

    def val_or_plan(keys, stage, fill=False):
        r = _domain_rows(validation, rep, *keys, fill=fill)
        if r:
            return r
        ms = _plan_methods(plan, stage)[:2]
        if not ms:
            return [_row(FILL, opt=False)]
        return [_row(m + (f" · {FILL}" if fill else ""), opt=(i == 1), reported=rep, method=m)
                for i, m in enumerate(ms)]

    s1 = {"key": "s1", "name": "Stage 1", "sub": "Hit Identification", "boxes": [
        {"grp": None, "h": "Target Engagement", "opt": False, "rows": val_or_plan(("biophys",), "Hit Validation")},
        {"grp": None, "h": "MOA Confirmation", "opt": False, "rows": val_or_plan(("function", "activity"), "Hit Validation")},
        {"grp": None, "h": "Pathway Validation", "opt": False, "rows": val_or_plan(("cellular",), "Hit Validation", fill=True)},
        {"grp": None, "h": "Orthogonal Validation", "opt": True, "rows": [_row(f"Orthogonal cellular / biophysical readout · {FILL}", opt=False)]},
        {"grp": None, "h": "Tier 1 ADMET", "opt": False, "rows": [_row("MDCK, Caco-2, HLM"), _row("HepG2 72 h CTG")]},
    ]}
    s2 = {"key": "s2", "name": "Stage 2", "sub": "Hit to Lead", "boxes": [
        {"grp": None, "h": "Function", "opt": False, "rows": [_row(f"Functional / pathway readout · {FILL}", opt=False)]},
        {"grp": None, "h": "Cross-reactivity_Species", "opt": False, "rows": [_row(f"{eff}-cell functional readout · {FILL}", opt=False)]},
        {"grp": None, "h": "Selectivity", "opt": False, "rows": [_row(f"{FAM} counter-panel"), _row(f"Off-pathway / paralog counter · {FILL}", opt=True)]},
        {"grp": None, "h": "Human Translational", "opt": False, "rows": [_row(f"Human PBMC readout · {FILL}"), _row(f"Human whole-blood readout · {FILL}")]},
        {"grp": None, "h": "Tier 1&2 ADMET/PK", "opt": False, "rows": [_row("Permeability, HLM, GSH trapping, CYP inhibition, Rat/mouse PK, hERG/HepG2, etc.")]},
    ]}
    s3 = {"key": "s3", "name": "Stage 3", "sub": "Lead Optimization", "wide": True, "boxes": [
        {"grp": "Selectivity & ADMET", "h": "Selectivity_Protein level", "opt": False, "rows": [_row(f"Tier 1: {FAM} panel"), _row(f"Tier 2: broader counter-panel · {FILL}", opt=True)]},
        {"grp": None, "h": "Selectivity_Cellular", "opt": True, "rows": [_row(f"Cellular selectivity counter · {FILL}", opt=False)]},
        {"grp": None, "h": "Tier 1/2/3 ADMET", "opt": False, "rows": [_row("HMS, TDI, GSH..."), _row("3D liver tox / hERG / CEREP44 / BSEP / Nav1.5 / Cav1.2 / iPS-CM MEA...")]},
        {"grp": "PK / PD", "h": "PK", "opt": False, "rows": [_row(pk)]},
        {"grp": None, "h": "In vivo acute PD", "opt": False, "rows": [_row(f"{eff} — {FILL} (acute PD model)", opt=False)]},
        {"grp": None, "h": "PK & Translation", "opt": False, "rows": [_row(f"{tox} PK"), _row("Human whole-blood cross-species profiling")]},
        {"grp": "Mechanism (exploratory)", "h": "MOA Exploration", "opt": True, "rows": (_domain_rows(validation, rep, "structure") or [_row(f"Structural MOA study · {FILL}", opt=False)])},
    ]}
    s4 = {"key": "s4", "name": "Stage 4", "sub": "Candidate Selection", "boxes": [
        {"grp": None, "h": "Advanced HC & Patient PBMC", "opt": False, "rows": [_row(f"Patient-derived readout · {FILL}", opt=False), _row(f"Biomarker / cytokine panel · {FILL}", opt=True)]},
        {"grp": None, "h": "In vivo PD & Efficacy", "opt": False, "rows": [_row(f"{eff} — {FILL} (disease model)", opt=False)]},
        {"grp": None, "h": "Met ID", "opt": False, "rows": [_row("(h / m / d / r / mk)")]},
        {"grp": None, "h": "Tox Counter-screening", "opt": False, "rows": [_row(f"Ames II, MNT, Phototox, {FAM} off-target panel, hERG...")]},
        {"grp": None, "h": "DRF", "opt": False, "rows": [_row("14 d — rodent & non-rodent")]},
        {"grp": None, "h": "non-GLP DRF", "opt": False, "rows": [_row("Mini-Tox — rodent & non-rodent")]},
    ]}

    return {"target": tgt,
            "mechanism": (target.get("mechanism") or plan.get("profile_label") or plan.get("profile") or ""),
            "frame": "",
            "species_identity": (validation or {}).get("species_identity", {}),
            "stages": [s1, s2, s3, s4],
            "notes": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--validation")
    ap.add_argument("--flow")
    ap.add_argument("--coverage")
    ap.add_argument("--target")
    ap.add_argument("--out")
    a = ap.parse_args()
    plan = pc.read_json(a.plan)
    opt = lambda p: pc.read_json(p) if p and os.path.exists(p) else None
    wf = build_workflow(plan, opt(a.validation), opt(a.flow), opt(a.coverage), opt(a.target))
    print(json.dumps(wf, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(wf, a.out)
    nb = sum(len(s["boxes"]) for s in wf["stages"])
    print(f"[build_workflow] target={wf['target']} stages={len(wf['stages'])} boxes={nb} "
          f"validation={'yes' if a.validation else 'no'}", file=sys.stderr)


if __name__ == "__main__":
    main()
