# Design — `assay-development` skill, Environment 2: Assay Ontology DB + Stage-Based Recommendation Engine

- **Date:** 2026-07-17
- **Skill:** `assay-development` (same skill; Environment 2)
- **Location:** `/data/jinxin.liu/skills/assay_development/`
- **Status:** Approved (design), pending implementation plan
- **Validation target:** NEK7
- **Depends on:** Environment 1 (literature mining → `cards.json` landscape) — *optional* input

---

## 1. Context & Goal

Environment 1 answers *"what has been reported for this target"* (the experimental landscape).
Environment 2 answers *"what should be done next, by stage"* — the wet/dry assay knowledge base
(workflow M4/M5) plus a stage-based recommendation engine (workflow M7) and development planner
(workflow M8). It produces a target- and modality-specific development roadmap with gap analysis
(workflow "Final Output" Sections 2, 4, 5).

### Design decisions locked during brainstorming

1. **Hybrid knowledge encoding** — a static, editable playbook + assay DB drives deterministic
   recommendations via a script; Claude adds target-specific prioritization and rationale.
   (Same script-deterministic / Claude-judgment split as Environment 1.)
2. **Modality + mechanism aware** — recommendations are conditioned on a resolved *profile*
   (inhibitor / activator / allosteric / degrader / covalent / default), because a degrader,
   an inhibitor, and an activator need very different assays.
3. **Optional dependency on Environment 1** — if `cards.json` is present, the engine does a
   reported-vs-recommended gap analysis; without it, it emits the canonical playbook only.
4. **New "development plan" deliverable** — a self-contained `development_plan.html` roadmap plus
   a structured `plan.json`, complementing (not replacing) Environment 1's `landscape.html`.

---

## 2. Architecture

House style unchanged: scripts produce deterministic JSON; Claude adds judgment; `data/` holds the
knowledge base; `assets/` holds the report template; `tests/` covers pure logic.

### Data layer (the "assay ontology database")

| File | Role |
|---|---|
| `data/ontology.json` (existing, 113 terms) | Matching vocabulary for Environment 1 — **unchanged** |
| `data/assay_db.json` (new) | Rich per-method attributes, keyed by `canonical` |
| `data/playbook.json` (new) | Profile × stage → recommended methods (core + supporting) with rationale |

**`assay_db.json`** — one object per method, keyed by the ontology `canonical` name:

```json
{
  "Surface Plasmon Resonance": {
    "wet_dry": "wet",
    "category": "Biophysics",
    "level": "Protein",
    "measures": "Real-time label-free binding kinetics (ka/kd) and affinity",
    "question": "Does the compound bind the target directly, and how tightly/fast?",
    "sample": "Purified protein + immobilization",
    "throughput": "medium",
    "cost": "medium",
    "timescale": "days",
    "prerequisites": ["Recombinant protein production"],
    "typical_readout": "KD, kon, koff",
    "default_stages": ["Hit Validation"]
  }
}
```

Field vocabularies (keep values from these sets so the report can style them):
- `wet_dry`: `wet` | `dry`
- `throughput`: `low` | `medium` | `high`
- `cost`: `low` | `medium` | `high`
- `timescale`: `hours` | `days` | `weeks` | `months`

Coverage: `assay_db.json` covers every canonical referenced by `playbook.json` plus the core
landscape methods; it may grow to cover all 113 ontology canonicals over time. A consistency test
(below) guarantees no dangling references.

**`playbook.json`** — profile-conditioned stage recommendations:

```json
{
  "profiles": {
    "inhibitor": {
      "label": "Small-molecule inhibitor (orthosteric / ATP-competitive)",
      "stages": {
        "Hit Identification": {
          "core": ["Virtual Screening", "AutoDock Vina", "Kinase Assay"],
          "supporting": ["DiffDock", "Pocket Detection"],
          "rationale": "Find chemical starting points and confirm biochemical inhibition."
        },
        "Hit Validation": {"core": ["Surface Plasmon Resonance", "..."], "supporting": ["..."], "rationale": "..."}
      }
    },
    "activator": { "...": "..." },
    "allosteric": { "...": "..." },
    "degrader": { "...": "..." },
    "covalent": { "...": "..." },
    "_default": { "...": "..." }
  }
}
```

Stages (canonical order): `Hit Identification → Hit Validation → MOA Validation → Lead Optimization → PCC`.

### Profiles covered in v1

`inhibitor` (orthosteric / ATP-competitive), `activator` (agonist / activator), `allosteric`
(PAM/NAM / allosteric modulator), `degrader` (molecular glue / PROTAC — ternary complex,
ubiquitination, HiBiT degradation, DC50/Dmax), `covalent` (covalent inhibitor), `_default`
(generic small molecule). **Out of scope v1:** antibody / biologics / peptide modalities.

### Scripts

| Script | Responsibility |
|---|---|
| `scripts/recommend.py` | Engine: profile resolution + playbook + assay_db + optional landscape → `plan.json` |
| `scripts/render_plan.py` | `plan.json` (+ template) → self-contained `development_plan.html` |

### Pipeline

