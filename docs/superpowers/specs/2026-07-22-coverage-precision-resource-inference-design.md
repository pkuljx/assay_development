# Coverage-count precision + landscape-inferred resource availability

_Design doc — 2026-07-22_

Two independent improvements to the `assay-development` skill, plus an end-to-end
re-validation on NEK7 (overwriting the previous `runs/NEK7/` outputs).

## Motivation

Two known weaknesses recorded in `STATUS.md`:

1. **Coverage-count precision.** `probe_assays.py` counts target-gene AND assay-phrase
   *co-occurrence anywhere* in a paper. This over-counts: generic single-word canonicals
   (e.g. "Solubility", "Cell Proliferation") match many unrelated papers, and even specific
   phrases match papers that merely *mention* the assay in intro/discussion without running
   it on the target. The count is reported to the user as the direct answer to "which assays
   have been used for this target", so the inflation is misleading.
2. **Resource availability is not inferred from the landscape.** In the dependency graph,
   the four resource nodes (recombinant protein, cell line, assay-ready structure, tool
   compound) always start as *not done*. A target with solved structures and reported
   SPR/cellular assays still shows every resource as unavailable, marking downstream nodes
   `blocked` when they are really `ready`.

Both fixes preserve the house split: deterministic scripts produce reproducible hard data;
Claude does small, focused semantic judgment; nothing fabricates experimental detail.

Verified precondition (live Europe PMC, 2026-07-22): section-scoped search works and does
exactly what we want. `(NEK7) AND "surface plasmon resonance"` → 51 hits;
`(NEK7) AND METHODS:"surface plasmon resonance"` → 24. Generic term `Solubility`:
149 anywhere → 10 in METHODS. `assay_db` carries `category` and `level` for all 125 methods
(the fields the resource inference relies on).

---

## Part 1 — Coverage-count precision

### 1.1 Methods-section-scoped query (deterministic, `probe_assays.py`)

Per assay, issue **two** Europe PMC queries instead of one:

- **Primary — `hit_count`:** `(<target synonyms>) AND METHODS:"<phrase>"` (+ `OPEN_ACCESS:Y`,
  `IN_EPMC:Y` when OA-only). The assay phrase must appear in the Methods section ≈ "the assay
  was very likely actually run", not merely name-dropped. The articles merged into the corpus
  are taken from **this** high-precision query (`pageSize=per_term`, `resultType=core`).
- **Secondary — `hit_count_any`:** `(<target synonyms>) AND "<phrase>"` (old behaviour),
  fetched cheaply with `pageSize=1`, `resultType=idlist` — only the `hitCount` is read.
  Retained per assay as a "mentioned anywhere" signal so abstract-only evidence is not lost.

Target-term cleaning and phrase selection (`_clean_target_terms`, `_count_phrase`) are unchanged.

New CLI flag `--section {methods,any}`:
- `methods` (default): the two-query behaviour above.
- `any`: old single-query behaviour (`hit_count` = anywhere count, no `hit_count_any`,
  no evidence). Backward-compatible path for offline/unit tests.

### 1.2 Evidence capture (deterministic, `probe_assays.py`)

For each assay whose **methods** `hit_count > 0`, take the top article from the
methods-scoped result, fetch its `fullTextXML`, run the existing
`playbook_common.sections_from_jats`, isolate the Methods section, and extract the
sentence(s) containing the phrase as `evidence`:

```json
{"id": "PMC1234567", "pmid": "...", "title": "...",
 "snippet": "...SPR was performed on immobilized NEK7 using a Biacore T200..."}
```

- `--evidence-per-assay N` (default 1): how many top articles to pull evidence from.
- `--no-evidence`: skip evidence fetching entirely (tests / offline / speed).
- Zero-hit assays get no evidence fetch.
- Evidence fetch failures (network, no full text, phrase not locatable in Methods) are
  non-fatal: log to stderr, leave `evidence: []`.

### 1.3 coverage.json shape

Each assay entry becomes:

```json
{"category": "Biophysics",
 "hit_count": 24,            // methods-scoped (primary)
 "hit_count_any": 51,        // anywhere (secondary)
 "fetched": 1,
 "evidence": [{"id": "...", "pmid": "...", "title": "...", "snippet": "..."}],
 "confirmed": null,          // filled by Claude in 1.4; null until then
 "confirm_reason": ""}
```

Written by `--coverage-out` as `{"coverage": {<canonical>: {...}}}` (unchanged envelope).
`--section any` omits `hit_count_any`/`evidence` and leaves `confirmed`/`confirm_reason` absent.

### 1.4 LLM confirmation (Claude's job; SKILL.md step)

After the probe, Claude reads coverage.json and, **for each assay that has `evidence`**,
sets:
- `confirmed`: `true` (the snippet shows the assay was applied to *this target*),
  `false` (co-occurrence only — the snippet does not support it), or `"uncertain"`
  (evidence ambiguous / insufficient).
- `confirm_reason`: one line grounded in the snippet.

Assays with **methods `hit_count == 0` and no evidence** are set `confirmed: false`
(not reported on the target). Claude saves coverage.json back in place. This is added to
SKILL.md Phase-1 as an explicit step between the probe and the report, and the coverage
table reported to the user shows the `confirmed` status (not the raw count alone).

### 1.5 Downstream signal consumption (`build_flow.py`)

