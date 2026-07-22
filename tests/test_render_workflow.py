import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

ASSET = os.path.join(os.path.dirname(__file__), "..", "assets", "workflow_template.html")


def test_template_has_placeholders_and_hook():
    tpl = open(ASSET, encoding="utf-8").read()
    assert "__WORKFLOW_JSON__" in tpl
    assert "__TARGET__" in tpl
    assert "const V =" in tpl
