import sys, os
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc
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


def _real_db_res():
    d = os.path.join(os.path.dirname(__file__), "..", "data")
    return pc.read_json(os.path.join(d, "assay_db.json")), pc.read_json(os.path.join(d, "resources.json"))


def test_satisfied_resources_structure_card():
    db, res = _real_db_res()
    ai = pc.build_alias_index()
    sat = bg.satisfied_resources(res, [{"type": "experiment", "method": "X-ray Crystallography"}], db, ai)
    assert "Assay-ready structure" in sat
    assert "Recombinant protein production" in sat  # X-ray is Protein-level wet
    assert "Cell line / HiBiT knock-in" not in sat


def test_satisfied_resources_cell_only():
    db, res = _real_db_res()
    ai = pc.build_alias_index()
    sat = bg.satisfied_resources(res, [{"type": "experiment", "method": "Reporter Gene Assay"}], db, ai)
    assert sat == {"Cell line / HiBiT knock-in"}


def test_satisfied_resources_tool_compound_never():
    db, res = _real_db_res()
    ai = pc.build_alias_index()
    sat = bg.satisfied_resources(res, [{"type": "tool", "tool_name": "AlphaFold", "category": "Structure Prediction"}], db, ai)
    assert "Assay-ready structure" in sat        # a computational model satisfies structure
    assert "Tool compound / probe" not in sat    # no satisfied_by -> never auto


def test_build_graph_resource_inferred_from_cards_unblocks_downstream():
    db, res = _real_db_res()
    plan = {"stages": [{"recommended": [{"method": "Surface Plasmon Resonance"}]}]}
    cards = [{"type": "experiment", "method": "X-ray Crystallography"}]  # Protein-level wet
    g = bg.build_graph("subset", db, res, plan=plan, cards=cards)
    nodes = {n["id"]: n for n in g["nodes"]}
    rp = nodes["Recombinant protein production"]
    assert rp["status"] == "done" and rp["auto_satisfied"] is True
    # SPR depends only on Recombinant protein production -> now ready
    assert nodes["Surface Plasmon Resonance"]["status"] == "ready"
