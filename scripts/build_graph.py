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


def weight_of(node):
    return WEIGHTS.get(node.get("timescale"), 0.2)


def weight_of_for(nodes):
    return lambda nid: weight_of(nodes[nid])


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


def _done_set(cards, alias_index=None):
    # node ids are canonical names, so credit each card both raw and (when it resolves)
    # in canonical form, letting synonym-named cards ("SPR") mark canonical nodes done.
    out = set()
    for c in cards or []:
        m = c.get("method") or c.get("tool_name")
        if not m:
            continue
        out.add(m.strip())
        if alias_index:
            canon = pc.canonicalize(m, alias_index)
            if canon:
                out.add(canon)
    return out


def _evidence_descriptors(cards, db, alias_index):
    """Per card, a {category, level, wet_dry} descriptor, preferring assay_db values
    (resolved via the alias index) and falling back to the card's own fields."""
    out = []
    for c in cards or []:
        name = c.get("method") or c.get("tool_name")
        if not name:
            continue
        canon = pc.canonicalize(name, alias_index) or name.strip()
        meta = db.get(canon, {})
        out.append({
            "category": meta.get("category") or c.get("category"),
            "level": meta.get("level") or c.get("level"),
            "wet_dry": meta.get("wet_dry") or ("dry" if c.get("type") == "tool" else c.get("wet_dry")),
        })
    return out


def _matches(desc, sb):
    hit = ((sb.get("categories") and desc.get("category") in sb["categories"]) or
           (sb.get("levels") and desc.get("level") in sb["levels"]))
    if not hit:
        return False
    if sb.get("wet_only") and desc.get("wet_dry") != "wet":
        return False
    return True


def satisfied_resources(resources, cards, db, alias_index):
    """Resource ids satisfied by landscape evidence (any card matching the resource's
    satisfied_by spec). Resources without satisfied_by are never returned."""
    descs = _evidence_descriptors(cards, db, alias_index)
    out = set()
    for rid, rv in resources.items():
        sb = rv.get("satisfied_by")
        if sb and any(_matches(d, sb) for d in descs):
            out.add(rid)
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
    wof = weight_of_for(nodes)
    ef, es = earliest_times(ids, edges, wof)
    cp = critical_path(ids, edges, ef, wof)
    cp_pairs = set(zip(cp, cp[1:]))
    alias_index = pc.build_alias_index() if cards is not None else None
    card_done = _done_set(cards, alias_index)
    sat = satisfied_resources(resources, cards, assay_db, alias_index) if cards is not None else set()
    done = card_done | sat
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
                          "critical": nid in cp, "status": st,
                          "auto_satisfied": nid in sat and nid not in card_done})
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
