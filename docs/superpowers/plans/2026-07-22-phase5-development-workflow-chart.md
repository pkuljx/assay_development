# Phase 5 — Development Workflow Chart — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a 5th phase that folds the earlier phases into a staged Hit ID → Hit to Lead → Lead Optimization → Candidate Selection → PCC workflow chart, output as an editable Markdown source and a self-contained HTML chart in the SLC15A4 visual grammar.

**Architecture:** `build_workflow.py` builds a fixed 4-stage `workflow.json` scaffold from prior-phase outputs (plan + optional validation/flow/coverage) with built-in ADMET/Tox rows and `⟨specify …⟩` placeholders; Claude fills cell lines / animal models / mechanism notes; `render_workflow.py` renders both `workflow.html` (from `assets/workflow_template.html`) and `workflow.md`. Mirrors the existing `build_*`/`render_*` split.

**Tech Stack:** Python 3.11 stdlib only (no biopython needed for these scripts), pytest. Self-contained HTML (no CDN).

## Global Constraints

- Interpreter for tests: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest` (base `python` lacks pytest). Run from repo root `/data/jinxin.liu/skills/assay_development`.
- Scripts locate data/assets repo-relative via `os.path.dirname(__file__)`; use `playbook_common` (`pc.read_json`/`pc.write_json`) for JSON I/O.
- HTML output must be self-contained: no `http://`/`https://`/CDN references.
- Tests must not hit the network (these scripts make no network calls anyway).
- Every workflow.json row is `{"t": str, "opt": bool}`; every box is `{"grp": str|null, "h": str, "opt": bool, "rows": [...]}`; stage `key` ∈ {s1,s2,s3,s4}.
- The 4 stages and their box headers are FIXED (the SLC15A4 grammar) — do not derive them from data.
- Commit after each task (green tests before commit).
- Reference output to reproduce: `runs/NEK7/workflow_nek7.{md,html}` (already on disk).

---

### Task 1: `assets/workflow_template.html` (data-driven template)

A self-contained HTML template that reads `const V = __WORKFLOW_JSON__` and renders meta line,
legend, the 4 stage columns, the PCC star, and a notes footer. `__TARGET__` fills the title.

**Files:**
- Create: `assets/workflow_template.html`
- Test: `tests/test_render_workflow.py` (asset-presence test only in this task)

**Interfaces:**
- Produces: a template with the literal tokens `__WORKFLOW_JSON__`, `__TARGET__`, and the hook `const V =`. Renders `V = {target, mechanism, frame, species_identity, stages[], notes[]}` where each stage is `{key,name,sub,boxes[]}`, each box `{grp,h,opt,rows[]}`, each row `{t,opt}`.

- [ ] **Step 1: Write the template file**

