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
