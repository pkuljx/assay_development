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
