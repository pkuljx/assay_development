# Design — `assay-development` skill, Environment 1: Literature Mining + Method Extraction

- **Date:** 2026-07-17
- **Skill name:** `assay-development`
- **Location:** `/data/jinxin.liu/skills/assay_development/`
- **Status:** Approved (design), pending implementation plan
- **Validation target:** NEK7

---

## 1. Context & Goal

The full vision (see `workflow.md`) is a "Drug Discovery Playbook Generator": input a target
(e.g. `NEK7 inhibitor`, `TMEM175 activator`), output a target-centric research roadmap covering
`Target Discovery → Hit ID → Hit Validation → Lead Opt → PCC` for both wet-lab experiments and
dry-lab / computational methods.

That vision is too large for one build. It decomposes into four environments, built one at a time:

```
Env 1 (THIS SPEC)  literature -> structured experimental cards + tool cards + landscape HTML   [V1]
Env 2              wet/dry assay ontology + stage-based recommendation rule engine              [M4/M5/M7]
Env 3              knowledge graph + development-roadmap planner                                 [M6/M8]
Env 4              patents, deeper repo/SOP mining, risk assessment, prioritization             [long-term]
```

**This spec covers Environment 1 only.** Its job: answer *"what assays and computational tools have
been reported for this target, under what conditions, from which sources?"* — i.e. the
**Experimental Landscape** (Section 1) and **Computational Tools** (Section 3) of the final output
format in `workflow.md`.

### Design decisions locked during brainstorming

1. **Start with literature mining + method extraction** (the hard V1 part), not the static rule engine.
2. **Corpus = two ingestion paths**: automated Europe PMC / PubMed search **and** user-provided local PDFs, both feeding one source-agnostic downstream pipeline.
3. **Extraction split**: scripts do the deterministic heavy lifting (search, download, parse, section-split, ontology dictionary matching → "narrowed" snippets); **Claude** does the semantic extraction (snippet → structured card) when running the skill. No extra LLM dependency.
4. **Deliverable**: structured JSON/CSV cards **plus** a self-contained HTML "landscape" report, mirroring the `cadd-target-assessment` house style.
5. **v1 scope**: PubMed/PMC full text + local PDFs + **GitHub** (for dry-lab tool resolution). **Patents are out** of v1.
6. **Environment**: a dedicated conda env named `skill`.

### Connectivity — verified 2026-07-17

| Channel | Result |
|---|---|
| NCBI E-utilities `esearch` | OK (NEK7 → 423 PubMed hits) |
| Europe PMC `search` + `fullTextXML` (+ OA filter) | OK (real OA article → 202 KB, 17 sections, Methods present) |
| NCBI `efetch` db=pmc (backup) | OK |
| UniProt REST | OK |
| GitHub REST API | OK |
| conda | Present; **no `skill` env yet** (must create) |

**Consequence:** Europe PMC is the **primary** full-text backbone (one API for search + OA filter +
full-text XML). NCBI E-utilities is the **backup** channel and drives the initial synonym query.

---

## 2. Architecture

House style follows the existing `cadd-target-assessment` skill: `SKILL.md` drives Claude; `scripts/`
produce reproducible hard data as JSON; `assets/` holds the HTML template; `data/` holds the ontology;
`evals/` holds trigger + end-to-end checks.

### Directory layout

```
assay_development/
├── SKILL.md                      # workflow instructions that drive Claude
├── workflow.md                   # original plan (kept)
├── docs/superpowers/specs/       # this design doc
├── scripts/
│   ├── playbook_common.py        # shared: HTTP retry/backoff, Entrez+EuropePMC+UniProt+GitHub wrappers,
│   │                             #         ontology loader, text cleaning, section splitter, JSON I/O
│   ├── expand_target.py          # M1-lite: target name -> official symbol + aliases -> query string
│   ├── search_lit.py             # Europe PMC (primary) / NCBI (backup) search -> ranked article list
│   ├── fetch_fulltext.py         # OA subset -> full-text XML -> corpus/<id>.json (sectioned)
│   ├── ingest_pdf.py             # local PDFs -> text -> sections -> corpus/<id>.json (same schema)
│   ├── narrow_methods.py         # ontology dictionary match -> snippets/<id>.json (+ github URLs)
│   ├── mine_github.py            # tool names / repo URLs -> GitHub metadata -> tool snippets
│   └── render_report.py          # cards.json + template -> landscape.html
├── data/
│   └── ontology.json             # full wet+dry ontology vocabulary (from workflow.md)
├── assets/
│   └── report_template.html      # landscape report template
└── evals/
    └── evals.json                # trigger-word + end-to-end evals
```

**Run-time artifacts** are written to a user-specified **working directory** (not the skill dir), so
the skill stays clean and re-runs are isolated:

