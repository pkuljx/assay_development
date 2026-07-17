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


def test_http_get_json_live_uniprot():
    # live smoke test; network required
    d = pc.http_get_json(
        "https://rest.uniprot.org/uniprotkb/search",
        params={"query": "gene:NEK7 AND organism_id:9606", "fields": "accession", "format": "json", "size": "1"},
    )
    assert d["results"][0]["primaryAccession"]
