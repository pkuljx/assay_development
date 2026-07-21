"""Render validation.json into a self-contained cross-validation flow chart (no CDN)."""
import argparse, json, os
import playbook_common as pc


def render(v, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    tpl = tpl.replace("__TARGET__", str(v.get("target", "target")))
    tpl = tpl.replace("__VALIDATION_JSON__", json.dumps(v, ensure_ascii=False))
    return tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validation", required=True)
    ap.add_argument("--out", default="validation.html")
    a = ap.parse_args()
    v = pc.read_json(a.validation)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "validation_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(v, tpl))
    nd = len(v.get("invitro_domains", []))
    print(f"[render_validation] wrote {a.out} ({nd} in-vitro domains, {len(v.get('invivo_species', []))} in-vivo arms)")


if __name__ == "__main__":
    main()
