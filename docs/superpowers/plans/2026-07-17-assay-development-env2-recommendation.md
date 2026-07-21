# assay-development Environment 2 (Assay Ontology DB + Stage-Based Recommendation Engine) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the assay ontology into a rich wet/dry knowledge base and build a modality-aware, stage-based recommendation engine that emits a target-specific development roadmap (with gap analysis against the Environment 1 landscape), delivered as `plan.json` + a self-contained `development_plan.html`.

**Architecture:** Same house style as Environment 1. Deterministic scripts (`recommend.py`, `render_plan.py`) compute recommendations from editable data files (`assay_db.json`, `playbook.json`) that reference the existing `ontology.json` canonicals; Claude adds target-specific prioritization + rationale. Optional dependency on Environment 1's `cards.json` enables gap analysis.

**Tech Stack:** Python 3.11 (conda env `skill`), stdlib only for Env 2 (no network). pytest for pure logic. Reuses `scripts/playbook_common.py` (read_json/write_json/load_ontology).

## Global Constraints

- **Env:** run scripts with `/data/jinxin.liu/miniconda3/envs/skill/bin/python`.
- **Location:** everything under `/data/jinxin.liu/skills/assay_development/`. Runtime artifacts (`plan.json`, `development_plan.html`) go to a caller `--workdir`, never the skill dir (already in `.gitignore`; add `plan.json`/`development_plan.html`).
- **Data references ontology:** every `canonical` used in `playbook.json` and every key in `assay_db.json` MUST exist in `data/ontology.json` (122 terms). Guaranteed by a consistency test.
- **Field vocabularies (exact):** `wet_dry` ∈ {`wet`,`dry`}; `throughput`/`cost` ∈ {`low`,`medium`,`high`}; `timescale` ∈ {`hours`,`days`,`weeks`,`months`}; `priority` ∈ {`core`,`supporting`}.
- **Stages (canonical order):** `Hit Identification`, `Hit Validation`, `MOA Validation`, `Lead Optimization`, `PCC`.
- **Profiles (v1):** `inhibitor`, `activator`, `allosteric`, `degrader`, `covalent`, `_default`.
- **No silent fallback:** unresolved modality/mechanism → `_default` profile, logged to stderr.
- **Verification:** pure logic → pytest; end-to-end → live run on NEK7 with expected observable output.
- **Ontology step already done:** the degrader/activator/covalent methods (§6a of the spec) are already in `ontology.json` (commit prior to this plan). This plan starts at the assay DB.
- **Commit** at the end of every task.

## File Structure

| Path | Responsibility |
|---|---|
| `data/assay_db.json` | Rich per-method attributes, keyed by ontology canonical |
| `data/playbook.json` | Profile × stage → {core[], supporting[], rationale} |
| `scripts/recommend.py` | Profile resolution + playbook expansion + landscape gap analysis → `plan.json` |
| `scripts/render_plan.py` | `plan.json` (+ template) → `development_plan.html` |
| `assets/plan_template.html` | Roadmap report template (5 stages × wet/dry, done/gap markers) |
| `tests/test_assay_db.py` | DB/playbook ↔ ontology consistency + field validation |
| `tests/test_recommend.py` | Profile resolution + done/gap classification (fixtures) |
| `SKILL.md` | Append "Phase 2 — Recommendation & Roadmap" section |

---

## Task 1: `data/assay_db.json` — rich per-method knowledge base + consistency test

**Files:**
- Create: `data/assay_db.json`
- Test: `tests/test_assay_db.py`

**Interfaces:**
- Consumes: `data/ontology.json` (122 canonicals), `playbook_common.load_ontology`.
- Produces: `assay_db.json` = object keyed by ontology `canonical` → `{wet_dry, category, level, measures, question, sample, throughput, cost, timescale, prerequisites[], typical_readout, default_stages[]}`.

**Required keys (must all be present — these are every method the Task-2 playbook references):**
`Virtual Screening, AutoDock Vina, DiffDock, Pocket Detection, Covalent Docking, Kinase Assay, ATP Competition, Fluorescence Polarization, Functional Activation Assay, Allosteric Modulation Assay, Surface Plasmon Resonance, Microscale Thermophoresis, Isothermal Titration Calorimetry, Thermal Shift Assay (DSF/TSA), Cell Viability, X-ray Crystallography, Cryo-EM, HDX-MS, Molecular Dynamics, Enhanced Sampling MD, Free Energy Perturbation, MM/GBSA / MM/PBSA, QSAR / ML Models, CRISPR / RNAi Perturbation, Co-Immunoprecipitation, Western Blot, Proteomics, Patch Clamp / Electrophysiology, Calcium Flux, cAMP Assay, Ternary Complex Assay, Cellular Degradation (HiBiT), E3 Ligase Binding, Target-E3 Proximity, Ubiquitination Assay, Covalent Occupancy, kinact/Ki Determination, Selectivity / Kinome Profiling, Microsomal Stability, CYP Inhibition, Permeability (Caco-2/PAMPA), Plasma Protein Binding, Solubility, Cardiotoxicity, In Vivo PK, Brain Penetration, Efficacy Model, Biomarker / PD, Toxicology / Safety, Genotoxicity`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_assay_db.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc

