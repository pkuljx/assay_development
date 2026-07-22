# Phase 5 — Development Workflow Chart

_Design doc — 2026-07-22_

Add a fifth phase to the `assay-development` skill: fold the earlier phases into a staged
**Hit Identification → Hit to Lead → Lead Optimization → Candidate Selection → PCC** workflow
chart, in the visual grammar of the reference SLC15A4 chart — per box a category with named
assays down to the cell line / animal model, dashed = orthogonal/optional. Output as an
editable Markdown source and a self-contained HTML chart.

House style is preserved: a deterministic script builds a scaffold JSON from prior-phase
outputs; Claude fills the target-specific semantic detail (cell lines, animal models,
mechanism nuance); scripts render both HTML (from a template) and Markdown (deterministic
serialization). This mirrors `build_flow`/`render_flow` and `build_validation`/`render_validation`.

The hand-built `runs/NEK7/workflow_nek7.{md,html}` (NEK7–NLRP3 PPI-disruptor) is the reference
output this phase must be able to reproduce.

## Why a 4-stage view (distinct from Phase 3's 3-stage fold)

Phase 3's flow scheme folds the five system stages into Hit/Lead/PCC for a *difficulty* view.
Phase 5 is a *clinical-pipeline* view (Hit ID / Hit to Lead / Lead Optimization / Candidate
Selection → PCC) matching how programs actually gate — with translational, selectivity, and
in-vivo species tracks the difficulty view does not carry. They are complementary; Phase 5
does not replace Phase 3.

## Components

### 1. `scripts/build_workflow.py` (deterministic scaffold)

```
build_workflow.py --plan <wd>/plan.json [--validation <wd>/validation.json]
                  [--flow <wd>/flow.json] [--coverage <wd>/coverage.json]
                  [--target <wd>/target.json] --out <wd>/workflow.json
```

- `--plan` is required; the rest optional. Degrades gracefully when optional inputs are absent.
- Emits `workflow.json` (schema below) with the **fixed 4-stage / fixed-box skeleton** and rows
  seeded from prior outputs + built-in defaults, with `⟨specify …⟩` placeholders where a
  cell line / animal model must be supplied by Claude.

### 2. Claude enrichment (semantic)

Claude reads `workflow.json` (+ Phase-1 landscape / Phase-4 validation for context) and:
- replaces every `⟨specify …⟩` placeholder with the concrete cell line / animal model / patient
  source (e.g. THP-1, mouse BMDM, human PBMC, MSU-induced peritonitis mouse, CAPS *Nlrp3* knock-in);
- adjusts `opt` (dashed) flags and adds/removes/relabels assay rows for the target's mechanism;
- writes `notes` — the mechanism-driven rationale bullets.
- Never fabricates a cell line it cannot justify; if unsure, leaves a shortened placeholder
  (`⟨cell line — confirm⟩`) rather than inventing a specific clone.

### 3. `scripts/render_workflow.py` (dual render)

```
render_workflow.py --workflow <wd>/workflow.json --out <wd>/workflow.html --md <wd>/workflow.md
```

- HTML: substitute `__WORKFLOW_JSON__` and `__TARGET__` into `assets/workflow_template.html`
  (self-contained, no CDN). `--md` optional; when given, also write the Markdown serialization.

### 4. `assets/workflow_template.html`

The data-driven SLC15A4-style template (generalized from `runs/NEK7/workflow_nek7.html`):
four colored chevron-headed stage columns, stacked boxes (solid / dashed), `↓` arrows, a PCC
star, a mechanism-notes footer. The inline `<script>` reads `const V = __WORKFLOW_JSON__` and
renders columns exactly as the NEK7 prototype does.

## workflow.json schema

