import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc


def test_load_ontology_nonempty():
    ont = pc.load_ontology()
    assert len(ont) >= 20
    assert all({"canonical", "aliases", "category", "level"} <= set(t) for t in ont)


def test_match_terms_finds_hits_with_context():
    ont = pc.load_ontology()
    txt = "Binding was measured by SPR on a Biacore T200. Docking used DiffDock. Cells assessed by western blot."
    hits = pc.match_terms(txt, ont)
    canon = {h["canonical"] for h in hits}
    assert "Surface Plasmon Resonance" in canon
    assert "DiffDock" in canon
    assert "Western Blot" in canon
    spr = next(h for h in hits if h["canonical"] == "Surface Plasmon Resonance")
    assert "Biacore" in spr["context"] and spr["level"] == "Protein"


def test_match_terms_word_boundary_no_false_pk():
    ont = pc.load_ontology()
    hits = pc.match_terms("The peak area was integrated.", ont)  # must not match PK inside 'peak'
    assert "In Vivo PK" not in {h["canonical"] for h in hits}


def test_biophysics_coverage():
    ont = pc.load_ontology()
    txt = ("Binding was assessed by ITC, nanoDSF on a Prometheus instrument, a thermal shift "
           "assay (TSA), bio-layer interferometry (BLI) on Octet, SEC-MALS, native mass "
           "spectrometry, and affinity selection mass spectrometry (ASMS).")
    canon = {h["canonical"] for h in pc.match_terms(txt, ont)}
    for expected in ["Isothermal Titration Calorimetry", "nanoDSF", "Thermal Shift Assay (DSF/TSA)",
                     "Bio-Layer Interferometry", "SEC-MALS", "Native Mass Spectrometry",
                     "Affinity Selection Mass Spectrometry"]:
        assert expected in canon, f"missing biophysics term: {expected}"


def test_biochemistry_coverage():
    ont = pc.load_ontology()
    txt = ("Compounds were profiled in an FP assay (fluorescence polarization), an HTRF assay, "
           "a TR-FRET binding assay, and an AlphaScreen counter-screen.")
    canon = {h["canonical"] for h in pc.match_terms(txt, ont)}
    for expected in ["Fluorescence Polarization", "HTRF", "TR-FRET", "AlphaScreen / AlphaLISA"]:
        assert expected in canon, f"missing biochemistry term: {expected}"
