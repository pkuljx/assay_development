import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import playbook_common as pc


def test_clean_text_collapses_whitespace():
    assert pc.clean_text("  a\n\n  b\t c  ") == "a b c"


def test_clean_text_strips_xml_refs_and_nbsp():
    assert pc.clean_text("SPR was  used.") == "SPR was used."


def test_json_roundtrip(tmp_path):
    p = tmp_path / "x.json"
    pc.write_json({"k": [1, 2]}, str(p))
    assert pc.read_json(str(p)) == {"k": [1, 2]}


def test_canonicalize_alias_to_canonical():
    idx = pc.build_alias_index()
    assert pc.canonicalize("SPR", idx) == "Surface Plasmon Resonance"
    assert pc.canonicalize("Biacore", idx) == "Surface Plasmon Resonance"
    # canonical resolves to itself, case-insensitively
    assert pc.canonicalize("surface plasmon resonance", idx) == "Surface Plasmon Resonance"
    assert pc.canonicalize("Cryo-EM", idx) == "Cryo-EM"
    # regex-fragment alias reduced to a literal (\\bTSA\\b -> tsa)
    assert pc.canonicalize("TSA", idx) == "Thermal Shift Assay (DSF/TSA)"


def test_canonicalize_unknown_returns_none():
    idx = pc.build_alias_index()
    assert pc.canonicalize("totally unknown assay", idx) is None
    assert pc.canonicalize("", idx) is None
    assert pc.canonicalize(None, idx) is None


def test_build_alias_index_drops_ambiguous_alias():
    onto = [
        {"canonical": "Method A", "aliases": ["shared", "a-only"], "category": "X", "level": "Protein"},
        {"canonical": "Method B", "aliases": ["shared", "b-only"], "category": "X", "level": "Protein"},
    ]
    idx = pc.build_alias_index(onto)
    assert pc.canonicalize("shared", idx) is None          # ambiguous -> dropped
    assert pc.canonicalize("a-only", idx) == "Method A"    # unambiguous alias kept
    assert pc.canonicalize("b-only", idx) == "Method B"
    assert pc.canonicalize("Method A", idx) == "Method A"  # canonical always resolves


def test_canonical_name_not_overridden_by_alias():
    # if one method's alias literal equals another's canonical, the canonical wins
    onto = [
        {"canonical": "TR-FRET", "aliases": [], "category": "X", "level": "Protein"},
        {"canonical": "Other", "aliases": ["TR-FRET"], "category": "X", "level": "Protein"},
    ]
    idx = pc.build_alias_index(onto)
    assert pc.canonicalize("TR-FRET", idx) == "TR-FRET"


def test_http_get_json_live_uniprot():
    # live smoke test; network required
    d = pc.http_get_json(
        "https://rest.uniprot.org/uniprotkb/search",
        params={"query": "gene:NEK7 AND organism_id:9606", "fields": "accession", "format": "json", "size": "1"},
    )
    assert d["results"][0]["primaryAccession"]
