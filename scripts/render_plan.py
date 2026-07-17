"""Render plan.json into a self-contained development_plan.html."""
import argparse, json, os
import playbook_common as pc


def render(plan, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    tpl = tpl.replace("__TARGET__", str(plan.get("target", "target")))
    tpl = tpl.replace("__PROFILE__", str(plan.get("profile_label", plan.get("profile", ""))))
    tpl = tpl.replace("__PLAN_JSON__", json.dumps(plan, ensure_ascii=False))
    return tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", default="development_plan.html")
    a = ap.parse_args()
    plan = pc.read_json(a.plan)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "plan_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(plan, tpl))
    print(f"[render_plan] wrote {a.out}")


if __name__ == "__main__":
    main()
