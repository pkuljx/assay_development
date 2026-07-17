"""Inject cards.json into the HTML template to produce a self-contained landscape report."""
import argparse, json, os
import playbook_common as pc


def render(cards, target_name, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    tpl = tpl.replace("__TARGET__", target_name)
    tpl = tpl.replace("__CARDS_JSON__", json.dumps(cards, ensure_ascii=False))
    return tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True)
    ap.add_argument("--target")
    ap.add_argument("--out", default="landscape.html")
    a = ap.parse_args()
    cards = pc.read_json(a.cards)
    tname = pc.read_json(a.target).get("gene", "target") if a.target else "target"
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "report_template.html")
    html = render(cards, tname, tpl)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[render_report] wrote {a.out} ({len(cards)} cards)")


if __name__ == "__main__":
    main()
