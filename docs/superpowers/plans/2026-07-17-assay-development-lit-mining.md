# assay-development (Environment 1: Literature Mining + Method Extraction) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first environment of the `assay-development` skill — a pipeline that, given a protein target, mines literature (Europe PMC / PubMed) and GitHub to produce structured experimental cards + computational-tool cards and a self-contained HTML "experimental landscape" report.

**Architecture:** House style follows `cadd-target-assessment`: `SKILL.md` drives Claude; `scripts/` produce reproducible JSON hard data; Claude does the semantic extraction from *narrowed* snippets; `assets/` holds the HTML template; `data/ontology.json` is the fixed wet+dry vocabulary. Scripts do the deterministic heavy lifting (search, download, parse, section-split, dictionary-match); Claude turns snippets into cards.

**Tech Stack:** Python 3.11 (conda env `skill`), Biopython (Entrez), lxml (JATS XML), PyMuPDF/`fitz` (PDF), stdlib `urllib` (Europe PMC / UniProt / GitHub REST), pytest (unit tests for pure logic).

## Global Constraints

- **Env:** all Python runs in conda env `skill` — interpreter `/data/jinxin.liu/miniconda3/envs/skill/bin/python`. Create it in Task 1.
- **Location:** everything lives under `/data/jinxin.liu/skills/assay_development/`. Runtime artifacts go to a caller-supplied `--workdir`, never into the skill dir.
- **Dependencies:** only `biopython`, `lxml`, `pymupdf`, `pytest`. Everything else is stdlib. No `requests`.
- **Scripts print JSON to stdout** and accept `--out <file>` (and `--workdir` where relevant) to also save. Mirror `cadd-target-assessment` CLI shape.
- **No silent truncation:** any capping (article count, etc.) must be logged to stderr as `found N / kept M`.
- **Network politeness:** NCBI calls set `tool=assay-development` + a contact email, rate-limit to ≤3 req/s, retry with exponential backoff on 429/5xx/timeout (all via `playbook_common.py`).
- **Language:** code comments/docstrings in English; user-facing report copy in English. (Repo mixes languages; new files here use English.)
- **Verification convention:** pure-logic functions get pytest unit tests (`tests/`); network scripts are gated by a documented live run with expected observable output. There is no CI.
- **Version tracking:** the skill folder is initialized as its own git repo (Task 1); each task ends with a commit.

## File Structure

| Path | Responsibility |
|---|---|
| `scripts/playbook_common.py` | Shared: HTTP+retry, JSON I/O, text cleaning, JATS+text section splitters, ontology loader + term matcher |
| `scripts/expand_target.py` | Target name → NCBI Gene + UniProt → synonyms + PubMed/EuropePMC query (`target.json`) |
| `scripts/search_lit.py` | Europe PMC search (+NCBI backup) → ranked article list (`search.json`) |
| `scripts/fetch_fulltext.py` | OA articles → `fullTextXML` → sectioned `corpus/<id>.json` |
| `scripts/ingest_pdf.py` | Local PDFs → text → sections → `corpus/<id>.json` (same schema) |
| `scripts/narrow_methods.py` | `corpus/*` → ontology-matched context snippets + GitHub URLs (`snippets/<id>.json`) |
| `scripts/mine_github.py` | Tool names / repo URLs → GitHub metadata (`tools_raw.json`) |
| `scripts/render_report.py` | `cards.json` + template → self-contained `landscape.html` |
| `data/ontology.json` | Fixed wet+dry ontology vocabulary (from `workflow.md`) |
| `assets/report_template.html` | Landscape report template (embedded CSS + JS renderer) |
| `SKILL.md` | Workflow instructions + Claude extraction step + card schemas |
| `evals/evals.json` | Trigger-word + end-to-end evals |
| `tests/` | pytest unit tests for pure-logic functions + fixtures |

---

## Task 1: Environment, git repo, and project skeleton

**Files:**
- Create: conda env `skill`
- Create: `/data/jinxin.liu/skills/assay_development/.gitignore`
- Create: dir skeleton `scripts/`, `data/`, `assets/`, `evals/`, `tests/`, `tests/fixtures/`

**Interfaces:**
- Consumes: nothing
- Produces: the `skill` interpreter at `/data/jinxin.liu/miniconda3/envs/skill/bin/python` with `Bio`, `lxml`, `fitz`, `pytest` importable; the directory skeleton.

- [ ] **Step 1: Create the conda env and install dependencies**

```bash
conda create -y -n skill python=3.11
/data/jinxin.liu/miniconda3/envs/skill/bin/python -m pip install biopython lxml pymupdf pytest
```

- [ ] **Step 2: Verify all imports resolve**

Run:
```bash
/data/jinxin.liu/miniconda3/envs/skill/bin/python -c "import Bio, lxml, fitz, pytest; print('Bio', Bio.__version__); print('fitz', fitz.__doc__.splitlines()[0] if fitz.__doc__ else 'ok'); print('OK')"
```
Expected: prints a Biopython version, a PyMuPDF line, and `OK` — no ImportError.

- [ ] **Step 3: Create directory skeleton and .gitignore**

```bash
cd /data/jinxin.liu/skills/assay_development
mkdir -p scripts data assets evals tests/fixtures
printf '%s\n' '__pycache__/' '*.pyc' '.pytest_cache/' '# runtime artifacts (should be written to an external --workdir, never committed)' 'corpus/' 'snippets/' 'target.json' 'search.json' 'tools_raw.json' 'cards.json' 'cards.csv' 'landscape.html' > .gitignore
```

- [ ] **Step 4: Initialize git and make the first commit**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
git init -q
git add .gitignore workflow.md docs/
git commit -q -m "chore: init assay-development skill repo + skeleton" && echo COMMITTED
```
Expected: prints `COMMITTED`. (workflow.md and the design/plan docs get tracked; runtime artifacts are ignored.)

- [ ] **Step 5: Confirm skeleton exists**

Run: `cd /data/jinxin.liu/skills/assay_development && ls -d scripts data assets evals tests tests/fixtures && echo SKELETON_OK`
Expected: lists all six dirs and prints `SKELETON_OK`.

---

## Task 2: `playbook_common.py` — HTTP, JSON I/O, text cleaning

**Files:**
- Create: `scripts/playbook_common.py`
- Test: `tests/test_common_core.py`

**Interfaces:**
- Consumes: stdlib only.
- Produces:
  - `http_get(url, params=None, headers=None, max_retries=4, timeout=30) -> str`
  - `http_get_json(url, params=None, headers=None, **kw) -> dict`
  - `read_json(path) -> object`
  - `write_json(obj, path, indent=2) -> None`
  - `clean_text(s) -> str`
  - constants `NCBI_TOOL="assay-development"`, `NCBI_EMAIL="assay-dev@localhost"`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_common_core.py
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc

def test_clean_text_collapses_whitespace():
    assert pc.clean_text("  a\n\n  b\t c  ") == "a b c"

def test_clean_text_strips_xml_refs_and_nbsp():
    assert pc.clean_text("SPR was  used.") == "SPR was used."

def test_json_roundtrip(tmp_path):
    p = tmp_path / "x.json"
    pc.write_json({"k": [1, 2]}, str(p))
    assert pc.read_json(str(p)) == {"k": [1, 2]}

def test_http_get_json_live_uniprot():
    # live smoke test; network required
    d = pc.http_get_json(
        "https://rest.uniprot.org/uniprotkb/search",
        params={"query": "gene:NEK7 AND organism_id:9606", "fields": "accession", "format": "json", "size": "1"},
    )
    assert d["results"][0]["primaryAccession"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_common_core.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'playbook_common'` (file not created yet).

