#!/usr/bin/env python3
"""Knowledge graph CLI: add | link | search | validate | validate-references."""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

WORKBENCH = Path(__file__).resolve().parent.parent
KG = WORKBENCH / "knowledge"
NODES = KG / "nodes.jsonl"
EDGES = KG / "edges.jsonl"

NODE_TYPES = {
    "paper", "concept", "project", "visualization",
    "conversation-insight", "person", "dataset",
}
EDGE_KINDS = {
    "cites", "derived-from", "contradicts", "implements",
    "visualizes", "explains", "related-to",
}
TYPE_DIRS = {
    "paper": "papers",
    "concept": "concepts",
    "project": "projects",
    "visualization": "visualizations",
    "conversation-insight": "insights",
    "person": "people",
    "dataset": "datasets",
}
CANONICAL_IDS = ("arxiv_id", "doi", "semantic_scholar_id", "pubmed_id", "openreview_id")

# cite-or-don't-claim (§5): a paper body must carry at least one quoted passage
# (markdown blockquote) AND a section/page locator.
_QUOTE_RE = re.compile(r"^\s*>\s*\S", re.M)
_REF_RE = re.compile(
    r"(pp?\.\s*\d+|§\s*\d|sec(?:tion|\.)\s*\d|fig\.\s*\d|tab(?:le|\.)\s*\d)", re.I
)


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", s.lower()).strip("-")[:80]


def today() -> str:
    return date.today().isoformat()


def load_nodes() -> list[dict]:
    if not NODES.exists():
        return []
    return [json.loads(l) for l in NODES.read_text().splitlines() if l.strip()]


def load_edges() -> list[dict]:
    if not EDGES.exists():
        return []
    return [json.loads(l) for l in EDGES.read_text().splitlines() if l.strip()]


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def save_nodes(nodes: list[dict]) -> None:
    """Rewrite nodes.jsonl (used to cache verification proof back into rows)."""
    NODES.write_text(
        "\n".join(json.dumps(n, ensure_ascii=False) for n in nodes)
        + ("\n" if nodes else "")
    )


def make_id(type_: str, title: str, day: str | None = None) -> str:
    return f"{type_}-{(day or today()).replace('-', '')}-{slugify(title)}"