```
<workdir>/
├── target.json          # normalized target + synonyms + query
├── search.json          # ranked article list (metadata, PMCID, OA flag)
├── corpus/<id>.json      # per-article cleaned text, split into sections
├── snippets/<id>.json    # ontology-matched context windows (what Claude reads)
├── tools_raw.json        # GitHub repo metadata for detected tools
├── cards.json            # extracted experimental cards + tool cards (Claude writes)
├── cards.csv             # flat CSV view
└── landscape.html        # self-contained report
```

### Pipeline stages (script = deterministic, Claude = semantic)

| # | Owner | Action | In → Out |
|---|---|---|---|
| 1 | `expand_target.py` | NCBI Gene + UniProt → official symbol, aliases, protein names → build query | `"NEK7"` → `target.json` |
| 2 | `search_lit.py` | Europe PMC search (OA filter) + NCBI backup → ranked list; **logs found N / kept M, never silently truncates** | `target.json` → `search.json` |
| 3 | `fetch_fulltext.py` | For OA articles, pull `fullTextXML`; split into sections (Methods / Materials & Methods / Supplementary / Code Availability / Data Availability); non-OA → abstract only, `fulltext:false` | `search.json` → `corpus/*` |
| 3'| `ingest_pdf.py` | Parse local PDFs (pymupdf) → same corpus schema (source-agnostic downstream) | PDF folder → `corpus/*` |
| 4 | `narrow_methods.py` | Load `ontology.json`; scan relevant sections; on wet/dry term hit, extract context window tagged term/category/level; also extract GitHub URLs from Code/Data Availability | `corpus/*` → `snippets/*` |
| 5 | `mine_github.py` | For detected tool names + repo URLs, call GitHub API → license, language, stars, pushed_at, topics, README excerpt | tool list → `tools_raw.json` |
| 6 | **Claude** | Read `snippets/*` + `tools_raw.json` → write structured experimental cards + tool cards; classify into ontology; infer stage; note gaps | `snippets/*` → `cards.json` |
| 7 | `render_report.py` | Inject `cards.json` into template → self-contained HTML | `cards.json` → `landscape.html` |

**Key scalability property:** Claude reads only the **narrowed snippets**, never full papers, so the
context stays bounded regardless of corpus size. Article count has a configurable cap; anything
dropped is logged (no silent truncation).

---

## 3. Data schemas

### Corpus entry `corpus/<id>.json` (source-agnostic)

```json
{
  "id": "PMC13274922",
  "pmid": "39012345",
  "source": "europepmc",            // or "pdf"
  "reference": "Author et al., Nature 2024; PMID:39012345",
  "doi": "10.1038/...",
  "fulltext": true,
  "sections": {
    "methods": "…",
    "materials_and_methods": "…",
    "supplementary": "…",
    "code_availability": "… https://github.com/org/tool …",
    "data_availability": "…"
  }
}
```

### Narrowed snippet `snippets/<id>.json` (script writes, Claude reads)

```json
{
  "id": "PMC13274922",
  "reference": "…; PMID:39012345",
  "fulltext": true,
  "hits": [
    {"matched_term": "SPR", "canonical": "Surface Plasmon Resonance",
     "category": "Biophysics", "level": "Protein", "section": "methods",
     "context": "SPR was performed using Biacore T200. Protein 100 nM in HEPES, 25 °C…"}
  ],
  "github_urls": ["https://github.com/org/tool"]
}
```

### Experimental card (Claude writes → `cards.json[]`, from `workflow.md` Data Model)

```json
{
  "type": "experiment",
  "target": "NEK7",
  "method": "SPR",
  "category": "Biophysics",
  "level": "Protein",
  "stage": "Hit Validation",
  "purpose": "Binding validation",
  "conditions": {"protein_conc": "100 nM", "buffer": "HEPES", "temperature": "25C"},
  "readout": "KD",
  "reference": "PMID:39012345",
  "fulltext_backed": true
}
```

### Tool card (Claude writes, GitHub-backed → `cards.json[]`, from `workflow.md` M5)

```json
{
  "type": "tool",
  "tool_name": "DiffDock",
  "category": "Docking",
  "github": "https://github.com/gcorso/DiffDock",
  "license": "MIT",
  "language": "Python",
  "gpu_required": true,
  "stars": 1234,
  "last_updated": "2025-11-01",
  "application": "Protein-ligand docking",
  "reference": "PMID:…"
}
```

---

## 4. Ontology `data/ontology.json`

Fixed vocabulary derived directly from `workflow.md` M4 (wet) + M5 (dry). Each term carries:
`canonical` name, `aliases` (regex-friendly, e.g. `SPR|surface plasmon`), `category`, `level`
(Protein / Cell / Animal / Computational), and optional `condition_keywords` / `readout_keywords` to
aid snippet extraction.

