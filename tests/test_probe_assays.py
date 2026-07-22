import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import probe_assays as pa


def test_count_phrase_prefers_clean_canonical():
    assert pa._count_phrase({"canonical": "Kinase Assay", "aliases": ["mobility shift kinase"]}) == "Kinase Assay"


def test_count_phrase_falls_back_to_first_clean_alias():
    # canonical has parens/slash -> use first alias that is clean and has a >=4 char word
    t = {"canonical": "Thermal Shift Assay (DSF/TSA)", "aliases": ["DSF", "thermal shift", "TSA"]}
    assert pa._count_phrase(t) == "thermal shift"


def test_count_phrase_skips_hyphenated_alias():
    t = {"canonical": "Bio-Layer Interferometry",
         "aliases": ["BLI", "bio-layer interferometry", "biolayer interferometry"]}
    assert pa._count_phrase(t) == "biolayer interferometry"


def test_clean_target_terms_drops_special_char_synonyms():
    target = {"gene": "NEK7", "input": "NEK7",
              "synonyms": ["NEK7", "Never in mitosis A-related kinase 7", "Serine/threonine-protein kinase Nek7"]}
    assert pa._clean_target_terms(target) == ["NEK7"]


def test_build_query_methods_scopes_phrase_to_methods_section():
    q = pa._build_query('"NEK7"', "surface plasmon resonance", "methods", oa_only=True)
    assert 'METHODS:"surface plasmon resonance"' in q
    assert "(OPEN_ACCESS:Y)" in q and "(IN_EPMC:Y)" in q
    assert '("NEK7")' in q


def test_build_query_any_is_bare_phrase():
    q = pa._build_query('"NEK7"', "surface plasmon resonance", "any", oa_only=False)
    assert '"surface plasmon resonance"' in q and "METHODS:" not in q
    assert "OPEN_ACCESS" not in q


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


def test_sentence_with_finds_phrase_sentence():
    txt = "Cells were lysed. SPR was performed on immobilized NEK7 using a Biacore T200. Data were fit."
    s = pa._sentence_with(txt, "SPR")
    assert s.startswith("SPR was performed") and "Biacore" in s


def test_sentence_with_absent_returns_empty():
    assert pa._sentence_with("No relevant methods here.", "cryo-EM") == ""


def test_gather_evidence_extracts_methods_snippet(monkeypatch):
    xml = ("<article><body><sec sec-type='methods'><title>Methods</title>"
           "<p>SPR was performed on immobilized NEK7 using a Biacore T200.</p>"
           "</sec></body></article>")
    monkeypatch.setattr(pa.pc, "http_get", lambda url, **kw: xml)
    ev = pa._gather_evidence([{"pmcid": "PMC1", "pmid": "1", "title": "T"}], "SPR", 1)
    assert len(ev) == 1 and ev[0]["id"] == "PMC1"
    assert "Biacore" in ev[0]["snippet"]


def test_probe_any_mode_single_count(monkeypatch):
    ontology = [{"canonical": "Solubility", "aliases": ["Solubility"], "category": "ADME/DMPK"}]

    def fake_json(url, params=None, **kw):
        assert "METHODS:" not in params["query"]
        return {"hitCount": 149, "resultList": {"result": []}}

    monkeypatch.setattr(pa.pc, "http_get_json", fake_json)
    cov, _ = pa.probe({"gene": "NEK7"}, ontology, [], section="any")
    e = cov["Solubility"]
    assert e["hit_count"] == 149 and "hit_count_any" not in e and "confirmed" not in e
