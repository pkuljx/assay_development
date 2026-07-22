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

Run the scripts with a Python that has the dependencies (biopython, lxml, pymupdf, pytest).
Activate your environment, then set `PY` to its interpreter (defaults to `python`):

```
export PY="${PY:-python}"        # or: export PY=/path/to/your/env/bin/python
$PY <script> ...
```

Pick a working directory for artifacts (e.g. `<TARGET>_assay/` or `/tmp/<TARGET>_assay`);
pass it as `--workdir`. Never write artifacts into the skill directory.

## Step A — Intake

Confirm the target, mechanism (inhibitor / activator / degrader / …), modality, and
indication. Ask 1–3 short questions only if the target name is ambiguous. Unambiguous
gene symbols (e.g. `NEK7`) proceed directly.

## Step B — Expand + search + fetch (scripts)

```
P="${PY:-python}"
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
     --per-term 1 --section methods --coverage-out <wd>/coverage.json
```

- Omit `--categories` to probe the whole ontology (wet + dry). `--per-term N` controls
  how many papers per assay are merged into `search.json` for extraction.
- The printed `coverage` map gives, per assay: `hit_count` = Europe PMC papers where the
  target co-occurs with the assay **in the Methods section** (`--section methods`, the
  default — a strong "the assay was actually run" signal) and `hit_count_any` = the legacy
  anywhere count ("merely mentioned"). Use `--section any` for the old single-count behaviour.
- For each assay with a Methods hit, the probe attaches an `evidence` snippet (the Methods
  sentence naming the assay). **Confirm it (your job):** read each `evidence` snippet and set
  that assay's `confirmed` to `true` (the assay was applied to *this target*), `false`
  (co-occurrence only), or `"uncertain"`, with a one-line `confirm_reason`; save coverage.json
  back. Assays with `hit_count == 0` are pre-set `confirmed:false`. `build_flow` then trusts
  only confirmed assays for the literature/difficulty signal.
- Report the coverage table with its `confirmed` status — it is the direct answer to "which
  assays have (and have NOT) been used for this target".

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

## Phase 3 — Development Flow Scheme (Environment 3)

Turn the Phase-2 plan into a staged **Hit → Lead → PCC** flow scheme: per stage, the assays to run,
*why* each is needed, and its *development difficulty* grounded in the literature landscape.

1. **Build the flow:**
   ```
   $P scripts/build_flow.py --plan <wd>/plan.json [--cards <wd>/cards.json] [--coverage <wd>/coverage.json] --out <wd>/flow.json
   ```
   - Folds the 5 system stages into 3: **Hit** = Hit Identification + Hit Validation;
     **Lead** = MOA Validation + Lead Optimization; **PCC** = PCC.
   - Difficulty is a deterministic baseline (cost / throughput / timescale / enabling-resource gates
     minus a literature signal), banded **Low / Medium / High**.
   - `--coverage` (from `probe_assays.py --coverage-out`) feeds per-assay literature volume
     (`hit_count`); without it, landscape reference counts are used.
2. **Calibrate (your job):** read `flow.json` (+ Phase-1 snippets). For each assay you MAY shift
   `difficulty` by one band and MUST write a one-line `difficulty_reason` grounded in the literature
   (reagent / cell-line / structure needs; how often the assay has been reported *on this target*).
   Refine `why` where a target-specific phrasing is clearer. Save back.
3. **Render:** `$P scripts/render_flow.py --flow <wd>/flow.json --out <wd>/flow_scheme.html`; link it.
4. **Report to the user:** the three stages, the **core** (key) assays per stage, the difficulty mix,
   and which assays are gaps vs already reported. Cross-check the highest-difficulty gaps against
   Phase-2's highest-value next step.

### Optional — dependency graph / critical path (advanced)