- [ ] **Step 3: Write minimal implementation**

```python
# scripts/playbook_common.py
"""Shared helpers for the assay-development skill scripts."""
import json, re, time, urllib.parse, urllib.request, urllib.error

NCBI_TOOL = "assay-development"
NCBI_EMAIL = "assay-dev@localhost"

_last_call = [0.0]
_MIN_INTERVAL = 0.34  # ~3 req/s

def _throttle():
    dt = time.time() - _last_call[0]
    if dt < _MIN_INTERVAL:
        time.sleep(_MIN_INTERVAL - dt)
    _last_call[0] = time.time()

def http_get(url, params=None, headers=None, max_retries=4, timeout=30):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    hdrs = {"User-Agent": NCBI_TOOL}
    if headers:
        hdrs.update(headers)
    last_err = None
    for attempt in range(max_retries):
        _throttle()
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"GET failed after {max_retries} retries: {url} ({last_err})")

def http_get_json(url, params=None, headers=None, **kw):
    h = {"Accept": "application/json"}
    if headers:
        h.update(headers)
    return json.loads(http_get(url, params=params, headers=h, **kw))

def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def write_json(obj, path, indent=2):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)

def clean_text(s):
    if not s:
        return ""
    s = s.replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_common_core.py -q`
Expected: 4 passed (the live UniProt test requires network; if offline, run `-k "not live"` and note it).

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/playbook_common.py tests/test_common_core.py
git commit -q -m "feat: playbook_common HTTP + JSON + text helpers" && echo COMMITTED
```

---

## Task 3: `playbook_common.py` — section splitters (JATS + flat text)

**Files:**
- Modify: `scripts/playbook_common.py` (append functions)
- Test: `tests/test_sections.py`
- Fixture: `tests/fixtures/sample_jats.xml`

**Interfaces:**
- Consumes: `clean_text` from Task 2.
- Produces:
  - `SECTION_KEYS = ["abstract","methods","materials_and_methods","supplementary","code_availability","data_availability","other"]`
  - `canonical_section(title) -> str|None` — maps a heading string to one of SECTION_KEYS.
  - `sections_from_jats(xml_str) -> dict[str,str]` — parse JATS/PMC XML body + back matter into `{section_key: text}`.
  - `sections_from_text(text) -> dict[str,str]` — heading-regex splitter for flat (PDF) text.

- [ ] **Step 1: Create the JATS fixture**

```xml
<!-- tests/fixtures/sample_jats.xml -->
<article><front><article-meta><abstract><p>We study NEK7.</p></abstract></article-meta></front>
<body>
<sec><title>Introduction</title><p>NEK7 is a kinase.</p></sec>
<sec><title>Materials and Methods</title><p>SPR was performed using Biacore T200. Protein 100 nM in HEPES at 25 C.</p></sec>
</body>
<back>
<sec sec-type="data-availability"><title>Data Availability</title><p>Data at Zenodo.</p></sec>
<sec><title>Code Availability</title><p>Code at https://github.com/org/tool.</p></sec>
</back></article>
```

- [ ] **Step 2: Write the failing test**

```python
# tests/test_sections.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "sample_jats.xml")

def test_canonical_section_maps_headings():
    assert pc.canonical_section("Materials and Methods") == "materials_and_methods"
    assert pc.canonical_section("METHODS") == "methods"
    assert pc.canonical_section("Experimental Procedures") == "methods"
    assert pc.canonical_section("Supporting Information") == "supplementary"
    assert pc.canonical_section("Code availability") == "code_availability"
    assert pc.canonical_section("Introduction") is None

def test_sections_from_jats():
    xml = open(FIX, encoding="utf-8").read()
    secs = pc.sections_from_jats(xml)
    assert "Biacore" in secs["materials_and_methods"]
    assert "github.com/org/tool" in secs["code_availability"]
    assert "Zenodo" in secs["data_availability"]
    assert "We study NEK7" in secs["abstract"]

def test_sections_from_text_flat():
    txt = "Intro text.\nMethods\nSPR was used with Biacore.\nData Availability\nAt Zenodo.\n"
    secs = pc.sections_from_text(txt)
    assert "Biacore" in secs["methods"]
    assert "Zenodo" in secs["data_availability"]
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_sections.py -q`
Expected: FAIL — `AttributeError: module 'playbook_common' has no attribute 'canonical_section'`.

- [ ] **Step 4: Append implementation to `scripts/playbook_common.py`**

```python
from lxml import etree

SECTION_KEYS = ["abstract", "methods", "materials_and_methods",
                "supplementary", "code_availability", "data_availability", "other"]

_SECTION_PATTERNS = [
    ("materials_and_methods", r"materials?\s*(and|&)\s*methods|methods?\s*(and|&)\s*materials"),
    ("methods", r"\bmethods?\b|experimental\s+procedures?|experimental\s+section|star\s*methods"),
    ("supplementary", r"supp?(lement(ary|al)?)?\s*(information|methods|materials|note)|supporting\s+information"),
    ("code_availability", r"code\s+availability"),
    ("data_availability", r"data\s+availability|availability\s+of\s+data"),
    ("abstract", r"\babstract\b|\bsummary\b"),
]

def canonical_section(title):
    if not title:
        return None
    t = title.strip().lower()
    for key, pat in _SECTION_PATTERNS:
        if re.search(pat, t):
            return key
    return None

def _collect_text(el):
    return clean_text(" ".join(el.itertext()))

def sections_from_jats(xml_str):
    out = {}
    parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True)
    root = etree.fromstring(xml_str.encode("utf-8"), parser=parser)
    if root is None:
        return out
    for ab in root.iter("abstract"):
        out.setdefault("abstract", "")
        out["abstract"] += (" " + _collect_text(ab)).strip()
    for sec in root.iter("sec"):
        title_el = sec.find("title")
        title = title_el.text if title_el is not None else ""
        stype = sec.get("sec-type", "")
        key = canonical_section(title) or canonical_section(stype.replace("-", " "))
        if key is None:
            continue
        text = _collect_text(sec)
        out[key] = (out.get(key, "") + " " + text).strip()
    return out

