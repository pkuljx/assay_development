"""Render graph.json into a self-contained dependency_graph.html (inline SVG, no CDN)."""
import argparse, json, os
import playbook_common as pc


def render(graph, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    title = f"Dependency Graph & Critical Path ({graph.get('scope', '')})"
    tpl = tpl.replace("__TITLE__", title)
    tpl = tpl.replace("__GRAPH_JSON__", json.dumps(graph, ensure_ascii=False))
    return tpl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", required=True)
    ap.add_argument("--out", default="dependency_graph.html")
    a = ap.parse_args()
    graph = pc.read_json(a.graph)
    tpl = os.path.join(os.path.dirname(__file__), "..", "assets", "graph_template.html")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(render(graph, tpl))
    print(f"[render_graph] wrote {a.out} ({len(graph.get('nodes', []))} nodes)")


if __name__ == "__main__":
    main()
