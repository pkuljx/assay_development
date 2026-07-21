import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_validation as bv
import fetch_orthologs as fo


def _meta(cat, wd="wet", cost="low"):
    return {"category": cat, "wet_dry": wd, "cost": cost, "throughput": "medium",
            "timescale": "days", "question": "q?", "prerequisites": []}


DB = {
    "Microscale Thermophoresis": _meta("Biophysics"),
    "Surface Plasmon Resonance": _meta("Biophysics"),
    "Kinase Assay": _meta("Biochemistry"),
    "Reporter Gene Assay": _meta("Cell-Functional"),
    "Western Blot": _meta("Cell-Mechanistic"),
    "Cryo-EM": _meta("Structure", cost="high"),
    "In Vivo PK": _meta("PK", "wet", "high"),
    "Efficacy Model": _meta("Efficacy", "wet", "high"),
    "Toxicology / Safety": _meta("Safety", "wet", "high"),
}
SPECIES = {"identity": {"mouse": 86.9, "rat": 87.9, "dog": 79.8, "monkey": 97.5}}


def test_four_invitro_domains_and_three_invivo_arms():
    out = bv.build_candidates(DB, {"gene": "X"}, cards=None, species=SPECIES)
    assert [d["domain"] for d in out["domains"]] == [n for n, _ in bv.DOMAINS]
    assert [iv["purpose"] for iv in out["invivo"]] == ["PK", "Efficacy", "Toxicity"]


def test_domain_category_mapping():
    out = bv.build_candidates(DB, {"gene": "X"})
    bio = next(d for d in out["domains"] if d["domain"].startswith("Biophysics"))
    methods = {c["method"] for c in bio["candidates"]}
    assert {"Microscale Thermophoresis", "Surface Plasmon Resonance"} <= methods
    cell = next(d for d in out["domains"] if d["domain"].startswith("Cellular"))
    cats = {c["category"] for c in cell["candidates"]}
    assert cats <= {"Cell-Functional", "Cell-Mechanistic"}


def test_done_merges_landscape_via_alias():
    # card uses the alias "MST" -> should mark the canonical candidate done
    out = bv.build_candidates(DB, {"gene": "X"}, cards=[{"method": "MST"}])
    bio = next(d for d in out["domains"] if d["domain"].startswith("Biophysics"))
    done = {c["method"]: c["done"] for c in bio["candidates"]}
    assert done["Microscale Thermophoresis"] is True
    assert done["Surface Plasmon Resonance"] is False


def test_species_passthrough_and_invivo_category():
    out = bv.build_candidates(DB, {"gene": "X"}, species=SPECIES)
    assert out["species"]["identity"]["monkey"] == 97.5
    tox = next(iv for iv in out["invivo"] if iv["purpose"] == "Toxicity")
    assert tox["category"] == "Safety"
    assert "Toxicology / Safety" in {c["method"] for c in tox["candidates"]}


def test_identity_metric():
    assert fo._identity("MKTAYIAKQR", "MKTAYIAKQR") == 100.0
    partial = fo._identity("MKTAYIAKQR", "MKTAYIAKQQ")
    assert 0 < partial < 100
