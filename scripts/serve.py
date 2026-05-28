#!/usr/bin/env python3
"""Livereload dev server for the knowledge viewer + visualizations.

Serves the `knowledge/` directory at http://localhost:5500.
- viewer: http://localhost:5500/viewer/viewer.html
- a viz:  http://localhost:5500/visualizations/<topic>.html

Watches JSONL + md + viewer + visualizations and reloads browsers on change.
"""

import json
from pathlib import Path

from livereload import Server

WORKBENCH = Path(__file__).resolve().parent.parent
KG = WORKBENCH / "knowledge"


def write_root_marker() -> None:
    """Expose the absolute repo root to the viewer for the 'Open in editor'
    link. Gitignored — never committed, so the public skeleton ships no path."""
    marker = KG / "viewer" / ".workbench-root.js"
    marker.write_text(
        f"window.WORKBENCH_ROOT = {json.dumps(str(WORKBENCH) + '/')};\n"
    )


def main() -> None:
    write_root_marker()
    server = Server()
    # Watch graph index
    server.watch(str(KG / "nodes.jsonl"))
    server.watch(str(KG / "edges.jsonl"))
    # Watch viewer source
    server.watch(str(KG / "viewer" / "*.html"))
    server.watch(str(KG / "viewer" / "*.js"))
    server.watch(str(KG / "viewer" / "*.css"))
    # Watch content
    server.watch(str(KG / "visualizations" / "*.html"))
    server.watch(str(KG / "papers" / "*.md"))
    server.watch(str(KG / "papers" / "_deep-dives" / "*.html"))
    server.watch(str(KG / "concepts" / "*.md"))
    server.watch(str(KG / "insights" / "*.md"))
    server.watch(str(KG / "podcasts" / "*.manifest.json"))

    print("knowledge viewer:")
    print("  http://localhost:5500/viewer/viewer.html")
    server.serve(root=str(KG), host="127.0.0.1", port=5500, open_url_delay=None)


if __name__ == "__main__":
    main()
