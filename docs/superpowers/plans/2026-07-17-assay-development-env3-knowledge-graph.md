# assay-development Environment 3 (Knowledge Graph + Cross-Stage Critical-Path) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the `prerequisites` in `assay_db.json` into a directed acyclic graph, compute cross-stage dependencies + the critical path (by depth and by estimated duration) + a ready/blocked frontier against the Env1 landscape, and deliver `graph.json` + a self-contained `dependency_graph.html`.

**Architecture:** Same house style. Deterministic scripts (`build_graph.py`, `render_graph.py`) over editable data (`assay_db.json` prerequisites + new `resources.json`). Three views: `full`, `subset` (an Env2 `plan.json`'s recommended methods + transitive prerequisites), and `full` + highlighted subset. Optional Env1 `cards.json` drives the done/ready/blocked frontier.

**Tech Stack:** Python 3.11 (conda env `skill`), stdlib only (no network). pytest for pure logic. Reuses `scripts/playbook_common.py`.

## Global Constraints

- **Env:** run scripts with `/data/jinxin.liu/miniconda3/envs/skill/bin/python`.
- **Location:** everything under `/data/jinxin.liu/skills/assay_development/`. Runtime artifacts (`graph.json`, `dependency_graph.html`) go to a caller `--workdir`; add them to `.gitignore`.
- **DAG invariant:** the prerequisite graph must be acyclic; `build_graph.py` detects cycles and exits non-zero listing offending nodes.
- **Duration weights (weeks):** `hours=0.02, days=0.2, weeks=1, months=4`.
- **Node status values:** `done` | `ready` | `blocked` | `out-of-scope` | `unknown` (unknown = no `--cards`).
- **Stages (canonical order for layout ordering):** `Hit Identification`, `Hit Validation`, `MOA Validation`, `Lead Optimization`, `PCC`; resource nodes have no stage and sort last within a layer.
- **cross_stage edge:** flagged only when both endpoints have distinct, non-null `default_stages`.
- **Consistency:** every prerequisite that is not an `assay_db` method must exist in `resources.json` (enforced by test).
- **Verification:** pure logic → pytest; end-to-end → NEK7 live run with expected observable output.
- **Commit** at the end of every task.

## File Structure

| Path | Responsibility |
|---|---|
| `data/resources.json` | Enabling/resource nodes (protein production, cell line, structure, tool compound) |
| `data/assay_db.json` (modify) | Add a few resource / cross-stage prerequisite edges |
| `scripts/build_graph.py` | DAG build + topo/cycle + depth + duration critical path + status frontier + layout → `graph.json` |
| `scripts/render_graph.py` | `graph.json` (+ template) → `dependency_graph.html` |
| `assets/graph_template.html` | Inline-SVG layered DAG renderer (no CDN) |
| `tests/test_resources.py` | resources ↔ assay_db prerequisite consistency + fields |
| `tests/test_build_graph.py` | topo / cycle / depth / duration critical path / frontier / subset scope |
| `SKILL.md` | Append "Phase 3 — Dependency Graph & Critical Path" section |

---

## Task 1: `data/resources.json` + wire prerequisites into `assay_db.json` + consistency test

**Files:**
- Create: `data/resources.json`
- Modify: `data/assay_db.json` (add resource / cross-stage prerequisite edges)
- Test: `tests/test_resources.py`

**Interfaces:**
- Consumes: `assay_db.json`, `ontology.json`.
- Produces: `resources.json` = object keyed by resource name → `{kind:"resource", wet_dry, timescale, question}`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_resources.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
TS = {"hours", "days", "weeks", "months"}

def _db():
    return pc.read_json(os.path.join(DATA, "assay_db.json"))

def _res():
    return pc.read_json(os.path.join(DATA, "resources.json"))

def test_resource_entries_valid():
    for k, v in _res().items():
        assert v.get("kind") == "resource", f"{k} kind must be resource"
        assert v["wet_dry"] in {"wet", "dry"}, f"{k} bad wet_dry"
        assert v["timescale"] in TS, f"{k} bad timescale"
        assert v.get("question"), f"{k} missing question"

def test_all_nonmethod_prereqs_are_resources():
    db = _db()
    res = _res()
    methods = set(db)
    for name, v in db.items():
        for p in v.get("prerequisites", []):
            assert p in methods or p in res, f"prereq '{p}' (of {name}) is neither a method nor a resource"

def test_resource_nodes_are_actually_used():
    db = _db()
    used = {p for v in db.values() for p in v.get("prerequisites", [])}
    for r in _res():
        assert r in used, f"resource '{r}' is declared but never referenced as a prerequisite"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_resources.py -q`
Expected: FAIL — `FileNotFoundError` (resources.json missing).

- [ ] **Step 3: Create `data/resources.json`**

```json
{
  "Recombinant protein production": {"kind": "resource", "wet_dry": "wet", "timescale": "weeks", "question": "Is purified, assay-ready protein available?"},
  "Cell line / HiBiT knock-in": {"kind": "resource", "wet_dry": "wet", "timescale": "months", "question": "Is an engineered cell line / reporter (e.g. HiBiT knock-in) available?"},
  "Assay-ready structure": {"kind": "resource", "wet_dry": "dry", "timescale": "days", "question": "Is a usable 3D structure or reliable model available?"},
  "Tool compound / probe": {"kind": "resource", "wet_dry": "wet", "timescale": "weeks", "question": "Is a tool compound / labeled probe available?"}
}
```

- [ ] **Step 4: Wire prerequisites into `data/assay_db.json`** (edit these entries' `prerequisites`)

Apply exactly these prerequisite changes (leave all other fields unchanged):
- `Pocket Detection`: `[]` → `["Assay-ready structure"]`
- `DiffDock`: `[]` → `["Assay-ready structure"]`
- `Molecular Dynamics`: `[]` → `["Assay-ready structure"]`
- `Cellular Degradation (HiBiT)`: `[]` → `["Cell line / HiBiT knock-in"]`
- `Target-E3 Proximity`: `[]` → `["Cell line / HiBiT knock-in"]`
- `Fluorescence Polarization`: `["Recombinant protein production"]` → `["Recombinant protein production", "Tool compound / probe"]`

(All other existing prerequisites, e.g. `Virtual Screening`←`Pocket Detection`, `X-ray Crystallography`→`Free Energy Perturbation`, `Microsomal Stability`→`In Vivo PK`, remain.)

- [ ] **Step 5: Run tests + re-run the Env2 consistency suite (nothing broken)**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P -c "import json; json.load(open('data/assay_db.json')); json.load(open('data/resources.json')); print('json ok')"
$P -m pytest tests/test_resources.py tests/test_assay_db.py -q
```
Expected: `json ok`; all pass (resources valid + used; assay_db still consistent).

- [ ] **Step 6: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add data/resources.json data/assay_db.json tests/test_resources.py
git commit -q -m "feat: resource/enabling nodes + wire cross-stage prerequisites" && echo COMMITTED
```

---

## Task 2: `build_graph.py` — graph primitives (edges, topo, cycle, depth, subset)

**Files:**
- Create: `scripts/build_graph.py`
- Test: `tests/test_build_graph.py`

**Interfaces:**
- Consumes: `playbook_common.read_json/load_ontology`, `assay_db.json`, `resources.json`.
- Produces (importable):
  - `WEIGHTS = {"hours":0.02,"days":0.2,"weeks":1,"months":4}`
  - `load_graph_nodes(assay_db, resources) -> dict[id -> {kind,wet_dry,timescale,default_stages,prerequisites}]`
  - `build_edges(nodes) -> list[(frm, to)]` (frm = prerequisite, to = dependent)
  - `predecessors(edges) -> dict[to -> list[frm]]`
  - `topo_order(node_ids, edges) -> list` (raises `ValueError` with offending nodes on a cycle)
  - `transitive_prereqs(targets, edges) -> set`
  - `depths(node_ids, edges) -> dict[id -> int]` (roots = 1)

- [ ] **Step 1: Write the failing test**

```python
# tests/test_build_graph.py
import sys, os
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_graph as bg

# tiny hand-checkable graph:  R -> A -> B ,  A -> C ,  (R root)
NODES = {
    "R": {"kind": "resource", "wet_dry": "wet", "timescale": "weeks", "default_stages": [], "prerequisites": []},
    "A": {"kind": "method", "wet_dry": "wet", "timescale": "days", "default_stages": ["Hit Validation"], "prerequisites": ["R"]},
    "B": {"kind": "method", "wet_dry": "wet", "timescale": "months", "default_stages": ["MOA Validation"], "prerequisites": ["A"]},
    "C": {"kind": "method", "wet_dry": "dry", "timescale": "hours", "default_stages": ["Hit Validation"], "prerequisites": ["A"]},
}
EDGES = bg.build_edges(NODES)

def test_build_edges():
    assert ("R", "A") in EDGES and ("A", "B") in EDGES and ("A", "C") in EDGES
    assert len(EDGES) == 3

def test_topo_order_respects_edges():
    order = bg.topo_order(list(NODES), EDGES)
    pos = {n: i for i, n in enumerate(order)}
    for frm, to in EDGES:
        assert pos[frm] < pos[to]

def test_cycle_raises():
    cyc = [("X", "Y"), ("Y", "X")]
    with pytest.raises(ValueError):
        bg.topo_order(["X", "Y"], cyc)

def test_transitive_prereqs():
    assert bg.transitive_prereqs(["B"], EDGES) == {"A", "R"}
    assert bg.transitive_prereqs(["C"], EDGES) == {"A", "R"}

def test_depths():
    d = bg.depths(list(NODES), EDGES)
    assert d["R"] == 1 and d["A"] == 2 and d["B"] == 3 and d["C"] == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_build_graph.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'build_graph'`.

- [ ] **Step 3: Write the primitives in `scripts/build_graph.py`**

```python
# scripts/build_graph.py
"""Build a prerequisite DAG over assay_db methods + resource nodes and compute
cross-stage dependencies, the critical path (depth + duration), and a status frontier."""
import argparse, json, os, sys
import playbook_common as pc

WEIGHTS = {"hours": 0.02, "days": 0.2, "weeks": 1.0, "months": 4.0}
STAGE_ORDER = ["Hit Identification", "Hit Validation", "MOA Validation", "Lead Optimization", "PCC"]


def load_graph_nodes(assay_db, resources):
    nodes = {}
    for k, v in assay_db.items():
        nodes[k] = {"kind": "method", "wet_dry": v.get("wet_dry"), "timescale": v.get("timescale"),
                    "default_stages": v.get("default_stages", []), "prerequisites": list(v.get("prerequisites", []))}
    for k, v in resources.items():
        nodes[k] = {"kind": "resource", "wet_dry": v.get("wet_dry"), "timescale": v.get("timescale"),
                    "default_stages": [], "prerequisites": []}
    return nodes


def build_edges(nodes):
    edges = []
    for nid, v in nodes.items():
        for p in v.get("prerequisites", []):
            if p in nodes:
                edges.append((p, nid))
    return edges


def predecessors(edges):
    preds = {}
    for frm, to in edges:
        preds.setdefault(to, []).append(frm)
    return preds


def topo_order(node_ids, edges):
    preds = predecessors(edges)
    indeg = {n: len(preds.get(n, [])) for n in node_ids}
    succ = {}
    for frm, to in edges:
        succ.setdefault(frm, []).append(to)
    queue = [n for n in node_ids if indeg[n] == 0]
    order = []
    while queue:
        n = queue.pop(0)
        order.append(n)
        for m in succ.get(n, []):
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    if len(order) != len(node_ids):
        stuck = [n for n in node_ids if indeg.get(n, 0) > 0]
        raise ValueError(f"cycle detected involving: {stuck}")
    return order


def transitive_prereqs(targets, edges):
    preds = predecessors(edges)
    seen, stack = set(), list(targets)
    while stack:
        n = stack.pop()
        for p in preds.get(n, []):
            if p not in seen:
                seen.add(p)
                stack.append(p)
    return seen


def depths(node_ids, edges):
    preds = predecessors(edges)
    d = {}
    for n in topo_order(node_ids, edges):
        d[n] = 1 + max((d[p] for p in preds.get(n, [])), default=0)
    return d
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_build_graph.py -q`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/build_graph.py tests/test_build_graph.py
git commit -q -m "feat: graph primitives (edges, topo, cycle, depth, subset closure)" && echo COMMITTED
```

---

## Task 3: `build_graph.py` — duration critical path + status frontier + layout + CLI

**Files:**
- Modify: `scripts/build_graph.py` (append metrics + assembly + CLI)
- Modify: `tests/test_build_graph.py` (append metric/frontier/scope tests)

**Interfaces:**
- Consumes: Task-2 primitives.
- Produces (importable + CLI):
  - `weight_of(node) -> float` (from `timescale` via `WEIGHTS`)
  - `earliest_times(node_ids, edges, wof) -> (ef: dict, es: dict)`
  - `critical_path(node_ids, edges, ef, wof) -> list[id]`
  - `node_status(nid, preds, done_set) -> str` (`done`/`ready`/`blocked`)
  - `layout(nodes_meta) -> None` (sets `x`,`y` in place; `DX=200`, `DY=64`)
  - `build_graph(scope, assay_db, resources, plan=None, cards=None) -> dict` (schema = spec §2)
  - CLI: `build_graph.py --scope full|subset [--plan plan.json] [--cards cards.json] [--out graph.json]`

- [ ] **Step 1: Append the failing tests**

```python
# append to tests/test_build_graph.py
def test_earliest_and_critical_path():
    wof = lambda n: bg.WEIGHTS[NODES[n]["timescale"]]
    ef, es = bg.earliest_times(list(NODES), EDGES, wof)
    # R(1) -> A(0.2) -> B(4):  ef[B] = 1 + 0.2 + 4 = 5.2 ; C branch shorter
    assert round(ef["B"], 2) == 5.2
    cp = bg.critical_path(list(NODES), EDGES, ef, wof)
    assert cp == ["R", "A", "B"]

def test_node_status_frontier():
    preds = bg.predecessors(EDGES)
    done = {"R"}
    assert bg.node_status("R", preds, done) == "done"
    assert bg.node_status("A", preds, done) == "ready"     # only prereq R is done
    assert bg.node_status("B", preds, done) == "blocked"   # prereq A not done

def test_build_graph_subset_scope():
    db = pc.read_json(os.path.join(os.path.dirname(__file__), "..", "data", "assay_db.json"))
    res = pc.read_json(os.path.join(os.path.dirname(__file__), "..", "data", "resources.json"))
    plan = {"stages": [{"recommended": [{"method": "Free Energy Perturbation"}]}]}
    g = bg.build_graph("subset", db, res, plan=plan)
    ids = {n["id"] for n in g["nodes"]}
    # FEP requires X-ray -> requires Recombinant protein production; all must be present, nothing else
    assert "Free Energy Perturbation" in ids and "X-ray Crystallography" in ids and "Recombinant protein production" in ids
    assert "In Vivo PK" not in ids  # unrelated method excluded from subset

def test_build_graph_full_highlights_subset():
    db = pc.read_json(os.path.join(os.path.dirname(__file__), "..", "data", "assay_db.json"))
    res = pc.read_json(os.path.join(os.path.dirname(__file__), "..", "data", "resources.json"))
    plan = {"stages": [{"recommended": [{"method": "Free Energy Perturbation"}]}]}
    g = bg.build_graph("full", db, res, plan=plan)
    assert len(g["nodes"]) == len(db) + len(res)
    assert "Free Energy Perturbation" in g["highlight_subset"]
    statuses = {n["id"]: n["status"] for n in g["nodes"]}
    assert statuses["In Vivo PK"] == "out-of-scope"  # not in subset, no landscape
```

- [ ] **Step 2: Run to verify the new tests fail**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_build_graph.py -q`
Expected: FAIL — `AttributeError: module 'build_graph' has no attribute 'earliest_times'`.

- [ ] **Step 3: Append metrics + assembly + CLI to `scripts/build_graph.py`**

```python
def weight_of(node):
    return WEIGHTS.get(node.get("timescale"), 0.2)


def earliest_times(node_ids, edges, wof):
    preds = predecessors(edges)
    ef, es = {}, {}
    for n in topo_order(node_ids, edges):
        start = max((ef[p] for p in preds.get(n, [])), default=0.0)
        es[n] = start
        ef[n] = start + wof(n)
    return ef, es


def critical_path(node_ids, edges, ef, wof):
    if not node_ids:
        return []
    preds = predecessors(edges)
    sink = max(node_ids, key=lambda n: ef[n])
    path = [sink]
    cur = sink
    while preds.get(cur):
        cur = max(preds[cur], key=lambda p: ef[p])
        path.append(cur)
    return list(reversed(path))


def node_status(nid, preds, done_set):
    if nid in done_set:
        return "done"
    ps = preds.get(nid, [])
    if all(p in done_set for p in ps):
        return "ready"
    return "blocked"


def _stage_idx(stages):
    for i, s in enumerate(STAGE_ORDER):
        if s in (stages or []):
            return i
    return len(STAGE_ORDER)  # resources / unstaged sort last


def layout(nodes_meta, DX=200, DY=64):
    by_layer = {}
    for n in nodes_meta:
        by_layer.setdefault(n["layer"], []).append(n)
    for layer, group in by_layer.items():
        group.sort(key=lambda n: (_stage_idx(n.get("_stages")), n["id"]))
        for i, n in enumerate(group):
            n["x"] = layer * DX + 40
            n["y"] = i * DY + 40


def _plan_methods(plan):
    return [m["method"] for s in plan.get("stages", []) for m in s.get("recommended", [])] if plan else []


def _done_set(cards):
    out = set()
    for c in cards or []:
        m = c.get("method") or c.get("tool_name")
        if m:
            out.add(m.strip())
    return out


def build_graph(scope, assay_db, resources, plan=None, cards=None):
    nodes = load_graph_nodes(assay_db, resources)
    edges_all = build_edges(nodes)
    topo_order(list(nodes), edges_all)  # raises on cycle
    subset = None
    if plan is not None:
        pm = [m for m in _plan_methods(plan) if m in nodes]
        subset = set(pm) | transitive_prereqs(pm, edges_all)
    if scope == "subset":
        assert subset is not None, "subset scope requires --plan"
        keep = subset
    else:
        keep = set(nodes)
    ids = [n for n in nodes if n in keep]
    edges = [(a, b) for (a, b) in edges_all if a in keep and b in keep]
    preds = predecessors(edges)
    dep = depths(ids, edges)
    ef, es = earliest_times(ids, edges, weight_of_for(nodes))
    cp = critical_path(ids, edges, ef, weight_of_for(nodes))
    cp_pairs = set(zip(cp, cp[1:]))
    done = _done_set(cards)
    node_objs = []
    for nid in ids:
        v = nodes[nid]
        st = node_status(nid, preds, done) if cards is not None else "unknown"
        if scope == "full" and subset is not None and nid not in subset and st != "done":
            st = "out-of-scope"
        node_objs.append({"id": nid, "kind": v["kind"], "wet_dry": v["wet_dry"],
                          "stage": (v["default_stages"] or [None])[0], "_stages": v["default_stages"],
                          "depth": dep[nid], "layer": dep[nid] - 1, "dur_weeks": round(weight_of(v), 3),
                          "earliest_start_weeks": round(es[nid], 3), "earliest_finish_weeks": round(ef[nid], 3),
                          "critical": nid in cp, "status": st})
    layout(node_objs)
    for n in node_objs:
        n.pop("_stages", None)
    edge_objs = []
    for a, b in edges:
        sa = (nodes[a]["default_stages"] or [None])[0]
        sb = (nodes[b]["default_stages"] or [None])[0]
        edge_objs.append({"from": a, "to": b, "critical": (a, b) in cp_pairs,
                          "cross_stage": bool(sa and sb and sa != sb)})
    ready = [n["id"] for n in node_objs if n["status"] == "ready"]
    blocked = [n["id"] for n in node_objs if n["status"] == "blocked"]
    return {"scope": scope, "profile": (plan or {}).get("profile"),
            "landscape_used": cards is not None, "nodes": node_objs, "edges": edge_objs,
            "critical_path": cp, "critical_path_depth": max(dep.values()) if dep else 0,
            "total_duration_weeks": round(max(ef.values()), 3) if ef else 0.0,
            "highlight_subset": sorted(subset) if subset is not None else [],
            "ready_frontier": ready, "blocked": blocked}


def weight_of_for(nodes):
    return lambda nid: weight_of(nodes[nid])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", choices=["full", "subset"], required=True)
    ap.add_argument("--plan")
    ap.add_argument("--cards")
    ap.add_argument("--out")
    a = ap.parse_args()
    here = os.path.dirname(__file__)
    db = pc.read_json(os.path.join(here, "..", "data", "assay_db.json"))
    res = pc.read_json(os.path.join(here, "..", "data", "resources.json"))
    plan = pc.read_json(a.plan) if a.plan and os.path.exists(a.plan) else None
    cards = pc.read_json(a.cards) if a.cards and os.path.exists(a.cards) else None
    if a.scope == "subset" and plan is None:
        print("[build_graph] --scope subset requires --plan", file=sys.stderr)
        sys.exit(2)
    g = build_graph(a.scope, db, res, plan, cards)
    print(json.dumps(g, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(g, a.out)
    print(f"[build_graph] scope={a.scope} nodes={len(g['nodes'])} edges={len(g['edges'])} "
          f"critical_path_weeks={g['total_duration_weeks']} depth={g['critical_path_depth']}", file=sys.stderr)


if __name__ == "__main__":
    main()
```
> Note: `build_graph` calls `weight_of_for(nodes)` which is defined below it in the module — fine at call time since it runs inside `main`/tests after import.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_build_graph.py -q`
Expected: 9 passed (5 from Task 2 + 4 new).

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/build_graph.py tests/test_build_graph.py
git commit -q -m "feat: critical path (duration) + status frontier + layout + build_graph CLI" && echo COMMITTED
```

---

## Task 4: `assets/graph_template.html` + `scripts/render_graph.py`

**Files:**
- Create: `assets/graph_template.html`
- Create: `scripts/render_graph.py`
- Fixture: `tests/fixtures/sample_graph.json`

**Interfaces:**
- Consumes: `playbook_common.read_json`, `graph.json` (schema spec §2).
- Produces: self-contained `dependency_graph.html`. Placeholders: `__TITLE__`, `__GRAPH_JSON__`.
- CLI: `render_graph.py --graph graph.json [--out dependency_graph.html]`

- [ ] **Step 1: Create the template**

```html
<!-- assets/graph_template.html -->
<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>__TITLE__</title>
<style>
 body{font:14px/1.4 -apple-system,Segoe UI,Roboto,sans-serif;margin:1.5rem auto;max-width:1400px;color:#1a1a1a;padding:0 1rem}
 h1{font-size:1.4rem} .banner{background:#eef;border:1px solid #ccd;padding:.5rem .7rem;border-radius:6px;margin:.5rem 0}
 .legend span{display:inline-block;margin-right:1rem;font-size:12px}
 .sw{display:inline-block;width:12px;height:12px;border-radius:2px;vertical-align:middle;margin-right:3px}
 svg{border:1px solid #eee;background:#fff;width:100%;height:auto}
 .node rect{rx:5;ry:5} .node text{font-size:11px}
</style></head><body>
<h1>__TITLE__</h1>
<div id="banner"></div>
<div class="legend">
 <span><i class="sw" style="background:#3a7"></i>done</span>
 <span><i class="sw" style="background:#4a90e2"></i>ready</span>
 <span><i class="sw" style="background:#bbb"></i>blocked</span>
 <span><i class="sw" style="background:#eee;border:1px solid #ccc"></i>out-of-scope</span>
 <span><i class="sw" style="background:#59f"></i>wet</span>
 <span><i class="sw" style="background:#e90"></i>dry (border)</span>
 <span style="color:#c00">&#9473;&#9473; critical path</span>
 <span style="color:#888">- - cross-stage</span>
</div>
<div id="graph"></div>
<script>
const G = __GRAPH_JSON__;
const W = 176, H = 40;
const pos = {}; G.nodes.forEach(n => pos[n.id] = n);
const maxX = Math.max(0, ...G.nodes.map(n => n.x)) + W + 40;
const maxY = Math.max(0, ...G.nodes.map(n => n.y)) + H + 40;
function esc(s){return String(s==null?"":s).replace(/[&<>]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[m]));}
const statusFill = {done:"#3a7", ready:"#4a90e2", blocked:"#bbb", "out-of-scope":"#eee", unknown:"#dfe7f0"};
let svg = `<svg viewBox="0 0 ${maxX} ${maxY}" xmlns="http://www.w3.org/2000/svg">`;
// edges first
for (const e of G.edges){
  const a = pos[e.from], b = pos[e.to];
  if(!a||!b) continue;
  const x1 = a.x + W, y1 = a.y + H/2, x2 = b.x, y2 = b.y + H/2;
  const stroke = e.critical ? "#c00" : "#999";
  const sw = e.critical ? 2.5 : 1;
  const dash = e.cross_stage ? ' stroke-dasharray="5,4"' : "";
  svg += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="${sw}"${dash}/>`;
}
// nodes
for (const n of G.nodes){
  const fill = statusFill[n.status] || "#dfe7f0";
  const border = n.wet_dry === "dry" ? "#e90" : "#59f";
  const bw = n.critical ? 3 : 1.5;
  svg += `<g class="node"><rect x="${n.x}" y="${n.y}" width="${W}" height="${H}" fill="${fill}" stroke="${border}" stroke-width="${bw}"/>`;
  svg += `<text x="${n.x+6}" y="${n.y+16}">${esc(n.id.slice(0,26))}</text>`;
  svg += `<text x="${n.x+6}" y="${n.y+31}" fill="#333">${esc(n.stage||n.kind)} · ${esc(n.status)}</text></g>`;
}
svg += `</svg>`;
document.getElementById("graph").innerHTML = svg;
const cp = (G.critical_path||[]).join("  →  ");
document.getElementById("banner").innerHTML =
 `<b>Scope:</b> ${esc(G.scope)} &nbsp; <b>Critical path:</b> ${G.total_duration_weeks} weeks, ${G.critical_path_depth} steps` +
 (G.landscape_used ? ` &nbsp; <b>Ready now:</b> ${esc((G.ready_frontier||[]).join(", ")||"—")}` : " <i>(no landscape)</i>") +
 `<br><b>Critical chain:</b> ${esc(cp)}`;
</script></body></html>
```

- [ ] **Step 2: Create fixture `tests/fixtures/sample_graph.json`**

```json
{"scope":"subset","profile":"degrader","landscape_used":true,
 "nodes":[
  {"id":"Recombinant protein production","kind":"resource","wet_dry":"wet","stage":null,"depth":1,"layer":0,"dur_weeks":1.0,"earliest_start_weeks":0.0,"earliest_finish_weeks":1.0,"critical":true,"status":"done","x":40,"y":40},
  {"id":"Ternary Complex Assay","kind":"method","wet_dry":"wet","stage":"Hit Validation","depth":2,"layer":1,"dur_weeks":0.2,"earliest_start_weeks":1.0,"earliest_finish_weeks":1.2,"critical":true,"status":"ready","x":240,"y":40},
  {"id":"Ubiquitination Assay","kind":"method","wet_dry":"wet","stage":"MOA Validation","depth":3,"layer":2,"dur_weeks":0.2,"earliest_start_weeks":1.2,"earliest_finish_weeks":1.4,"critical":true,"status":"blocked","x":440,"y":40}],
 "edges":[
  {"from":"Recombinant protein production","to":"Ternary Complex Assay","critical":true,"cross_stage":false},
  {"from":"Ternary Complex Assay","to":"Ubiquitination Assay","critical":true,"cross_stage":true}],
 "critical_path":["Recombinant protein production","Ternary Complex Assay","Ubiquitination Assay"],
 "critical_path_depth":3,"total_duration_weeks":1.4,"highlight_subset":["Ternary Complex Assay","Ubiquitination Assay"],
 "ready_frontier":["Ternary Complex Assay"],"blocked":["Ubiquitination Assay"]}
```

- [ ] **Step 3: Write `scripts/render_graph.py`**

```python
# scripts/render_graph.py
"""Render graph.json into a self-contained dependency_graph.html (inline SVG, no CDN)."""
import argparse, json, os
import playbook_common as pc

def render(graph, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    title = f"Dependency Graph & Critical Path ({graph.get('scope','')})"
    tpl = tpl.replace("__TITLE__", title)
    tpl = tpl.replace("__GRAPH_JSON__", json.dumps(graph, ensure_ascii=False))
    return tpl

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", required=True)
    ap.add_argument("--out", default="dependency_graph.html")
    a = ap.parse_args()
    graph = pc.read_json(a.graph)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "graph_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(graph, tpl))
    print(f"[render_graph] wrote {a.out} ({len(graph.get('nodes',[]))} nodes)")

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Verify rendering on the fixture**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P scripts/render_graph.py --graph tests/fixtures/sample_graph.json --out /tmp/graph.html
grep -c "Ubiquitination Assay" /tmp/graph.html && grep -c "<svg" /tmp/graph.html && grep -c "critical" /tmp/graph.html
$P -c "import re,json; t=open('/tmp/graph.html').read(); json.loads(re.search(r'const G = (\{.*?\});',t,re.S).group(1)); print('embedded JSON OK')"
```
Expected: greps ≥1; `embedded JSON OK`.

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add assets/graph_template.html scripts/render_graph.py tests/fixtures/sample_graph.json
git commit -q -m "feat: dependency-graph SVG template + render_graph" && echo COMMITTED
```

---

## Task 5: SKILL.md — append "Phase 3 — Dependency Graph & Critical Path"

**Files:**
- Modify: `SKILL.md` (insert before the `## Scope` heading)

- [ ] **Step 1: Insert the Phase 3 section immediately before `## Scope`**

```markdown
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
```

- [ ] **Step 2: Verify + update the Scope line**

Edit the `## Scope` paragraph to add Phase 3 to "In scope" and remove "knowledge-graph construction" from "Out of scope". Then run:
```bash
cd /data/jinxin.liu/skills/assay_development
/data/jinxin.liu/miniconda3/envs/skill/bin/python - <<'PY'
t=open("SKILL.md").read()
assert "Phase 3 — Dependency Graph & Critical Path" in t
assert "build_graph.py" in t and "render_graph.py" in t
assert t.startswith("---")
print("SKILL.md Phase 3 OK")
PY
```
Expected: `SKILL.md Phase 3 OK`.

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add SKILL.md
git commit -q -m "docs: SKILL.md Phase 3 dependency-graph workflow" && echo COMMITTED
```

---

## Task 6: End-to-end NEK7 acceptance + evals

**Files:**
- Modify: `evals/evals.json` (add Phase-3 block)

- [ ] **Step 1: Add Phase-3 evals** (merge as new top-level keys, keep valid JSON)

```json
{
  "phase3_end_to_end": {
    "target": "NEK7",
    "acceptance": [
      "degrader subset graph contains 'Cell line / HiBiT knock-in' -> 'Cellular Degradation (HiBiT)'",
      "graph contains 'Ternary Complex Assay' -> 'Ubiquitination Assay' (cross_stage)",
      "critical path is a cross-stage chain with total_duration_weeks > 0",
      "with inhibitor landscape, done nodes' dependents become ready",
      "dependency_graph.html renders nodes + edges with critical path highlighted"
    ]
  }
}
```

- [ ] **Step 2: End-to-end — degrader subset graph (no landscape)**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
WD=/tmp/nek7_env3; rm -rf $WD; mkdir -p $WD
$P scripts/expand_target.py --query NEK7 --out $WD/target.json >/dev/null 2>&1
$P scripts/recommend.py --modality "molecular glue" --mechanism degrader --target $WD/target.json --out $WD/plan.json >/dev/null 2>&1
$P scripts/build_graph.py --scope subset --plan $WD/plan.json --out $WD/graph.json 2>&1 | grep build_graph
$P - <<'PY'
import json
g=json.load(open('/tmp/nek7_env3/graph.json'))
E={(e['from'],e['to']) for e in g['edges']}
print("HiBiT chain:", ("Cell line / HiBiT knock-in","Cellular Degradation (HiBiT)") in E)
print("ternary->ubiq:", ("Ternary Complex Assay","Ubiquitination Assay") in E)
print("cross_stage edges:", sum(1 for e in g['edges'] if e['cross_stage']))
print("critical path weeks:", g['total_duration_weeks'], "depth:", g['critical_path_depth'])
print("critical path:", " -> ".join(g['critical_path']))
PY
```
Expected: both chain checks `True`; cross_stage edges ≥1; `total_duration_weeks` > 0; a printed critical chain.

- [ ] **Step 3: End-to-end — inhibitor + landscape (ready frontier)**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
WD=/tmp/nek7_env3
cat > $WD/cards.json <<'JSON'
[{"type":"experiment","method":"Recombinant protein production"},
 {"type":"experiment","method":"Surface Plasmon Resonance"},
 {"type":"experiment","method":"Kinase Assay"},
 {"type":"experiment","method":"X-ray Crystallography"}]
JSON
$P scripts/recommend.py --modality "small molecule" --mechanism inhibitor --target $WD/target.json --out $WD/plan_inh.json >/dev/null 2>&1
$P scripts/build_graph.py --scope subset --plan $WD/plan_inh.json --cards $WD/cards.json --out $WD/graph_inh.json 2>&1 | grep build_graph
$P - <<'PY'
import json
g=json.load(open('/tmp/nek7_env3/graph_inh.json'))
st={n['id']:n['status'] for n in g['nodes']}
print("X-ray done:", st.get("X-ray Crystallography")=="done")
print("FEP ready (X-ray done):", st.get("Free Energy Perturbation"))
print("ready frontier:", g['ready_frontier'][:6])
PY
$P scripts/render_graph.py --graph $WD/graph_inh.json --out $WD/dependency_graph.html
grep -c "<svg" $WD/dependency_graph.html
```
Expected: `X-ray done: True`; FEP status `ready` (its only prereq X-ray is done); a non-empty ready frontier; svg present.

- [ ] **Step 4: Full test suite green**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/ -q`
Expected: all tests pass (Env1 + Env2 + Env3).

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add evals/evals.json
git commit -q -m "test: Env3 evals + end-to-end NEK7 (subset graph, critical path, frontier)" && echo COMMITTED
```

---

## Definition of Done

- Tasks 1–6 committed; `pytest tests/ -q` green (Env1 + Env2 + Env3).
- `resources.json` + wired prerequisites; every non-method prerequisite is a resource.
- `build_graph.py` builds a DAG (cycle-detected), computes topo order, depth, duration critical path, earliest start/finish, and a done/ready/blocked frontier for `full` / `subset` / `full+highlight` scopes.
- End-to-end NEK7: degrader subset graph shows the HiBiT and ternary→ubiquitination chains and a cross-stage critical path with a duration estimate; inhibitor+landscape marks done nodes and surfaces the ready frontier; `dependency_graph.html` renders.
- Deferred (later): cost/resource-leveling, parallel-track scheduling, probabilistic timelines, antibody/peptide graphs, patents/SOP.
