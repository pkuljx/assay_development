"""Render flow.json into a self-contained flow_scheme.html (staged Hit->Lead->PCC,
per-assay why + development difficulty). No CDN, inline CSS."""
import argparse, json, os
import playbook_common as pc


def render(flow, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    tpl = tpl.replace("__TARGET__", str(flow.get("target", "target")))
    tpl = tpl.replace("__PROFILE__", str(flow.get("profile_label", flow.get("profile", ""))))
    tpl = tpl.replace("__FLOW_JSON__", json.dumps(flow, ensure_ascii=False))
    return tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--flow", required=True)
    ap.add_argument("--out", default="flow_scheme.html")
    a = ap.parse_args()
    flow = pc.read_json(a.flow)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "flow_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(flow, tpl))
    n = sum(len(s.get("assays", [])) for s in flow.get("stages", []))
    print(f"[render_flow] wrote {a.out} ({n} assays)")


if __name__ == "__main__":
    main()
