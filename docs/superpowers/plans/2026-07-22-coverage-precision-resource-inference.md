# Coverage-count precision + landscape-inferred resource availability — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the assay-coverage probe count what was actually *done on the target* (Methods-section-scoped query + LLM confirmation), and let the dependency graph infer resource availability (protein / cell line / structure) from the Phase-1 landscape.

**Architecture:** Deterministic scripts produce hard data (Europe PMC Methods-scoped counts + evidence snippets; resource-satisfaction from `assay_db` category/level); Claude does one focused semantic judgment (confirm each assay's evidence). Two independent script changes (`probe_assays.py` + `build_flow.py` for coverage; `resources.json` + `build_graph.py` for resources), then docs and an end-to-end NEK7 re-validation.

**Tech Stack:** Python 3.11 stdlib + biopython/lxml/pymupdf (env `glue`), pytest. Europe PMC REST. No new dependencies.

## Global Constraints

- Interpreter is `$PY` (defaults to `python`); for the NEK7 run use the `glue` conda env: `conda activate glue`.
- Never write artifacts into the skill dir; run outputs go under `runs/<TARGET>/`.
- Preserve the deterministic-script / LLM-judgment split; scripts never fabricate experimental detail.
- All Europe PMC access goes through `playbook_common.http_get` / `http_get_json` (throttled, retried).
- Scripts locate data repo-relative via `os.path.dirname(__file__)`; keep that pattern.
- Tests must not make live network calls — mock `pc.http_get` / `pc.http_get_json`.
- Run the full suite with `$PY -m pytest tests/ -q`; existing 61 tests plus new cases must pass.
- Commit after each task (green tests before commit).

---

### Task 1: Methods-section-scoped probe query + two counts

Add a `--section {methods,any}` mode to `probe_assays.py`. In `methods` mode (new default),
each assay gets a primary `hit_count` from a `METHODS:"<phrase>"` query and a secondary
`hit_count_any` from the legacy anywhere query. `any` mode reproduces the old single-count
behaviour.

**Files:**
- Modify: `scripts/probe_assays.py`
- Test: `tests/test_probe_assays.py`

**Interfaces:**
- Produces: `_build_query(syns, phrase, section, oa_only) -> str`; `probe(target, ontology, categories, per_term=3, oa_only=True, section="methods", evidence_per_assay=1, with_evidence=True) -> (coverage_dict, articles_list)`. Coverage entry in `methods` mode: `{"category", "hit_count", "hit_count_any", "fetched", "evidence", "confirmed", "confirm_reason"}`; in `any` mode: `{"category", "hit_count", "fetched"}`.

- [ ] **Step 1: Write the failing test for the query builder**

Add to `tests/test_probe_assays.py`:

```python
def test_build_query_methods_scopes_phrase_to_methods_section():
    q = pa._build_query('"NEK7"', "surface plasmon resonance", "methods", oa_only=True)
    assert 'METHODS:"surface plasmon resonance"' in q
    assert "(OPEN_ACCESS:Y)" in q and "(IN_EPMC:Y)" in q
    assert '("NEK7")' in q


def test_build_query_any_is_bare_phrase():
    q = pa._build_query('"NEK7"', "surface plasmon resonance", "any", oa_only=False)
    assert '"surface plasmon resonance"' in q and "METHODS:" not in q
    assert "OPEN_ACCESS" not in q
```

- [ ] **Step 2: Run it to verify it fails**

Run: `$PY -m pytest tests/test_probe_assays.py::test_build_query_methods_scopes_phrase_to_methods_section -v`
Expected: FAIL — `AttributeError: module 'probe_assays' has no attribute '_build_query'`.

- [ ] **Step 3: Add the query builder and refactor `probe` to use it + emit two counts**

In `scripts/probe_assays.py`, add after `_count_phrase`:

```python
def _build_query(syns, phrase, section="methods", oa_only=True):
    """Europe PMC query. In 'methods' mode the assay phrase is scoped to the Methods
    section (`METHODS:"..."`), so a hit means the assay was very likely *run*, not just
    named in intro/discussion. 'any' mode is the legacy anywhere match."""
    field = 'METHODS:' if section == "methods" else ''
    q = f'({syns}) AND {field}"{phrase}"'
    if oa_only:
        q += " AND (OPEN_ACCESS:Y) AND (IN_EPMC:Y)"
    return q
```

Replace the body of `probe` with:

```python
def probe(target, ontology, categories, per_term=3, oa_only=True,
          section="methods", evidence_per_assay=1, with_evidence=True):
    syns = " OR ".join(f'"{s}"' for s in _clean_target_terms(target))
    coverage, articles = {}, {}
    for term in ontology:
        if categories and term["category"] not in categories:
            continue
        phrase = _count_phrase(term)
        q = _build_query(syns, phrase, section, oa_only)
        try:
            d = pc.http_get_json(EPMC, params={"query": q, "format": "json",
                                               "pageSize": str(per_term), "resultType": "core"})
        except Exception as e:
            print(f"[probe_assays] '{term['canonical']}' query failed: {e}", file=sys.stderr)
            continue
        hits = d.get("resultList", {}).get("result", [])
        entry = {"category": term["category"], "hit_count": int(d.get("hitCount", 0)),
                 "fetched": len(hits)}
        if section == "methods":
            try:
                d2 = pc.http_get_json(EPMC, params={
                    "query": _build_query(syns, phrase, "any", oa_only),
                    "format": "json", "pageSize": "1", "resultType": "idlist"})
                entry["hit_count_any"] = int(d2.get("hitCount", 0))
            except Exception as e:
                print(f"[probe_assays] '{term['canonical']}' anywhere count failed: {e}", file=sys.stderr)
                entry["hit_count_any"] = None
            entry["evidence"] = []
            entry["confirmed"] = None
            entry["confirm_reason"] = ""
            if with_evidence and entry["hit_count"] > 0:
                entry["evidence"] = _gather_evidence(hits, phrase, evidence_per_assay)
            if entry["hit_count"] == 0:
                entry["confirmed"] = False
                entry["confirm_reason"] = "no Methods-section co-occurrence in OA full text"
        coverage[term["canonical"]] = entry
        for r in hits:
            a = _article(r)
            if a["id"]:
                articles[a["id"]] = a
    return coverage, list(articles.values())
```

Add a stub for `_gather_evidence` (fully implemented in Task 2) so the module imports:

```python
def _gather_evidence(hits, phrase, limit):
    return []  # implemented in Task 2
```

- [ ] **Step 4: Run both query-builder tests to verify they pass**

Run: `$PY -m pytest tests/test_probe_assays.py -k build_query -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Write + run the two-count probe test (mocked HTTP)**

Add to `tests/test_probe_assays.py`:

```python
def test_probe_methods_mode_emits_two_counts(monkeypatch):
    ontology = [{"canonical": "Surface Plasmon Resonance", "aliases": ["SPR"], "category": "Biophysics"}]
    calls = []

    def fake_json(url, params=None, **kw):
        calls.append(params["query"])
        # methods query -> core results; anywhere query -> idlist
        if "METHODS:" in params["query"]:
            return {"hitCount": 24, "resultList": {"result": [
                {"id": "PMC1", "pmcid": "PMC1", "pmid": "1", "title": "t", "isOpenAccess": "Y"}]}}
        return {"hitCount": 51, "resultList": {"result": []}}

    monkeypatch.setattr(pa.pc, "http_get_json", fake_json)
    cov, arts = pa.probe({"gene": "NEK7"}, ontology, [], per_term=1, with_evidence=False)
    e = cov["Surface Plasmon Resonance"]
    assert e["hit_count"] == 24 and e["hit_count_any"] == 51
    assert e["confirmed"] is None and e["evidence"] == []
    assert any("METHODS:" in q for q in calls) and any("METHODS:" not in q for q in calls)


def test_probe_any_mode_single_count(monkeypatch):
    ontology = [{"canonical": "Solubility", "aliases": ["Solubility"], "category": "ADME/DMPK"}]

    def fake_json(url, params=None, **kw):
        assert "METHODS:" not in params["query"]
        return {"hitCount": 149, "resultList": {"result": []}}

    monkeypatch.setattr(pa.pc, "http_get_json", fake_json)
    cov, _ = pa.probe({"gene": "NEK7"}, ontology, [], section="any")
    e = cov["Solubility"]
    assert e["hit_count"] == 149 and "hit_count_any" not in e and "confirmed" not in e
```

Run: `$PY -m pytest tests/test_probe_assays.py -v`
Expected: PASS (all, incl. the 4 pre-existing `_count_phrase`/`_clean_target_terms` tests).

- [ ] **Step 6: Commit**

```bash
git add scripts/probe_assays.py tests/test_probe_assays.py
git commit -m "feat: probe_assays — Methods-scoped primary count + anywhere secondary count (--section)"
```

---

### Task 2: Evidence-snippet capture for LLM confirmation

For each assay with a Methods hit, pull the top article's `fullTextXML`, isolate the Methods
section, and extract the sentence containing the phrase as `evidence`.

**Files:**
- Modify: `scripts/probe_assays.py`
- Test: `tests/test_probe_assays.py`

**Interfaces:**
- Produces: `_sentence_with(text, phrase) -> str` (first sentence containing `phrase`, ≤400 chars, else `""`); `_gather_evidence(hits, phrase, limit) -> list[{"id","pmid","title","snippet"}]` (real implementation, replacing the Task-1 stub).

- [ ] **Step 1: Write the failing test for sentence extraction**

Add to `tests/test_probe_assays.py`:

```python
def test_sentence_with_finds_phrase_sentence():
    txt = "Cells were lysed. SPR was performed on immobilized NEK7 using a Biacore T200. Data were fit."
    s = pa._sentence_with(txt, "SPR")
    assert s.startswith("SPR was performed") and "Biacore" in s


def test_sentence_with_absent_returns_empty():
    assert pa._sentence_with("No relevant methods here.", "cryo-EM") == ""
```

- [ ] **Step 2: Run it to verify it fails**

Run: `$PY -m pytest tests/test_probe_assays.py -k sentence_with -v`
Expected: FAIL — `AttributeError: ... has no attribute '_sentence_with'`.

- [ ] **Step 3: Implement `_sentence_with` and `_gather_evidence`**

In `scripts/probe_assays.py`, add the `FULLTEXT_URL` constant near `EPMC` at the top:

```python
FULLTEXT_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
```

Replace the Task-1 `_gather_evidence` stub with:

```python
def _sentence_with(text, phrase):
    """First sentence in `text` containing `phrase` (case-insensitive), trimmed to 400 chars."""
    for sent in re.split(r"(?<=[.!?])\s+", text or ""):
        if phrase.lower() in sent.lower():
            return sent.strip()[:400]
    return ""


def _methods_text(pmcid):
    xml = pc.http_get(FULLTEXT_URL.format(pmcid=pmcid))
    secs = pc.sections_from_jats(xml)
    return " ".join(secs.get(k, "") for k in ("materials_and_methods", "methods")).strip()


def _gather_evidence(hits, phrase, limit):
    """For up to `limit` top hits, fetch full text, locate the Methods sentence naming the
    phrase. Failures (no pmcid / no full text / phrase not in Methods) are skipped, not fatal."""
    out = []
    for r in hits[:limit]:
        pmcid = r.get("pmcid")
        if not pmcid:
            continue
        try:
            snip = _sentence_with(_methods_text(pmcid), phrase)
        except Exception as e:
            print(f"[probe_assays] evidence fetch failed for {pmcid}: {e}", file=sys.stderr)
            continue
        if snip:
            out.append({"id": pmcid, "pmid": r.get("pmid"),
                        "title": pc.clean_text(r.get("title", "")), "snippet": snip})
    return out
```

- [ ] **Step 4: Run the sentence test + an evidence integration test**

Add to `tests/test_probe_assays.py`:

```python
def test_gather_evidence_extracts_methods_snippet(monkeypatch):
    xml = ("<article><body><sec sec-type='methods'><title>Methods</title>"
           "<p>SPR was performed on immobilized NEK7 using a Biacore T200.</p>"
           "</sec></body></article>")
    monkeypatch.setattr(pa.pc, "http_get", lambda url, **kw: xml)
    ev = pa._gather_evidence([{"pmcid": "PMC1", "pmid": "1", "title": "T"}], "SPR", 1)
    assert len(ev) == 1 and ev[0]["id"] == "PMC1"
    assert "Biacore" in ev[0]["snippet"]
```

Run: `$PY -m pytest tests/test_probe_assays.py -v`
Expected: PASS (all).

- [ ] **Step 5: Wire the new CLI flags**

In `main()` of `scripts/probe_assays.py`, add arguments and thread them into `probe`:

```python
    ap.add_argument("--section", choices=["methods", "any"], default="methods",
                    help="methods = scope the assay phrase to the Methods section (default); "
                         "any = legacy anywhere match")
    ap.add_argument("--evidence-per-assay", type=int, default=1,
                    help="top articles per assay to pull a Methods evidence snippet from")
    ap.add_argument("--no-evidence", action="store_true", help="skip evidence fetching")
```

Change the `probe(...)` call in `main()` to:

```python
    coverage, probed = probe(target, ontology, cats, a.per_term, not a.no_oa_only,
                             section=a.section, evidence_per_assay=a.evidence_per_assay,
                             with_evidence=not a.no_evidence)
```

- [ ] **Step 6: Smoke-test the CLI wiring offline**

Run: `$PY scripts/probe_assays.py --help`
Expected: help text lists `--section`, `--evidence-per-assay`, `--no-evidence`. (No network call.)

- [ ] **Step 7: Commit**

```bash
git add scripts/probe_assays.py tests/test_probe_assays.py
git commit -m "feat: probe_assays — Methods evidence snippets + confirmation scaffold + CLI flags"
```

---

### Task 3: Confirmation-gated literature signal in build_flow

`build_flow.py` must respect the `confirmed` field: a `confirmed:false` method contributes no
literature signal and is never "well reported"; `confirmed:true` marks it well-reported;
`null`/`uncertain`/absent keep the legacy threshold behaviour.

**Files:**
- Modify: `scripts/build_flow.py`
- Test: `tests/test_build_flow.py`

**Interfaces:**
- Consumes: coverage entries `{"hit_count", "confirmed"?}` per method (Task 1/2 shape).
- Produces: `_coverage_map(coverage) -> dict[str, dict]` (now returns the full per-method dict, not just an int).

- [ ] **Step 1: Write failing tests for the three confirmation cases**

Add to `tests/test_build_flow.py`:

```python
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
```

- [ ] **Step 2: Run them to verify they fail**

Run: `$PY -m pytest tests/test_build_flow.py -k confirmed -v`
Expected: FAIL — `confirmed:false` still yields `lit_count == 50` / discount applied (old logic ignores `confirmed`).

- [ ] **Step 3: Update `_coverage_map` and the signal computation**

In `scripts/build_flow.py`, replace `_coverage_map` with:

```python
def _coverage_map(coverage):
    """Return {canonical: full-entry-dict}. Accepts the probe stdout envelope
    ({"coverage": {...}}) or a bare map."""
    if not coverage:
        return {}
    m = coverage.get("coverage", coverage)
    return {k: v for k, v in m.items() if isinstance(v, dict)}
```

In `build_flow`, replace the current per-method `lit`/`well` lines:

```python
            meta = db.get(name, {})
            lit = hit_counts.get(name, ref_counts.get(name, 0))
            well = hit_counts.get(name, 0) >= WELL_REPORTED_HITS or ref_counts.get(name, 0) >= WELL_REPORTED_REFS
```

with (renaming the local `hit_counts` binding at the top of `build_flow` from `_coverage_map`
to `cov_map`):

```python
            meta = db.get(name, {})
            lit, well = _lit_signal(cov_map.get(name), ref_counts.get(name, 0))
```

At the top of `build_flow`, change:

```python
    hit_counts = _coverage_map(coverage)
```

to:

```python
    cov_map = _coverage_map(coverage)
```

Add the helper above `build_flow`:

```python
def _lit_signal(cov, ref_count):
    """(lit_count, well_reported) honoring an assay's confirmation state.
    confirmed False -> discard; True -> well-reported; uncertain -> count only;
    null/absent (or no coverage entry) -> legacy threshold on hit_count / ref_count."""
    if cov is None:
        return ref_count, ref_count >= WELL_REPORTED_REFS
    hc = int(cov.get("hit_count", 0))
    confirmed = cov.get("confirmed", None)
    if confirmed is False:
        return 0, False
    if confirmed is True:
        return hc, True
    if confirmed == "uncertain":
        return hc, False
    return hc, (hc >= WELL_REPORTED_HITS or ref_count >= WELL_REPORTED_REFS)
```

- [ ] **Step 4: Run the full build_flow suite**

Run: `$PY -m pytest tests/test_build_flow.py -v`
Expected: PASS — the 3 new tests plus all pre-existing ones (incl.
`test_coverage_hit_count_marks_well_reported`, whose coverage entry has no `confirmed` key and
so takes the legacy branch: `hit_count 50 >= 20` → well-reported, `lit_count == 50`).

- [ ] **Step 5: Commit**

```bash
git add scripts/build_flow.py tests/test_build_flow.py
git commit -m "feat: build_flow — confirmation-gated literature signal"
```

---

### Task 4: `satisfied_by` specs in resources.json

Declare which landscape evidence satisfies the three concrete resource nodes. Data only.

**Files:**
- Modify: `data/resources.json`
- Test: `tests/test_resources.py`

**Interfaces:**
- Produces: each resource may carry `"satisfied_by": {"categories"?: [...], "levels"?: [...], "wet_only"?: bool}`. Tool compound / probe has none.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_resources.py`:

```python
def test_satisfied_by_references_real_db_fields():
    db = _db()
    cats = {v["category"] for v in db.values()}
    lvls = {v["level"] for v in db.values()}
    res = _res()
    for name, spec in ((n, v.get("satisfied_by")) for n, v in res.items()):
        if not spec:
            continue
        for c in spec.get("categories", []):
            assert c in cats, f"{name} satisfied_by category '{c}' not in assay_db"
        for l in spec.get("levels", []):
            assert l in lvls, f"{name} satisfied_by level '{l}' not in assay_db"


def test_expected_resources_have_satisfied_by():
    res = _res()
    assert res["Recombinant protein production"].get("satisfied_by")
    assert res["Cell line / HiBiT knock-in"].get("satisfied_by")
    assert res["Assay-ready structure"].get("satisfied_by")
    assert not res["Tool compound / probe"].get("satisfied_by")  # stays manual
```

- [ ] **Step 2: Run it to verify it fails**

Run: `$PY -m pytest tests/test_resources.py -k satisfied -v`
Expected: FAIL — no `satisfied_by` keys yet.

- [ ] **Step 3: Add `satisfied_by` to `data/resources.json`**

Replace the file with (adds `satisfied_by` to the first three; Tool compound unchanged):

```json
{
  "Recombinant protein production": {"kind": "resource", "wet_dry": "wet", "timescale": "weeks", "question": "Is purified, assay-ready protein available?", "satisfied_by": {"levels": ["Protein"], "wet_only": true}},
  "Cell line / HiBiT knock-in": {"kind": "resource", "wet_dry": "wet", "timescale": "months", "question": "Is an engineered cell line / reporter (e.g. HiBiT knock-in) available?", "satisfied_by": {"levels": ["Cell"]}},
  "Assay-ready structure": {"kind": "resource", "wet_dry": "dry", "timescale": "days", "question": "Is a usable 3D structure or reliable model available?", "satisfied_by": {"categories": ["Structure", "Structure Prediction", "Protein Design"]}},
  "Tool compound / probe": {"kind": "resource", "wet_dry": "wet", "timescale": "weeks", "question": "Is a tool compound / labeled probe available?"}
}
```

- [ ] **Step 4: Run the resources suite**

Run: `$PY -m pytest tests/test_resources.py -v`
Expected: PASS (new + 3 pre-existing).

- [ ] **Step 5: Commit**

```bash
git add data/resources.json tests/test_resources.py
git commit -m "feat: resources — satisfied_by specs for protein/cell/structure nodes"
```

---

### Task 5: Infer resource availability from the landscape in build_graph

Add `satisfied_resources(...)`, union it into the graph's `done` set, and flag auto-satisfied
resource nodes so downstream nodes flip `blocked → ready`.

**Files:**
- Modify: `scripts/build_graph.py`
- Test: `tests/test_build_graph.py`

**Interfaces:**
- Consumes: `resources` with `satisfied_by` (Task 4); `assay_db` `category`/`level`/`wet_dry`; `pc.build_alias_index`, `pc.canonicalize`.
- Produces: `satisfied_resources(resources, cards, db, alias_index) -> set[str]`; each node object gains `"auto_satisfied": bool`.

- [ ] **Step 1: Write failing tests for `satisfied_resources`**

Add to `tests/test_build_graph.py`:

```python
def _real_db_res():
    d = os.path.join(os.path.dirname(__file__), "..", "data")
    return pc.read_json(os.path.join(d, "assay_db.json")), pc.read_json(os.path.join(d, "resources.json"))


def test_satisfied_resources_structure_card():
    db, res = _real_db_res()
    ai = pc.build_alias_index()
    sat = bg.satisfied_resources(res, [{"type": "experiment", "method": "X-ray Crystallography"}], db, ai)
    assert "Assay-ready structure" in sat
    assert "Recombinant protein production" in sat  # X-ray is Protein-level wet
    assert "Cell line / HiBiT knock-in" not in sat


def test_satisfied_resources_cell_only():
    db, res = _real_db_res()
    ai = pc.build_alias_index()
    sat = bg.satisfied_resources(res, [{"type": "experiment", "method": "Reporter Gene Assay"}], db, ai)
    assert sat == {"Cell line / HiBiT knock-in"}


def test_satisfied_resources_tool_compound_never():
    db, res = _real_db_res()
    ai = pc.build_alias_index()
    sat = bg.satisfied_resources(res, [{"type": "tool", "tool_name": "AlphaFold", "category": "Structure Prediction"}], db, ai)
    assert "Assay-ready structure" in sat        # a computational model satisfies structure
    assert "Tool compound / probe" not in sat    # no satisfied_by -> never auto
```

- [ ] **Step 2: Run them to verify they fail**

Run: `$PY -m pytest tests/test_build_graph.py -k satisfied_resources -v`
Expected: FAIL — `AttributeError: module 'build_graph' has no attribute 'satisfied_resources'`.

- [ ] **Step 3: Implement `satisfied_resources` and helpers**

In `scripts/build_graph.py`, add after `_done_set`:

```python
def _evidence_descriptors(cards, db, alias_index):
    """Per card, a {category, level, wet_dry} descriptor, preferring assay_db values
    (resolved via the alias index) and falling back to the card's own fields."""
    out = []
    for c in cards or []:
        name = c.get("method") or c.get("tool_name")
        if not name:
            continue
        canon = pc.canonicalize(name, alias_index) or name.strip()
        meta = db.get(canon, {})
        out.append({
            "category": meta.get("category") or c.get("category"),
            "level": meta.get("level") or c.get("level"),
            "wet_dry": meta.get("wet_dry") or ("dry" if c.get("type") == "tool" else c.get("wet_dry")),
        })
    return out


def _matches(desc, sb):
    hit = ((sb.get("categories") and desc.get("category") in sb["categories"]) or
           (sb.get("levels") and desc.get("level") in sb["levels"]))
    if not hit:
        return False
    if sb.get("wet_only") and desc.get("wet_dry") != "wet":
        return False
    return True


def satisfied_resources(resources, cards, db, alias_index):
    """Resource ids satisfied by landscape evidence (any card matching the resource's
    satisfied_by spec). Resources without satisfied_by are never returned."""
    descs = _evidence_descriptors(cards, db, alias_index)
    out = set()
    for rid, rv in resources.items():
        sb = rv.get("satisfied_by")
        if sb and any(_matches(d, sb) for d in descs):
            out.add(rid)
    return out
```

- [ ] **Step 4: Run the `satisfied_resources` tests**

Run: `$PY -m pytest tests/test_build_graph.py -k satisfied_resources -v`
Expected: PASS (3).

- [ ] **Step 5: Wire it into `build_graph` (done-set union + auto_satisfied flag)**

In `build_graph`, replace:

```python
    done = _done_set(cards, pc.build_alias_index() if cards is not None else None)
```

with:

```python
    alias_index = pc.build_alias_index() if cards is not None else None
    card_done = _done_set(cards, alias_index)
    sat = satisfied_resources(resources, cards, db, alias_index) if cards is not None else set()
    done = card_done | sat
```

In the node-object construction loop, add the `auto_satisfied` field:

```python
        node_objs.append({"id": nid, "kind": v["kind"], "wet_dry": v["wet_dry"],
                          "stage": (v["default_stages"] or [None])[0], "_stages": v["default_stages"],
                          "depth": dep[nid], "layer": dep[nid] - 1, "dur_weeks": round(weight_of(v), 3),
                          "earliest_start_weeks": round(es[nid], 3), "earliest_finish_weeks": round(ef[nid], 3),
                          "critical": nid in cp, "status": st,
                          "auto_satisfied": nid in sat and nid not in card_done})
```

- [ ] **Step 6: Write + run the end-to-end wiring test**

Add to `tests/test_build_graph.py`:

```python
def test_build_graph_resource_inferred_from_cards_unblocks_downstream():
    db, res = _real_db_res()
    plan = {"stages": [{"recommended": [{"method": "Surface Plasmon Resonance"}]}]}
    cards = [{"type": "experiment", "method": "X-ray Crystallography"}]  # Protein-level wet
    g = bg.build_graph("subset", db, res, plan=plan, cards=cards)
    nodes = {n["id"]: n for n in g["nodes"]}
    rp = nodes["Recombinant protein production"]
    assert rp["status"] == "done" and rp["auto_satisfied"] is True
    # SPR depends only on Recombinant protein production -> now ready
    assert nodes["Surface Plasmon Resonance"]["status"] == "ready"
```

Run: `$PY -m pytest tests/test_build_graph.py -v`
Expected: PASS (all — new + pre-existing).

- [ ] **Step 7: Commit**

```bash
git add scripts/build_graph.py tests/test_build_graph.py
git commit -m "feat: build_graph — infer resource availability from landscape (auto_satisfied)"
```

---

### Task 6: Documentation — SKILL.md confirmation step + STATUS.md

Document the new confirmation step and the two coverage counts in the skill entrypoint, and
move the two items to "done" in STATUS.md.

**Files:**
- Modify: `SKILL.md`
- Modify: `STATUS.md`

- [ ] **Step 1: Update the probe/coverage guidance in SKILL.md**

In `SKILL.md`, under **"Recommended: assay-coverage probe"**, replace the bullet describing
`coverage`/`hit_count` with:

```markdown
- The printed `coverage` map gives, per assay: `hit_count` = Europe PMC papers where the
  target co-occurs with the assay **in the Methods section** (`--section methods`, the
  default — a strong "the assay was actually run" signal) and `hit_count_any` = the legacy
  anywhere count ("merely mentioned"). Use `--section any` for the old single-count behaviour.
- For each assay with a Methods hit, the probe attaches an `evidence` snippet (the Methods
  sentence naming the assay). **Confirm it (your job):** read each `evidence` snippet and set
  that assay's `confirmed` to `true` (the assay was applied to *this target*), `false`
  (co-occurrence only), or `"uncertain"`, with a one-line `confirm_reason`; save coverage.json
  back. Assays with `hit_count == 0` are pre-set `confirmed:false`. `build_flow` then trusts
  only confirmed assays for the literature/difficulty signal.
- Report the coverage table with its `confirmed` status — it is the direct answer to "which
  assays have (and have NOT) been used for this target".
```

Update the Step B / probe command example to add `--coverage-out` and note `--section`:

```markdown
$P scripts/probe_assays.py --target <wd>/target.json --search <wd>/search.json \
     --per-term 1 --section methods --coverage-out <wd>/coverage.json
```

- [ ] **Step 2: Note landscape resource inference in the dependency-graph section**

In `SKILL.md`, in the **"Optional — dependency graph / critical path"** subsection, append:

```markdown
With `--cards`, resource nodes (protein / cell line / structure) are auto-satisfied from
landscape evidence (a structure card satisfies "Assay-ready structure"; a Protein-level wet
assay satisfies "Recombinant protein production"; a Cell-level assay satisfies the cell line),
so downstream nodes are `ready` rather than falsely `blocked`. Such nodes are flagged
`auto_satisfied`. "Tool compound / probe" is not inferred and stays manual.
```

- [ ] **Step 3: Update STATUS.md**

In `STATUS.md`, under **"### Done (2026-07-21)"**, add two bullets (and update the date
heading to include 2026-07-22, or add a new `### Done (2026-07-22)` block):

```markdown
### Done (2026-07-22)
- **✅ Coverage-count precision** — probe now scopes the assay phrase to the Methods section
  (`--section methods`, default) for the primary `hit_count`, keeps the anywhere count as
  `hit_count_any`, and attaches a Methods evidence snippet per assay; Claude confirms each
  (`confirmed` true/false/uncertain) and `build_flow` trusts only confirmed assays.
- **✅ Landscape-inferred resource availability** — `resources.json` `satisfied_by` +
  `build_graph.satisfied_resources` mark protein/cell/structure resource nodes done from
  landscape evidence (`auto_satisfied`), so downstream nodes are `ready` not falsely `blocked`.
```

Remove the now-resolved "Coverage-count precision" and "Resource availability isn't inferred
from the landscape" items from the "Data quality" / "Correctness" lists below.

- [ ] **Step 4: Commit**

```bash
git add SKILL.md STATUS.md
git commit -m "docs: SKILL/STATUS — coverage confirmation step + landscape resource inference"
```

---

### Task 7: End-to-end re-validation on NEK7 (overwrite runs/NEK7)

Run the full pipeline with the `glue` env and overwrite the prior NEK7 outputs. This is a
verification task (no new unit tests); capture the before/after coverage and resource shift.

**Files:**
- Overwrite: `runs/NEK7/*` (gitignored; not committed)

- [ ] **Step 1: Activate the env and set PY**

```bash
conda activate glue
export PY=python
$PY -c "import Bio, lxml, fitz; print('glue ok')"
```
Expected: `glue ok` (biopython, lxml, pymupdf import).

- [ ] **Step 2: Re-run the full suite in the glue env**

Run: `$PY -m pytest tests/ -q`
Expected: all pass (61 pre-existing + new).

- [ ] **Step 3: Phase 1 — expand / search / Methods-scoped probe (overwrite)**

```bash
WD=runs/NEK7
$PY scripts/expand_target.py  --query NEK7 --out $WD/target.json
$PY scripts/search_lit.py     --target $WD/target.json --retmax 40 --oa-only --out $WD/search.json
$PY scripts/probe_assays.py   --target $WD/target.json --search $WD/search.json --per-term 1 \
      --section methods --out $WD/search.json --coverage-out $WD/coverage.json
$PY scripts/fetch_fulltext.py --search $WD/search.json --workdir $WD --limit 60
$PY scripts/narrow_methods.py --workdir $WD
$PY scripts/mine_github.py    --snippets-dir $WD/snippets --out $WD/tools_raw.json
```
Expected: `coverage.json` written; entries carry `hit_count`, `hit_count_any`, `evidence`,
`confirmed` (null for methods-hit assays, false for zero-hit).

- [ ] **Step 4: Claude — extract cards.json and confirm coverage**

Read `$WD/snippets/*.json` + `$WD/tools_raw.json` → write `$WD/cards.json` (Phase-1 extraction,
per SKILL.md Step D). Then read `$WD/coverage.json`, and for each assay with `evidence`, set
`confirmed` (true/false/uncertain) + `confirm_reason` from the snippet; save back.

- [ ] **Step 5: Phase 2–3 — plan + flow (inhibitor profile)**

```bash
$PY scripts/recommend.py   --modality "small molecule" --mechanism inhibitor \
      --cards $WD/cards.json --target $WD/target.json --out $WD/plan_inhibitor.json
$PY scripts/render_plan.py --plan $WD/plan_inhibitor.json --out $WD/development_plan_inhibitor.html
$PY scripts/build_flow.py  --plan $WD/plan_inhibitor.json --cards $WD/cards.json \
      --coverage $WD/coverage.json --out $WD/flow_inhibitor.json
```
Claude calibrates `flow_inhibitor.json` difficulty/why → then:
```bash
$PY scripts/render_flow.py --flow $WD/flow_inhibitor.json --out $WD/flow_scheme_inhibitor.html
```

- [ ] **Step 6: Dependency graph — confirm resource inference unblocks downstream**

```bash
$PY scripts/build_graph.py  --scope subset --plan $WD/plan_inhibitor.json --cards $WD/cards.json \
      --out $WD/graph_inhibitor.json
$PY scripts/render_graph.py --graph $WD/graph_inhibitor.json --out $WD/dependency_graph_inhibitor.html
$PY -c "import json; g=json.load(open('runs/NEK7/graph_inhibitor.json')); \
print('auto_satisfied:', [n['id'] for n in g['nodes'] if n.get('auto_satisfied')]); \
print('ready:', g['ready_frontier'][:10]); print('blocked:', g['blocked'][:10])"
```
Expected: NEK7 (many solved structures + reported SPR/kinase/cellular assays) shows
`Assay-ready structure` / `Recombinant protein production` / `Cell line / HiBiT knock-in` in
`auto_satisfied`; their dependents appear in `ready`, not `blocked`.

- [ ] **Step 7: Report before/after to the user**

Summarize: (a) coverage precision — for a few representative assays, `hit_count_any` vs
`hit_count` vs `confirmed`; how many assays dropped from "reported" after Methods-scoping +
confirmation. (b) Resource shift — which resource nodes are now auto-satisfied and which
downstream assays moved blocked→ready. Link the regenerated HTML reports. (Artifacts under
`runs/NEK7/` are gitignored — no commit.)

---

## Self-Review

**Spec coverage:**
- §1.1 Methods-scoped query + two counts → Task 1. ✓
- §1.2 evidence capture → Task 2. ✓
- §1.3 coverage.json shape → Tasks 1–2 (fields emitted). ✓
- §1.4 LLM confirmation step → SKILL.md (Task 6 Step 1) + executed in Task 7 Step 4. ✓
- §1.5 build_flow signal → Task 3. ✓
- §2.1 resources.json satisfied_by → Task 4. ✓
- §2.2 satisfied_resources → Task 5 Steps 1–4. ✓
- §2.3 wiring + auto_satisfied + cards-only condition → Task 5 Steps 5–6. ✓
- Testing section → per-task tests + Task 7 Step 2. ✓
- NEK7 re-validation (overwrite) → Task 7. ✓
- STATUS.md move-to-done → Task 6 Step 3. ✓

**Placeholder scan:** the Task-1 `_gather_evidence` stub is intentional and explicitly
replaced in Task 2 Step 3 (noted in both). No TBD/TODO/"handle edge cases" left.

**Type consistency:** `_build_query`, `probe(...)` kwargs, `_gather_evidence`,
`_sentence_with`, `_coverage_map` (now dict-valued), `_lit_signal`, `satisfied_resources`,
`_evidence_descriptors`, `_matches`, and the `auto_satisfied` node field are used with the
same signatures/shapes across tasks. `_coverage_map`'s return type change (int→dict) is
consumed only by the updated `build_flow` in the same task (Task 3).
