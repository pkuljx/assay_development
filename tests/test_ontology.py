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


def test_cellular_coverage():
    ont = pc.load_ontology()
    txt = ("NEK7 was depleted by siRNA knockdown and CRISPR. Interaction was shown by "
           "co-immunoprecipitation and confirmed by RT-qPCR and immunohistochemistry (IHC). "
           "Pyroptosis was measured by LDH release; ASC speck formation reported inflammasome "
           "assembly. Target engagement used CETSA.")
    canon = {h["canonical"] for h in pc.match_terms(txt, ont)}
    for expected in ["CRISPR / RNAi Perturbation", "Co-Immunoprecipitation", "qPCR",
                     "Immunohistochemistry", "Pyroptosis / LDH Release",
                     "Inflammasome Assembly (ASC speck)", "CETSA (Cellular Thermal Shift)"]:
        assert expected in canon, f"missing cellular term: {expected}"


def test_animal_dmpk_coverage():
    ont = pc.load_ontology()
    txt = ("ADME: microsomal stability, CYP inhibition, Caco-2 permeability, plasma protein "
           "binding, and brain penetration across the blood-brain barrier were assessed. Efficacy "
           "used a DSS-induced colitis model. Cardiac safety used a hERG assay.")
    canon = {h["canonical"] for h in pc.match_terms(txt, ont)}
    for expected in ["Microsomal Stability", "CYP Inhibition", "Permeability (Caco-2/PAMPA)",
                     "Plasma Protein Binding", "Brain Penetration",
                     "Inflammatory/Autoimmune Disease Model", "Cardiotoxicity"]:
        assert expected in canon, f"missing animal/DMPK term: {expected}"


def test_degrader_modality_coverage():
    ont = pc.load_ontology()
    txt = ("The molecular glue induced a ternary complex (TR-FRET ternary assay). In vitro "
           "ubiquitination was measured; cellular degradation used a HiBiT assay with DC50/Dmax. "
           "CRBN binding (E3 ligase binding) and target-E3 proximity by NanoBRET were confirmed.")
    canon = {h["canonical"] for h in pc.match_terms(txt, ont)}
    for expected in ["Ternary Complex Assay", "Ubiquitination Assay", "Cellular Degradation (HiBiT)",
                     "E3 Ligase Binding", "Target-E3 Proximity"]:
        assert expected in canon, f"missing degrader term: {expected}"


def test_activator_covalent_coverage():
    ont = pc.load_ontology()
    txt = ("The agonist showed a functional activation assay EC50. A positive allosteric modulator "
           "shifted the curve (allosteric modulation). The covalent inhibitor occupancy was measured "
           "by intact protein mass spectrometry, and kinact/Ki was determined.")
    canon = {h["canonical"] for h in pc.match_terms(txt, ont)}
    for expected in ["Functional Activation Assay", "Allosteric Modulation Assay",
                     "Covalent Occupancy", "kinact/Ki Determination"]:
        assert expected in canon, f"missing activator/covalent term: {expected}"


def test_computational_coverage():
    ont = pc.load_ontology()
    txt = ("Binding free energy by MM/GBSA. Enhanced sampling via metadynamics. Homology modeling "
           "with MODELLER; RoseTTAFold used for the complex. Induced fit docking and virtual "
           "screening were performed. Thermodynamic integration and a QSAR model complemented.")
    canon = {h["canonical"] for h in pc.match_terms(txt, ont)}
    for expected in ["MM/GBSA / MM/PBSA", "Enhanced Sampling MD", "Homology Modeling", "RoseTTAFold",
                     "Induced Fit / Ensemble Docking", "Virtual Screening",
                     "Thermodynamic Integration", "QSAR / ML Models"]:
        assert expected in canon, f"missing computational term: {expected}"
