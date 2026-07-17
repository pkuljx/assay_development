---
name: assay-development
description: >-
  Mine the literature and GitHub for a protein target and produce a structured
  "experimental landscape" — which wet-lab assays (SPR, MST, ITC, crystallography,
  cryo-EM, kinase/functional/cellular assays, PK/PD/tox...) and which computational
  tools (docking, molecular dynamics, FEP, structure prediction, generative
  chemistry) have been reported for it, with conditions, readouts, development
  stage, and sources — delivered as structured JSON cards plus a self-contained
  HTML report. Use when the user names a target and asks what assays / experiments
  or computational methods have been used or should be considered, wants to survey
  the "experimental landscape" for a target, or is planning assay development.
---

# Assay Development — Experimental Landscape (Environment 1)

Given a protein target, mine Europe PMC (+ optional local PDFs) and GitHub, then turn
the *narrowed* method snippets into structured cards and a self-contained HTML report.
Scripts do the deterministic heavy lifting (search, download, section-split,
ontology dictionary-match); **you** (Claude) do the semantic extraction from the small,
pre-narrowed snippets — never read full papers.

## Environment

Run every script with the `skill` conda env interpreter:

```
/data/jinxin.liu/miniconda3/envs/skill/bin/python <script> ...
```

Pick a working directory for artifacts (e.g. `MG/<TARGET>_assay/` or `/tmp/<TARGET>_assay`);
pass it as `--workdir`. Never write artifacts into the skill directory.

## Step A — Intake

Confirm the target, mechanism (inhibitor / activator / degrader / …), modality, and
indication. Ask 1–3 short questions only if the target name is ambiguous. Unambiguous
gene symbols (e.g. `NEK7`) proceed directly.

## Step B — Expand + search + fetch (scripts)

```
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P scripts/expand_target.py  --query <TARGET> --out <wd>/target.json
$P scripts/search_lit.py     --target <wd>/target.json --retmax 40 --oa-only --out <wd>/search.json
$P scripts/fetch_fulltext.py --search <wd>/search.json --workdir <wd>
# If the user supplied a folder of PDFs (e.g. paywalled papers they already have):
$P scripts/ingest_pdf.py     --pdf-dir <dir> --workdir <wd>
```

`--oa-only` focuses on full-text-retrievable articles; drop it to include abstract-only
hits too. `search_lit` logs `found N / kept M` to stderr — report that, don't hide it.

### Recommended: assay-coverage probe (recall booster)

Relevance-ranked search buries papers that used *rarer* assays (a target's top-N hits
are dominated by its mainstream biology), so ITC / nanoDSF / FP / HTRF / BLI etc. get
missed even when they exist. Run `probe_assays.py` to deliberately pull the papers that
used each assay and merge them into the corpus, and to get a per-assay coverage table:

```
$P scripts/probe_assays.py --target <wd>/target.json --search <wd>/search.json \
     --categories "Biophysics,Biochemistry" --per-term 3
```

- Omit `--categories` to probe the whole ontology (wet + dry).
- The printed `coverage` map gives, per assay, `hit_count` = approximate number of
  Europe PMC papers where the target co-occurs with that assay (a "has this been
  reported?" signal — approximate, not a guarantee the assay was run on the target;
  confirm from the fetched full text). `--per-term N` controls how many papers per
  assay are merged into `search.json` for extraction.
- Report the coverage table to the user — it is the direct answer to "which assays have
  (and have NOT) been used for this target".

## Step C — Narrow (scripts)

```
$P scripts/narrow_methods.py --workdir <wd>
$P scripts/mine_github.py    --snippets-dir <wd>/snippets --out <wd>/tools_raw.json
```

## Step D — Extract (Claude — this is your job)