def sections_from_text(text):
    lines = text.splitlines()
    out, current = {}, "other"
    for ln in lines:
        key = canonical_section(ln.strip()) if len(ln.strip().split()) <= 6 else None
        if key:
            current = key
            out.setdefault(current, "")
            continue
        out[current] = (out.get(current, "") + " " + ln).strip()
    return {k: clean_text(v) for k, v in out.items() if v.strip()}
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_sections.py -q`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/playbook_common.py tests/test_sections.py tests/fixtures/sample_jats.xml
git commit -q -m "feat: JATS + flat-text section splitters" && echo COMMITTED
```

---

## Task 4: `data/ontology.json` + ontology loader/matcher

**Files:**
- Create: `data/ontology.json`
- Modify: `scripts/playbook_common.py` (append loader + matcher)
- Test: `tests/test_ontology.py`

**Interfaces:**
- Consumes: `clean_text` from Task 2.
- Produces:
  - `load_ontology(path=None) -> list[dict]` — default path is `../data/ontology.json` relative to the script.
  - `match_terms(text, ontology, window_chars=280) -> list[dict]` — each hit: `{matched_term, canonical, category, level, context}`.

- [ ] **Step 1: Create `data/ontology.json` (seed subset — extend to full workflow.md vocabulary)**

```json
[
  {"canonical": "Surface Plasmon Resonance", "aliases": ["SPR", "surface plasmon resonance", "Biacore"], "category": "Biophysics", "level": "Protein"},
  {"canonical": "Microscale Thermophoresis", "aliases": ["MST", "microscale thermophoresis"], "category": "Biophysics", "level": "Protein"},
  {"canonical": "Isothermal Titration Calorimetry", "aliases": ["ITC", "isothermal titration calorimetry"], "category": "Biophysics", "level": "Protein"},
  {"canonical": "Differential Scanning Fluorimetry", "aliases": ["DSF", "thermal shift", "differential scanning fluorimetry"], "category": "Biophysics", "level": "Protein"},
  {"canonical": "Bio-Layer Interferometry", "aliases": ["BLI", "bio-layer interferometry", "Octet"], "category": "Biophysics", "level": "Protein"},
  {"canonical": "X-ray Crystallography", "aliases": ["X-ray", "crystallography", "co-crystal", "crystal structure"], "category": "Structure", "level": "Protein"},
  {"canonical": "Cryo-EM", "aliases": ["cryo-EM", "cryo electron microscopy", "cryogenic electron microscopy"], "category": "Structure", "level": "Protein"},
  {"canonical": "HDX-MS", "aliases": ["HDX-MS", "hydrogen deuterium exchange"], "category": "Structure", "level": "Protein"},
  {"canonical": "Kinase Assay", "aliases": ["kinase assay", "kinase activity", "ADP-Glo", "ATP competition"], "category": "Biochemistry", "level": "Protein"},
  {"canonical": "Reporter Gene Assay", "aliases": ["reporter gene", "luciferase reporter"], "category": "Cell-Functional", "level": "Cell"},
  {"canonical": "Cell Viability", "aliases": ["cell viability", "CellTiter", "MTT", "MTS assay"], "category": "Cell-Functional", "level": "Cell"},
  {"canonical": "Western Blot", "aliases": ["western blot", "immunoblot"], "category": "Cell-Mechanistic", "level": "Cell"},
  {"canonical": "Flow Cytometry", "aliases": ["flow cytometry", "FACS"], "category": "Cell-Mechanistic", "level": "Cell"},
  {"canonical": "RNA-seq", "aliases": ["RNA-seq", "RNA sequencing", "transcriptomics"], "category": "Omics", "level": "Cell"},
  {"canonical": "Pharmacokinetics", "aliases": ["pharmacokinetic", "\\bPK\\b", "bioavailability"], "category": "PK", "level": "Animal"},
  {"canonical": "AlphaFold", "aliases": ["AlphaFold", "AF2", "AF3"], "category": "Structure Prediction", "level": "Computational"},
  {"canonical": "RFdiffusion", "aliases": ["RFdiffusion", "RF diffusion"], "category": "Protein Design", "level": "Computational"},
  {"canonical": "AutoDock Vina", "aliases": ["AutoDock Vina", "\\bVina\\b", "Smina", "GNINA"], "category": "Docking", "level": "Computational"},
  {"canonical": "DiffDock", "aliases": ["DiffDock"], "category": "Docking", "level": "Computational"},
  {"canonical": "GROMACS", "aliases": ["GROMACS", "AMBER", "OpenMM", "NAMD", "molecular dynamics", "\\bMD simulation"], "category": "Molecular Dynamics", "level": "Computational"},
  {"canonical": "FEP", "aliases": ["FEP\\+?", "free energy perturbation", "Perses", "OpenFE"], "category": "Free Energy", "level": "Computational"},
  {"canonical": "REINVENT", "aliases": ["REINVENT", "MolGPT", "Pocket2Mol", "generative model"], "category": "Generative Chemistry", "level": "Computational"}
]
```
> NOTE: this is the seed. During implementation, extend it to the *full* wet+dry vocabulary listed in `workflow.md` M4/M5 (add MST/ITC variants, apoptosis/migration/differentiation, ELISA/IF/HCI/scRNA-seq, proteomics/metabolomics/spatial, PD/Efficacy/Safety terms, OpenFold/Chai-1/Protenix/SeedFold, ProteinMPNN/ESM/Boltz, GraphGA). Keep the same object shape.

- [ ] **Step 2: Write the failing test**

```python
# tests/test_ontology.py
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
    hits = pc.match_terms("The peak area was integrated.", ont)  # 'PK' must not match 'peak'
    assert "Pharmacokinetics" not in {h["canonical"] for h in hits}
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_ontology.py -q`
Expected: FAIL — `AttributeError: ... has no attribute 'load_ontology'`.

- [ ] **Step 4: Append loader + matcher to `scripts/playbook_common.py`**

