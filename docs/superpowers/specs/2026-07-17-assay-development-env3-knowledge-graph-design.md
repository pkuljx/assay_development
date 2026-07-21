# Design — `assay-development` skill, Environment 3: Knowledge Graph + Cross-Stage Critical-Path Planning

- **Date:** 2026-07-17
- **Skill:** `assay-development` (same skill; Environment 3)
- **Location:** `/data/jinxin.liu/skills/assay_development/`
- **Status:** Approved (design), pending implementation plan
- **Validation target:** NEK7
- **Depends on:** Environment 2 (`assay_db.json` prerequisites, `plan.json`) required; Environment 1 (`cards.json`) optional.

---

## 1. Context & Goal

Environment 2 recommends stage-by-stage methods (`plan.json`) but treats them as a flat list.
Environment 3 turns the `prerequisites` already encoded in `assay_db.json` into a **directed
acyclic graph (DAG)** and computes cross-stage dependencies and the **critical path** (workflow M6
knowledge graph + development-planner sequencing). It answers: *in what order must these be done,
what is the longest (rate-limiting) chain and its estimated duration, and — given what's already
done — what can start now vs. what is blocked?*

### Design decisions locked during brainstorming

1. **Three views:** `full` (whole `assay_db` + resources), `subset` (a `plan.json`'s recommended
   methods + their transitive prerequisites), and `full + highlighted subset`.
2. **Formal resource nodes:** a small set of enabling/resource nodes (protein production, cell line,
   etc.) so dependency chains are complete and actionable; plus a few added cross-stage prerequisite edges.
3. **Critical path by both metrics:** dependency **depth** (number of steps) and cumulative
   **duration** (from `timescale` weights).
4. **Deliverable:** `graph.json` + a self-contained HTML DAG (`dependency_graph.html`, inline SVG/JS,
   no external CDN).

### Grounding data (verified 2026-07-17)

`assay_db.json`: 27 methods carry prerequisites; existing cross-stage chains include
`Pocket Detection → Virtual Screening` (Hit ID), `Kinase Assay → ATP Competition`,
`Ternary Complex Assay → Ubiquitination Assay`, `Molecular Dynamics → Enhanced Sampling MD / MM/GBSA`,
`X-ray Crystallography → Free Energy Perturbation` (MOA→Lead Opt),
`Microsomal Stability → In Vivo PK → {Brain Penetration, Efficacy Model, Biomarker / PD, Toxicology / Safety}`
(Lead Opt→PCC). The only non-method prerequisite today is `Recombinant protein production`.

---

## 2. Architecture

House style unchanged: deterministic scripts + editable data + self-contained HTML; pure logic tested.

### Data layer

| File | Role |
|---|---|
| `data/assay_db.json` (existing) | Per-method attributes incl. `prerequisites` — extended with a few cross-stage/resource edges |
| `data/resources.json` (new) | Small set of enabling/resource nodes |

**`resources.json`** — keyed by node name; minimal schema (subset of assay_db):

```json
{
  "Recombinant protein production": {"kind": "resource", "wet_dry": "wet", "timescale": "weeks",
    "question": "Is purified, assay-ready protein available?"},
  "Cell line / HiBiT knock-in": {"kind": "resource", "wet_dry": "wet", "timescale": "months",
    "question": "Is an engineered cell line/reporter available?"},
  "Assay-ready structure": {"kind": "resource", "wet_dry": "dry", "timescale": "days",
    "question": "Is a usable 3D structure/model available?"},
  "Tool compound / probe": {"kind": "resource", "wet_dry": "wet", "timescale": "weeks",
    "question": "Is a tool compound / labeled probe available?"}
}
```

`assay_db.json` prerequisite additions (examples; wire where sensible): `Cellular Degradation (HiBiT)`
and `Target-E3 Proximity` ← `Cell line / HiBiT knock-in`; docking/MD nodes ← `Assay-ready structure`;
`Fluorescence Polarization` ← `Tool compound / probe`. Method nodes keep `kind: "method"` (implicit).

### Scripts

| Script | Responsibility |
|---|---|
| `scripts/build_graph.py` | Build DAG (methods + resources), compute topo order / depth / duration critical path / status frontier / layered layout → `graph.json` |
| `scripts/render_graph.py` | `graph.json` (+ template) → self-contained `dependency_graph.html` |

### `build_graph.py` behavior

- **CLI:** `build_graph.py --scope full|subset [--plan plan.json] [--cards cards.json] [--out graph.json]`.
- **Nodes:** every `assay_db` method + every `resources.json` node. Each node id = its name.
- **Edges:** for each node, `prerequisite → node` for every prerequisite (method or resource).
- **Scope:**
  - `full`: all nodes.
  - `subset`: restrict to a `plan.json`'s recommended methods **plus their transitive prerequisites**
    (upstream closure), even if a prerequisite is not itself recommended.
  - `full` + `--plan`: full graph, with `highlight_subset` = the subset node ids; nodes outside the
    subset get `status: "out-of-scope"` (unless the landscape marks them done).