`_coverage_map` and `build_flow` change so the literature signal respects confirmation.
Per method `m` with coverage entry `cov`:

- `confirmed is False` → `lit_count = 0`, never well-reported (co-occurrence discarded).
- `confirmed is True` → well-reported on target (Claude verified); `lit_count = cov.hit_count`.
- `confirmed == "uncertain"` → `lit_count = cov.hit_count`, **not** well-reported
  (ambiguous evidence does not earn the difficulty discount).
- `confirmed is null` / absent (e.g. the `--section any` legacy path, or a method with only
  `ref_counts` from cards) → unchanged legacy behaviour: `lit_count = cov.hit_count` and
  well-reported iff `hit_count >= WELL_REPORTED_HITS` or `ref_counts >= WELL_REPORTED_REFS`.

`difficulty_score` / bands are otherwise unchanged.

---

## Part 2 — Landscape-inferred resource availability

### 2.1 `satisfied_by` in resources.json (data-driven)

Add a `satisfied_by` spec to the three concrete resources, keyed on the `category` / `level`
that `assay_db` already carries. A resource is satisfied when **any** landscape "done"
method matches its spec:

| Resource node | `satisfied_by` | Rationale |
|---|---|---|
| Recombinant protein production | `{"levels": ["Protein"], "wet_only": true}` | Any wet Protein-level assay (SPR/ITC/enzyme/structure) implies purified protein existed. |
| Cell line / HiBiT knock-in | `{"levels": ["Cell"]}` | Any reported cell-level assay implies a usable cell system. |
| Assay-ready structure | `{"categories": ["Structure", "Structure Prediction", "Protein Design"]}` | An experimental structure or a computational model is available. |
| Tool compound / probe | *(omitted)* | Evidence too weak to infer; stays manual. |

`satisfied_by` is optional; a resource without it never auto-satisfies (current behaviour).

### 2.2 `satisfied_resources()` in build_graph.py

```
satisfied_resources(resources, cards, db, alias_index) -> set[str]
```

For each card, resolve its method/tool name through `canonicalize` (fallback: raw name),
look up `category`/`level` in `assay_db`, and fall back to the card's own `category`/`level`
when the name is not in `assay_db` (e.g. a tool card). A resource is satisfied if any such
evidence descriptor matches its `satisfied_by` (`categories` OR `levels`; `wet_only` requires
the method's `wet_dry == "wet"`).

### 2.3 Wiring into the graph

In `build_graph`, after computing the card-derived `done` set, union in
`satisfied_resources(...)`. `node_status` then reports those resource nodes as `done` and
their dependents flip `blocked → ready`. Auto-satisfied resource nodes carry
`auto_satisfied: true` in the node object for transparency in the rendered graph; nodes
marked done directly by a card do not.

Resource inference is only active when `--cards` is supplied (same condition as the existing
done/status logic). Without cards, statuses remain `unknown` as today.

---

## Testing

- `test_probe_assays.py`: METHODS query construction; two-query counting (`hit_count`
  vs `hit_count_any`); evidence extraction from a JATS fixture; `--section any` reverts to
  the single-query shape (no `hit_count_any`/evidence). HTTP is mocked (no live calls).
- `test_resources.py`: every `satisfied_by` references categories/levels that exist in
  `assay_db`; Tool compound has no `satisfied_by`.
- `test_build_graph.py`: `satisfied_resources` returns the expected set for representative
  card sets; a structure card flips `Assay-ready structure` and its dependents to
  `done`/`ready`; auto-satisfied nodes carry the flag; no-cards path unchanged.
- `test_build_flow.py`: `confirmed: False` zeroes the literature signal and denies
  well-reported; `confirmed: True` grants it; `null`/absent uses the count without
  well-reported. Existing difficulty banding unchanged.
- Target: existing 61 tests plus the new cases all pass (`$PY -m pytest tests/ -q`).

## End-to-end re-validation on NEK7

Run the full pipeline with the `glue` conda env (biopython + lxml + pymupdf) and
**overwrite the existing `runs/NEK7/` artifacts**:

1. Phase 1 through `probe_assays.py` with `--section methods --coverage-out`.
2. Claude confirms coverage (1.4), saving `coverage.json` back.
3. Phases 2–3 (`recommend.py`, `build_flow.py`, `render_flow.py`) consuming the confirmed
   coverage.
4. `build_graph.py --scope subset --cards ...` and confirm resource nodes that were
   `blocked` are now `ready` (protein / cell / structure), with `auto_satisfied` flags.
5. Report: before/after coverage counts (anywhere vs methods vs confirmed), and the
   blocked→ready resource shift.

## Out of scope

- Tool-compound/probe auto-inference (kept manual).
- Confirming zero-hit assays with an LLM pass (only methods-hit assays get evidence).
- Any change to the anywhere-count for the `--section any` legacy path.
- On-disk caching of Europe PMC responses (separate STATUS.md item).

## Files touched

- `scripts/probe_assays.py` — methods-scoped query, two counts, evidence capture, flags.
- `scripts/build_flow.py` — confirmation-gated literature signal.
- `scripts/build_graph.py` — `satisfied_resources` + wiring + `auto_satisfied` flag.
- `data/resources.json` — `satisfied_by` specs.
- `SKILL.md` — Phase-1 confirmation step; note the two counts + confirmed status.
- `tests/` — updated/added cases above.
- `STATUS.md` — move the two items from "to optimize" to "done".
