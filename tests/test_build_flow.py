import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_flow as bf


# minimal plan spanning all 5 system stages
PLAN = {
    "target": "T", "profile": "inhibitor", "profile_label": "Inhibitor", "landscape_used": True,
    "stages": [
        {"stage": "Hit Identification", "rationale": "find hits",
         "recommended": [{"method": "Virtual Screening", "wet_dry": "dry", "priority": "core", "done": False},
                         {"method": "Kinase Assay", "wet_dry": "wet", "priority": "core", "done": True}]},
        {"stage": "Hit Validation", "rationale": "confirm binding",
         "recommended": [{"method": "Surface Plasmon Resonance", "wet_dry": "wet", "priority": "core", "done": True},
                         {"method": "Kinase Assay", "wet_dry": "wet", "priority": "supporting", "done": True}]},
        {"stage": "MOA Validation", "rationale": "mechanism",
         "recommended": [{"method": "Cryo-EM", "wet_dry": "wet", "priority": "core", "done": False}]},
        {"stage": "Lead Optimization", "rationale": "optimize",
         "recommended": [{"method": "Microsomal Stability", "wet_dry": "wet", "priority": "core", "done": False}]},
        {"stage": "PCC", "rationale": "in vivo",
         "recommended": [{"method": "In Vivo PK", "wet_dry": "wet", "priority": "core", "done": False}]},
    ],
}
DB = {
    "Virtual Screening": {"cost": "low", "throughput": "high", "timescale": "days", "prerequisites": ["Pocket Detection"], "category": "Docking"},
    "Kinase Assay": {"cost": "medium", "throughput": "high", "timescale": "days", "prerequisites": ["Recombinant protein production"], "category": "Biochemistry"},
    "Surface Plasmon Resonance": {"cost": "medium", "throughput": "medium", "timescale": "days", "prerequisites": ["Recombinant protein production"], "category": "Biophysics"},
    "Cryo-EM": {"cost": "high", "throughput": "low", "timescale": "months", "prerequisites": ["Recombinant protein production"], "category": "Structure"},
    "Microsomal Stability": {"cost": "low", "throughput": "high", "timescale": "days", "prerequisites": [], "category": "ADME/DMPK"},
    "In Vivo PK": {"cost": "high", "throughput": "low", "timescale": "weeks", "prerequisites": ["Microsomal Stability", "In Vivo PK"], "category": "PK"},
}


def _flow():
    return bf.build_flow(PLAN, DB)


def test_five_stages_fold_to_three():
    f = _flow()
    assert [s["group"] for s in f["stages"]] == ["Hit", "Lead", "PCC"]


def test_hit_group_draws_from_both_hit_stages():
    f = _flow()
    hit = next(s for s in f["stages"] if s["group"] == "Hit")
    assert set(hit["source_stages"]) == {"Hit Identification", "Hit Validation"}


def test_duplicate_method_merged_core_wins():
    # Kinase Assay is supporting in Hit Validation but core in Hit Identification -> merged as core, once
    f = _flow()
    hit = next(s for s in f["stages"] if s["group"] == "Hit")
    kin = [a for a in hit["assays"] if a["method"] == "Kinase Assay"]
    assert len(kin) == 1 and kin[0]["is_core"] is True


def test_difficulty_bands():
    # cheap high-throughput, no gating -> Low
    assert bf.band(bf.difficulty_score(DB["Virtual Screening"], done=False, well_reported=False)) == "Low"
    # cryo-EM: high cost + low throughput + months + protein -> High
    assert bf.difficulty_score(DB["Cryo-EM"], False, False) >= 6
    assert bf.band(bf.difficulty_score(DB["Cryo-EM"], False, False)) == "High"


def test_landscape_done_reduces_score():
    meta = DB["Surface Plasmon Resonance"]
    assert bf.difficulty_score(meta, done=True, well_reported=False) == \
        bf.difficulty_score(meta, done=False, well_reported=False) - 1


def test_in_vivo_prereq_adds_gate():
    # In Vivo PK prereq itself -> +2 in-vivo gate
    hi = bf.difficulty_score(DB["In Vivo PK"], False, False)
    assert bf.band(hi) == "High"


def test_difficulty_counts_sum_to_assay_total():
    f = _flow()
    n = sum(len(s["assays"]) for s in f["stages"])
    c = f["difficulty_counts"]
    assert c["Low"] + c["Medium"] + c["High"] == n


def test_coverage_hit_count_marks_well_reported():
    cov = {"coverage": {"Cryo-EM": {"hit_count": 50}}}
    f = bf.build_flow(PLAN, DB, coverage=cov)
    cryo = next(a for s in f["stages"] for a in s["assays"] if a["method"] == "Cryo-EM")
    assert cryo["lit_count"] == 50  # well_reported (>=20) -> one point shaved off baseline
    assert cryo["difficulty_score"] == bf.difficulty_score(DB["Cryo-EM"], False, False) - 1


def test_confirmed_false_zeroes_literature_signal():
    cov = {"coverage": {"Cryo-EM": {"hit_count": 50, "confirmed": False}}}
    f = bf.build_flow(PLAN, DB, coverage=cov)
    cryo = next(a for s in f["stages"] for a in s["assays"] if a["method"] == "Cryo-EM")
    assert cryo["lit_count"] == 0
    # not well_reported -> no discount vs baseline
    assert cryo["difficulty_score"] == bf.difficulty_score(DB["Cryo-EM"], False, False)


def test_confirmed_true_marks_well_reported():
    cov = {"coverage": {"Cryo-EM": {"hit_count": 3, "confirmed": True}}}
    f = bf.build_flow(PLAN, DB, coverage=cov)
    cryo = next(a for s in f["stages"] for a in s["assays"] if a["method"] == "Cryo-EM")
    assert cryo["lit_count"] == 3
    # confirmed True -> well_reported even though count (3) is below WELL_REPORTED_HITS
    assert cryo["difficulty_score"] == bf.difficulty_score(DB["Cryo-EM"], False, False) - 1


def test_confirmed_uncertain_no_well_reported():
    cov = {"coverage": {"Cryo-EM": {"hit_count": 50, "confirmed": "uncertain"}}}
    f = bf.build_flow(PLAN, DB, coverage=cov)
    cryo = next(a for s in f["stages"] for a in s["assays"] if a["method"] == "Cryo-EM")
    assert cryo["lit_count"] == 50
    assert cryo["difficulty_score"] == bf.difficulty_score(DB["Cryo-EM"], False, False)


def test_confirmed_string_false_is_normalized():
    # a hand-edited/mis-serialized string "false" must behave like boolean False,
    # not silently fall through to the legacy count-keeping path.
    cov = {"coverage": {"Cryo-EM": {"hit_count": 50, "confirmed": "false"}}}
    f = bf.build_flow(PLAN, DB, coverage=cov)
    cryo = next(a for s in f["stages"] for a in s["assays"] if a["method"] == "Cryo-EM")
    assert cryo["lit_count"] == 0
    assert cryo["difficulty_score"] == bf.difficulty_score(DB["Cryo-EM"], False, False)


def test_confirmed_string_true_is_normalized():
    cov = {"coverage": {"Cryo-EM": {"hit_count": 3, "confirmed": "TRUE"}}}
    f = bf.build_flow(PLAN, DB, coverage=cov)
    cryo = next(a for s in f["stages"] for a in s["assays"] if a["method"] == "Cryo-EM")
    assert cryo["lit_count"] == 3
    assert cryo["difficulty_score"] == bf.difficulty_score(DB["Cryo-EM"], False, False) - 1
