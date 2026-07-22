# assay-development skill — Status & Roadmap

_Last updated: 2026-07-22_

A Claude Code skill that turns a protein target into an evidence-backed, modality-aware
drug-discovery playbook. Built in five environments (phases), each with its own spec, plan,
and a passing test suite. House style follows `cadd-target-assessment`: deterministic Python
scripts produce reproducible JSON hard data; Claude does the semantic judgment; outputs are
self-contained HTML reports.

- **Location:** this repository (`assay_development/`)
- **Env:** a Python env with biopython, lxml, pymupdf, pytest — set `$PY` to its interpreter (or activate it and use `python`)
- **State:** 20 scripts, 5 data/ontology files, **91 tests passing**, 35 commits, git-tracked (runtime artifacts under `runs/` are gitignored)

---

## What is done

### Phase 1 — Literature mining → experimental landscape (Env 1)
Given a target, mine Europe PMC / PubMed full text + local PDFs + GitHub, and extract the
"what has been reported" landscape.
- `expand_target.py` — target → UniProt/gene synonyms → query (NCBI + UniProt).
- `search_lit.py` — Europe PMC search (OA filter), logs `found N / kept M`.
- `probe_assays.py` — **assay-coverage recall booster**: one targeted OA search per ontology
  assay, merges assay-diverse papers + prints a per-assay coverage table.
- `fetch_fulltext.py` — OA full-text XML → sectioned corpus; `ingest_pdf.py` — local PDFs → same schema.
- `narrow_methods.py` — ontology dictionary match → context snippets + GitHub URLs.
- `mine_github.py` — repo metadata (license/language/stars/README) for detected tools.
- Claude extracts `cards.json` (experiment + tool cards) → `render_report.py` → `landscape.html`.

### Phase 2 — Modality-aware stage recommendation (Env 2)
Given modality + mechanism (+ optional Phase-1 landscape), recommend stage-by-stage assays/compute
and flag gaps.
- `data/assay_db.json` — **125-method** knowledge base, full ontology coverage (wet_dry, measures,
  question, sample, throughput, cost, timescale, prerequisites, readout, default_stages).
- `data/playbook.json` — **6 profiles × 5 stages** (inhibitor / activator / allosteric / degrader /
  covalent / _default), core + supporting + rationale.
- `recommend.py` — profile resolution + playbook expansion + done/gap vs landscape → `plan.json`;
  `render_plan.py` → `development_plan.html`.

### Phase 3 — Development flow scheme (Env 3)
Fold the Phase-2 plan into a staged **Hit → Lead → PCC** flow scheme: per stage, the assays to run,
*why* each is needed, and a *development difficulty* grounded in the literature.
- `build_flow.py` — folds 5 system stages → 3 (Hit/Lead/PCC), computes a deterministic difficulty
  baseline (cost/throughput/timescale + enabling-resource gates − literature signal → Low/Med/High),
  merges landscape done + literature counts. Claude calibrates difficulty/reason. `render_flow.py`
  + `assets/flow_template.html` → self-contained `flow_scheme.html` (difficulty badges, core highlight).
- `probe_assays.py --coverage-out` persists the per-assay `hit_count` as a literature-volume signal.
- **Optional advanced view** — `build_graph.py` / `render_graph.py`: prerequisite DAG + topo sort +
  cycle detection + duration critical path + done/ready/blocked frontier; `dependency_graph.html`.
  Backed by `data/resources.json` (4 enabling/resource nodes wired into `assay_db` prerequisites).

### Phase 4 — Cross-validation selection (Env 4)
A curated flow chart: **2 orthogonal assays per validation domain** (Biophysics / functional activity
/ cellular / structure-MOA) + **identity-backed in-vivo species** (PK / Efficacy / Toxicity), each with
rationale and explicit exclusions.
- `fetch_orthologs.py` — UniProt orthologs (mouse/rat/dog/monkey) + Biopython % identity to human.
- `build_validation.py` — per-domain candidate pool from `assay_db` (+ landscape done). Claude picks
  the orthogonal pairs and species with reasons. `render_validation.py` + `assets/validation_template.html`
  → self-contained `validation.html` (side-by-side pair cards, cross-validation note, greyed exclusions,
  identity bars).