- **Wet — Protein:** Biophysics (SPR, MST, ITC, DSF, BLI, NMR); Structure (Cryo-EM, X-ray, NMR structure, HDX-MS); Biochemistry (kinase assay, enzyme assay, ATP competition, binding, functional).
- **Wet — Cell:** Functional (reporter gene, viability, proliferation, apoptosis, migration, differentiation); Mechanistic (Western blot, ELISA, flow cytometry, IF, HCI, scRNA-seq); Omics (RNA-seq, proteomics, metabolomics, spatial transcriptomics).
- **Wet — Animal:** PK, PD, Efficacy, Safety.
- **Dry — Computational:** Structure prediction (AlphaFold, OpenFold, Chai-1, Protenix…); Protein design (RFdiffusion, ProteinMPNN, ESM, Boltz); Docking (Vina, Smina, GNINA, DiffDock); MD (GROMACS, AMBER, OpenMM, NAMD); Free energy (FEP+, Perses, OpenFE); Generative chemistry (REINVENT, MolGPT, GraphGA, Pocket2Mol).

This file is the reusable foundation for Environments 2 and 3.

---

## 5. SKILL.md workflow (how Claude drives it)

1. **Intake** — confirm target, mechanism (inhibitor/activator/degrader…), modality, indication; brief Q&A only if ambiguous (NEK7 is unambiguous → proceed).
2. **Expand** — `expand_target.py` → synonyms + query.
3. **Collect** — `search_lit.py` → `fetch_fulltext.py`; if the user pointed at a PDF folder, also `ingest_pdf.py`.
4. **Narrow** — `narrow_methods.py` → snippets; `mine_github.py` on detected tools/URLs.
5. **Extract** — Claude reads snippets + tool metadata → writes `cards.json` (experiment + tool cards), classifies, infers stage, records a short gap note.
6. **Render** — `render_report.py` → `landscape.html`.

---

## 6. Environment & dependencies

Create conda env `skill` and install: `biopython` (Entrez), `lxml` (XML parsing), `pymupdf` (PDF).
Everything else is Python stdlib (`urllib` for Europe PMC/GitHub/UniProt REST). NCBI politeness:
set tool/email, rate-limit, retry with backoff (in `playbook_common.py`).

---

## 7. Out of scope for v1 (deferred to later environments)

Patents (Google Patents / WIPO / USPTO / CNIPA); knowledge-graph builder; stage-based recommendation
engine; development-roadmap planner; SOP generation; risk assessment; automatic download of paywalled
full text. (GitHub **is** in v1, scoped to resolving dry-lab tools surfaced by the corpus.)

---

## 8. Validation (no test-suite convention; end-to-end is the check)

Run the full pipeline on **NEK7** and confirm:

1. `expand_target.py` returns sensible synonyms (NEK7, NIMA-related kinase 7, Q8TDX7…).
2. `search_lit.py` returns real, relevant OA articles; the found/kept counts are logged.
3. `fetch_fulltext.py` retrieves full-text with populated Methods sections.
4. `narrow_methods.py` snippets contain genuine method mentions (e.g. crystallography, kinase assay, NLRP3 functional assays) and any GitHub URLs.
5. `mine_github.py` resolves detected tools to real repos with license/language.
6. Claude produces well-formed experiment + tool cards; stage inference is reasonable.
7. `render_report.py` renders a valid self-contained `landscape.html`.

---

## 9. Risks & mitigations

- **OA coverage gap** — key NEK7 method papers may be paywalled → only abstracts. *Mitigation:* local-PDF ingestion path; report clearly flags `fulltext_backed=false` cards.
- **Dictionary false positives/negatives** — ontology matching may over/under-fire. *Mitigation:* Claude filters/validates snippets during extraction; ontology aliases tuned against NEK7 output.
- **GitHub rate limits** — unauthenticated API is 60 req/h. *Mitigation:* cache, small batch sizes, optional `GITHUB_TOKEN` env var.
- **NCBI/Europe PMC rate limits & downtime** — *Mitigation:* backoff, backup channel (NCBI ⇄ Europe PMC), resumable corpus (skip already-fetched IDs).

---

## 10. Incremental build order (implementation will follow this)

Per user preference ("step by step, not all at once"), implementation proceeds in small, independently
verifiable steps rather than one big drop. Rough ordering (to be detailed by the writing-plans skill):

1. Create `skill` conda env + `playbook_common.py` + `data/ontology.json`.
2. `expand_target.py` (verify on NEK7).
3. `search_lit.py` + `fetch_fulltext.py` (verify OA retrieval).
4. `ingest_pdf.py` (verify on a local PDF).
5. `narrow_methods.py` (verify snippets on NEK7 corpus).
6. `mine_github.py` (verify tool resolution).
7. `SKILL.md` + Claude extraction step → `cards.json`.
8. `assets/report_template.html` + `render_report.py` → `landscape.html`.
9. `evals/evals.json` + full end-to-end run on NEK7.
