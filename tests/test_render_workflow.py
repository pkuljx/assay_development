import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

ASSET = os.path.join(os.path.dirname(__file__), "..", "assets", "workflow_template.html")


def test_template_has_placeholders_and_hook():
    tpl = open(ASSET, encoding="utf-8").read()
    assert "__WORKFLOW_JSON__" in tpl
    assert "__TARGET__" in tpl
    assert "const V =" in tpl


import build_workflow as _bw  # noqa: E402
import render_workflow as rw  # noqa: E402

WF = {
    "target": "NEK7", "mechanism": "PPI disruptor", "frame": "inflammasome",
    "species_identity": {"mouse": 97.7},
    "stages": [
        {"key": "s1", "name": "Stage 1", "sub": "Hit Identification", "boxes": [
            {"grp": None, "h": "Target Engagement", "opt": False,
             "rows": [{"t": "SPR", "opt": False}, {"t": "MST", "opt": True}]}]},
        {"key": "s2", "name": "Stage 2", "sub": "Hit to Lead", "boxes": [
            {"grp": None, "h": "Function", "opt": False, "rows": [{"t": "IL-1β", "opt": False}]}]},
        {"key": "s3", "name": "Stage 3", "sub": "Lead Optimization", "boxes": [
            {"grp": "PK / PD", "h": "PK", "opt": False, "rows": [{"t": "Rat", "opt": False}]}]},
        {"key": "s4", "name": "Stage 4", "sub": "Candidate Selection", "boxes": [
            {"grp": None, "h": "DRF", "opt": False, "rows": [{"t": "14 d", "opt": False}]}]},
    ],
    "notes": ["mechanism-driven bullet"],
}


def test_render_html_substitutes_and_is_self_contained():
    tpl = open(ASSET, encoding="utf-8").read()
    html = rw.render_html(WF, tpl)
    assert "__WORKFLOW_JSON__" not in html and "__TARGET__" not in html
    assert "NEK7" in html and "Target Engagement" in html and "DRF" in html
    assert "http://" not in html and "https://" not in html and "cdn" not in html.lower()


def test_render_md_has_stages_notes_and_dashed():
    md = rw.render_md(WF)
    for sub in ["Hit Identification", "Hit to Lead", "Lead Optimization", "Candidate Selection"]:
        assert sub in md
    assert "★ PCC" in md
    assert "⋯" in md          # the dashed MST row
    assert "mechanism-driven bullet" in md


def test_render_html_escapes_untrusted_strings():
    tpl = open(ASSET, encoding="utf-8").read()
    wf = {"target": "NEK7</title><b>x", "mechanism": "", "frame": "", "species_identity": {},
          "stages": [{"key": "s1", "name": "S1", "sub": "Hit", "boxes": [
              {"grp": None, "h": "H", "opt": False, "rows": [{"t": "note </script><img> here", "opt": False}]}]}],
          "notes": ["</script> break attempt"]}
    html = rw.render_html(wf, tpl)
    assert html.count("</script>") == 1          # only the template's own closing tag
    assert "NEK7</title>" not in html             # target angle-brackets escaped
