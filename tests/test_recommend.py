import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc
import recommend as rec

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
PB = pc.read_json(os.path.join(DATA, "playbook.json"))
DB = pc.read_json(os.path.join(DATA, "assay_db.json"))
PROFILES = PB["profiles"]


def test_resolve_profile():
    assert rec.resolve_profile("small molecule", "inhibitor", PROFILES) == "inhibitor"
    assert rec.resolve_profile("small molecule", "agonist", PROFILES) == "activator"
    assert rec.resolve_profile("molecular glue", "degrader", PROFILES) == "degrader"
    assert rec.resolve_profile("PROTAC", "", PROFILES) == "degrader"
    assert rec.resolve_profile("", "covalent inhibitor", PROFILES) == "covalent"
    assert rec.resolve_profile("antibody", "unknown-thing", PROFILES) == "_default"


def test_build_plan_no_landscape_all_undone():
    plan = rec.build_plan("inhibitor", PB, DB, target={"gene": "NEK7"}, cards=None)
    assert plan["profile"] == "inhibitor" and plan["landscape_used"] is False
    assert len(plan["stages"]) == 5
    assert plan["gap_summary"]["done"] == 0
    assert plan["gap_summary"]["gaps"] == plan["gap_summary"]["total_recommended"]


def test_build_plan_marks_done_from_cards():
    cards = [{"type": "experiment", "method": "Surface Plasmon Resonance"},
             {"type": "experiment", "method": "Kinase Assay"}]
    plan = rec.build_plan("inhibitor", PB, DB, target={"gene": "NEK7"}, cards=cards)
    hv = next(s for s in plan["stages"] if s["stage"] == "Hit Validation")
    spr = next(m for m in hv["recommended"] if m["method"] == "Surface Plasmon Resonance")
    assert spr["done"] is True
    assert "Surface Plasmon Resonance" not in hv["gaps"]
    assert plan["landscape_used"] is True and plan["gap_summary"]["done"] >= 2


def test_profile_switch_changes_recommendations():
    inh = rec.build_plan("inhibitor", PB, DB)["stages"][0]["recommended"]
    deg = rec.build_plan("degrader", PB, DB)["stages"][0]["recommended"]
    assert {m["method"] for m in inh} != {m["method"] for m in deg}
    assert any(m["method"] == "Ternary Complex Assay"
               for s in rec.build_plan("degrader", PB, DB)["stages"] for m in s["recommended"])