def cmd_add(args):
    if args.type not in NODE_TYPES:
        sys.exit(f"unknown type {args.type}; allowed: {sorted(NODE_TYPES)}")
    visibility = args.visibility or "private"
    nid = args.id or make_id(args.type, args.title)
    existing = {n["id"] for n in load_nodes()}
    if nid in existing:
        sys.exit(f"duplicate id: {nid}")
    subdir = TYPE_DIRS[args.type]
    md_dir = KG / subdir
    md_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(args.title)
    if args.md_path:
        md_path = WORKBENCH / args.md_path
    else:
        md_path = md_dir / f"{slug}.md"
    if not md_path.exists():
        body = args.body or f"# {args.title}\n\n_(body goes here)_\n"
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(body)
    extra = json.loads(args.extra) if args.extra else {}
    if args.type == "paper" and not any(extra.get(k) for k in CANONICAL_IDS):
        sys.exit(
            "paper node requires a canonical id in --extra "
            f"(one of {list(CANONICAL_IDS)})"
        )
    row = {
        "id": nid,
        "type": args.type,
        "visibility": visibility,
        "title": args.title,
        "tags": [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else [],
        "created": today(),
        "md": str(md_path.relative_to(WORKBENCH)),
        "extra": extra,
    }
    append_jsonl(NODES, row)
    if args.json:
        print(json.dumps({"ok": True, "id": nid, "md": row["md"]}))
    else:
        print(f"added: {nid}")
        print(f"  md:  {row['md']}")


def cmd_link(args):
    if args.kind not in EDGE_KINDS:
        sys.exit(f"unknown kind {args.kind}; allowed: {sorted(EDGE_KINDS)}")
    ids = {n["id"] for n in load_nodes()}
    if args.src not in ids:
        sys.exit(f"src not found: {args.src}")
    if args.dst not in ids:
        sys.exit(f"dst not found: {args.dst}")
    row = {"src": args.src, "kind": args.kind, "dst": args.dst, "created": today()}
    if args.note:
        row["note"] = args.note
    append_jsonl(EDGES, row)
    if args.json:
        print(json.dumps({"ok": True, "edge": row}))
    else:
        print(f"linked: {args.src} --{args.kind}--> {args.dst}")


def cmd_search(args):
    q = args.query.lower()
    fuzzy_enabled = getattr(args, "fuzzy", False)
    threshold = getattr(args, "threshold", 60)
    limit = getattr(args, "limit", 20)
    if fuzzy_enabled:
        from rapidfuzz import fuzz  # already a dep (see validate-references)
    hits = []
    for n in load_nodes():
        if args.type and n["type"] != args.type:
            continue
        score = 0.0
        title_lower = n["title"].lower()
        tags_joined = " ".join(n.get("tags", [])).lower()
        if q in title_lower:
            score += 3
        if q in tags_joined:
            score += 2
        if q in n["id"].lower():
            score += 1
        fuzzy_score = None
        if fuzzy_enabled:
            # WRatio adapts to length mismatches better than token_set_ratio
            # for short queries against multi-word titles (e.g. typo "attetion"
            # vs "Attention is all you need" stays > 70 instead of dropping to ~48).
            ft = fuzz.WRatio(q, title_lower)
            fg = fuzz.WRatio(q, tags_joined) if tags_joined else 0
            fuzzy_score = max(ft, fg)
            if ft >= threshold:
                score += (ft / 100.0) * 3
            if fg >= threshold:
                score += (fg / 100.0) * 2
        if score > 0:
            n_out = dict(n)
            if fuzzy_enabled and fuzzy_score is not None:
                n_out["fuzzy_score"] = fuzzy_score
            hits.append((score, n_out))
    hits.sort(key=lambda x: -x[0])
    hits = hits[:limit]
    if args.json:
        print(json.dumps([n for _, n in hits]))
        return
    if not hits:
        print("(no hits)")
        return
    for s, n in hits:
        fz = f" fuzzy={n.get('fuzzy_score')}" if "fuzzy_score" in n else ""
        print(f"[{s:g}] {n['id']}  ({n['type']}, {n.get('visibility','?')}){fz}")
        print(f"      {n['title']}  tags={n.get('tags', [])}")
        print(f"      {n['md']}")


def cmd_validate(args):
    nodes = load_nodes()
    edges = load_edges()
    ids: set[str] = set()
    errors: list[str] = []
    for i, n in enumerate(nodes):
        if n["id"] in ids:
            errors.append(f"duplicate id at row {i}: {n['id']}")
        ids.add(n["id"])
        if n["type"] not in NODE_TYPES:
            errors.append(f"unknown type at {n['id']}: {n['type']}")
        if "visibility" not in n:
            errors.append(f"missing visibility at {n['id']}")
        elif n["visibility"] not in ("private", "public"):
            errors.append(f"bad visibility at {n['id']}: {n['visibility']}")
        md_path = WORKBENCH / n["md"]
        if not md_path.exists():
            errors.append(f"missing md for {n['id']}: {n['md']}")
        if n["type"] == "paper":
            extra = n.get("extra", {})
            ids_present = [k for k in CANONICAL_IDS if extra.get(k)]
            if not ids_present:
                errors.append(
                    f"paper {n['id']} has no canonical id (arxiv/doi/s2/pmid/openreview)"
                )
            if not extra.get("verified"):
                errors.append(
                    f"paper {n['id']}: no verified block — run "
                    f"`kg.py validate-references` to fetch and cache proof"
                )
            if md_path.exists():
                body = md_path.read_text()
                if not (_QUOTE_RE.search(body) and _REF_RE.search(body)):
                    errors.append(
                        f"paper {n['id']}: md lacks a quoted passage with a "
                        f"section/page reference (cite-or-don't-claim §5)"
                    )
    for i, e in enumerate(edges):
        if e["src"] not in ids:
            errors.append(f"edge row {i}: dangling src {e['src']}")
        if e["dst"] not in ids:
            errors.append(f"edge row {i}: dangling dst {e['dst']}")
        if e["kind"] not in EDGE_KINDS:
            errors.append(f"edge row {i}: unknown kind {e['kind']}")
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        sys.exit(1)
    if args.json:
        print(json.dumps({"ok": True, "nodes": len(nodes), "edges": len(edges)}))
    else:
        print(f"OK  nodes={len(nodes)} edges={len(edges)}")


# --- deterministic reference validators ----------------------------------


def _fuzz_ok(got: str, expected: str) -> tuple[bool, float]:
    from rapidfuzz import fuzz
    score = fuzz.token_set_ratio(got.lower(), expected.lower()) / 100.0
    return score >= 0.85, score


def _verify_arxiv(arxiv_id, expected_title):
    import requests
    url = f"http://export.arxiv.org/api/query?id_list={arxiv_id}"
    r = requests.get(url, timeout=20)
    if r.status_code != 200:
        return False, f"http {r.status_code}", 0.0
    m = re.search(r"<entry>.*?<title>(.*?)</title>", r.text, re.DOTALL)
    if not m:
        return False, "no <entry><title>", 0.0
    got = re.sub(r"\s+", " ", m.group(1)).strip()
    ok, score = _fuzz_ok(got, expected_title)
    return ok, got, score


def _verify_doi(doi, expected_title):
    import requests
    url = f"https://api.crossref.org/works/{doi}"
    r = requests.get(url, timeout=20, headers={"User-Agent": "phd-workbench/0.1"})
    if r.status_code != 200:
        return False, f"http {r.status_code}", 0.0
    try:
        got = r.json()["message"]["title"][0]
    except Exception as e:
        return False, f"no title in response: {e}", 0.0
    ok, score = _fuzz_ok(got, expected_title)
    return ok, got, score


def _verify_s2(s2_id, expected_title):
    import requests
    url = f"https://api.semanticscholar.org/graph/v1/paper/{s2_id}?fields=title"
    r = requests.get(url, timeout=20)
    if r.status_code != 200:
        return False, f"http {r.status_code}", 0.0
    got = r.json().get("title", "")
    ok, score = _fuzz_ok(got, expected_title)
    return ok, got, score


def _verify_pubmed(pmid, expected_title):
    import requests
    url = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
        f"?db=pubmed&id={pmid}&retmode=json"
    )
    r = requests.get(url, timeout=20)
    if r.status_code != 200:
        return False, f"http {r.status_code}", 0.0
    try:
        got = r.json()["result"][str(pmid)]["title"]
    except Exception as e:
        return False, f"no title: {e}", 0.0
    ok, score = _fuzz_ok(got, expected_title)
    return ok, got, score


