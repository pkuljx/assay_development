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