For sequencing / rate-limiting analysis, build the prerequisite DAG instead of (or alongside) the flow:
```
$P scripts/build_graph.py --scope subset --plan <wd>/plan.json [--cards <wd>/cards.json] --out <wd>/graph.json
$P scripts/render_graph.py --graph <wd>/graph.json --out <wd>/dependency_graph.html
```
`--scope full` maps the whole 125-method library (`--plan` highlights the active subset); with
`--cards`, nodes are marked `done` / `ready` / `blocked` and the critical path + duration are computed.

With `--cards`, resource nodes (protein / cell line / structure) are auto-satisfied from
landscape evidence (a structure card satisfies "Assay-ready structure"; a Protein-level wet
assay satisfies "Recombinant protein production"; a Cell-level assay satisfies the cell line),
so downstream nodes are `ready` rather than falsely `blocked`. Such nodes are flagged
`auto_satisfied`. "Tool compound / probe" is not inferred and stays manual.

## Phase 4 — Cross-Validation Selection (Environment 4)

A focused flow chart that picks **two orthogonal (mutually-validating) assays per validation domain**
and **recommends a species per in-vivo arm**, each with a rationale and explicit exclusions. Unlike
the flow scheme (which lists everything), this is a curated, judgment-driven shortlist.

1. **Cross-species identity (real data):**
   ```
   $P scripts/fetch_orthologs.py --target <wd>/target.json --out <wd>/species.json
   ```
   Fetches orthologs (mouse/rat/dog/monkey) from UniProt and computes % identity to human
   (Biopython global alignment) — the evidence behind species recommendations.
2. **Candidate pool:**
   ```
   $P scripts/build_validation.py --target <wd>/target.json [--cards <wd>/cards.json] \
        --species <wd>/species.json --out <wd>/validation_candidates.json
   ```
   Aggregates, per domain (Biophysics / functional activity / cellular / structure-MOA) and per
   in-vivo arm (PK / Efficacy / Toxicity), the assay_db candidates with cost / wet-dry / done.
3. **Select (your job — the core step):** first fix the compound's **mechanism/binding site**, because
   it flips which assays are appropriate — an orthosteric/active-site (or transport-pore) inhibitor
   binds a defined pocket, so thermal-shift methods (nanoDSF/TSA) DO work and interface-competition
   assays are irrelevant; a PPI/interface disruptor is the opposite (flat interface → thermal-shift
   insensitive; interface-competition is the primary readout). Do not assume "PPI" just because the
   biology involves a protein–protein complex — confirm with the user/intake what the molecule binds.
   Then read the candidate pool + Phase-1 landscape (membrane/oligomer? endolysosomal?) + identities.
   Write `<wd>/validation.json`: for each domain choose **2 orthogonal** assays with `principle` /
   `why` / `cost`, a `cross_validation` note (why the pair is orthogonal), and `excluded` items with
   reasons (e.g. "membrane protein → SPR solid-phase immobilization distorts → use solution MST";
   "out of scope: interface-competition, since this is a transport inhibitor not a PPI disruptor").
   For each in-vivo arm pick a species justified by identity + disease-model availability + cost.
   Include `species_identity`.
4. **Render:** `$P scripts/render_validation.py --validation <wd>/validation.json --out <wd>/validation.html`; link it.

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

## Scope

**In scope:** (Phase 1) Europe PMC / PubMed full text, local PDFs, GitHub tool resolution;
(Phase 2) modality-aware stage-based recommendation + development roadmap with gap analysis;
(Phase 3) staged Hit→Lead→PCC development flow scheme with per-assay rationale + literature-grounded
development difficulty (prerequisite dependency-graph / critical-path view is optional);
(Phase 4) cross-validation selection — two orthogonal assays per domain + identity-backed in-vivo
species recommendations, with rationale and exclusions. **Out of scope** (later environments): patents, SOP generation, antibody/peptide profiles, quantitative
cost/resource-leveling and probabilistic timelines. If the user asks for those, say they are planned
for a later version.