Create `assets/workflow_template.html` with exactly this content:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TARGET__ — Development Workflow</title>
<style>
  :root{
    --s1:#2f9fd6; --s1b:#d8eef8; --s1e:#bfe1f0;
    --s2:#e07a45; --s2b:#fbe1d3; --s2e:#f2c9b3;
    --s3:#d9a441; --s3b:#f6ecd0; --s3e:#ecdcb0;
    --s4:#5fb56a; --s4b:#dcefdc; --s4e:#c2e2c4;
    --ink:#1f2937; --mut:#6b7280; --line:#cfd4da;
  }
  *{box-sizing:border-box}
  body{margin:0;font:14px/1.4 -apple-system,Segoe UI,Roboto,Helvetica,Arial,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--ink);background:#fff;padding:20px 22px}
  h1{font-size:20px;margin:0 0 2px}
  .meta{color:var(--mut);font-size:12.5px;margin-bottom:14px}
  .meta b{color:var(--ink)}
  .legend{font-size:12px;color:var(--mut);margin:6px 0 16px}
  .legend .chip{display:inline-block;border:1px solid var(--line);border-radius:5px;padding:1px 7px;margin-right:8px}
  .legend .chip.opt{border-style:dashed}
  .board{display:flex;gap:16px;align-items:flex-start;overflow-x:auto;padding-bottom:12px}
  .col{flex:0 0 300px;min-width:270px}
  .col.wide{flex-basis:320px}
  .hdr{position:relative;color:#fff;font-weight:700;text-align:center;padding:11px 26px 11px 16px;
       clip-path:polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%, 16px 50%);
       border-radius:3px;margin-bottom:12px}
  .hdr small{display:block;font-weight:600;font-size:11.5px;opacity:.95}
  .col:first-child .hdr{clip-path:polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%)}
  .grp{font-size:11px;font-weight:700;letter-spacing:.02em;color:var(--mut);text-transform:uppercase;margin:10px 2px 6px}
  .box{border:1.5px solid var(--line);border-radius:8px;background:#fff;overflow:hidden;box-shadow:0 1px 2px rgba(0,0,0,.04)}
  .box.opt{border-style:dashed;border-color:#9aa2ad;background:#fcfcfd}
  .box-h{font-weight:700;font-size:13px;padding:6px 10px}
  .box.opt .box-h{font-style:italic;color:#3f4753}
  .rows{padding:2px 0}
  .row{padding:6px 11px;border-top:1px solid #eef0f2;font-size:12.7px}
  .rows .row:first-child{border-top:0}
  .row.opt{border:1px dashed #b9bfc8;margin:5px 9px;border-radius:6px;color:#586070;font-style:italic;background:#fafbfc}
  .arrow{display:flex;justify-content:center;color:#9aa2ad;font-size:16px;line-height:1;margin:5px 0}
  .pcc{flex:0 0 auto;align-self:center;text-align:center;margin-left:4px}
  .pcc .star{font-size:34px;color:#16a34a;line-height:1}
  .pcc .lbl{font-weight:800;color:#15803d;margin-top:2px}
  .pcc .sub{font-size:11px;color:var(--mut)}
  .note{margin-top:20px;border-top:1px solid var(--line);padding-top:12px;font-size:12.5px;color:#374151;max-width:1100px}
  .note h3{font-size:13px;margin:0 0 6px}
  .note li{margin:3px 0}
  @media print{body{padding:8px}.board{overflow:visible;flex-wrap:nowrap}}
</style>
</head>
<body>
  <h1>__TARGET__ — Development Workflow</h1>
  <div class="meta" id="meta"></div>
  <div class="legend">
    <span class="chip">solid = core</span>
    <span class="chip opt">dashed = orthogonal / optional / exploratory</span>
    cells &amp; models named explicitly
  </div>
  <div class="board" id="board"></div>
  <div class="note" id="note"></div>
<script>
const V = __WORKFLOW_JSON__;
const esc = s => String(s==null?"":s).replace(/[&<>]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[m]));

document.getElementById("meta").innerHTML = [
  V.mechanism?`<b>Mechanism:</b> ${esc(V.mechanism)}`:"",
  V.frame?`<b>Frame:</b> ${esc(V.frame)}`:"",
  (V.species_identity&&Object.keys(V.species_identity).length)?
    `<b>Ortholog identity vs human:</b> `+Object.entries(V.species_identity)
      .map(([k,x])=>`${esc(k)} ${x==null?"n/a":x+"%"}`).join(" · "):""
].filter(Boolean).join(" &nbsp;|&nbsp; ");

const board = document.getElementById("board");
for(const st of (V.stages||[])){
  const col = document.createElement("div");
  col.className = "col" + (st.wide ? " wide" : "");
  const c = st.key;
  col.innerHTML = `<div class="hdr" style="background:var(--${c})">${esc(st.name)}<small>${esc(st.sub)}</small></div>`;
  (st.boxes||[]).forEach((b,i)=>{
    if(b.grp) col.insertAdjacentHTML("beforeend", `<div class="grp">${esc(b.grp)}</div>`);
    else if(i>0) col.insertAdjacentHTML("beforeend", `<div class="arrow">↓</div>`);
    const rows = (b.rows||[]).map(r=>`<div class="row${r.opt?" opt":""}">${esc(r.t)}</div>`).join("");
    col.insertAdjacentHTML("beforeend",
      `<div class="box${b.opt?" opt":""}">`+
      `<div class="box-h" style="background:var(--${c}b);border-bottom:1px solid var(--${c}e)">${esc(b.h)}</div>`+
      `<div class="rows">${rows}</div></div>`);
  });
  board.appendChild(col);
}
board.insertAdjacentHTML("beforeend",
  `<div class="pcc"><div class="star">★</div><div class="lbl">PCC</div><div class="sub">Pre-Clinical Candidate</div></div>`);

if(V.notes && V.notes.length){
  document.getElementById("note").innerHTML =
    `<h3>Notes</h3><ul>`+V.notes.map(n=>`<li>${esc(n)}</li>`).join("")+`</ul>`;
}
</script>
</body>
</html>
```

- [ ] **Step 2: Write the asset-presence test**

Create `tests/test_render_workflow.py` with this first test:

```python
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

ASSET = os.path.join(os.path.dirname(__file__), "..", "assets", "workflow_template.html")


def test_template_has_placeholders_and_hook():
    tpl = open(ASSET, encoding="utf-8").read()
    assert "__WORKFLOW_JSON__" in tpl
    assert "__TARGET__" in tpl
    assert "const V =" in tpl
```

- [ ] **Step 3: Run the asset test**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_render_workflow.py::test_template_has_placeholders_and_hook -v`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add assets/workflow_template.html tests/test_render_workflow.py
git commit -m "feat: Phase 5 — data-driven workflow chart HTML template"
```

---

### Task 2: `scripts/build_workflow.py` (scaffold builder)

Build the fixed 4-stage `workflow.json`, seeding rows from prior outputs + built-in defaults +
`⟨specify …⟩` placeholders.

**Files:**
- Create: `scripts/build_workflow.py`
- Test: `tests/test_build_workflow.py`

**Interfaces:**
- Consumes: `plan.json` (`stages[].{stage,recommended[].{method,priority,done}}`), optional `validation.json` (`invitro_domains[].{domain,selected[].{method,principle}}`, `invivo_species[].{purpose,recommended}`, `species_identity`), optional `flow.json` (`stages[].assays[].{method,done}`), optional `coverage.json` (`coverage.{name}.confirmed`), optional `target.json` (`gene`, `mechanism`?).
- Produces: `build_workflow(plan, validation=None, flow=None, coverage=None, target=None) -> dict` with keys `target, mechanism, frame, species_identity, stages, notes`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_build_workflow.py`:

```python
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_workflow as bw

PLAN = {"target": "NEK7", "profile": "inhibitor", "stages": [
    {"stage": "Hit Identification", "recommended": [{"method": "Virtual Screening", "priority": "core", "done": False}]},
    {"stage": "Hit Validation", "recommended": [{"method": "Surface Plasmon Resonance", "priority": "core", "done": True}]},
    {"stage": "Lead Optimization", "recommended": [{"method": "Selectivity / Kinome Profiling", "priority": "core", "done": False}]},
    {"stage": "PCC", "recommended": [{"method": "In Vivo PK", "priority": "core", "done": False}]},
]}
VALIDATION = {
    "species_identity": {"mouse": 97.7, "dog": 99.3},
    "invitro_domains": [
        {"domain": "Biophysics — direct binding", "selected": [
            {"method": "Surface Plasmon Resonance", "principle": "surface kinetics"},
            {"method": "Microscale Thermophoresis", "principle": "solution"}]},
        {"domain": "Functional activity — interface competition", "selected": [
            {"method": "AlphaScreen / AlphaLISA", "principle": "bead proximity"},
            {"method": "HTRF", "principle": "FRET"}]},
        {"domain": "Cellular / functional", "selected": [
            {"method": "Proximity Labeling / PLA", "principle": "in-situ"},
            {"method": "Inflammasome Assembly (ASC speck)", "principle": "assembly"}]},
        {"domain": "Structure / binding mode", "selected": [
            {"method": "Cryo-EM", "principle": "complex"},
            {"method": "HDX-MS", "principle": "footprint"}]},
    ],
    "invivo_species": [
        {"purpose": "Pharmacokinetics (PK)", "recommended": "Rat"},
        {"purpose": "Efficacy", "recommended": "Mouse"},
        {"purpose": "Toxicology / Safety", "recommended": "Dog"},
    ],
}
FLOW = {"stages": [{"assays": [{"method": "Surface Plasmon Resonance", "done": True}]}]}


def _stage(wf, key):
    return next(s for s in wf["stages"] if s["key"] == key)

def _box(wf, key, header_substr):
    return next(b for b in _stage(wf, key)["boxes"] if header_substr.lower() in b["h"].lower())


def test_four_fixed_stages_present():
    wf = bw.build_workflow(PLAN)
    assert [s["key"] for s in wf["stages"]] == ["s1", "s2", "s3", "s4"]
    assert _stage(wf, "s1")["sub"] == "Hit Identification"
    assert _stage(wf, "s4")["sub"] == "Candidate Selection"


def test_row_and_box_shape():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    for s in wf["stages"]:
        for b in s["boxes"]:
            assert set(b) >= {"grp", "h", "opt", "rows"}
            for r in b["rows"]:
                assert set(r) == {"t", "opt"} and isinstance(r["t"], str) and isinstance(r["opt"], bool)


def test_validation_selected_maps_to_boxes_second_is_dashed():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    te = _box(wf, "s1", "Target Engagement")
    assert te["rows"][0]["t"].endswith("surface kinetics") or "Surface Plasmon Resonance" in te["rows"][0]["t"]
    assert te["rows"][0]["opt"] is False and te["rows"][1]["opt"] is True  # 2nd orthogonal -> dashed
    moa = _box(wf, "s1", "MOA Confirmation")
    assert "AlphaScreen" in moa["rows"][0]["t"]
    exp = _box(wf, "s3", "MOA Exploration")
    assert any("Cryo-EM" in r["t"] for r in exp["rows"])


def test_reported_methods_get_check_prefix():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    te = _box(wf, "s1", "Target Engagement")
    assert te["rows"][0]["t"].startswith("✓ ")  # SPR reported (flow done + val selected)


def test_builtin_admet_rows_present():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    t1 = _box(wf, "s1", "Tier 1 ADMET")
    assert any("Caco-2" in r["t"] for r in t1["rows"])
    drf = _box(wf, "s4", "DRF")
    assert any("14 d" in r["t"] for r in drf["rows"])
    met = _box(wf, "s4", "Met ID")
    assert any("h / m / d / r / mk" in r["t"] for r in met["rows"])


def test_cellfill_placeholders_present():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    pv = _box(wf, "s1", "Pathway Validation")
    assert any("⟨" in r["t"] for r in pv["rows"])


def test_invivo_species_seeded():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    pd = _box(wf, "s3", "In vivo acute PD")
    assert any("Mouse" in r["t"] for r in pd["rows"])
    assert wf["species_identity"]["dog"] == 99.3


def test_graceful_without_validation():
    wf = bw.build_workflow(PLAN)  # no validation/flow
    assert [s["key"] for s in wf["stages"]] == ["s1", "s2", "s3", "s4"]
    te = _box(wf, "s1", "Target Engagement")
    assert len(te["rows"]) >= 1  # fell back to plan / placeholder, no crash
    assert wf["species_identity"] == {}
```

- [ ] **Step 2: Run to verify they fail**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_build_workflow.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'build_workflow'`.

- [ ] **Step 3: Implement `scripts/build_workflow.py`**

Create `scripts/build_workflow.py` with exactly this content:

```python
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
        {"grp": None, "h": "non-GLP DRF", "opt": False, "rows": [_row("Mini-Tox — rodent & non-rodent")]},
        {"grp": None, "h": "DRF", "opt": False, "rows": [_row("14 d — rodent & non-rodent")]},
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_build_workflow.py -v`
Expected: PASS (8 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/build_workflow.py tests/test_build_workflow.py
git commit -m "feat: Phase 5 — build_workflow scaffold from plan/validation/flow"
```

---

### Task 3: `scripts/render_workflow.py` (HTML + MD render)

Render `workflow.json` to `workflow.html` (template substitution) and, when `--md` is given, to
an editable `workflow.md` (deterministic serialization).

**Files:**
- Create: `scripts/render_workflow.py`
- Test: `tests/test_render_workflow.py` (extend)

**Interfaces:**
- Consumes: `workflow.json` (Task 2 schema).
- Produces: `render_html(wf, template_str) -> str`; `render_md(wf) -> str`.

- [ ] **Step 1: Write the failing tests (append to `tests/test_render_workflow.py`)**

```python
import build_workflow as _bw  # noqa: E402
import render_workflow as rw  # noqa: E402

WF = {
    "target": "NEK7", "mechanism": "PPI disruptor", "frame": "inflammasome",
    "species_identity": {"mouse": 97.7},
    "stages": [
        {"key": "s1", "name": "Stage 1", "sub": "Hit Identification", "boxes": [
            {"grp": None, "h": "Target Engagement", "opt": False,
             "rows": [{"t": "SPR", "opt": False}, {"t": "MST", "opt": True}]}]},
        {"key": "s2", "name": "Stage 2", "sub": "Hit to Lead", "boxes": [
            {"grp": None, "h": "Function", "opt": False, "rows": [{"t": "IL-1β", "opt": False}]}]},
        {"key": "s3", "name": "Stage 3", "sub": "Lead Optimization", "boxes": [
            {"grp": "PK / PD", "h": "PK", "opt": False, "rows": [{"t": "Rat", "opt": False}]}]},
        {"key": "s4", "name": "Stage 4", "sub": "Candidate Selection", "boxes": [
            {"grp": None, "h": "DRF", "opt": False, "rows": [{"t": "14 d", "opt": False}]}]},
    ],
    "notes": ["mechanism-driven bullet"],
}


def test_render_html_substitutes_and_is_self_contained():
    tpl = open(ASSET, encoding="utf-8").read()
    html = rw.render_html(WF, tpl)
    assert "__WORKFLOW_JSON__" not in html and "__TARGET__" not in html
    assert "NEK7" in html and "Target Engagement" in html and "DRF" in html
    assert "http://" not in html and "https://" not in html and "cdn" not in html.lower()


def test_render_md_has_stages_notes_and_dashed():
    md = rw.render_md(WF)
    for sub in ["Hit Identification", "Hit to Lead", "Lead Optimization", "Candidate Selection"]:
        assert sub in md
    assert "★ PCC" in md
    assert "⋯" in md          # the dashed MST row
    assert "mechanism-driven bullet" in md
```

- [ ] **Step 2: Run to verify they fail**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_render_workflow.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'render_workflow'` (the asset test from Task 1 still passes).

- [ ] **Step 3: Implement `scripts/render_workflow.py`**

Create `scripts/render_workflow.py` with exactly this content:

```python
"""Phase 5 — render workflow.json into a self-contained HTML chart (from the template) and an
editable Markdown source."""
import argparse, json, os
import playbook_common as pc


def render_html(wf, template_str):
    s = template_str.replace("__TARGET__", str(wf.get("target", "target")))
    return s.replace("__WORKFLOW_JSON__", json.dumps(wf, ensure_ascii=False))


def render_md(wf):
    L = []
    L.append(f"# {wf.get('target','target')} — Development Workflow")
    L.append("")
    meta = []
    if wf.get("mechanism"):
        meta.append(f"**Mechanism:** {wf['mechanism']}")
    if wf.get("frame"):
        meta.append(f"**Frame:** {wf['frame']}")
    ident = wf.get("species_identity") or {}
    if ident:
        meta.append("**Ortholog identity vs human:** " +
                    " · ".join(f"{k} {('n/a' if v is None else str(v)+'%')}" for k, v in ident.items()))
    if meta:
        L.append(" | ".join(meta))
        L.append("")
    L.append("_Legend: ▸ solid = core · ⋯ dashed = orthogonal / optional / exploratory_")
    L.append("")
    for st in wf.get("stages", []):
        L.append(f"## {st['name']} — {st['sub']}")
        L.append("")
        for i, b in enumerate(st.get("boxes", [])):
            if i > 0:
                L.append("↓")
                L.append("")
            mark = "⋯" if b.get("opt") else "▸"
            title = f"{b['grp']} / {b['h']}" if b.get("grp") else b["h"]
            L.append(f"{mark} **{title}**")
            for r in b.get("rows", []):
                pre = "- ⋯ " if r.get("opt") else "- "
                L.append(pre + r["t"])
            L.append("")
        L.append("---")
        L.append("")
    L.append("→ ★ **PCC** (Pre-Clinical Candidate)")
    L.append("")
    if wf.get("notes"):
        L.append("### Notes")
        for n in wf["notes"]:
            L.append(f"- {n}")
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workflow", required=True)
    ap.add_argument("--out", default="workflow.html")
    ap.add_argument("--md")
    a = ap.parse_args()
    wf = pc.read_json(a.workflow)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "workflow_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render_html(wf, open(tpl, encoding="utf-8").read()))
    msg = f"[render_workflow] wrote {a.out}"
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(render_md(wf))
        msg += f" + {a.md}"
    print(msg)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_render_workflow.py -v`
Expected: PASS (asset test + 2 render tests).

- [ ] **Step 5: Full suite regression check**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/ -q`
Expected: all pass (79 pre-existing + new).

- [ ] **Step 6: Commit**

```bash
git add scripts/render_workflow.py tests/test_render_workflow.py
git commit -m "feat: Phase 5 — render_workflow HTML + editable Markdown"
```

---

### Task 4: Documentation — SKILL.md Phase 5 + STATUS.md + README.md

**Files:**
- Modify: `SKILL.md`, `STATUS.md`, `README.md`

- [ ] **Step 1: Add Phase 5 to SKILL.md**

After the Phase 4 section (before `## Scope`), insert:

```markdown
## Phase 5 — Development Workflow Chart (Environment 5)

Fold the earlier phases into a staged **Hit Identification → Hit to Lead → Lead Optimization →
Candidate Selection → PCC** workflow chart (the clinical-pipeline view), output as an editable
Markdown source and a self-contained HTML chart.

1. **Build the scaffold:**
   ```
   $P scripts/build_workflow.py --plan <wd>/plan.json [--validation <wd>/validation.json] \
        [--flow <wd>/flow.json] [--coverage <wd>/coverage.json] [--target <wd>/target.json] --out <wd>/workflow.json
   ```
   Four fixed stages with fixed box categories; rows are seeded from validation (the 2 orthogonal
   assays per domain), the in-vivo species, plan methods, and built-in ADMET/Tox/DRF plumbing.
   Cell-line / animal-model slots are left as `⟨specify …⟩` placeholders.
2. **Enrich (your job):** read `workflow.json`. Replace every `⟨specify …⟩` with the concrete
   cell line / animal model / patient source (e.g. THP-1, mouse BMDM, human PBMC, a named disease
   model); adjust `opt` (dashed) flags and add/relabel rows for the mechanism; write `notes` with
   the mechanism-driven rationale. Do not invent a specific clone you cannot justify — leave a
   `⟨… — confirm⟩` note instead. Set `mechanism`/`frame` if empty.
3. **Render:**
   ```
   $P scripts/render_workflow.py --workflow <wd>/workflow.json --out <wd>/workflow.html --md <wd>/workflow.md
   ```
4. **Report to the user:** the four stages and the named cells/models, and link `workflow.html`
   (self-contained) and `workflow.md` (editable). This is complementary to Phase 3's difficulty
   view, not a replacement.
```

- [ ] **Step 2: Add Phase 5 to STATUS.md**

Under the `### Done (2026-07-22)` block, append:

```markdown
- **✅ Phase 5 — development workflow chart** — `build_workflow.py` folds plan/validation/flow into
  a fixed 4-stage Hit ID→Hit to Lead→Lead Optimization→Candidate Selection→PCC scaffold (built-in
  ADMET/Tox rows, `⟨specify …⟩` cell/model placeholders); Claude fills cells/models/notes;
  `render_workflow.py` emits a self-contained HTML chart + an editable Markdown source
  (`assets/workflow_template.html`).
```

Also update the "Phase" count in the header summary line and the repo map's `scripts/`/`assets/`
counts to include the two new scripts and the template.

- [ ] **Step 3: Add the 5th stage to README.md**

In the four-stage table in `README.md`, add a row:

```markdown
| **5. 开发流程图 (Workflow Chart)** | 折叠为 Hit ID→Hit to Lead→Lead Optimization→Candidate Selection→PCC 的临床管线视图；每个 box 细到 assay/细胞/动物模型，虚线=正交/可选 | `workflow.html` + `workflow.md` |
```

Also add the Phase 5 commands to the README quick-start block, mirroring the SKILL.md commands.

- [ ] **Step 4: Commit**

```bash
git add SKILL.md STATUS.md README.md
git commit -m "docs: Phase 5 — SKILL/STATUS/README workflow chart"
```

---

### Task 5: End-to-end validation on NEK7

Generate the Phase-5 outputs for NEK7 and confirm they reproduce the hand-built reference.
Verification task — no new unit tests. `runs/NEK7/` is gitignored; nothing is committed.

**Files:**
- Overwrite: `runs/NEK7/workflow.{json,html,md}`

- [ ] **Step 1: Build the scaffold**

```bash
P=/data/jinxin.liu/miniconda3/envs/glue/bin/python
WD=runs/NEK7
$P scripts/build_workflow.py --plan $WD/plan_inhibitor.json --validation $WD/validation.json \
     --flow $WD/flow_inhibitor.json --coverage $WD/coverage.json --target $WD/target.json --out $WD/workflow.json
```
Expected: `workflow.json` with 4 stages; SPR/MST in Target Engagement, AlphaScreen/HTRF in MOA
Confirmation, Cryo-EM/HDX-MS in MOA Exploration, species seeded, `⟨specify …⟩` in cell/model boxes.

- [ ] **Step 2: Claude enriches workflow.json**

Read `runs/NEK7/workflow.json` (+ `runs/NEK7/workflow_nek7.md` as the reference target). Replace
`⟨specify …⟩` with the NEK7–NLRP3 cells/models (THP-1 LPS+nigericin, mouse BMDM, human PBMC/whole
blood, MSU-induced peritonitis mouse, CAPS *Nlrp3* knock-in, patient PBMC), set
`mechanism`/`frame`, refine dashed flags, and write `notes` (the mechanism-driven bullets). Save back.

- [ ] **Step 3: Render**

```bash
$P scripts/render_workflow.py --workflow $WD/workflow.json --out $WD/workflow.html --md $WD/workflow.md
```

- [ ] **Step 4: Verify against the reference**

```bash
$P - <<'PY'
import json
wf=json.load(open('runs/NEK7/workflow.json'))
assert [s['key'] for s in wf['stages']]==['s1','s2','s3','s4']
leftover=[r['t'] for s in wf['stages'] for b in s['boxes'] for r in b['rows'] if '⟨specify' in r['t']]
print('unfilled placeholders (should be 0):', len(leftover))
html=open('runs/NEK7/workflow.html').read()
print('self-contained:', 'http://' not in html and 'https://' not in html)
print('has PCC + Cryo-EM:', 'PCC' in html and 'Cryo-EM' in html)
PY
```
Expected: 0 unfilled placeholders, self-contained True, PCC + Cryo-EM present. Compare
`workflow.md` to `workflow_nek7.md` — same 4-stage structure and equivalent content.

- [ ] **Step 5: Retire the hand-built prototype + report**

Once the generated `workflow.{md,html}` match the reference, remove the hand-built
`runs/NEK7/workflow_nek7.{md,html}` (superseded by the script-generated files). Report to the user:
the generated files, confirmation the placeholders are all filled, and that Phase 5 reproduces the
hand-built chart.

---

## Self-Review

**Spec coverage:**
- Component 1 `build_workflow.py` (scaffold, seeding map, built-in ADMET, placeholders, fallback) → Task 2. ✓
- Component 2 Claude enrichment → SKILL.md Phase 5 step 2 (Task 4) + executed in Task 5 Step 2. ✓
- Component 3 `render_workflow.py` (HTML + MD) → Task 3. ✓
- Component 4 `assets/workflow_template.html` → Task 1. ✓
- workflow.json schema (row `{t,opt}`, box `{grp,h,opt,rows}`, key s1–s4) → Task 2 tests. ✓
- Fixed skeleton + seeding table (validation-domain substring, invivo purpose, plan fallback, `✓` reported prefix, built-ins) → Task 2 implementation + tests. ✓
- MD serialization format → Task 3 `render_md` + test. ✓
- Testing section → Tasks 1–3 tests + Task 3 Step 5 full suite. ✓
- NEK7 end-to-end + retire prototype → Task 5. ✓
- Docs (SKILL/STATUS/README) → Task 4. ✓

**Placeholder scan:** the `⟨specify …⟩`/`⟨target-family⟩` tokens are intentional runtime output
(Claude-fill markers), not plan TODOs. No "TBD"/"handle edge cases"/vacuous tests. The render/build
code blocks are complete.

**Type consistency:** `build_workflow(plan, validation, flow, coverage, target)` returns the dict
consumed by `render_html`/`render_md`; row shape `{t,opt}` and box shape `{grp,h,opt,rows}` are
produced by `_row`/the stage literals and asserted by tests and read identically by the template JS
and `render_md`. `_reported` output feeds `_row`'s `reported` arg. Stage `key`s s1–s4 match the
template's `--s1..--s4` CSS vars. CLI flags (`--plan/--validation/--flow/--coverage/--target/--out`
for build; `--workflow/--out/--md` for render) are consistent between the plan's commands, the
scripts, and the SKILL.md/README docs.