```python
import os

def _default_ontology_path():
    return os.path.join(os.path.dirname(__file__), "..", "data", "ontology.json")

def load_ontology(path=None):
    return read_json(path or _default_ontology_path())

def _compile_ontology(ontology):
    compiled = []
    for term in ontology:
        parts = []
        for a in term["aliases"]:
            # If alias already looks like a regex (has \b or \\), use as-is; else word-ish match.
            parts.append(a if re.search(r"\\[bB]|\\\\|\+|\?", a) else re.escape(a))
        rx = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(parts) + r")(?![A-Za-z0-9])", re.IGNORECASE)
        compiled.append((rx, term))
    return compiled

def match_terms(text, ontology, window_chars=280):
    text = clean_text(text)
    hits, seen = [], set()
    for rx, term in _compile_ontology(ontology):
        m = rx.search(text)
        if not m:
            continue
        key = term["canonical"]
        if key in seen:
            continue
        seen.add(key)
        s = max(0, m.start() - window_chars // 2)
        e = min(len(text), m.end() + window_chars // 2)
        hits.append({
            "matched_term": m.group(0),
            "canonical": term["canonical"],
            "category": term["category"],
            "level": term["level"],
            "context": text[s:e],
        })
    return hits
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_ontology.py -q`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add data/ontology.json scripts/playbook_common.py tests/test_ontology.py
git commit -q -m "feat: ontology vocabulary + loader/matcher" && echo COMMITTED
```

---

## Task 5: `expand_target.py` — synonym expansion + query builder

**Files:**
- Create: `scripts/expand_target.py`

**Interfaces:**
- Consumes: `http_get_json`, `write_json` from Task 2.
- Produces: `target.json`:
  ```json
  {"input":"NEK7","gene":"NEK7","uniprot":"Q8TDX7","organism":"Homo sapiens",
   "protein_names":["Serine/threonine-protein kinase Nek7","NimA-related protein kinase 7"],
   "synonyms":["NEK7","NIMA-related kinase 7","never in mitosis A-related kinase 7"],
   "query":"(\"NEK7\" OR \"NIMA-related kinase 7\" OR ...)"}
  ```
- CLI: `python scripts/expand_target.py --query NEK7 [--organism 9606] [--out target.json]`

- [ ] **Step 1: Write the script**

```python
# scripts/expand_target.py
"""Normalize a target name -> official gene/UniProt names + synonyms + a literature query."""
import argparse, sys
import playbook_common as pc