### Ontology (shared foundation)
`data/ontology.json` — **125 methods** across Biophysics, Biochemistry, Structure, Cell (functional /
mechanistic), Omics, ADME/DMPK, PK/PD/Efficacy/Safety, Degrader assays, and computational categories
(structure prediction, protein design, docking, MD, free energy, generative chemistry).

### Validated end-to-end on NEK7
Ran all three phases; produced 5 reports in `runs/NEK7/` and a degrader-vs-inhibitor comparison
(8 degrader-only assays, 14 inhibitor-only incl. the whole docking/MD/FEP compute chain, 17 shared).

---

## What it can do (capabilities)

1. **Survey a target's experimental landscape** from live literature — which wet-lab assays and
   computational tools have been reported, with sources, full-text-backed vs abstract-only.
2. **Answer "has assay X been done on target Y?"** via the coverage probe (approximate co-occurrence
   counts across Europe PMC), across 125 method types.
3. **Recommend a stage-by-stage development plan** conditioned on modality + mechanism, with gap
   analysis against what's already reported, and a highest-value next step.
4. **Compare strategies** (e.g. molecular glue vs inhibitor) — which assays/compute differ.
5. **Stage the development flow** — a Hit→Lead→PCC flow scheme with, per assay, *why* it's needed and
   a literature-grounded *development difficulty* (Low/Med/High); optional dependency DAG for
   critical-path / sequencing analysis.
6. **Ingest paywalled papers** the user already has (local PDF path).
7. Everything reproducible (scripts → JSON) and self-contained (HTML reports, no CDN).

---

## What to optimize next (details)

### Done (2026-07-22)
- **✅ Phase 5 — development workflow chart** — `build_workflow.py` folds plan/validation/flow into
  a fixed 4-stage Hit ID→Hit to Lead→Lead Optimization→Candidate Selection→PCC scaffold (built-in
  ADMET/Tox rows, `⟨specify …⟩` cell/model placeholders); Claude fills cells/models/notes;
  `render_workflow.py` emits a self-contained HTML chart + an editable Markdown source
  (`assets/workflow_template.html`).
- **✅ Coverage-count precision** — probe now scopes the assay phrase to the Methods section
  (`--section methods`, default) for the primary `hit_count`, keeps the anywhere count as
  `hit_count_any`, and attaches a Methods evidence snippet per assay; Claude confirms each
  (`confirmed` true/false/uncertain) and `build_flow` trusts only confirmed assays.
- **✅ Landscape-inferred resource availability** — `resources.json` `satisfied_by` +
  `build_graph.satisfied_resources` mark protein/cell/structure resource nodes done from
  landscape evidence (`auto_satisfied`), so downstream nodes are `ready` not falsely `blocked`.

### Done (2026-07-21)
- **✅ assay_db now covers the full ontology** — extended 50 → **125 methods**; `test_db_covers_full_ontology`
  guards 100% coverage, so `--scope full` maps the whole library (126 nodes / 103 edges, no cycle).
- **✅ Prerequisite graph enriched** — cell-branch assays wired to the cell-line resource, structure-based
  compute to the structure resource, in-vivo assays cross-stage onto `In Vivo PK`; deeper critical paths.
- **✅ Alias-normalized done/gap matching** — `playbook_common.canonicalize()` resolves any ontology
  synonym (SPR/Biacore → Surface Plasmon Resonance) before comparison in `recommend.py` and
  `build_graph.py`; canonical wins over aliases, ambiguous aliases dropped, raw fallback preserved.
  Fixes silent gap mislabeling when a landscape card used a synonym.

### Correctness / modeling
- **Phase-1 stage classification is heuristic** (category→stage map). The authoritative stage is the
  Phase-2 profile playbook; consider dropping/soft-labeling stage on landscape cards to avoid confusion.
