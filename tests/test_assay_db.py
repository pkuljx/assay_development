import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc

REQUIRED = {"wet_dry", "category", "level", "measures", "question", "sample",
            "throughput", "cost", "timescale", "prerequisites", "typical_readout", "default_stages"}
WET_DRY = {"wet", "dry"}
TP = {"low", "medium", "high"}
TS = {"hours", "days", "weeks", "months"}
STAGES = {"Hit Identification", "Hit Validation", "MOA Validation", "Lead Optimization", "PCC"}

# every method the playbook references must have a DB entry (also re-checked in test_recommend)
PLAYBOOK_METHODS = {
 "Virtual Screening", "AutoDock Vina", "DiffDock", "Pocket Detection", "Covalent Docking", "Kinase Assay",
 "ATP Competition", "Fluorescence Polarization", "Functional Activation Assay", "Allosteric Modulation Assay",
 "Surface Plasmon Resonance", "Microscale Thermophoresis", "Isothermal Titration Calorimetry",
 "Thermal Shift Assay (DSF/TSA)", "Cell Viability", "X-ray Crystallography", "Cryo-EM", "HDX-MS",
 "Molecular Dynamics", "Enhanced Sampling MD", "Free Energy Perturbation", "MM/GBSA / MM/PBSA", "QSAR / ML Models",
 "CRISPR / RNAi Perturbation", "Co-Immunoprecipitation", "Western Blot", "Proteomics",
 "Patch Clamp / Electrophysiology", "Calcium Flux", "cAMP Assay", "Ternary Complex Assay",
 "Cellular Degradation (HiBiT)", "E3 Ligase Binding", "Target-E3 Proximity", "Ubiquitination Assay",
 "Covalent Occupancy", "kinact/Ki Determination", "Selectivity / Kinome Profiling", "Microsomal Stability",
 "CYP Inhibition", "Permeability (Caco-2/PAMPA)", "Plasma Protein Binding", "Solubility", "Cardiotoxicity",
 "In Vivo PK", "Brain Penetration", "Efficacy Model", "Biomarker / PD", "Toxicology / Safety", "Genotoxicity"}


def _db():
    return pc.read_json(os.path.join(os.path.dirname(__file__), "..", "data", "assay_db.json"))


def test_db_keys_are_ontology_canonicals():
    canon = {t["canonical"] for t in pc.load_ontology()}
    missing = [k for k in _db() if k not in canon]
    assert not missing, f"assay_db keys not in ontology: {missing}"


def test_db_covers_full_ontology():
    # every ontology canonical must have an assay_db entry, so --scope full graphs
    # cover the whole method library.
    canon = {t["canonical"] for t in pc.load_ontology()}
    missing = [c for c in canon if c not in _db()]
    assert not missing, f"ontology canonicals missing from assay_db: {missing}"


def test_db_covers_all_playbook_methods():
    missing = [m for m in PLAYBOOK_METHODS if m not in _db()]
    assert not missing, f"assay_db missing playbook methods: {missing}"


def test_db_entries_valid():
    for k, v in _db().items():
        assert REQUIRED <= set(v), f"{k} missing fields: {REQUIRED - set(v)}"
        assert v["wet_dry"] in WET_DRY, f"{k} bad wet_dry"
        assert v["throughput"] in TP and v["cost"] in TP, f"{k} bad throughput/cost"
        assert v["timescale"] in TS, f"{k} bad timescale"
        assert set(v["default_stages"]) <= STAGES, f"{k} bad default_stages"
        assert isinstance(v["prerequisites"], list)


STAGE_ORDER = ["Hit Identification", "Hit Validation", "MOA Validation", "Lead Optimization", "PCC"]
PROFILES = {"inhibitor", "activator", "allosteric", "degrader", "covalent", "_default"}


def _playbook():
    return pc.read_json(os.path.join(os.path.dirname(__file__), "..", "data", "playbook.json"))["profiles"]


def test_playbook_has_all_profiles_and_stages():
    pb = _playbook()
    assert PROFILES <= set(pb), f"missing profiles: {PROFILES - set(pb)}"
    for name, prof in pb.items():
        assert set(prof["stages"]) == set(STAGE_ORDER), f"{name} stages wrong"


def test_playbook_methods_exist_in_ontology_and_db():
    canon = {t["canonical"] for t in pc.load_ontology()}
    db = _db()
    for name, prof in _playbook().items():
        for stage, rec in prof["stages"].items():
            for m in rec["core"] + rec["supporting"]:
                assert m in canon, f"{name}/{stage}: '{m}' not in ontology"
                assert m in db, f"{name}/{stage}: '{m}' not in assay_db"