def expand(name, organism="9606"):
    d = pc.http_get_json(
        "https://rest.uniprot.org/uniprotkb/search",
        params={"query": f'(gene:{name} OR protein_name:{name}) AND organism_id:{organism} AND reviewed:true',
                "fields": "accession,gene_names,protein_name", "format": "json", "size": "1"},
    )
    results = d.get("results", [])
    gene, acc, organism_name = name, None, None
    protein_names, synonyms = [], {name}
    if results:
        r = results[0]
        acc = r.get("primaryAccession")
        organism_name = "Homo sapiens" if organism == "9606" else organism
        genes = r.get("genes", [])
        if genes:
            gv = genes[0]
            gene = gv.get("geneName", {}).get("value", name)
            synonyms.add(gene)
            for syn in gv.get("synonyms", []):
                synonyms.add(syn.get("value", ""))
        desc = r.get("proteinDescription", {})
        rec = desc.get("recommendedName", {})
        full = rec.get("fullName", {}).get("value")
        if full:
            protein_names.append(full); synonyms.add(full)
        for alt in desc.get("alternativeNames", []):
            v = alt.get("fullName", {}).get("value")
            if v:
                protein_names.append(v); synonyms.add(v)
    synonyms = sorted({s for s in synonyms if s})
    query = "(" + " OR ".join(f'"{s}"' for s in synonyms) + ")"
    return {"input": name, "gene": gene, "uniprot": acc, "organism": organism_name,
            "protein_names": protein_names, "synonyms": synonyms, "query": query}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", required=True)
    ap.add_argument("--organism", default="9606")
    ap.add_argument("--out")
    a = ap.parse_args()
    res = expand(a.query, a.organism)
    print(pc.json.dumps(res, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(res, a.out)
        print(f"[expand_target] wrote {a.out}", file=sys.stderr)

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify live on NEK7**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python scripts/expand_target.py --query NEK7`
Expected: JSON with `"gene":"NEK7"`, `"uniprot":"Q8TDX7"`, `protein_names` containing "Nek7", `synonyms` including "NIMA-related kinase 7", and a non-empty `query` string.

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/expand_target.py
git commit -q -m "feat: expand_target synonym expansion + query builder" && echo COMMITTED
```

---

## Task 6: `search_lit.py` — Europe PMC search (+NCBI backup)

**Files:**
- Create: `scripts/search_lit.py`

**Interfaces:**
- Consumes: `http_get_json`, `read_json`, `write_json` from Task 2; `target.json` from Task 5.
- Produces: `search.json`:
  ```json
  {"query":"...", "found": 1921, "kept": 40,
   "articles":[{"id":"PMC13274922","pmid":"39012345","pmcid":"PMC13274922",
                "is_oa":true,"title":"...","journal":"...","year":"2024","doi":"..."}]}
  ```
- CLI: `python scripts/search_lit.py --target target.json [--retmax 40] [--oa-only] [--out search.json]`

- [ ] **Step 1: Write the script**

```python
# scripts/search_lit.py
"""Search Europe PMC for a target's literature; return a ranked, deduped article list."""
import argparse, sys
import playbook_common as pc

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

def search(query, retmax=40, oa_only=False):
    q = query + (" AND (OPEN_ACCESS:Y)" if oa_only else "")
    d = pc.http_get_json(EPMC, params={"query": q, "format": "json",
                                       "pageSize": str(min(retmax, 100)), "resultType": "core"})
    found = int(d.get("hitCount", 0))
    articles = []
    for r in d.get("resultList", {}).get("result", []):
        articles.append({
            "id": r.get("pmcid") or r.get("id"),
            "pmid": r.get("pmid"),
            "pmcid": r.get("pmcid"),
            "is_oa": r.get("isOpenAccess") == "Y",
            "title": pc.clean_text(r.get("title", "")),
            "journal": r.get("journalTitle", ""),
            "year": r.get("pubYear", ""),
            "doi": r.get("doi", ""),
            "abstract": pc.clean_text(r.get("abstractText", "")),
        })
    kept = articles[:retmax]
    print(f"[search_lit] found {found} / kept {len(kept)}", file=sys.stderr)
    return {"query": q, "found": found, "kept": len(kept), "articles": kept}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, help="target.json from expand_target")
    ap.add_argument("--retmax", type=int, default=40)
    ap.add_argument("--oa-only", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    query = pc.read_json(a.target)["query"]
    res = search(query, a.retmax, a.oa_only)
    print(pc.json.dumps(res, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(res, a.out)
        print(f"[search_lit] wrote {a.out}", file=sys.stderr)

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify live on NEK7**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P scripts/expand_target.py --query NEK7 --out /tmp/nek7_target.json >/dev/null
$P scripts/search_lit.py --target /tmp/nek7_target.json --retmax 10 --oa-only --out /tmp/nek7_search.json
```
Expected: stderr logs `found <big N> / kept 10`; JSON `articles` has 10 entries, each with a real `title`, most with `pmcid` and `is_oa:true`.

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/search_lit.py
git commit -q -m "feat: search_lit Europe PMC search" && echo COMMITTED
```

---

## Task 7: `fetch_fulltext.py` — OA full text → sectioned corpus

**Files:**
- Create: `scripts/fetch_fulltext.py`

**Interfaces:**
- Consumes: `http_get`, `read_json`, `write_json`, `sections_from_jats`, `clean_text` from Tasks 2/3; `search.json` from Task 6.
- Produces: `corpus/<id>.json` per article (schema from spec §3); returns an index `{fetched, fulltext, abstract_only}`.
- CLI: `python scripts/fetch_fulltext.py --search search.json --workdir <dir> [--limit 40]`

- [ ] **Step 1: Write the script**

```python
# scripts/fetch_fulltext.py
"""For OA articles, download Europe PMC fullTextXML and split into sections -> corpus/<id>.json."""
import argparse, os, sys
import playbook_common as pc

def fetch_one(article, workdir):
    aid = article["id"]
    out_path = os.path.join(workdir, "corpus", f"{aid}.json")
    if os.path.exists(out_path):
        return "skipped"
    entry = {"id": aid, "pmid": article.get("pmid"), "pmcid": article.get("pmcid"),
             "source": "europepmc", "doi": article.get("doi", ""),
             "reference": f'{article.get("journal","")} {article.get("year","")}; PMID:{article.get("pmid")}'.strip(),
             "fulltext": False, "sections": {}}
    if article.get("pmcid") and article.get("is_oa"):
        url = f'https://www.ebi.ac.uk/europepmc/webservices/rest/{article["pmcid"]}/fullTextXML'
        try:
            xml = pc.http_get(url)
            secs = pc.sections_from_jats(xml)
            if secs:
                entry["sections"] = secs
                entry["fulltext"] = True
        except Exception as e:
            print(f"[fetch_fulltext] {aid} fulltext failed: {e}", file=sys.stderr)
    if not entry["fulltext"] and article.get("abstract"):
        entry["sections"] = {"abstract": article["abstract"]}
    pc.write_json(entry, out_path)
    return "fulltext" if entry["fulltext"] else "abstract_only"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--limit", type=int, default=40)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.workdir, "corpus"), exist_ok=True)
    arts = pc.read_json(a.search)["articles"][:a.limit]
    counts = {"fulltext": 0, "abstract_only": 0, "skipped": 0}
    for art in arts:
        counts[fetch_one(art, a.workdir)] += 1
    print(f"[fetch_fulltext] {counts}", file=sys.stderr)
    print(pc.json.dumps({"fetched": len(arts), **counts}, indent=2))

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify live on NEK7**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
rm -rf /tmp/nek7wd && mkdir -p /tmp/nek7wd
$P scripts/fetch_fulltext.py --search /tmp/nek7_search.json --workdir /tmp/nek7wd --limit 10
ls /tmp/nek7wd/corpus | head
$P - <<'PY'
import json, glob
n=0
for f in glob.glob('/tmp/nek7wd/corpus/*.json'):
    d=json.load(open(f))
    if d['fulltext'] and any(k in d['sections'] for k in ('methods','materials_and_methods')): n+=1
print('articles_with_methods_fulltext:', n)
PY
```
Expected: `corpus/` has ~10 JSON files; `articles_with_methods_fulltext` ≥ 1 (a real NEK7 OA paper with a populated Methods section).

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/fetch_fulltext.py
git commit -q -m "feat: fetch_fulltext OA full text -> sectioned corpus" && echo COMMITTED
```

---

## Task 8: `ingest_pdf.py` — local PDFs → corpus (same schema)

**Files:**
- Create: `scripts/ingest_pdf.py`

**Interfaces:**
- Consumes: `sections_from_text`, `clean_text`, `write_json` from Tasks 2/3; PyMuPDF (`fitz`).
- Produces: `corpus/<slug>.json` with `source:"pdf"`, same schema as Task 7.
- CLI: `python scripts/ingest_pdf.py --pdf-dir <dir> --workdir <dir>`

- [ ] **Step 1: Write the script**

```python
# scripts/ingest_pdf.py
"""Parse local PDFs -> text -> sections -> corpus/<slug>.json (same schema as fetch_fulltext)."""
import argparse, glob, os, re, sys
import fitz  # PyMuPDF
import playbook_common as pc

def slug(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.splitext(os.path.basename(name))[0])[:80]

def ingest_one(path, workdir):
    doc = fitz.open(path)
    text = "\n".join(page.get_text("text") for page in doc)
    doc.close()
    doi = ""
    m = re.search(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", text)
    if m:
        doi = m.group(0).rstrip(".")
    secs = pc.sections_from_text(text)
    if not secs:
        secs = {"other": pc.clean_text(text)[:20000]}
    entry = {"id": "pdf_" + slug(path), "pmid": None, "pmcid": None, "source": "pdf",
             "doi": doi, "reference": os.path.basename(path),
             "fulltext": True, "sections": secs}
    out_path = os.path.join(workdir, "corpus", entry["id"] + ".json")
    pc.write_json(entry, out_path)
    return entry["id"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--workdir", required=True)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.workdir, "corpus"), exist_ok=True)
    pdfs = sorted(glob.glob(os.path.join(a.pdf_dir, "*.pdf")))
    ids = [ingest_one(p, a.workdir) for p in pdfs]
    print(f"[ingest_pdf] ingested {len(ids)} PDFs", file=sys.stderr)
    print(pc.json.dumps({"ingested": len(ids), "ids": ids}, indent=2))

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify on any local PDF**

Run (uses one PDF from the MG project as a smoke test; substitute any PDF):
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
mkdir -p /tmp/pdftest
SRC=$(find /data/jinxin.liu -maxdepth 4 -name '*.pdf' 2>/dev/null | head -1)
echo "using: $SRC"; cp "$SRC" /tmp/pdftest/ 2>/dev/null
$P scripts/ingest_pdf.py --pdf-dir /tmp/pdftest --workdir /tmp/nek7wd
```
Expected: prints `ingested 1`; a new `corpus/pdf_*.json` exists with non-empty `sections`. (If no PDF is found on disk, note it and defer verification until the user supplies one.)

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/ingest_pdf.py
git commit -q -m "feat: ingest_pdf local PDFs -> corpus" && echo COMMITTED
```

---

## Task 9: `narrow_methods.py` — corpus → ontology snippets + GitHub URLs

**Files:**
- Create: `scripts/narrow_methods.py`
- Test: `tests/test_github_url.py`

**Interfaces:**
- Consumes: `load_ontology`, `match_terms`, `read_json`, `write_json`, `clean_text` from Tasks 2/4.
- Produces:
  - `extract_github_urls(text) -> list[str]` (importable, unit-tested)
  - `snippets/<id>.json` per corpus entry (schema from spec §3, plus `github_urls`).
- CLI: `python scripts/narrow_methods.py --workdir <dir>`

- [ ] **Step 1: Write the failing test for the URL extractor**

```python
# tests/test_github_url.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import narrow_methods as nm

def test_extract_github_urls_dedup_and_clean():
    txt = "Code at https://github.com/gcorso/DiffDock. Also github.com/org/tool). See https://github.com/gcorso/DiffDock again."
    urls = nm.extract_github_urls(txt)
    assert "https://github.com/gcorso/DiffDock" in urls
    assert "https://github.com/org/tool" in urls
    assert len(urls) == 2  # deduped, trailing punctuation stripped
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_github_url.py -q`
Expected: FAIL — `ModuleNotFoundError`/`AttributeError` (script not created).

- [ ] **Step 3: Write the script**

```python
# scripts/narrow_methods.py
"""Reduce corpus articles to ontology-matched context snippets + detected GitHub URLs."""
import argparse, glob, os, re, sys
import playbook_common as pc

_GH = re.compile(r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", re.IGNORECASE)

def extract_github_urls(text):
    urls = []
    for m in _GH.finditer(text or ""):
        u = m.group(0).rstrip(".,);:]")
        if not u.lower().startswith("http"):
            u = "https://" + u
        if u not in urls:
            urls.append(u)
    # also catch bare "github.com/x/y"
    for m in re.finditer(r"(?<!/)github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", text or "", re.IGNORECASE):
        u = "https://" + m.group(0).rstrip(".,);:]")
        if u not in urls:
            urls.append(u)
    return urls

# sections worth scanning for method mentions
_SCAN = ["methods", "materials_and_methods", "supplementary", "abstract",
         "code_availability", "data_availability", "other"]

def narrow_one(entry, ontology):
    hits, seen = [], set()
    joined = " ".join(entry["sections"].get(k, "") for k in _SCAN)
    for sec in _SCAN:
        text = entry["sections"].get(sec, "")
        if not text:
            continue
        for h in pc.match_terms(text, ontology):
            if h["canonical"] in seen:
                continue
            seen.add(h["canonical"])
            h["section"] = sec
            hits.append(h)
    return {"id": entry["id"], "reference": entry.get("reference", ""),
            "fulltext": entry.get("fulltext", False), "hits": hits,
            "github_urls": extract_github_urls(joined)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    a = ap.parse_args()
    ontology = pc.load_ontology()
    os.makedirs(os.path.join(a.workdir, "snippets"), exist_ok=True)
    n_hits = 0
    for f in sorted(glob.glob(os.path.join(a.workdir, "corpus", "*.json"))):
        entry = pc.read_json(f)
        snip = narrow_one(entry, ontology)
        n_hits += len(snip["hits"])
        pc.write_json(snip, os.path.join(a.workdir, "snippets", entry["id"] + ".json"))
    print(f"[narrow_methods] total hits across corpus: {n_hits}", file=sys.stderr)
    print(pc.json.dumps({"total_hits": n_hits}, indent=2))

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run unit test to verify it passes**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/test_github_url.py -q`
Expected: 1 passed.

- [ ] **Step 5: Verify live on the NEK7 corpus**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P scripts/narrow_methods.py --workdir /tmp/nek7wd
$P - <<'PY'
import json, glob, collections
c=collections.Counter()
for f in glob.glob('/tmp/nek7wd/snippets/*.json'):
    for h in json.load(open(f))['hits']: c[h['canonical']]+=1
print('top method mentions:', c.most_common(10))
PY
```
Expected: `total_hits` > 0; top mentions include plausible NEK7 methods (e.g. X-ray Crystallography, Kinase Assay, Western Blot, or MD).

- [ ] **Step 6: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/narrow_methods.py tests/test_github_url.py
git commit -q -m "feat: narrow_methods ontology snippets + github url extraction" && echo COMMITTED
```

---

## Task 10: `mine_github.py` — resolve tools to repo metadata

**Files:**
- Create: `scripts/mine_github.py`

**Interfaces:**
- Consumes: `http_get_json`, `write_json` from Task 2; optional `GITHUB_TOKEN` env var.
- Produces: `tools_raw.json`: `[{tool_name, github, license, language, stars, last_updated, topics, readme_excerpt}]`.
- CLI: `python scripts/mine_github.py (--repos url[,url...] | --names name[,name...] | --snippets-dir <dir>) [--out tools_raw.json]`

- [ ] **Step 1: Write the script**

```python
# scripts/mine_github.py
"""Resolve GitHub repo URLs / tool names to repo metadata via the GitHub REST API."""
import argparse, base64, glob, json, os, sys
import playbook_common as pc

def _headers():
    h = {"Accept": "application/vnd.github+json"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h

def _repo_meta(owner, repo):
    d = pc.http_get_json(f"https://api.github.com/repos/{owner}/{repo}", headers=_headers())
    readme = ""
    try:
        rd = pc.http_get_json(f"https://api.github.com/repos/{owner}/{repo}/readme", headers=_headers())
        readme = base64.b64decode(rd.get("content", "")).decode("utf-8", "replace")[:1200]
    except Exception:
        pass
    return {"tool_name": d.get("name"), "github": d.get("html_url"),
            "license": (d.get("license") or {}).get("spdx_id"),
            "language": d.get("language"), "stars": d.get("stargazers_count"),
            "last_updated": (d.get("pushed_at") or "")[:10],
            "topics": d.get("topics", []), "readme_excerpt": pc.clean_text(readme)}

def _search_repo(name):
    d = pc.http_get_json("https://api.github.com/search/repositories",
                         params={"q": name, "per_page": "1", "sort": "stars"}, headers=_headers())
    items = d.get("items", [])
    if not items:
        return None
    return items[0]["owner"]["login"], items[0]["name"]

def _parse_url(u):
    parts = u.rstrip("/").split("github.com/", 1)[-1].split("/")
    return (parts[0], parts[1]) if len(parts) >= 2 else None

def collect_urls_from_snippets(d):
    urls = set()
    for f in glob.glob(os.path.join(d, "*.json")):
        for u in pc.read_json(f).get("github_urls", []):
            urls.add(u)
    return sorted(urls)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos")
    ap.add_argument("--names")
    ap.add_argument("--snippets-dir")
    ap.add_argument("--out")
    a = ap.parse_args()
    targets = []  # list of (owner, repo) or ("__name__", name)
    if a.repos:
        targets += [_parse_url(u) for u in a.repos.split(",") if _parse_url(u)]
    if a.snippets_dir:
        targets += [_parse_url(u) for u in collect_urls_from_snippets(a.snippets_dir) if _parse_url(u)]
    names = a.names.split(",") if a.names else []
    out = []
    for t in {t for t in targets if t}:
        try:
            out.append(_repo_meta(*t))
        except Exception as e:
            print(f"[mine_github] {t} failed: {e}", file=sys.stderr)
    for nm in names:
        hit = _search_repo(nm.strip())
        if hit:
            try:
                m = _repo_meta(*hit); m["query_name"] = nm.strip(); out.append(m)
            except Exception as e:
                print(f"[mine_github] search {nm} failed: {e}", file=sys.stderr)
    print(f"[mine_github] resolved {len(out)} repos", file=sys.stderr)
    print(pc.json.dumps(out, ensure_ascii=False, indent=2))
    if a.out:
        pc.write_json(out, a.out)

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify live**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P scripts/mine_github.py --repos https://github.com/gcorso/DiffDock
```
Expected: JSON with `tool_name:"DiffDock"`, a `license` (e.g. "MIT"), `language:"Python"`, an integer `stars`, and a non-empty `readme_excerpt`. (Unauthenticated GitHub allows 60 req/h; if rate-limited, set `GITHUB_TOKEN` and retry.)

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add scripts/mine_github.py
git commit -q -m "feat: mine_github repo metadata resolver" && echo COMMITTED
```

---

## Task 11: `assets/report_template.html` + `render_report.py`

**Files:**
- Create: `assets/report_template.html`
- Create: `scripts/render_report.py`
- Fixture: `tests/fixtures/sample_cards.json`

**Interfaces:**
- Consumes: `read_json` from Task 2; `cards.json` (schema from spec §3, produced by Claude in Task 12).
- Produces: self-contained `landscape.html`. The template embeds CSS + a small JS renderer and two placeholders: `__TARGET__` and `__CARDS_JSON__`.
- CLI: `python scripts/render_report.py --cards cards.json --target target.json [--out landscape.html]`

- [ ] **Step 1: Create the template**

```html
<!-- assets/report_template.html -->
<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Experimental Landscape — __TARGET__</title>
<style>
 body{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:2rem auto;max-width:1100px;color:#1a1a1a}
 h1{font-size:1.6rem} h2{margin-top:2rem;border-bottom:2px solid #eee;padding-bottom:.3rem}
 table{border-collapse:collapse;width:100%;margin:.5rem 0} th,td{border:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top;font-size:13px}
 th{background:#f5f7fa} .tag{display:inline-block;background:#eef;border-radius:4px;padding:1px 6px;font-size:11px;margin:1px}
 .noft{color:#b00} a{color:#0645ad}
</style></head><body>
<h1>Experimental Landscape — __TARGET__</h1>
<div id="app"></div>
<script>
const CARDS = __CARDS_JSON__;
const exp = CARDS.filter(c=>c.type==="experiment"), tools = CARDS.filter(c=>c.type==="tool");
function esc(s){return String(s==null?"":s).replace(/[&<>]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[m]));}
function table(rows,cols){let h="<table><tr>"+cols.map(c=>`<th>${c[0]}</th>`).join("")+"</tr>";
 for(const r of rows){h+="<tr>"+cols.map(c=>`<td>${c[1](r)}</td>`).join("")+"</tr>";}return h+"</table>";}
const stages=["Hit Identification","Hit Validation","MOA Validation","Lead Optimization","PCC","Unassigned"];
let html="<h2>Section 1 — Assays reported</h2>";
for(const st of stages){const rows=exp.filter(c=>(c.stage||"Unassigned")===st);if(!rows.length)continue;
 html+=`<h3>${st}</h3>`+table(rows,[["Method",r=>esc(r.method)],["Category",r=>esc(r.category)],
  ["Level",r=>esc(r.level)],["Purpose",r=>esc(r.purpose)],
  ["Conditions",r=>Object.entries(r.conditions||{}).map(([k,v])=>`<span class=tag>${esc(k)}: ${esc(v)}</span>`).join(" ")],
  ["Readout",r=>esc(r.readout)],
  ["Source",r=>`${esc(r.reference)}${r.fulltext_backed?"":" <span class=noft>(abstract only)</span>"}`]]);}
html+="<h2>Section 3 — Computational tools</h2>";
html+=table(tools,[["Tool",r=>`<a href="${esc(r.github)}">${esc(r.tool_name)}</a>`],["Category",r=>esc(r.category)],
 ["License",r=>esc(r.license)],["Lang",r=>esc(r.language)],["GPU",r=>r.gpu_required?"yes":""],
 ["Stars",r=>esc(r.stars)],["Updated",r=>esc(r.last_updated)],["Application",r=>esc(r.application)]]);
document.getElementById("app").innerHTML=html;
</script></body></html>
```

- [ ] **Step 2: Create a sample cards fixture**

```json
[
 {"type":"experiment","target":"NEK7","method":"X-ray Crystallography","category":"Structure","level":"Protein","stage":"MOA Validation","purpose":"Determine inhibitor binding mode","conditions":{"resolution":"2.1 A"},"readout":"structure","reference":"PMID:12345","fulltext_backed":true},
 {"type":"experiment","target":"NEK7","method":"Kinase Assay","category":"Biochemistry","level":"Protein","stage":"Hit Validation","purpose":"IC50","conditions":{"ATP":"100 uM"},"readout":"IC50","reference":"PMID:22222","fulltext_backed":false},
 {"type":"tool","tool_name":"DiffDock","category":"Docking","github":"https://github.com/gcorso/DiffDock","license":"MIT","language":"Python","gpu_required":true,"stars":1200,"last_updated":"2025-11-01","application":"Docking","reference":"PMID:33333"}
]
```

- [ ] **Step 3: Write the renderer**

```python
# scripts/render_report.py
"""Inject cards.json into the HTML template to produce a self-contained landscape report."""
import argparse, json, os
import playbook_common as pc

def render(cards, target_name, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    tpl = tpl.replace("__TARGET__", target_name)
    tpl = tpl.replace("__CARDS_JSON__", json.dumps(cards, ensure_ascii=False))
    return tpl

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True)
    ap.add_argument("--target")
    ap.add_argument("--out", default="landscape.html")
    a = ap.parse_args()
    cards = pc.read_json(a.cards)
    tname = pc.read_json(a.target).get("gene", "target") if a.target else "target"
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "report_template.html")
    html = render(cards, tname, tpl)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[render_report] wrote {a.out} ({len(cards)} cards)")

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Verify rendering on the fixture**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
$P scripts/render_report.py --cards tests/fixtures/sample_cards.json --out /tmp/landscape.html
grep -c "DiffDock" /tmp/landscape.html && grep -c "X-ray Crystallography" /tmp/landscape.html && grep -c "abstract only" /tmp/landscape.html
```
Expected: each grep prints ≥1 (tool, assay, and the abstract-only flag all rendered). Optionally open `/tmp/landscape.html` in a browser to eyeball tables.

- [ ] **Step 5: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add assets/report_template.html scripts/render_report.py tests/fixtures/sample_cards.json
git commit -q -m "feat: HTML landscape template + render_report" && echo COMMITTED
```

---

## Task 12: `SKILL.md` — workflow + Claude extraction step

**Files:**
- Create: `SKILL.md`

**Interfaces:**
- Consumes: all scripts above.
- Produces: the skill entrypoint document that drives Claude through intake → scripts → extraction → render.

- [ ] **Step 1: Write `SKILL.md`**

Write the file with this exact frontmatter and structure (fill the body per the outline):

```markdown
---
name: assay-development
description: >-
  Mine the literature and GitHub for a protein target and produce a structured
  "experimental landscape" — which wet-lab assays (SPR, MST, ITC, crystallography,
  kinase/functional assays, PK/PD...) and which computational tools (docking, MD,
  FEP, structure prediction, generative chemistry) have been reported for it, with
  conditions, readouts, development stage, and sources — delivered as structured
  JSON cards plus a self-contained HTML report. Use when the user names a target and
  asks what assays/experiments or computational methods have been used or should be
  considered, to survey the "experimental landscape", or to plan assay development.
---

# Assay Development — Experimental Landscape (Environment 1)

## Environment
Run every script with the `skill` conda env interpreter:
`/data/jinxin.liu/miniconda3/envs/skill/bin/python <script> ...`
Pick a working directory for artifacts (e.g. `MG/<TARGET>_assay/`); pass it as `--workdir`.

## Step A — Intake
Confirm target, mechanism (inhibitor/activator/degrader...), modality, indication.
Ask 1–3 short questions only if the name is ambiguous. Unambiguous gene symbols proceed directly.

## Step B — Expand + search + fetch (scripts)
1. `expand_target.py --query <TARGET> --out <wd>/target.json`
2. `search_lit.py --target <wd>/target.json --retmax 40 --out <wd>/search.json` (add `--oa-only` for full-text focus)
3. `fetch_fulltext.py --search <wd>/search.json --workdir <wd>`
4. If the user supplied a PDF folder: `ingest_pdf.py --pdf-dir <dir> --workdir <wd>`

## Step C — Narrow (scripts)
5. `narrow_methods.py --workdir <wd>`
6. `mine_github.py --snippets-dir <wd>/snippets --out <wd>/tools_raw.json`

## Step D — Extract (Claude — this is your job)
Read `<wd>/snippets/*.json` and `<wd>/tools_raw.json`. Produce `<wd>/cards.json`, a JSON
array mixing two card types. DO NOT fabricate conditions — only record what the snippet states;
mark `fulltext_backed:false` when the source is abstract-only.

Experiment card:
{"type":"experiment","target":"...","method":"...","category":"...","level":"Protein|Cell|Animal",
 "stage":"Hit Identification|Hit Validation|MOA Validation|Lead Optimization|PCC",
 "purpose":"...","conditions":{...},"readout":"...","reference":"PMID:...","fulltext_backed":true}

Tool card (merge tools_raw.json metadata; fill application/gpu_required from README/context):
{"type":"tool","tool_name":"...","category":"...","github":"...","license":"...","language":"...",
 "gpu_required":true,"stars":0,"last_updated":"YYYY-MM-DD","application":"...","reference":"PMID:..."}

Stage inference guide: binding/affinity → Hit Validation; HTS/virtual screening/docking → Hit Identification;
mutagenesis/cryo-EM/HDX/long MD → MOA Validation; ADME/selectivity/microsome/CYP/hERG → Lead Optimization;
rodent PK/tox/safety → PCC.

Also write a short gap note (2–4 bullets): assays NOT reported, computational approaches missing,
highest-value next step.

## Step E — Render
7. `render_report.py --cards <wd>/cards.json --target <wd>/target.json --out <wd>/landscape.html`

## Output to the user
Summarize: how many articles (full-text vs abstract-only), the assay landscape by stage,
the computational tools with deployability (license/GPU), and the gap note. Link `landscape.html`.

## Also produce cards.csv
Flatten experiment cards to CSV columns: target,method,category,level,stage,purpose,readout,reference,fulltext_backed.
```

- [ ] **Step 2: Validate frontmatter parses**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
/data/jinxin.liu/miniconda3/envs/skill/bin/python - <<'PY'
import re
t=open("SKILL.md").read()
fm=re.match(r"^---\n(.*?)\n---\n", t, re.S)
assert fm, "no frontmatter"
assert "name: assay-development" in fm.group(1)
assert "description:" in fm.group(1)
print("SKILL.md frontmatter OK")
PY
```
Expected: `SKILL.md frontmatter OK`.

- [ ] **Step 3: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add SKILL.md
git commit -q -m "feat: SKILL.md workflow + extraction spec" && echo COMMITTED
```

---

## Task 13: `evals/evals.json` + full end-to-end NEK7 run

**Files:**
- Create: `evals/evals.json`

**Interfaces:**
- Consumes: the whole pipeline.
- Produces: trigger evals + a documented end-to-end acceptance run.

- [ ] **Step 1: Write `evals/evals.json`**

```json
{
  "trigger_positive": [
    "What assays have been used for NEK7?",
    "Survey the experimental landscape for KRAS degraders",
    "Which computational tools were reported for TMEM175?",
    "Help me plan assay development for NLRP3"
  ],
  "trigger_negative": [
    "Convert these cif files to pdb",
    "Run an MD simulation of TMEM175"
  ],
  "end_to_end": {
    "target": "NEK7",
    "steps": ["expand_target", "search_lit --oa-only", "fetch_fulltext", "narrow_methods", "mine_github", "extract(cards.json)", "render_report"],
    "acceptance": [
      "target.json resolves UniProt Q8TDX7",
      "search.json found>0 and kept>0",
      "at least 1 corpus entry with fulltext methods section",
      "snippets total_hits>0 with plausible NEK7 methods",
      "cards.json has >=3 experiment cards and >=0 tool cards, valid schema",
      "landscape.html renders Section 1 + Section 3 without JS errors"
    ]
  }
}
```

- [ ] **Step 2: Run the full pipeline end-to-end on NEK7**

Run:
```bash
cd /data/jinxin.liu/skills/assay_development
P=/data/jinxin.liu/miniconda3/envs/skill/bin/python
WD=/tmp/nek7_e2e; rm -rf $WD; mkdir -p $WD
$P scripts/expand_target.py --query NEK7 --out $WD/target.json
$P scripts/search_lit.py --target $WD/target.json --retmax 25 --oa-only --out $WD/search.json
$P scripts/fetch_fulltext.py --search $WD/search.json --workdir $WD
$P scripts/narrow_methods.py --workdir $WD
$P scripts/mine_github.py --snippets-dir $WD/snippets --out $WD/tools_raw.json
echo "--- snippets ready for Claude extraction; then: ---"
echo "$P scripts/render_report.py --cards $WD/cards.json --target $WD/target.json --out $WD/landscape.html"
```
Expected: every script exits 0; `$WD/snippets/` populated; stderr shows found/kept and total_hits>0. Then (as Claude) perform Step D extraction to write `$WD/cards.json`, run the render command, and confirm `landscape.html` opens with populated Section 1 and Section 3.

- [ ] **Step 3: Full pytest suite green**

Run: `cd /data/jinxin.liu/skills/assay_development && /data/jinxin.liu/miniconda3/envs/skill/bin/python -m pytest tests/ -q`
Expected: all tests pass (the one live UniProt test needs network).

- [ ] **Step 4: Commit**

```bash
cd /data/jinxin.liu/skills/assay_development
git add evals/evals.json
git commit -q -m "test: evals + end-to-end NEK7 acceptance" && echo COMMITTED
```

---

## Definition of Done

- All 13 tasks committed; `pytest tests/ -q` green.
- End-to-end NEK7 run produces `target.json`, `search.json`, `corpus/`, `snippets/`, `tools_raw.json`, `cards.json`, `cards.csv`, `landscape.html`.
- `landscape.html` shows the reported-assay landscape by stage + the computational-tool table.
- Deferred to later environments (per spec §7): patents, knowledge graph, recommendation engine, roadmap planner, SOP generation.