- **Extraction conditions are sparse**: landscape cards currently record method + count but not
  conditions/readouts (to avoid fabrication from short snippets). A focused per-hit extraction pass
  could fill conditions/readout faithfully.

### Scope / features (deferred)
- **Modalities**: add antibody / peptide / RNA profiles (v1 covers small-molecule + degrader).
- **Patents** (Google Patents / WIPO / USPTO / CNIPA) — deferred in Env 1.
- **SOP generator** (workflow V3) — turn a chosen plan into protocol drafts.
- **Quantitative planning**: cost/resource-leveling, parallel-track scheduling with capacity limits,
  probabilistic timelines (Env 3 currently gives a single deterministic critical-path duration).
- **Knowledge-graph persistence**: currently the DAG is rebuilt per run; a persisted, queryable graph
  (workflow M6) would enable cross-target reuse.

### Engineering / robustness
- **Network resilience**: Europe PMC / NCBI / GitHub are hit live; add on-disk caching so re-runs are
  instant and offline-friendly.
- **GitHub rate limit**: unauthenticated is 60 req/h; document/setting `GITHUB_TOKEN` for larger runs.
- **Report polish**: landscape stage grouping, per-category filters, and a combined one-page
  target dossier merging all three phases.
- **No CI**: tests run manually via `pytest tests/ -q`; a pre-commit/CI hook would catch regressions.

---

## Repo map

```
assay_development/
├── SKILL.md                     # entrypoint: Phase 1/2/3 workflow for Claude
├── STATUS.md                    # this file
├── workflow.md                  # original vision (V1–V4)
├── data/
│   ├── ontology.json            # 125 methods (matcher vocab)
│   ├── assay_db.json            # 125 methods (rich attributes, full ontology coverage)
│   ├── playbook.json            # 6 profiles × 5 stages
│   └── resources.json           # 4 enabling/resource nodes
├── scripts/                     # 20 scripts (see phases above); playbook_common.py = shared lib
├── assets/                      # report / plan / graph / flow / workflow templates (.html)
├── tests/                       # 91 pytest tests + fixtures
├── evals/evals.json             # trigger + end-to-end evals (all 3 phases)
├── docs/superpowers/specs/      # 3 design docs (one per environment)
├── docs/superpowers/plans/      # 3 implementation plans
└── runs/NEK7/                   # example end-to-end output (gitignored)
```

## How to run (quick reference)

```
P="${PY:-python}"
WD=runs/<TARGET>
# Phase 1
$P scripts/expand_target.py --query <TARGET> --out $WD/target.json
$P scripts/search_lit.py --target $WD/target.json --retmax 25 --oa-only --out $WD/search.json
$P scripts/probe_assays.py --target $WD/target.json --search $WD/search.json --per-term 1
$P scripts/fetch_fulltext.py --search $WD/search.json --workdir $WD --limit 70
$P scripts/narrow_methods.py --workdir $WD
$P scripts/mine_github.py --snippets-dir $WD/snippets --out $WD/tools_raw.json
#   → Claude reads snippets → cards.json → $P scripts/render_report.py --cards $WD/cards.json --target $WD/target.json --out $WD/landscape.html
# Phase 2
$P scripts/recommend.py --modality <m> --mechanism <x> --cards $WD/cards.json --target $WD/target.json --out $WD/plan.json
$P scripts/render_plan.py --plan $WD/plan.json --out $WD/development_plan.html
# Phase 3 — flow scheme (default)
$P scripts/build_flow.py --plan $WD/plan.json --cards $WD/cards.json --out $WD/flow.json
#   → Claude calibrates difficulty/why → $P scripts/render_flow.py --flow $WD/flow.json --out $WD/flow_scheme.html
# Phase 3 — dependency graph (optional advanced)
$P scripts/build_graph.py --scope subset --plan $WD/plan.json --cards $WD/cards.json --out $WD/graph.json
$P scripts/render_graph.py --graph $WD/graph.json --out $WD/dependency_graph.html
```