```json
{
  "target": "NEK7",
  "mechanism": "NEK7–NLRP3 interface (PPI) disruptor · kinase-independent",
  "frame": "NLRP3-inflammasome inflammatory / autoimmune disease",
  "species_identity": {"mouse": 97.7, "rat": 98.0, "dog": 99.3, "monkey": 99.3},
  "stages": [
    {"key": "s1", "name": "Stage 1", "sub": "Hit Identification", "boxes": [
      {"grp": null, "h": "Target Engagement", "opt": false, "rows": [
        {"t": "Surface Plasmon Resonance — compound→NEK7 KD / kon-koff", "opt": false},
        {"t": "Microscale Thermophoresis — solution, orthogonal", "opt": true}
      ]}
    ]}
  ],
  "notes": ["mechanism-driven rationale bullets"]
}
```

- Every row is `{"t": str, "opt": bool}`; every box is `{"grp": str|null, "h": str, "opt": bool, "rows": [...]}`.
- `key` ∈ {s1,s2,s3,s4}; drives the stage color in the template. `grp` renders a small caption above the box.

## Fixed skeleton + seeding map

The 4 stages and their box list are hardcoded (the SLC15A4 grammar). Each box's rows come from
one of three sources — **built-in** (fixed default text, target-agnostic ADMET/Tox/PK plumbing),
**seeded** (from a prior-phase output), or **Claude-fill** (a `⟨specify …⟩` placeholder for a
cell line / model). `[fam]` = the target family/off-target label (best-effort from `target.json`,
else a `⟨target-family⟩` placeholder).

| Stage | Box | Rows source |
|---|---|---|
| S1 Hit Identification | Target Engagement | **seed** validation Biophysics `selected` (1st solid, 2nd dashed); else plan Hit-Validation binding methods |
| | MOA Confirmation | **seed** validation functional-activity `selected`; else plan core |
| | Pathway Validation | **seed** validation cellular `selected` + **Claude-fill** cell line |
| | Orthogonal Validation (dashed box) | **seed** next cellular/biophysics orthogonal; else plan supporting |
| | Tier 1 ADMET | **built-in**: `MDCK, Caco-2, HLM` · `HepG2 72 h CTG` |
| S2 Hit to Lead | Function | **seed** plan functional / validation cellular + **Claude-fill** cell |
| | Cross-reactivity_Species | **Claude-fill** species cell (mouse BMDM …), labelled from efficacy species |
| | Selectivity | **seed** plan selectivity methods + **Claude-fill** `[fam]` members |
| | Human Translational | **built-in**: `Human PBMC …` · `Human whole-blood …` (+ Claude-fill stimulus) |
| | Tier 1&2 ADMET/PK | **built-in**: `Permeability, HLM, GSH trapping, CYP inhibition, Rat/mouse PK, hERG/HepG2, etc.` |
| S3 Lead Optimization | Selectivity_Protein level | **seed** plan + **Claude-fill** `[fam]` panel |
| | Selectivity_Cellular (dashed) | **seed** plan cellular selectivity |
| | Tier 1/2/3 ADMET | **built-in**: `HMS, TDI, GSH...` · `3D liver tox / hERG / CEREP44 / BSEP / Nav1.5 / Cav1.2 / iPS-CM MEA...` |
| | PK | **seed** invivo PK species (`Mouse / Rat`) |
| | In vivo acute PD | **seed** efficacy species + **Claude-fill** model |
| | PK & Translation | **seed** tox/PK species (`Dog / Monkey PK`) · **built-in** `whole-blood cross-species profiling` |
| | MOA Exploration (dashed) | **seed** validation structure `selected` (e.g. Cryo-EM / HDX-MS) |
| S4 Candidate Selection | Advanced HC & Patient PBMC | **Claude-fill** patient source (+ dashed extras) |
| | In vivo PD & Efficacy | **seed** efficacy species + **Claude-fill** disease model(s) |
| | Met ID | **built-in**: `(h / m / d / r / mk)` |
| | Tox Counter-screening | **built-in**: `Ames II, MNT, Phototox, [fam] off-target panel, hERG...` |
| | non-GLP DRF | **built-in**: `Mini-Tox — rodent & non-rodent` |
| | DRF | **built-in**: `14 d — rodent & non-rodent` |

