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
