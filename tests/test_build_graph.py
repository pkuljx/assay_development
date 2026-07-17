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
