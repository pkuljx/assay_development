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