- **Cycle detection:** if the prerequisite graph has a cycle, exit non-zero with the offending nodes
  (the data is meant to be a DAG).
- **Metrics:**
  - `depth[node]` = longest number of nodes on any path ending at `node` (roots = 1).
  - duration weight per node from `timescale`: `hours=0.02, days=0.2, weeks=1, months=4` (weeks).
  - `earliest_finish[node]` = weight[node] + max(earliest_finish[prereqs]); `earliest_start` = that − weight.
  - **critical path** = the root→sink path maximizing cumulative duration weight; also report the
    max-depth (steps). `total_duration_weeks` = max earliest_finish.
- **Status (needs `--cards`):** `done` if node (method) canonical in landscape; else `ready` if all
  prerequisites are `done` (or it has none); else `blocked`. Resources default `blocked`/`ready` by
  the same rule (a resource with no prereqs and not done → `ready`). Without `--cards`, status = `"unknown"`.
- **Layout:** `layer = depth − 1`; within a layer order by `(default_stage index, name)`; assign
  `x = layer * DX`, `y = order * DY`. Edge flags: `critical` (both endpoints consecutive on the
  critical path) and `cross_stage` (endpoints have different `default_stages`).

### `graph.json` schema

```json
{
  "scope": "subset",
  "profile": "degrader",
  "landscape_used": true,
  "nodes": [
    {"id": "Ubiquitination Assay", "kind": "method", "wet_dry": "wet", "stage": "MOA Validation",
     "depth": 4, "layer": 3, "dur_weeks": 0.2, "earliest_start_weeks": 1.2, "earliest_finish_weeks": 1.4,
     "critical": true, "status": "blocked", "x": 540, "y": 60}
  ],
  "edges": [{"from": "Ternary Complex Assay", "to": "Ubiquitination Assay", "critical": true, "cross_stage": true}],
  "critical_path": ["Recombinant protein production", "Ternary Complex Assay", "Ubiquitination Assay"],
  "critical_path_depth": 4,
  "total_duration_weeks": 1.4,
  "highlight_subset": ["..."],
  "ready_frontier": ["..."],
  "blocked": ["..."]
}
```

### Visualization (`render_graph.py` + `assets/graph_template.html`)

Inline SVG drawn from `graph.json` by embedded JS (no CDN). Nodes = boxes positioned by `x/y`,
colored by `wet_dry` (wet/dry) with a status accent (done=green, ready=blue, blocked=grey/red,
out-of-scope=faded). Edges = lines; **critical-path edges bold/red**, cross-stage edges dashed.
Legend + a summary banner: critical-path duration (weeks), depth (steps), and the ready-frontier list.

---

## 3. SKILL.md addition

Append a **"Phase 3 — Dependency Graph & Critical Path"** section:

1. `build_graph.py --scope subset --plan <wd>/plan.json [--cards <wd>/cards.json] --out <wd>/graph.json`
   (use `--scope full` for the whole-library map, add `--plan` to highlight the active subset).
2. Claude reads `graph.json` and reports: the critical path + estimated duration, cross-stage
   dependencies, and the **ready frontier** (what can start now) vs blocked items.
3. `render_graph.py --graph <wd>/graph.json --out <wd>/dependency_graph.html`; link it.

---

## 4. Testing (pure logic → pytest; end-to-end → NEK7)

- `tests/test_build_graph.py` (fixtures, no network):
  - topological order respects all edges;
  - depth + duration critical path correct on a hand-checked fixture;
  - **cycle detection** raises / non-zero on a cyclic fixture;
  - `ready`/`blocked`/`done` frontier correct given a fixture landscape;
  - `subset` scope = recommended ∪ transitive prerequisites (no extra nodes);
  - resource nodes appear and connect (chain not broken).
- `tests/test_resources.py`: every `resources.json` node referenced by an `assay_db` prerequisite
  exists; resource entries have required fields.
- End-to-end NEK7:
  - `degrader` subset graph contains `Cell line / HiBiT knock-in → Cellular Degradation (HiBiT)` and
    `Ternary Complex Assay → Ubiquitination Assay`;
  - critical path is a real cross-stage chain with a non-zero duration;
  - with the NEK7 inhibitor landscape, SPR/Kinase/Cryo-EM are `done` and their dependents become `ready`;
  - `dependency_graph.html` renders nodes + edges with the critical path highlighted.

---

## 5. Out of scope for v1 (later)

Quantitative cost/resource-leveling, parallel-track scheduling with capacity limits, probabilistic
timelines, antibody/peptide graphs, interactive graph editing, patents/SOP.

---

## 6. Incremental build order (implementation will follow this)

1. `data/resources.json` + wire resource/cross-stage prerequisites into `assay_db.json` + `tests/test_resources.py`.
2. `build_graph.py` graph construction + topo/cycle detection + depth + subset scope (+ tests).
3. `build_graph.py` duration critical path + earliest start/finish + status frontier + layout (+ tests).
4. `assets/graph_template.html` + `render_graph.py` + fixture render check.
5. SKILL.md Phase 3 section.
6. End-to-end NEK7 (subset degrader graph + full+highlight) + evals.