REQUIRED = {"wet_dry","category","level","measures","question","sample",
            "throughput","cost","timescale","prerequisites","typical_readout","default_stages"}
WET_DRY = {"wet","dry"}; TP = {"low","medium","high"}; TS = {"hours","days","weeks","months"}
STAGES = {"Hit Identification","Hit Validation","MOA Validation","Lead Optimization","PCC"}

# every method the playbook references must have a DB entry (also re-checked in test_recommend)
PLAYBOOK_METHODS = {
 "Virtual Screening","AutoDock Vina","DiffDock","Pocket Detection","Covalent Docking","Kinase Assay",
 "ATP Competition","Fluorescence Polarization","Functional Activation Assay","Allosteric Modulation Assay",
 "Surface Plasmon Resonance","Microscale Thermophoresis","Isothermal Titration Calorimetry",
 "Thermal Shift Assay (DSF/TSA)","Cell Viability","X-ray Crystallography","Cryo-EM","HDX-MS",
 "Molecular Dynamics","Enhanced Sampling MD","Free Energy Perturbation","MM/GBSA / MM/PBSA","QSAR / ML Models",
 "CRISPR / RNAi Perturbation","Co-Immunoprecipitation","Western Blot","Proteomics",
 "Patch Clamp / Electrophysiology","Calcium Flux","cAMP Assay","Ternary Complex Assay",
 "Cellular Degradation (HiBiT)","E3 Ligase Binding","Target-E3 Proximity","Ubiquitination Assay",
 "Covalent Occupancy","kinact/Ki Determination","Selectivity / Kinome Profiling","Microsomal Stability",
 "CYP Inhibition","Permeability (Caco-2/PAMPA)","Plasma Protein Binding","Solubility","Cardiotoxicity",
 "In Vivo PK","Brain Penetration","Efficacy Model","Biomarker / PD","Toxicology / Safety","Genotoxicity"}

def _db():
    return pc.read_json(os.path.join(os.path.dirname(__file__), "..", "data", "assay_db.json"))