def _verify_openreview(oid, expected_title):
    import requests
    url = f"https://api.openreview.net/notes?id={oid}"
    r = requests.get(url, timeout=20)
    if r.status_code != 200:
        return False, f"http {r.status_code}", 0.0
    try:
        notes = r.json().get("notes") or []
        if not notes:
            return False, "empty notes", 0.0
        got = notes[0]["content"]["title"]
        if isinstance(got, dict):  # OpenReview API v2
            got = got.get("value", "")
    except Exception as e:
        return False, f"parse error: {e}", 0.0
    ok, score = _fuzz_ok(got, expected_title)
    return ok, got, score


VERIFIERS = [
    ("arxiv_id", _verify_arxiv),
    ("doi", _verify_doi),
    ("semantic_scholar_id", _verify_s2),
    ("pubmed_id", _verify_pubmed),
    ("openreview_id", _verify_openreview),
]


def cmd_validate_references(args):
    nodes = load_nodes()
    targets = nodes if not args.check else [n for n in nodes if n["id"] == args.check]
    if args.check and not targets:
        sys.exit(f"node not found: {args.check}")
    results = []
    failures = []
    dirty = False
    for n in targets:
        if n["type"] != "paper":
            continue
        extra = n.setdefault("extra", {})
        verified = False
        detail = {"ok": False, "reason": "no canonical id present"}
        for key, fn in VERIFIERS:
            val = extra.get(key)
            if not val:
                continue
            try:
                ok, got, score = fn(val, n["title"])
                detail = {"via": key, "got": got, "score": score, "ok": ok}
                if ok:
                    verified = True
                    # cache proof so it's offline-consumable by `validate`
                    # and satisfies the README "verified block" contract
                    extra["verified"] = {
                        "via": key,
                        "score": round(score, 4),
                        "checked": today(),
                    }
                    dirty = True
                    break
            except Exception as e:
                detail = {"via": key, "error": str(e), "ok": False}
        results.append({"id": n["id"], "verified": verified, "detail": detail})
        if not verified:
            failures.append(n["id"])
    if dirty:
        save_nodes(nodes)
    if args.json:
        print(json.dumps({"ok": not failures, "results": results}))
    else:
        for r in results:
            mark = "OK  " if r["verified"] else "FAIL"
            print(f"{mark}: {r['id']}  {r['detail']}")
    if failures and not args.allow_fail:
        sys.exit(1)


def main():
    p = argparse.ArgumentParser(prog="kg")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add"); a.set_defaults(func=cmd_add)
    a.add_argument("--type", required=True)
    a.add_argument("--title", required=True)
    a.add_argument("--tags", default="")
    a.add_argument("--id", default=None)
    a.add_argument("--body", default=None, help="markdown body content")
    a.add_argument("--md-path", default=None, help="path relative to workbench root; overrides default")
    a.add_argument("--extra", default=None, help="JSON object for extra fields")
    a.add_argument("--visibility", choices=["private", "public"], default=None)
    a.add_argument("--json", action="store_true")

    l = sub.add_parser("link"); l.set_defaults(func=cmd_link)
    l.add_argument("src"); l.add_argument("kind"); l.add_argument("dst")
    l.add_argument("--note", default=None)
    l.add_argument("--json", action="store_true")

    s = sub.add_parser("search"); s.set_defaults(func=cmd_search)
    s.add_argument("query")
    s.add_argument("--type", default=None)
    s.add_argument("--fuzzy", action="store_true",
        help="also rank by rapidfuzz token_set_ratio over title and tags; catches plurals, hyphens, typos")
    s.add_argument("--threshold", type=int, default=60,
        help="minimum fuzzy ratio 0-100 to contribute; default 60")
    s.add_argument("--limit", type=int, default=20,
        help="max results returned; default 20")
    s.add_argument("--json", action="store_true")

    v = sub.add_parser("validate"); v.set_defaults(func=cmd_validate)
    v.add_argument("--json", action="store_true")

    vr = sub.add_parser("validate-references"); vr.set_defaults(func=cmd_validate_references)
    vr.add_argument("--check", default=None, help="single node id")
    vr.add_argument("--allow-fail", action="store_true")
    vr.add_argument("--json", action="store_true")

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