Read `<wd>/snippets/*.json` and `<wd>/tools_raw.json`. Produce `<wd>/cards.json`, a JSON
array mixing two card types. **Do not fabricate conditions** — only record what a snippet
states. Mark `fulltext_backed:false` when the snippet's source is abstract-only
(the snippet's `fulltext` field tells you).

Experiment card:

```json
{"type":"experiment","target":"...","method":"...","category":"...","level":"Protein|Cell|Animal",
 "stage":"Hit Identification|Hit Validation|MOA Validation|Lead Optimization|PCC",
 "purpose":"...","conditions":{"...":"..."},"readout":"...","reference":"PMID:...","fulltext_backed":true}
```

Tool card (merge `tools_raw.json` metadata; fill `application` / `gpu_required` from the
README excerpt or the citing context):

```json
{"type":"tool","tool_name":"...","category":"...","github":"...","license":"...","language":"...",
 "gpu_required":true,"stars":0,"last_updated":"YYYY-MM-DD","application":"...","reference":"PMID:..."}
```

Stage inference guide:
- binding / affinity (SPR, MST, ITC, kinase IC50) → **Hit Validation**
- HTS / fragment / DEL / virtual screening / docking → **Hit Identification**
- mutagenesis / cryo-EM / X-ray / HDX / long MD → **MOA Validation**
- ADME / selectivity / microsome / CYP / hERG → **Lead Optimization**
- rodent PK / PD biomarker / toxicology / safety → **PCC**
- If unclear, use `Unassigned`.

Also write a short **gap note** (2–4 bullets): assays NOT reported for this target,
computational approaches that seem missing, and the highest-value next step.

## Step E — Render

```
$P scripts/render_report.py --cards <wd>/cards.json --target <wd>/target.json --out <wd>/landscape.html
```

## Step F — Also produce cards.csv

Flatten the experiment cards to CSV with columns:
`target,method,category,level,stage,purpose,readout,reference,fulltext_backed`.

## Output to the user

Summarize: how many articles (full-text vs abstract-only), the assay landscape by stage,
the computational tools with deployability (license / language / GPU), and the gap note.
Link the generated `landscape.html`.

## Phase 2 — Recommendation & Roadmap (Environment 2)

Given a target's **modality + mechanism** (and, optionally, the Phase-1 landscape), recommend the
stage-by-stage experiments/computational strategies and flag gaps.

1. **Confirm profile inputs** — modality (small molecule / molecular glue / PROTAC / …) and
   mechanism (inhibitor / activator / allosteric / degrader / covalent). Reuse Phase-1 intake if known.
2. **Run the engine:**
   ```
   $P scripts/recommend.py --modality <m> --mechanism <x> \
        [--cards <wd>/cards.json] [--target <wd>/target.json] --out <wd>/plan.json
   ```
   With `--cards` (the Phase-1 landscape) it marks each recommended method reported/gap. Without it,
   everything shows as a gap (canonical playbook only). The resolved profile is logged to stderr —
   report it; if it fell back to `_default`, say so and ask the user to confirm the modality/mechanism.
3. **Enrich (your job):** read `<wd>/plan.json` (+ landscape). Adjust `priority` for target-specific
   context, refine per-stage `rationale` if needed, and set `gap_summary.highest_value_next` to the
   single most valuable next experiment (usually a core-priority gap at the current stage). Save back.
4. **Render:** `$P scripts/render_plan.py --plan <wd>/plan.json --out <wd>/development_plan.html`
5. **Report to the user:** the resolved profile, per-stage recommended-vs-done-vs-gap, and the
   highest-value next experiment. Link `development_plan.html`.

Profiles: `inhibitor`, `activator`, `allosteric`, `degrader`, `covalent`, `_default`.
Antibody/biologic/peptide modalities are not covered yet.

## Phase 3 — Dependency Graph & Critical Path (Environment 3)

Turn the `prerequisites` into a directed graph to see cross-stage dependencies, the rate-limiting
critical path, and — given the Phase-1 landscape — what can start now.

1. **Build the graph:**
   ```
   $P scripts/build_graph.py --scope subset --plan <wd>/plan.json [--cards <wd>/cards.json] --out <wd>/graph.json
   ```
   - `--scope subset` focuses on the active plan (recommended methods + their transitive prerequisites).
   - `--scope full` maps the whole library; add `--plan` to highlight the active subset.
   - With `--cards` (the Phase-1 landscape), nodes are marked `done` / `ready` / `blocked`.
2. **Report (your job):** read `graph.json` and tell the user: the **critical path** and its estimated
   duration (weeks) + depth, the notable **cross-stage dependencies**, and the **ready frontier**
   (what can start now) vs blocked items. Cross-check the ready frontier against Phase-2's
   highest-value next step.
3. **Render:** `$P scripts/render_graph.py --graph <wd>/graph.json --out <wd>/dependency_graph.html`; link it.

Views: `subset` (focused), `full` (whole library), `full --plan` (library with subset highlighted).

## Scope

**In scope:** (Phase 1) Europe PMC / PubMed full text, local PDFs, GitHub tool resolution;
(Phase 2) modality-aware stage-based recommendation + development roadmap with gap analysis;
(Phase 3) prerequisite dependency graph + cross-stage critical-path planning. **Out of
scope** (later environments): patents, SOP generation, antibody/peptide profiles, quantitative
cost/resource-leveling and probabilistic timelines. If the user asks for those, say they are planned
for a later version.
