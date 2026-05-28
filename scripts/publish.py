#!/usr/bin/env python3
"""Build the sanitized public/ static site from the workbench KG.

Steps:
  1. Validate KG (structural + reference) — abort on failure.
  2. Scan all *public* node body files for secrets/PII — abort on failure.
  3. Filter nodes/edges to visibility=public (edges kept only if both endpoints public).
  4. Copy node body files to public/<type>s/<filename>, stripping <!-- private --> blocks.
  5. Copy viewer/ to public/graph/.
  6. Write public/data/{nodes,edges}.jsonl.
  7. Render public/index.html from profile.yaml + template.
  8. Re-scan public/ for secrets — abort on failure.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

WORKBENCH = Path(__file__).resolve().parent.parent
KG = WORKBENCH / "knowledge"
PUBLIC = WORKBENCH / "public"
DATA = PUBLIC / "data"
PROFILE = PUBLIC / "profile.yaml"

PRIVATE_BLOCK = re.compile(r"<!--\s*private\s*-->.*?<!--\s*/private\s*-->", re.DOTALL)


def fail(msg: str, code: int = 1) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(code)


def run(cmd: list[str], allow_fail: bool = False) -> subprocess.CompletedProcess:
    print(f"  $ {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=WORKBENCH)
    if res.returncode != 0 and not allow_fail:
        fail(f"command failed: {' '.join(cmd)}", res.returncode)
    return res


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def main() -> None:
    print("== /kg-publish ==")

    if not PROFILE.exists():
        fail(f"missing {PROFILE.relative_to(WORKBENCH)} — author identity must be explicitly authored. See public/profile.example.yaml.")

    print("\n[1/8] kg validate")
    run(["uv", "run", "python", "scripts/kg.py", "validate"])

    print("\n[2/8] kg validate-references")
    run(["uv", "run", "python", "scripts/kg.py", "validate-references"])

    nodes = load_jsonl(KG / "nodes.jsonl")
    edges = load_jsonl(KG / "edges.jsonl")
    public_nodes = [n for n in nodes if n.get("visibility") == "public"]
    public_ids = {n["id"] for n in public_nodes}
    public_edges = [e for e in edges if e["src"] in public_ids and e["dst"] in public_ids]

    if not public_nodes:
        fail("no public nodes — mark at least one node with visibility=public before publishing.")

    print(f"\n[3/8] filter: {len(public_nodes)}/{len(nodes)} nodes public, {len(public_edges)}/{len(edges)} edges public")

    print("\n[4/8] pre-scan source files for secrets")
    src_files = [WORKBENCH / n["md"] for n in public_nodes if (WORKBENCH / n["md"]).exists()]
    if src_files:
        run(["uv", "run", "python", "scripts/scan_secrets.py", *map(str, src_files)])

    # reset public/ output dirs (preserve profile.yaml, index template, etc.)
    print("\n[5/8] rebuild public/ tree")
    for sub in ("data", "graph", "papers", "concepts", "insights", "visualizations", "projects", "assets"):
        d = PUBLIC / sub
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    # write filtered nodes/edges (also rewrite md path to public/ layout)
    out_nodes = []
    for n in public_nodes:
        src = WORKBENCH / n["md"]
        if not src.exists():
            fail(f"node {n['id']}: md missing {n['md']}")
        # public path mirrors workbench layout under public/
        relparts = Path(n["md"]).parts
        # knowledge/<typedir>/<file> -> public/<typedir>/<file>
        sub = relparts[1] if relparts[0] == "knowledge" else relparts[0]
        public_md = PUBLIC / sub / Path(n["md"]).name
        public_md.parent.mkdir(parents=True, exist_ok=True)
        body = src.read_text()
        body = PRIVATE_BLOCK.sub("", body)
        public_md.write_text(body)
        nn = dict(n)
        nn["md"] = str(public_md.relative_to(PUBLIC))
        out_nodes.append(nn)

    (DATA / "nodes.jsonl").write_text("\n".join(json.dumps(n, ensure_ascii=False) for n in out_nodes) + ("\n" if out_nodes else ""))
    (DATA / "edges.jsonl").write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in public_edges) + ("\n" if public_edges else ""))

    print("\n[6/8] copy viewer -> public/graph/")
    viewer_src = KG / "viewer"
    for f in viewer_src.iterdir():
        shutil.copy(f, PUBLIC / "graph" / f.name)

    # site favicon/touch icons (referenced as ../assets/ by viewer + visualizations)
    assets_src = KG / "assets"
    if assets_src.exists():
        for f in assets_src.iterdir():
            if f.is_file():
                shutil.copy(f, PUBLIC / "assets" / f.name)

    # viewer.js's loadData tries ../nodes.jsonl then ../data/nodes.jsonl, so it
    # auto-adapts to both dev (knowledge/) and prod (public/) layouts.
    # md paths in public/ are already stored without the "knowledge/" prefix,
    # which the viewer strips anyway — no patching needed.

    print("\n[7/8] render index.html from profile.yaml")
    profile = yaml.safe_load(PROFILE.read_text()) or {}
    render_index(profile, public_nodes, public_edges)

    print("\n[8/8] post-scan public/ for secrets")
    run(["uv", "run", "python", "scripts/scan_secrets.py", str(PUBLIC)])

    print(f"\nOK  public/ built. {len(public_nodes)} nodes, {len(public_edges)} edges.")
    print("Deploy: copy public/ contents to your static host (gh-pages, Vercel, Netlify, ...).")


def render_index(profile: dict, nodes: list[dict], edges: list[dict]) -> None:
    name = profile.get("name", "Unnamed")
    tagline = profile.get("tagline", "")
    about = profile.get("about", "")
    links = profile.get("links", [])
    by_type: dict[str, list[dict]] = {}
    for n in nodes:
        by_type.setdefault(n["type"], []).append(n)

    def escape(s: str) -> str:
        return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    sections_html = ""
    for t, items in sorted(by_type.items()):
        items.sort(key=lambda x: x.get("created", ""), reverse=True)
        rows = "\n".join(
            f'<li><a href="{escape(n["md"])}">{escape(n["title"])}</a> '
            f'<span class="muted">· {escape(n.get("created", ""))} · {", ".join(escape(t) for t in n.get("tags", []))}</span></li>'
            for n in items
        )
        sections_html += f'<section><h2>{escape(t)}s ({len(items)})</h2><ul>{rows}</ul></section>\n'

    links_html = " · ".join(f'<a href="{escape(l["url"])}">{escape(l["label"])}</a>' for l in links)

    html = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<link rel="icon" type="image/png" href="assets/favicon.png"/>
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png"/>
<title>{escape(name)}</title>
<style>
  :root {{ --bg:#0f1117; --text:#e6e8ee; --muted:#8b93a7; --accent:#6c5ce7; --border:#262a36; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
    font:16px/1.6 -apple-system, "Inter", system-ui, sans-serif; }}
  .wrap {{ max-width: 820px; margin: 0 auto; padding: 48px 24px; }}
  h1 {{ font-size: clamp(28px,5vw,40px); margin: 0 0 8px;
    background: linear-gradient(135deg,#fff,var(--accent));
    -webkit-background-clip: text; background-clip: text; color: transparent; }}
  .tagline {{ color: var(--muted); margin-bottom: 24px; font-size: 18px; }}
  .links {{ margin: 16px 0 32px; }}
  .links a {{ color: var(--accent); text-decoration: none; margin-right: 4px; }}
  .links a:hover {{ text-decoration: underline; }}
  .about {{ margin-bottom: 32px; }}
  section {{ margin: 24px 0; padding-top: 16px; border-top: 1px solid var(--border); }}
  h2 {{ font-size: 18px; color: var(--muted); font-weight: 500; text-transform: uppercase; letter-spacing: 0.08em; margin: 0 0 12px; }}
  ul {{ list-style: none; padding: 0; margin: 0; }}
  li {{ padding: 6px 0; }}
  a {{ color: var(--text); }}
  .muted {{ color: var(--muted); font-size: 13px; }}
  .cta {{ display: inline-block; padding: 8px 16px; background: var(--accent); color:#fff;
    border-radius: 6px; text-decoration: none; margin-top: 8px; font-weight: 600; }}
</style></head><body>
<div class="wrap">
  <h1>{escape(name)}</h1>
  <div class="tagline">{escape(tagline)}</div>
  <div class="links">{links_html}</div>
  <div class="about">{escape(about)}</div>
  <a class="cta" href="graph/viewer.html">Open knowledge graph →</a>
  {sections_html}
  <footer style="margin-top:48px;color:var(--muted);font-size:12px;border-top:1px solid var(--border);padding-top:16px;">
    Built from the workbench knowledge graph. {len(nodes)} public nodes · {len(edges)} edges.
  </footer>
</div>
</body></html>
"""
    (PUBLIC / "index.html").write_text(html)


if __name__ == "__main__":
    main()
