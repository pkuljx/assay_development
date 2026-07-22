"""Phase 5 — render workflow.json into a self-contained HTML chart (from the template) and an
editable Markdown source."""
import argparse, json, os
import playbook_common as pc


def render_html(wf, template_str):
    target = str(wf.get("target", "target"))
    target_esc = (target.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    s = template_str.replace("__TARGET__", target_esc)
    json_str = json.dumps(wf, ensure_ascii=False).replace("<", "\\u003c")
    return s.replace("__WORKFLOW_JSON__", json_str)


def render_md(wf):
    L = []
    L.append(f"# {wf.get('target','target')} — Development Workflow")
    L.append("")
    meta = []
    if wf.get("mechanism"):
        meta.append(f"**Mechanism:** {wf['mechanism']}")
    if wf.get("frame"):
        meta.append(f"**Frame:** {wf['frame']}")
    ident = wf.get("species_identity") or {}
    if ident:
        meta.append("**Ortholog identity vs human:** " +
                    " · ".join(f"{k} {('n/a' if v is None else str(v)+'%')}" for k, v in ident.items()))
    if meta:
        L.append(" | ".join(meta))
        L.append("")
    L.append("_Legend: ▸ solid = core · ⋯ dashed = orthogonal / optional / exploratory_")
    L.append("")
    for st in wf.get("stages", []):
        L.append(f"## {st['name']} — {st['sub']}")
        L.append("")
        for i, b in enumerate(st.get("boxes", [])):
            if i > 0 and not b.get("grp"):
                L.append("↓")
                L.append("")
            mark = "⋯" if b.get("opt") else "▸"
            title = f"{b['grp']} / {b['h']}" if b.get("grp") else b["h"]
            L.append(f"{mark} **{title}**")
            for r in b.get("rows", []):
                pre = "- ⋯ " if r.get("opt") else "- "
                L.append(pre + r["t"])
            L.append("")
        L.append("---")
        L.append("")
    L.append("→ **★ PCC** (Pre-Clinical Candidate)")
    L.append("")
    if wf.get("notes"):
        L.append("### Notes")
        for n in wf["notes"]:
            L.append(f"- {n}")
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workflow", required=True)
    ap.add_argument("--out", default="workflow.html")
    ap.add_argument("--md")
    a = ap.parse_args()
    wf = pc.read_json(a.workflow)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "workflow_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render_html(wf, open(tpl, encoding="utf-8").read()))
    msg = f"[render_workflow] wrote {a.out}"
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(render_md(wf))
        msg += f" + {a.md}"
    print(msg)


if __name__ == "__main__":
    main()
