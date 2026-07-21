# Design — Phase 3 as a staged Flow Scheme (why + development difficulty)

_Date: 2026-07-21_

## Goal

Replace Phase 3's dependency-graph HTML with a **staged flow scheme** that reads like a
drug-discovery flow chart (modeled on the user's TMEM175 example): organized as
**Hit → Lead → PCC**, and for every assay showing (a) *why it is needed*, and
(b) its *development difficulty* grounded in the literature landscape.

Decisions locked with the user:
- Flow scheme **replaces** the dependency graph as the default Phase-3 output.
- Difficulty is **hybrid**: a deterministic script baseline, then Claude calibration
  against Phase-1 literature snippets.
- Difficulty is a **3-level** scale (Low / Medium / High).

## Stage folding (system 5 → flow 3)

| Flow stage | Merged from |
|---|---|
| Hit  | Hit Identification + Hit Validation |
| Lead | MOA Validation + Lead Optimization |
| PCC  | PCC |

Each flow stage carries a one-line purpose (joined from the source stages' rationales).
Assays are mapped by their plan stage; duplicates within a flow stage are merged by method
name (core priority wins).

## Data model — `flow.json`

```json
{
  "target": "...", "profile": "...", "profile_label": "...", "landscape_used": true,
  "stages": [
    {"group": "Hit", "source_stages": ["Hit Identification","Hit Validation"],
     "rationale": "...",
     "assays": [
       {"method": "...", "category": "...", "wet_dry": "wet|dry", "is_core": true,
        "done": true, "lit_count": 12,
        "why": "assay-level reason (assay_db.question, Claude-refinable)",
        "difficulty": "Low|Medium|High", "difficulty_score": 3,
        "difficulty_reason": "", "prerequisites": ["..."]}
     ]}
  ],
  "difficulty_counts": {"Low": 0, "Medium": 0, "High": 0}
}
```

## Difficulty scoring (deterministic baseline → Claude calibration)

Baseline score per assay, from `assay_db` attributes + landscape:

- Intrinsic effort: `cost` (low/med/high → 0/1/2) + `throughput` (high/med/low → 0/1/2)
  + `timescale` (hours/days → 0, weeks → 1, months → 2).
- Enabling-resource gate (from `prerequisites`): needs cell line (`Cell line / HiBiT knock-in`)
  **+2**; needs in vivo (`In Vivo PK`) **+2**; needs structure / recombinant protein / tool
  compound **+1** each.
- Literature adjustment: reported for this target (`done`) **−1**; well-reported
  (`lit_count` ≥ threshold, default: coverage hit_count ≥ 20 or ≥ 3 refs) an extra **−1**;
  never reported → no reduction (relatively harder to stand up).
- Clamp at 0. Band: `≤2 Low`, `3–5 Medium`, `≥6 High` (thresholds are named constants).

**Claude calibration** (SKILL.md step): read Phase-1 snippets, may shift one band and write a
one-line `difficulty_reason` (e.g. "needs M393T knock-in line; only single-digit reports → High";
"SPR mature on this target, many reports → Low"). Also refine `why` per target where useful.

## Script pipeline (Phase 3)

- New `build_flow.py --plan plan.json [--cards cards.json] [--coverage coverage.json] --out flow.json`
  — fold stages, compute baseline difficulty, merge landscape done + literature counts.
- Claude calibrates `flow.json` (difficulty / difficulty_reason / why).
- New `render_flow.py` + `assets/flow_template.html` → self-contained `flow_scheme.html`
  (no CDN, inline CSS reusing the house style: green left-border stage headers, wet/dry
  accents, done/gap colors; adds difficulty badges Low=green / Medium=amber / High=red and a
  green highlight box for core assays, mirroring the example's "Green Boxes").
- `probe_assays.py` gains optional `--coverage-out coverage.json` so the per-assay
  `hit_count` (a literature-volume signal) is persistable for difficulty scoring.

## Dependency graph disposition

`build_graph.py` / `render_graph.py` and their tests are **kept** (critical-path/duration
analysis still has value), but they become an *optional* advanced analysis. SKILL.md Phase 3
is rewritten so the flow scheme is the default deliverable.

## Tests & evals

- New `tests/test_build_flow.py`: 5→3 folding (Hit group draws from both Hit stages);
  difficulty banding on known attribute sets; landscape `done` reduces score and marks done;
  core flag preserved; `difficulty_counts` sums to the assay total.
- Update `evals.json` phase3 section: assert flow-scheme outcomes (3 stages; every assay has a
  Low/Medium/High difficulty; Hit stage contains methods from both Hit Identification and Hit
  Validation; core assays highlighted) instead of dependency-graph assertions.
- Full `pytest` stays green.

## Validation

1. `pytest tests/ -q` fully green.
2. NEK7 end-to-end: `build_flow` from `plan_inhibitor.json` (+ cards) → 3 stages with
   difficulty distribution; render `flow_scheme.html`; open-check structure.

## Risks

- Difficulty thresholds are heuristic; keep them as named constants so calibration is easy,
  and always surface `difficulty_reason` so the reasoning is transparent (never a bare badge).
- Merging duplicate assays across the two source stages must not drop the core flag.
