# Design — Full-ontology assay_db + alias-normalized done/gap matching

_Date: 2026-07-21_

## Goal

Two focused improvements to the `assay-development` skill:

1. **Extend `assay_db.json` from 50 → 122 methods** so it covers the *entire* ontology.
   This makes `build_graph.py --scope full` a complete map of the method library (today
   it silently drops the 72 methods that have no `assay_db` entry).
2. **Alias-normalize done/gap matching** so a Phase-1 landscape card that uses any known
   synonym (e.g. "SPR", "Biacore") is correctly credited against the canonical method
   ("Surface Plasmon Resonance") in Phase-2 recommendation and Phase-3 graph status.
   Today matching is exact-lowercase string equality and only works because Claude happens
   to extract canonical names.

## Non-goals

- Landscape → resource-node satisfaction inference (separate STATUS item).
- New modality profiles, patents, SOP generation.
- Changing the ontology (the 122 canonicals + aliases are the source of truth as-is).

## Current state (verified)

- `data/ontology.json` — 122 entries, each `{canonical, aliases[], category, level}`.
- `data/assay_db.json` — 50 entries keyed by canonical, each with 12 fields:
  `wet_dry, category, level, measures, question, sample, throughput, cost, timescale,
  prerequisites, typical_readout, default_stages`.
- **All 50 assay_db keys are valid ontology canonicals (0 orphans).** So extension =
  add the 72 missing canonicals; the key space stays unified.
- `resources.json` — 4 root resource nodes: `Recombinant protein production`,
  `Cell line / HiBiT knock-in`, `Assay-ready structure`, `Tool compound / probe`.
- `build_graph.py` builds nodes from `assay_db` keys + resources; edges from `prerequisites`.
- Enum constraints enforced by `tests/test_assay_db.py::test_db_entries_valid`:
  `wet_dry ∈ {wet,dry}`, `throughput/cost ∈ {low,medium,high}`,
  `timescale ∈ {hours,days,weeks,months}`, `default_stages ⊆ the 5 stages`.

## Work item 1 — assay_db extension (50 → 122)

Author the 72 missing canonicals directly in `data/assay_db.json`, each with the full
12-field schema. Rules:

- `category` / `level` copied verbatim from the ontology entry (keeps them consistent).
- `measures` / `question` / `sample` / `typical_readout` — authored from domain knowledge,
  matching the terse style of the existing 50.
- Enum fields chosen per method so `test_db_entries_valid` passes automatically.
- `default_stages` assigned per method (see stage conventions below).

### Prerequisite enrichment (whole graph)

The user chose to enrich the whole graph, so `prerequisites` are revised across all 122
methods (new + existing) to give realistic, mostly cross-stage chains wired to the 4 root
resource nodes. Consistent wiring rules:

- **Protein-level wet assays** (Biophysics / Biochemistry / Structure / Degrader-Protein)
  → require `Recombinant protein production`.
- **Cell-level wet assays** (Cell-Functional / Cell-Mechanistic / Omics / Degrader-Cell)
  → require `Cell line / HiBiT knock-in`.
- **Structure-based compute** (Docking / MD / Free Energy / structure-based generative)
  → require `Assay-ready structure`.
- **Structure-prediction & de-novo protein-design tools** (AlphaFold, RoseTTAFold, ESM,
  RFdiffusion, …) → roots (no prerequisite); they *produce* structure.
- **Probe-dependent assays** (Fluorescence Polarization, Target-E3 Proximity, TR-FRET
  displacement, radioligand, NanoBRET) → also require `Tool compound / probe`.
- **In vivo assays** (PD / Efficacy / Safety at Animal level, Tissue Distribution,
  Brain Penetration) → depend on `In Vivo PK` (cross-stage into PCC), which itself depends
  on `Microsomal Stability`.
- Method-to-method chains where scientifically natural (e.g. `Enhanced Sampling MD` ←
  `Molecular Dynamics`; `MM/GBSA` ← `Molecular Dynamics`; `Ubiquitination Assay` ←
  `Ternary Complex Assay`; `ATP Competition` ← `Kinase Assay`).

### Stage conventions (default_stages)

- Structure prediction / pocket / docking / virtual screening / generative → Hit Identification
- Biophysics / biochemistry binding & functional → Hit Validation (some also Hit Identification)
- Structure determination / HDX / CETSA / mutagenesis / MD → MOA Validation
- ADME/DMPK / selectivity / FEP / QSAR → Lead Optimization
- In vivo PK/PD/efficacy/safety → PCC

### Test-preservation constraint

`test_build_graph.py::test_subset_scope` asserts the FEP subset closure is **exactly**
`{Free Energy Perturbation, X-ray Crystallography, Recombinant protein production}`.
To avoid a spurious test churn, enrichment **keeps the prerequisites of those three nodes
unchanged** (`FEP ← X-ray Crystallography ← Recombinant protein production`, resource is a
root). If a genuinely better wiring forces a change, the test's expected set is updated in
the same commit with a note — never silently.

### New coverage-guard test

Add `test_db_covers_full_ontology` to `tests/test_assay_db.py`: assert every ontology
canonical has an `assay_db` entry. This turns "full-scope graph is complete" into an
enforced invariant.

## Work item 2 — alias-normalized done/gap matching

Add a resolver to `scripts/playbook_common.py`:

```python
def build_alias_index(ontology=None) -> dict[str, str]:
    # lowercased alias/canonical -> canonical.
    # aliases that map to >1 canonical are AMBIGUOUS: dropped from the index.

def canonicalize(name, alias_index) -> str | None:
    # exact canonical (lowercased) first, then alias; else None.
```

- **Alias source:** the ontology's existing `aliases[]` plus each `canonical` itself.
  Regex-style aliases (e.g. `"\\bTSA\\b"`, `"FEP\\+?"`) are normalized to a plain literal
  for the lookup key (strip `\b`, `\+?`, etc.); if a literal can't be derived, that alias
  is skipped (the canonical is still indexed by its own name).
- **Ambiguity guard:** if two canonicals claim the same alias literal, that literal is
  excluded from the index (and logged), so it never silently resolves to the wrong method.
- **No-regression fallback:** callers first try `canonicalize`; if it returns `None`, they
  fall back to today's raw-lowercase compare, so anything that matches now keeps matching.

### Consumers

- `recommend.py::landscape_methods` — resolve each card's `method`/`tool_name` to canonical
  before adding to the done-set; compare playbook methods (already canonical) against it.
- `build_graph.py::_done_set` — same normalization so graph node status (done/ready/blocked)
  credits synonym-named cards.

### Tests

`tests/test_common_core.py` (or a new `test_alias.py`):
- `SPR` → `Surface Plasmon Resonance`; `Biacore` → same.
- `surface plasmon resonance` (canonical, any case) → itself.
- unknown string → `None` (falls back to raw compare).
- an alias deliberately shared by two canonicals → excluded (returns `None`).

## Validation

1. `pytest tests/ -q` fully green (43 existing + new).
2. Re-run NEK7 end-to-end at **`--scope full`**: confirm all 122 methods appear as nodes,
   the DAG has no cycle, and the critical path / durations are sane.
3. Spot-check that NEK7 inhibitor plan still credits SPR/Kinase/Cryo-EM as done, and that a
   synonym (inject "SPR" into a test card) now resolves.

## Risks

- Enrichment changes existing NEK7 subset-graph outputs and critical-path durations
  (expected; chains get deeper). Regenerate `runs/NEK7/` artifacts and eyeball.
- A cycle could be introduced by a bad prerequisite edge; `build_graph.topo_order` raises on
  cycles, and the NEK7 full-scope run will catch it.
