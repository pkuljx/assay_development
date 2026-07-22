import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_workflow as bw

PLAN = {"target": "NEK7", "profile": "inhibitor", "stages": [
    {"stage": "Hit Identification", "recommended": [{"method": "Virtual Screening", "priority": "core", "done": False}]},
    {"stage": "Hit Validation", "recommended": [{"method": "Surface Plasmon Resonance", "priority": "core", "done": True}]},
    {"stage": "Lead Optimization", "recommended": [{"method": "Selectivity / Kinome Profiling", "priority": "core", "done": False}]},
    {"stage": "PCC", "recommended": [{"method": "In Vivo PK", "priority": "core", "done": False}]},
]}
VALIDATION = {
    "species_identity": {"mouse": 97.7, "dog": 99.3},
    "invitro_domains": [
        {"domain": "Biophysics — direct binding", "selected": [
            {"method": "Surface Plasmon Resonance", "principle": "surface kinetics"},
            {"method": "Microscale Thermophoresis", "principle": "solution"}]},
        {"domain": "Functional activity — interface competition", "selected": [
            {"method": "AlphaScreen / AlphaLISA", "principle": "bead proximity"},
            {"method": "HTRF", "principle": "FRET"}]},
        {"domain": "Cellular / functional", "selected": [
            {"method": "Proximity Labeling / PLA", "principle": "in-situ"},
            {"method": "Inflammasome Assembly (ASC speck)", "principle": "assembly"}]},
        {"domain": "Structure / binding mode", "selected": [
            {"method": "Cryo-EM", "principle": "complex"},
            {"method": "HDX-MS", "principle": "footprint"}]},
    ],
    "invivo_species": [
        {"purpose": "Pharmacokinetics (PK)", "recommended": "Rat"},
        {"purpose": "Efficacy", "recommended": "Mouse"},
        {"purpose": "Toxicology / Safety", "recommended": "Dog"},
    ],
}
FLOW = {"stages": [{"assays": [{"method": "Surface Plasmon Resonance", "done": True}]}]}


def _stage(wf, key):
    return next(s for s in wf["stages"] if s["key"] == key)

def _box(wf, key, header_substr):
    return next(b for b in _stage(wf, key)["boxes"] if header_substr.lower() in b["h"].lower())


def test_four_fixed_stages_present():
    wf = bw.build_workflow(PLAN)
    assert [s["key"] for s in wf["stages"]] == ["s1", "s2", "s3", "s4"]
    assert _stage(wf, "s1")["sub"] == "Hit Identification"
    assert _stage(wf, "s4")["sub"] == "Candidate Selection"


def test_row_and_box_shape():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    for s in wf["stages"]:
        for b in s["boxes"]:
            assert set(b) >= {"grp", "h", "opt", "rows"}
            for r in b["rows"]:
                assert set(r) == {"t", "opt"} and isinstance(r["t"], str) and isinstance(r["opt"], bool)


def test_validation_selected_maps_to_boxes_second_is_dashed():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    te = _box(wf, "s1", "Target Engagement")
    assert te["rows"][0]["t"].endswith("surface kinetics") or "Surface Plasmon Resonance" in te["rows"][0]["t"]
    assert te["rows"][0]["opt"] is False and te["rows"][1]["opt"] is True  # 2nd orthogonal -> dashed
    moa = _box(wf, "s1", "MOA Confirmation")
    assert "AlphaScreen" in moa["rows"][0]["t"]
    exp = _box(wf, "s3", "MOA Exploration")
    assert any("Cryo-EM" in r["t"] for r in exp["rows"])


def test_reported_methods_get_check_prefix():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    te = _box(wf, "s1", "Target Engagement")
    assert te["rows"][0]["t"].startswith("✓ ")  # SPR reported (flow done + val selected)


def test_builtin_admet_rows_present():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    t1 = _box(wf, "s1", "Tier 1 ADMET")
    assert any("Caco-2" in r["t"] for r in t1["rows"])
    drf = next(b for b in next(s for s in wf["stages"] if s["key"] == "s4")["boxes"] if b["h"] == "DRF")
    assert any("14 d" in r["t"] for r in drf["rows"])
    met = _box(wf, "s4", "Met ID")
    assert any("h / m / d / r / mk" in r["t"] for r in met["rows"])


def test_cellfill_placeholders_present():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    pv = _box(wf, "s1", "Pathway Validation")
    assert any("⟨" in r["t"] for r in pv["rows"])


def test_invivo_species_seeded():
    wf = bw.build_workflow(PLAN, VALIDATION, FLOW)
    pd = _box(wf, "s3", "In vivo acute PD")
    assert any("Mouse" in r["t"] for r in pd["rows"])
    assert wf["species_identity"]["dog"] == 99.3


def test_graceful_without_validation():
    wf = bw.build_workflow(PLAN)  # no validation/flow
    assert [s["key"] for s in wf["stages"]] == ["s1", "s2", "s3", "s4"]
    te = _box(wf, "s1", "Target Engagement")
    assert len(te["rows"]) >= 1  # fell back to plan / placeholder, no crash
    assert wf["species_identity"] == {}