Validation-domain → box matching is by case-insensitive substring on the domain label
(`biophys*`→Target Engagement, `function*`/`activity`→MOA Confirmation, `cellular`→Pathway
Validation, `structure`→MOA Exploration). invivo arm → box by `purpose` (`pharmacokinet*`→PK,
`efficacy`→In vivo PD, `tox*`→Tox/PK&Translation).

When `--validation` is absent, the seed columns fall back to `plan.json` recommended methods at
the corresponding system stage; species boxes fall back to `Mouse / Rat` and `⟨species⟩`
placeholders. `done`/reported markers (a `✓` prefix on the row text) come from `flow.json`
assay `done` or `coverage` `confirmed:true`, when provided.

## Markdown serialization (`render_workflow.py --md`)

Deterministic dump of `workflow.json`: title + meta line (mechanism / frame / identity), a
legend (`▸` solid / `⋯` dashed), then per stage a `## Stage N — <sub>` with each box as
`▸/⋯ **<grp? / h>**` and rows as `- <t>` (`- ⋯ <t>` when `opt`), `↓` between boxes, a final
`→ ★ PCC`, and a `### notes` section. Editable and diff-friendly; matches
`runs/NEK7/workflow_nek7.md` structure.

## Testing

- `test_build_workflow.py`: the 4 fixed stages (s1–s4) and their box headers are always present;
  a mini `validation.json` maps its `selected` assays into Target Engagement / MOA Confirmation /
  Pathway Validation / MOA Exploration with the 2nd pick dashed; invivo species land in PK /
  In vivo PD / PK & Translation; built-in ADMET/Tox/DRF/Met-ID rows are present verbatim;
  `⟨specify …⟩` placeholders appear for cell/model boxes; `--validation`-absent path falls back to
  `plan.json` without error; every row is `{t,opt}` and every box is `{grp,h,opt,rows}`.
- `test_render_workflow.py`: given a workflow.json, HTML contains `__TARGET__`-substituted target
  and every box header with no leftover `__WORKFLOW_JSON__`/`__TARGET__`; the MD serialization
  contains all four `## Stage` headings, the `★ PCC` terminator, `⋯` for dashed rows, and the
  notes; no external URL/CDN in the HTML.
- Asset test (extend `tests/` or a small check): `assets/workflow_template.html` contains both
  placeholders and the `const V =` hook.
- Target: existing 79 tests plus the new cases pass.

## End-to-end validation on NEK7

Run Phase 5 on the existing `runs/NEK7/` (plan_inhibitor.json + validation.json + flow_inhibitor.json):
`build_workflow.py` → Claude enriches (the NEK7–NLRP3 PPI cells/models/notes) → `render_workflow.py`
→ `workflow.html` + `workflow.md`. Confirm the output reproduces the hand-built reference
(`workflow_nek7.{md,html}`) in structure and content; then the hand-built files can be retired in
favor of the script-generated ones.

## Out of scope

- No new modality logic; Phase 5 consumes whatever profile Phases 2–4 resolved.
- No auto-selection of disease models or cell lines from literature — those are Claude-fill from
  domain knowledge / the landscape, not scraped.
- Mermaid/other diagram formats (HTML + MD only).

## Files touched

- Create: `scripts/build_workflow.py`, `scripts/render_workflow.py`, `assets/workflow_template.html`,
  `tests/test_build_workflow.py`, `tests/test_render_workflow.py`.
- Modify: `SKILL.md` (Phase 5 section), `STATUS.md` (Phase 5 done + repo map), `README.md`
  (add the 5th stage row).
- Regenerate (not committed; gitignored): `runs/NEK7/workflow.{json,html,md}`.