def test_db_keys_are_ontology_canonicals():
    canon = {t["canonical"] for t in pc.load_ontology()}
    missing = [k for k in _db() if k not in canon]
    assert not missing, f"assay_db keys not in ontology: {missing}"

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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_assay_db.py -q`
Expected: FAIL — `FileNotFoundError`/collection error (assay_db.json missing).

- [ ] **Step 3: Author `data/assay_db.json`**

Write one entry per canonical in the Required-keys list. Schema (fill honestly per method; keep values in the allowed vocabularies):

```json
{
  "Surface Plasmon Resonance": {
    "wet_dry": "wet", "category": "Biophysics", "level": "Protein",
    "measures": "Real-time label-free binding kinetics and affinity",
    "question": "Does the compound bind the target directly, and how tightly?",
    "sample": "Purified protein + chip immobilization", "throughput": "medium",
    "cost": "medium", "timescale": "days", "prerequisites": ["Recombinant protein production"],
    "typical_readout": "KD, kon, koff", "default_stages": ["Hit Validation"]
  },
  "Virtual Screening": {
    "wet_dry": "dry", "category": "Docking", "level": "Computational",
    "measures": "Ranked docking of a compound library against the pocket",
    "question": "Which library compounds are plausible binders to prioritize?",
    "sample": "3D structure or model + compound library", "throughput": "high",
    "cost": "low", "timescale": "days", "prerequisites": ["Pocket Detection"],
    "typical_readout": "Docking score ranking", "default_stages": ["Hit Identification"]
  },
  "Ternary Complex Assay": {
    "wet_dry": "wet", "category": "Degrader Assay", "level": "Protein",
    "measures": "Formation/stability of target-glue-E3 ternary complex",
    "question": "Does the molecule induce a productive target-E3 ternary complex?",
    "sample": "Purified target + E3 (+ tags)", "throughput": "medium", "cost": "medium",
    "timescale": "days", "prerequisites": ["Recombinant protein production"],
    "typical_readout": "TR-FRET/AlphaLISA signal, cooperativity alpha",
    "default_stages": ["Hit Identification", "Hit Validation"]
  },
  "Cellular Degradation (HiBiT)": {
    "wet_dry": "wet", "category": "Degrader Assay", "level": "Cell",
    "measures": "Time/dose-dependent loss of target protein in cells",
    "question": "Does the degrader reduce cellular target levels (DC50/Dmax)?",
    "sample": "HiBiT/endogenous tagged cell line", "throughput": "high", "cost": "medium",
    "timescale": "days", "prerequisites": [], "typical_readout": "DC50, Dmax, kdeg",
    "default_stages": ["Hit Identification", "Hit Validation"]
  },
  "Microsomal Stability": {
    "wet_dry": "wet", "category": "ADME/DMPK", "level": "ADME",
    "measures": "Metabolic turnover in liver microsomes",
    "question": "Is the compound metabolically stable enough to progress?",
    "sample": "Liver microsomes + compound", "throughput": "high", "cost": "low",
    "timescale": "days", "prerequisites": [], "typical_readout": "CLint, t1/2",
    "default_stages": ["Lead Optimization"]
  },
  "Free Energy Perturbation": {
    "wet_dry": "dry", "category": "Free Energy", "level": "Computational",
    "measures": "Alchemical relative binding free energy between analogs",
    "question": "Which analog modification improves potency, before synthesis?",
    "sample": "High-quality complex structure", "throughput": "medium", "cost": "high",
    "timescale": "days", "prerequisites": ["X-ray Crystallography"],
    "typical_readout": "ddG (kcal/mol)", "default_stages": ["Lead Optimization"]
  },
  "In Vivo PK": {
    "wet_dry": "wet", "category": "PK", "level": "Animal",
    "measures": "Systemic exposure after IV/PO dosing in rodents",
    "question": "What is the exposure/half-life/bioavailability in vivo?",
    "sample": "Rodents + bioanalysis", "throughput": "low", "cost": "high",
    "timescale": "weeks", "prerequisites": ["Microsomal Stability"],
    "typical_readout": "AUC, Cmax, t1/2, F%", "default_stages": ["PCC"]
  },
  "Cryo-EM": {
    "wet_dry": "wet", "category": "Structure", "level": "Protein",
    "measures": "Near-atomic 3D structure of the (complex) by single-particle cryo-EM",
    "question": "What is the binding mode / mechanism at the structural level?",
    "sample": "Purified (complex), grids", "throughput": "low", "cost": "high",
    "timescale": "months", "prerequisites": ["Recombinant protein production"],
    "typical_readout": "3D density + model", "default_stages": ["MOA Validation"]
  }
}
```
> Author the remaining Required-keys methods with the same field set (wet-lab assays → `wet`; docking/MD/FEP/QSAR/ADMET → `dry`). Keep `category`/`level` matching the ontology entry. The three tests enforce completeness + validity.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_assay_db.py -q`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add data/assay_db.json tests/test_assay_db.py
git commit -q -m "feat: assay_db knowledge base (wet/dry per-method attributes)" && echo COMMITTED
```

---

## Task 2: `data/playbook.json` — profile × stage recommendations + consistency test

**Files:**
- Create: `data/playbook.json`
- Modify: `tests/test_assay_db.py` (append playbook↔ontology/db consistency test)

**Interfaces:**
- Consumes: `ontology.json`, `assay_db.json`.
- Produces: `playbook.json` = `{"profiles": {<profile>: {"label": str, "stages": {<stage>: {"core":[], "supporting":[], "rationale": str}}}}}`.

- [ ] **Step 1: Write `data/playbook.json`** (exact content)

```json
{
  "profiles": {
    "inhibitor": {
      "label": "Small-molecule inhibitor (orthosteric / ATP-competitive)",
      "stages": {
        "Hit Identification": {"core": ["Virtual Screening", "AutoDock Vina", "Kinase Assay"], "supporting": ["DiffDock", "Pocket Detection", "Fluorescence Polarization"], "rationale": "Find chemical starting points computationally and confirm biochemical inhibition."},
        "Hit Validation": {"core": ["Surface Plasmon Resonance", "Kinase Assay", "Thermal Shift Assay (DSF/TSA)"], "supporting": ["Isothermal Titration Calorimetry", "Microscale Thermophoresis", "Cell Viability"], "rationale": "Confirm direct binding, biochemical potency, and cellular activity."},
        "MOA Validation": {"core": ["X-ray Crystallography", "ATP Competition"], "supporting": ["Cryo-EM", "HDX-MS", "Molecular Dynamics", "CRISPR / RNAi Perturbation"], "rationale": "Establish binding mode and mechanism of inhibition."},
        "Lead Optimization": {"core": ["Selectivity / Kinome Profiling", "Microsomal Stability", "Permeability (Caco-2/PAMPA)"], "supporting": ["CYP Inhibition", "Plasma Protein Binding", "Solubility", "Cardiotoxicity", "Free Energy Perturbation", "MM/GBSA / MM/PBSA"], "rationale": "Optimize selectivity, potency, and DMPK/safety liabilities."},
        "PCC": {"core": ["In Vivo PK", "Efficacy Model", "Toxicology / Safety"], "supporting": ["Biomarker / PD", "Genotoxicity"], "rationale": "Demonstrate in vivo exposure, efficacy, and preliminary safety."}
      }
    },
    "activator": {
      "label": "Small-molecule activator / agonist",
      "stages": {
        "Hit Identification": {"core": ["Virtual Screening", "Functional Activation Assay"], "supporting": ["AutoDock Vina", "Pocket Detection"], "rationale": "Screen for compounds that increase target activity."},
        "Hit Validation": {"core": ["Functional Activation Assay", "Surface Plasmon Resonance"], "supporting": ["Microscale Thermophoresis", "Thermal Shift Assay (DSF/TSA)", "Patch Clamp / Electrophysiology", "Calcium Flux", "cAMP Assay"], "rationale": "Confirm binding and a genuine functional activation readout."},
        "MOA Validation": {"core": ["Cryo-EM", "Functional Activation Assay"], "supporting": ["X-ray Crystallography", "HDX-MS", "Molecular Dynamics", "Enhanced Sampling MD", "CRISPR / RNAi Perturbation"], "rationale": "Explain how binding drives the active conformation."},
        "Lead Optimization": {"core": ["Selectivity / Kinome Profiling", "Microsomal Stability", "Permeability (Caco-2/PAMPA)"], "supporting": ["CYP Inhibition", "Plasma Protein Binding", "Solubility", "Cardiotoxicity"], "rationale": "Optimize selectivity and DMPK/safety."},
        "PCC": {"core": ["In Vivo PK", "Efficacy Model", "Toxicology / Safety"], "supporting": ["Biomarker / PD", "Brain Penetration"], "rationale": "Show in vivo exposure/efficacy; check CNS exposure if relevant."}
      }
    },
    "allosteric": {
      "label": "Allosteric modulator (PAM / NAM)",
      "stages": {
        "Hit Identification": {"core": ["Virtual Screening", "Allosteric Modulation Assay"], "supporting": ["Functional Activation Assay", "Pocket Detection", "AutoDock Vina"], "rationale": "Find allosteric-site binders and confirm modulation."},
        "Hit Validation": {"core": ["Allosteric Modulation Assay", "Surface Plasmon Resonance"], "supporting": ["Microscale Thermophoresis", "Thermal Shift Assay (DSF/TSA)", "Isothermal Titration Calorimetry"], "rationale": "Confirm binding and cooperativity/modulation."},
        "MOA Validation": {"core": ["Cryo-EM", "HDX-MS"], "supporting": ["X-ray Crystallography", "Molecular Dynamics", "Enhanced Sampling MD", "Allosteric Modulation Assay"], "rationale": "Localize the allosteric site and mechanism."},
        "Lead Optimization": {"core": ["Selectivity / Kinome Profiling", "Microsomal Stability"], "supporting": ["Permeability (Caco-2/PAMPA)", "CYP Inhibition", "Plasma Protein Binding", "MM/GBSA / MM/PBSA"], "rationale": "Optimize selectivity and DMPK."},
        "PCC": {"core": ["In Vivo PK", "Efficacy Model", "Toxicology / Safety"], "supporting": ["Biomarker / PD"], "rationale": "In vivo exposure, efficacy, safety."}
      }
    },
    "degrader": {
      "label": "Molecular glue / PROTAC degrader",
      "stages": {
        "Hit Identification": {"core": ["Ternary Complex Assay", "Cellular Degradation (HiBiT)"], "supporting": ["Virtual Screening", "AutoDock Vina", "E3 Ligase Binding"], "rationale": "Find molecules that induce target-E3 proximity and cellular degradation."},
        "Hit Validation": {"core": ["Cellular Degradation (HiBiT)", "Ternary Complex Assay", "E3 Ligase Binding"], "supporting": ["Surface Plasmon Resonance", "Target-E3 Proximity", "Western Blot"], "rationale": "Confirm DC50/Dmax, ternary complex, and E3 engagement."},
        "MOA Validation": {"core": ["Ubiquitination Assay", "Cryo-EM", "Target-E3 Proximity"], "supporting": ["X-ray Crystallography", "Proteomics", "CRISPR / RNAi Perturbation", "Co-Immunoprecipitation"], "rationale": "Prove ubiquitin transfer, structure of the ternary complex, and degradation dependence."},
        "Lead Optimization": {"core": ["Selectivity / Kinome Profiling", "Microsomal Stability", "Proteomics"], "supporting": ["Permeability (Caco-2/PAMPA)", "Plasma Protein Binding", "Solubility", "CYP Inhibition"], "rationale": "Optimize degradation selectivity (global proteomics) and DMPK."},
        "PCC": {"core": ["In Vivo PK", "Efficacy Model", "Toxicology / Safety"], "supporting": ["Biomarker / PD", "Genotoxicity"], "rationale": "In vivo exposure, degradation-driven efficacy, safety."}
      }
    },
    "covalent": {
      "label": "Covalent inhibitor",
      "stages": {
        "Hit Identification": {"core": ["Covalent Occupancy", "Kinase Assay"], "supporting": ["Virtual Screening", "Covalent Docking"], "rationale": "Detect covalent adduct formation and biochemical inhibition."},
        "Hit Validation": {"core": ["Covalent Occupancy", "kinact/Ki Determination"], "supporting": ["Surface Plasmon Resonance", "X-ray Crystallography"], "rationale": "Quantify covalent kinetics (kinact/Ki) and confirm the adduct."},
        "MOA Validation": {"core": ["X-ray Crystallography", "Covalent Occupancy"], "supporting": ["HDX-MS", "Proteomics", "Molecular Dynamics"], "rationale": "Confirm covalent site and off-target reactivity."},
        "Lead Optimization": {"core": ["Selectivity / Kinome Profiling", "Covalent Occupancy", "Microsomal Stability"], "supporting": ["Permeability (Caco-2/PAMPA)", "Plasma Protein Binding", "Proteomics"], "rationale": "Optimize selectivity and minimize off-target covalent labeling."},
        "PCC": {"core": ["In Vivo PK", "Efficacy Model", "Toxicology / Safety"], "supporting": ["Genotoxicity", "Biomarker / PD"], "rationale": "In vivo exposure/efficacy; covalent-specific safety (genotox)."}
      }
    },
    "_default": {
      "label": "Generic small molecule",
      "stages": {
        "Hit Identification": {"core": ["Virtual Screening", "AutoDock Vina"], "supporting": ["DiffDock", "Pocket Detection", "Fluorescence Polarization"], "rationale": "Computationally prioritize and biochemically confirm hits."},
        "Hit Validation": {"core": ["Surface Plasmon Resonance", "Thermal Shift Assay (DSF/TSA)", "Cell Viability"], "supporting": ["Microscale Thermophoresis", "Isothermal Titration Calorimetry"], "rationale": "Confirm binding and cellular activity."},
        "MOA Validation": {"core": ["X-ray Crystallography", "Cryo-EM"], "supporting": ["HDX-MS", "Molecular Dynamics", "CRISPR / RNAi Perturbation", "Western Blot"], "rationale": "Establish binding mode and mechanism."},
        "Lead Optimization": {"core": ["Selectivity / Kinome Profiling", "Microsomal Stability", "Permeability (Caco-2/PAMPA)"], "supporting": ["CYP Inhibition", "Plasma Protein Binding", "Solubility", "Cardiotoxicity"], "rationale": "Optimize selectivity and DMPK/safety."},
        "PCC": {"core": ["In Vivo PK", "Efficacy Model", "Toxicology / Safety"], "supporting": ["Biomarker / PD", "Genotoxicity"], "rationale": "In vivo exposure, efficacy, safety."}
      }
    }
  }
}
```

- [ ] **Step 2: Append the playbook consistency test**

```python
# append to tests/test_assay_db.py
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
```

- [ ] **Step 3: Run tests**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_assay_db.py -q`
Expected: 5 passed (3 from Task 1 + 2 new). If a playbook method is missing from `assay_db.json`, add it and re-run.