| # | Owner | Action | In → Out |
|---|---|---|---|
| 1 | `recommend.py` | Resolve `--modality`/`--mechanism` → profile; for each stage pull core+supporting methods; enrich from `assay_db`; if `--cards` given, mark `done` (method appears in landscape) and compute `gap` | args (+ `cards.json`, `target.json`) → `plan.json` |
| 2 | **Claude** | Read `plan.json` + landscape → set target-specific `priority`, write per-stage `rationale`, pick "highest-value next step" | `plan.json` → `plan.json` (enriched) |
| 3 | `render_plan.py` | Render roadmap (5 stages × wet/dry), done ✓ / gap ⚠, gap summary | `plan.json` → `development_plan.html` |

**Profile resolution** (`recommend.py`): map free-text `--mechanism` (inhibitor/activator/
degrader/…) and `--modality` (small molecule / glue / PROTAC / …) to a profile key; fall back to
`_default` when unrecognized (and log the fallback to stderr — no silent default).

**`done` matching**: a recommended method is `done` if its canonical appears among the landscape's
experiment/tool cards (match by canonical, case-insensitive). `gap` = recommended core/supporting
methods that are not `done`.

---

## 3. Data schemas

### `plan.json` (recommend.py writes; Claude enriches)

```json
{
  "target": "NEK7",
  "profile": "degrader",
  "profile_label": "Molecular glue / PROTAC degrader",
  "landscape_used": true,
  "stages": [
    {
      "stage": "Hit Validation",
      "recommended": [
        {"method": "Ternary Complex Assay", "wet_dry": "wet", "priority": "core",
         "question": "Does the glue induce a target–E3 ternary complex?",
         "done": false, "refs": []}
      ],
      "gaps": ["Ternary Complex Assay", "..."]
    }
  ],
  "gap_summary": {"total_recommended": 0, "done": 0, "gaps": 0, "highest_value_next": ""}
}
```

`priority` (`core`|`supporting`) starts from the playbook and may be refined by Claude.
`highest_value_next` and per-stage `rationale` are Claude-authored.

---

## 4. SKILL.md addition

Append a **"Phase 2 — Recommendation & Roadmap"** section:

1. Intake profile: confirm modality + mechanism (reuse Phase-1 intake if already known).
2. `recommend.py --modality <m> --mechanism <x> [--cards <wd>/cards.json] [--target <wd>/target.json] --out <wd>/plan.json`
3. Claude enrichment: read `plan.json` (+ landscape), set priorities, write rationale + highest-value next step, save back.
4. `render_plan.py --plan <wd>/plan.json --out <wd>/development_plan.html`
5. Report to user: per-stage recommended vs done vs gap, and the single highest-value next experiment.

---

## 5. Testing (pure logic gets pytest; end-to-end is the acceptance)

- `tests/test_assay_db.py`:
  - every `canonical` referenced by `playbook.json` exists in `ontology.json`;
  - every `assay_db.json` key exists in `ontology.json`;
  - every method referenced by `playbook.json` has an `assay_db.json` entry;
  - each `assay_db` entry has required fields with values from the allowed vocabularies.
- `tests/test_recommend.py` (fixtures, no network):
  - profile resolution maps mechanism/modality → correct profile, unknown → `_default`;
  - `done`/`gap` classification correct given a fixture `cards.json`;
  - switching profile changes the recommended set;
  - no-landscape mode yields all `done:false` and full gaps.
- End-to-end on NEK7:
  - `degrader` profile → ternary-complex / ubiquitination / HiBiT recommended and flagged as
    **gaps** (not in Env 1 landscape);
  - `inhibitor` profile → SPR / Kinase Assay / Cryo-EM flagged **done** (present in Env 1 landscape);
  - `development_plan.html` renders 5 stages × wet/dry with done/gap markers.

---

## 6. Out of scope for v1 (later environments)

Knowledge-graph construction (Env 3), antibody/biologic/peptide profiles, SOP generation, patents,
quantitative cost/timeline modeling, automated experiment scheduling.

---

## 6a. Ontology additions required by the new profiles

Some methods the profiles must recommend are not yet in `ontology.json` (which was built for the
literature-landscape vocabulary). Since the consistency test requires every playbook canonical to
exist in `ontology.json`, implementation must first **add these modality-specific methods** to
`ontology.json` (with matcher aliases) *and* `assay_db.json`:

- **Degrader**: Ternary Complex Assay (TR-FRET/AlphaLISA ternary), Ubiquitination Assay,
  Cellular Degradation (HiBiT / immunoblot, DC50/Dmax), E3 Ligase Binding (CRBN/VHL), Proximity
  (NanoBRET target–E3).
- **Activator / allosteric**: Functional Activation Assay (agonist EC50), Allosteric Modulation
  Assay (PAM/NAM shift).
- **Covalent**: Covalent Occupancy (intact-protein MS / labeling), kinact/Ki determination.

Adding these to `ontology.json` also improves Environment 1 recall for degrader/activator programs,
so it is a shared benefit. This is the first implementation step.

## 7. Incremental build order (implementation will follow this)

1. Add modality-specific methods (§6a) to `ontology.json` (+ matcher-coverage test).
2. `data/assay_db.json` (seed: all playbook-referenced + core landscape methods) + consistency test.
3. `data/playbook.json` (6 profiles × 5 stages) + consistency test.
4. `recommend.py` profile resolution + playbook expansion (no landscape) + tests.
5. `recommend.py` landscape gap analysis (`--cards`) + tests.
6. `assets/plan_template.html` + `render_plan.py` + fixture render check.
7. SKILL.md Phase 2 section.
8. End-to-end NEK7 (degrader + inhibitor profiles) + acceptance.