- [ ] **Step 4: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add data/playbook.json tests/test_assay_db.py
git commit -q -m "feat: playbook (6 profiles x 5 stages) + consistency tests" && echo COMMITTED
```

---

## Task 3: `scripts/recommend.py` — profile resolution + expansion + gap analysis

**Files:**
- Create: `scripts/recommend.py`
- Test: `tests/test_recommend.py`

**Interfaces:**
- Consumes: `playbook_common.read_json/write_json/load_ontology`, `data/playbook.json`, `data/assay_db.json`, optional Env1 `cards.json`, optional `target.json`.
- Produces (importable + CLI):
  - `resolve_profile(modality, mechanism, profiles) -> str`
  - `landscape_methods(cards) -> set[str]` (lowercased canonical names present)
  - `build_plan(profile_key, playbook, db, target=None, cards=None) -> dict` (schema = spec §3)
  - CLI: `recommend.py --modality <m> --mechanism <x> [--cards cards.json] [--target target.json] [--out plan.json]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_recommend.py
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
    assert any(m["method"] == "Ternary Complex Assay" for s in rec.build_plan("degrader", PB, DB)["stages"] for m in s["recommended"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_recommend.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'recommend'`.

- [ ] **Step 3: Write `scripts/recommend.py`**

```python
# scripts/recommend.py
"""Modality-aware, stage-based experiment recommendation engine.

Deterministically expands the playbook for a resolved profile, enriches each method
from assay_db, and (optionally) marks methods already reported in an Env1 landscape.
"""
import argparse, json, os, sys
import playbook_common as pc

STAGE_ORDER = ["Hit Identification", "Hit Validation", "MOA Validation", "Lead Optimization", "PCC"]

# profile priority (most specific first) with their trigger keywords.
# Ordered so that e.g. "covalent inhibitor" resolves to covalent, not inhibitor.
_PROFILE_KEYWORDS = [
    ("degrader", ["molecular glue", "degrader", "degradation", "protac", "glue"]),
    ("covalent", ["covalent"]),
    ("allosteric", ["allosteric", "modulator"]),
    ("activator", ["activator", "agonist", "activate"]),
    ("inhibitor", ["inhibitor", "inhibit", "antagonist"]),
]

def resolve_profile(modality, mechanism, profiles):
    text = f"{modality or ''} {mechanism or ''}".lower()
    for prof, kws in _PROFILE_KEYWORDS:
        if prof in profiles and any(kw in text for kw in kws):
            return prof
    print(f"[recommend] no profile match for modality='{modality}' mechanism='{mechanism}'; using _default",
          file=sys.stderr)
    return "_default"

def landscape_methods(cards):
    out = set()
    for c in cards or []:
        m = c.get("method") or c.get("tool_name")
        if m:
            out.add(m.strip().lower())
    return out

def build_plan(profile_key, playbook, db, target=None, cards=None):
    prof = playbook["profiles"][profile_key]
    done_set = landscape_methods(cards)
    stages, total, done, gaps = [], 0, 0, 0
    for stage in STAGE_ORDER:
        rec = prof["stages"][stage]
        methods = []
        for prio in ("core", "supporting"):
            for m in rec[prio]:
                meta = db.get(m, {})
                is_done = m.strip().lower() in done_set
                total += 1
                done += 1 if is_done else 0
                gaps += 0 if is_done else 1
                methods.append({"method": m, "wet_dry": meta.get("wet_dry"),
                                "question": meta.get("question"), "priority": prio,
                                "done": is_done, "refs": []})
        stages.append({"stage": stage, "rationale": rec["rationale"], "recommended": methods,
                       "gaps": [x["method"] for x in methods if not x["done"]]})
    return {"target": (target or {}).get("gene", "target"), "profile": profile_key,
            "profile_label": prof["label"], "landscape_used": bool(cards), "stages": stages,
            "gap_summary": {"total_recommended": total, "done": done, "gaps": gaps,
                            "highest_value_next": ""}}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modality", default="")
    ap.add_argument("--mechanism", default="")
    ap.add_argument("--cards")
    ap.add_argument("--target")
    ap.add_argument("--out")
    a = ap.parse_args()
    here = os.path.dirname(__file__)
    playbook = pc.read_json(os.path.join(here, "..", "data", "playbook.json"))
    db = pc.read_json(os.path.join(here, "..", "data", "assay_db.json"))
    profile = resolve_profile(a.modality, a.mechanism, playbook["profiles"])
    cards = pc.read_json(a.cards) if a.cards and os.path.exists(a.cards) else None
    target = pc.read_json(a.target) if a.target and os.path.exists(a.target) else None
    plan = build_plan(profile, playbook, db, target, cards)
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(plan, a.out)
    gs = plan["gap_summary"]
    print(f"[recommend] profile={profile} recommended={gs['total_recommended']} "
          f"done={gs['done']} gaps={gs['gaps']}", file=sys.stderr)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_recommend.py -q`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/recommend.py tests/test_recommend.py
git commit -q -m "feat: recommend engine (profile resolution + gap analysis)" && echo COMMITTED
```

---

## Task 4: `assets/plan_template.html` + `scripts/render_plan.py`

**Files:**
- Create: `assets/plan_template.html`
- Create: `scripts/render_plan.py`
- Fixture: `tests/fixtures/sample_plan.json`

**Interfaces:**
- Consumes: `playbook_common.read_json`, `plan.json` (schema spec §3).
- Produces: self-contained `development_plan.html`. Template placeholders: `__TARGET__`, `__PROFILE__`, `__PLAN_JSON__`.
- CLI: `render_plan.py --plan plan.json [--out development_plan.html]`

- [ ] **Step 1: Create the template**

```html
<!-- assets/plan_template.html -->
<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Development Plan — __TARGET__</title>
<style>
 body{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:2rem auto;max-width:1150px;color:#1a1a1a;padding:0 1rem}
 h1{font-size:1.6rem} h2{margin-top:1.6rem;background:#f5f7fa;padding:.4rem .6rem;border-left:4px solid #4c7}
 .sub{color:#555;margin:.2rem 0 .6rem}
 table{border-collapse:collapse;width:100%;margin:.3rem 0} th,td{border:1px solid #ddd;padding:5px 8px;text-align:left;font-size:13px;vertical-align:top}
 th{background:#fafafa} .wet{border-left:3px solid #59f} .dry{border-left:3px solid #e90}
 .done{color:#2a2;font-weight:600} .gap{color:#c00;font-weight:600}
 .core{font-weight:600} .sup{color:#666}
 .banner{background:#eef;border:1px solid #ccd;padding:.6rem .8rem;border-radius:6px;margin:.6rem 0}
</style></head><body>
<h1>Development Plan — __TARGET__</h1>
<div class="sub">Profile: <b>__PROFILE__</b></div>
<div id="app"></div>
<script>
const PLAN = __PLAN_JSON__;
function esc(s){return String(s==null?"":s).replace(/[&<>]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[m]));}
const gs = PLAN.gap_summary || {};
let html = `<div class="banner"><b>Gap summary:</b> ${gs.done||0}/${gs.total_recommended||0} recommended assays already reported; <b>${gs.gaps||0}</b> gaps.` +
  (gs.highest_value_next ? ` &nbsp; <b>Highest-value next step:</b> ${esc(gs.highest_value_next)}` : "") +
  (PLAN.landscape_used ? "" : " <i>(no Env1 landscape supplied — all shown as not-done)</i>") + `</div>`;
for(const st of PLAN.stages){
  html += `<h2>${esc(st.stage)}</h2><div class="sub">${esc(st.rationale||"")}</div>`;
  html += "<table><tr><th>Method</th><th>W/D</th><th>Priority</th><th>Question</th><th>Status</th></tr>";
  for(const m of st.recommended){
    const cls = m.wet_dry==="dry" ? "dry" : "wet";
    const pr = m.priority==="core" ? "<span class=core>core</span>" : "<span class=sup>supporting</span>";
    const status = m.done ? "<span class=done>✓ reported</span>" : "<span class=gap>⚠ gap</span>";
    html += `<tr class="${cls}"><td>${esc(m.method)}</td><td>${esc(m.wet_dry||"")}</td><td>${pr}</td><td>${esc(m.question||"")}</td><td>${status}</td></tr>`;
  }
  html += "</table>";
}
document.getElementById("app").innerHTML = html;
</script></body></html>
```

- [ ] **Step 2: Create fixture `tests/fixtures/sample_plan.json`**

```json
{"target":"NEK7","profile":"degrader","profile_label":"Molecular glue / PROTAC degrader","landscape_used":true,
 "stages":[{"stage":"Hit Validation","rationale":"Confirm DC50/Dmax and ternary complex.",
   "recommended":[
     {"method":"Cellular Degradation (HiBiT)","wet_dry":"wet","question":"Does it degrade target?","priority":"core","done":false,"refs":[]},
     {"method":"Surface Plasmon Resonance","wet_dry":"wet","question":"Direct binding?","priority":"supporting","done":true,"refs":["PMID:1"]}],
   "gaps":["Cellular Degradation (HiBiT)"]}],
 "gap_summary":{"total_recommended":2,"done":1,"gaps":1,"highest_value_next":"Cellular Degradation (HiBiT)"}}
```

- [ ] **Step 3: Write `scripts/render_plan.py`**

```python
# scripts/render_plan.py
"""Render plan.json into a self-contained development_plan.html."""
import argparse, json, os
import playbook_common as pc

def render(plan, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    tpl = tpl.replace("__TARGET__", str(plan.get("target", "target")))
    tpl = tpl.replace("__PROFILE__", str(plan.get("profile_label", plan.get("profile", ""))))
    tpl = tpl.replace("__PLAN_JSON__", json.dumps(plan, ensure_ascii=False))
    return tpl

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", default="development_plan.html")
    a = ap.parse_args()
    plan = pc.read_json(a.plan)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "plan_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(plan, tpl))
    print(f"[render_plan] wrote {a.out}")

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Verify rendering on the fixture**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P scripts/render_plan.py --plan tests/fixtures/sample_plan.json --out /tmp/plan.html
grep -c "Cellular Degradation" /tmp/plan.html && grep -c "gap" /tmp/plan.html && grep -c "reported" /tmp/plan.html
$P -c "import re,json; t=open('/tmp/plan.html').read(); json.loads(re.search(r'const PLAN = (\{.*?\});',t,re.S).group(1)); print('embedded JSON OK')"
```
Expected: greps ≥1; `embedded JSON OK`.

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add assets/plan_template.html scripts/render_plan.py tests/fixtures/sample_plan.json
git commit -q -m "feat: development-plan HTML template + render_plan" && echo COMMITTED
```

---

## Task 5: SKILL.md — append "Phase 2 — Recommendation & Roadmap"

**Files:**
- Modify: `SKILL.md` (append a new section before the "Scope" section)

**Interfaces:**
- Consumes: all Env2 scripts/data.
- Produces: the Phase-2 workflow instructions for Claude.

- [ ] **Step 1: Append the Phase 2 section to `SKILL.md`**

Insert this block immediately before the `## Scope (Environment 1)` heading:

```markdown
## Phase 2 — Recommendation & Roadmap (Environment 2)

Given a target's **modality + mechanism** (and, optionally, the Phase-1 landscape), recommend the
stage-by-stage experiments/computational strategies and flag gaps.

1. **Confirm profile inputs** — modality (small molecule / molecular glue / PROTAC / …) and
   mechanism (inhibitor / activator / allosteric / degrader / covalent). Reuse Phase-1 intake if known.
2. **Run the engine:**
   ```
   $P scripts/recommend.py --modality <m> --mechanism <x> \
        [--cards <wd>/cards.json] [--target <wd>/target.json] --out <wd>/plan.json
   ```
   With `--cards` (the Phase-1 landscape) it marks each recommended method reported/gap. Without it,
   everything shows as a gap (canonical playbook only). The resolved profile is logged to stderr —
   report it; if it fell back to `_default`, say so and ask the user to confirm the modality/mechanism.
3. **Enrich (your job):** read `<wd>/plan.json` (+ landscape). Adjust `priority` for target-specific
   context, write a per-stage `rationale` refinement if needed, and set `gap_summary.highest_value_next`
   to the single most valuable next experiment (usually a core-priority gap at the current stage).
   Save back to `plan.json`.
4. **Render:** `$P scripts/render_plan.py --plan <wd>/plan.json --out <wd>/development_plan.html`
5. **Report to the user:** the resolved profile, per-stage recommended-vs-done-vs-gap, and the
   highest-value next experiment. Link `development_plan.html`.

Profiles available: `inhibitor`, `activator`, `allosteric`, `degrader`, `covalent`, `_default`.
Antibody/biologic/peptide modalities are not covered yet.
```

- [ ] **Step 2: Verify the section is present and frontmatter still valid**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
/data/jinxin.liu/miniconda3/envs/skill/bin/python - <<'PY'
t=open("SKILL.md").read()
assert "Phase 2 — Recommendation & Roadmap" in t
assert "recommend.py" in t and "render_plan.py" in t
assert t.startswith("---")  # frontmatter intact
print("SKILL.md Phase 2 OK")
PY
```
Expected: `SKILL.md Phase 2 OK`.

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add SKILL.md
git commit -q -m "docs: SKILL.md Phase 2 recommendation workflow" && echo COMMITTED
```

---

## Task 6: End-to-end NEK7 acceptance (degrader gaps + inhibitor done) + evals

**Files:**
- Modify: `evals/evals.json` (add Phase-2 triggers + end-to-end)

**Interfaces:**
- Consumes: the whole Env2 pipeline.

- [ ] **Step 1: Add Phase-2 evals**

Append to `evals/evals.json` a `"phase2"` block (valid JSON — merge into the existing object):

```json
{
  "phase2_trigger_positive": [
    "What experiments should I run next for NEK7?",
    "Recommend a development plan for a KRAS degrader",
    "What's the highest-value next assay for my NLRP3 activator?"
  ],
  "phase2_end_to_end": {
    "target": "NEK7",
    "acceptance": [
      "degrader profile recommends Ternary Complex Assay / Cellular Degradation (HiBiT) / Ubiquitination Assay",
      "with NEK7 inhibitor landscape, SPR/Kinase Assay/Cryo-EM flagged done",
      "development_plan.html renders 5 stages with done/gap markers"
    ]
  }
}
```
(Keep the file valid JSON — if the existing file is a single object, add these as new top-level keys.)

- [ ] **Step 2: End-to-end run — degrader profile (no landscape → all gaps)**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
WD=/tmp/nek7_env2; rm -rf $WD; mkdir -p $WD
$P scripts/expand_target.py --query NEK7 --out $WD/target.json >/dev/null 2>&1
$P scripts/recommend.py --modality "molecular glue" --mechanism degrader --target $WD/target.json --out $WD/plan_degrader.json 2>&1 | grep recommend
$P -c "import json; p=json.load(open('$WD/plan_degrader.json')); ms=[m['method'] for s in p['stages'] for m in s['recommended']]; print('degrader has ternary/HiBiT/ubiq:', all(x in ms for x in ['Ternary Complex Assay','Cellular Degradation (HiBiT)','Ubiquitination Assay']))"
```
Expected: stderr `profile=degrader ... gaps=<all>`; prints `True`.

- [ ] **Step 3: End-to-end run — inhibitor profile with NEK7 landscape (SPR/Kinase/Cryo-EM done)**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
WD=/tmp/nek7_env2
cat > $WD/cards.json <<'JSON'
[{"type":"experiment","method":"Surface Plasmon Resonance"},
 {"type":"experiment","method":"Kinase Assay"},
 {"type":"experiment","method":"Cryo-EM"},
 {"type":"experiment","method":"X-ray Crystallography"},
 {"type":"experiment","method":"Molecular Dynamics"}]
JSON
$P scripts/recommend.py --modality "small molecule" --mechanism inhibitor --cards $WD/cards.json --target $WD/target.json --out $WD/plan_inhibitor.json 2>&1 | grep recommend
$P -c "
import json; p=json.load(open('$WD/plan_inhibitor.json'))
done={m['method'] for s in p['stages'] for m in s['recommended'] if m['done']}
print('done includes SPR/Kinase/Cryo-EM/X-ray:', {'Surface Plasmon Resonance','Kinase Assay','Cryo-EM','X-ray Crystallography'} <= done)
print('landscape_used:', p['landscape_used'], 'done_count:', p['gap_summary']['done'])"
$P scripts/render_plan.py --plan $WD/plan_inhibitor.json --out $WD/development_plan.html
grep -c "gap" $WD/development_plan.html && grep -c "reported" $WD/development_plan.html
```
Expected: `done includes SPR/Kinase/Cryo-EM/X-ray: True`; `landscape_used: True done_count: >=4`; greps ≥1.

- [ ] **Step 4: Full test suite green**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/ -q`
Expected: all tests pass (Env1 + Env2).

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add evals/evals.json
git commit -q -m "test: Env2 evals + end-to-end NEK7 (degrader gaps, inhibitor done)" && echo COMMITTED
```

---

## Definition of Done

- Tasks 1–6 committed; `pytest tests/ -q` green (Env1 + Env2).
- `data/assay_db.json` covers every playbook method; `data/playbook.json` has 6 profiles × 5 stages; both consistent with `ontology.json`.
- `recommend.py` resolves modality/mechanism → profile, expands the stage playbook, and marks done/gap against an optional Env1 landscape.
- End-to-end NEK7: degrader profile surfaces ternary-complex/HiBiT/ubiquitination as gaps; inhibitor profile with landscape marks SPR/Kinase/Cryo-EM/X-ray as done; `development_plan.html` renders.
- Deferred (later): antibody/peptide profiles, knowledge graph, SOP generation, quantitative cost/timeline modeling.
