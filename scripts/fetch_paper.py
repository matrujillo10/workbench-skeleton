#!/usr/bin/env python3
"""Fetch a paper PDF deterministically by canonical id.

Lookup order:
  1. inbox/papers/<filename> — user-provided paywalled drop (matches any id).
  2. Free source by id type:
       - arxiv:<id> or bare arXiv id (e.g. 1706.03762 / 2304.12345v2)  -> arxiv PDF
       - s2:<paperId>                                                  -> S2 openAccessPdf
       - doi:<doi>                                                     -> Unpaywall via S2 by DOI
       - pmid:<id> or pmcid:<id>                                       -> PMC PDF
       - biorxiv:<doi>                                                 -> bioRxiv PDF

Outputs JSON: {ok, source, pdf_url, pdf_local, id, normalized_id}.
Saves to knowledge/papers/_pdfs/<normalized_id>.pdf.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

import requests

WORKBENCH = Path(__file__).resolve().parent.parent
PDFS = WORKBENCH / "knowledge" / "papers" / "_pdfs"
INBOX = WORKBENCH / "inbox" / "papers"
UA = {"User-Agent": "phd-workbench/0.1 (academic research; contact via workbench README)"}


# --- normalization ----------------------------------------------------


ARXIV_RE = re.compile(r"^(?:arxiv:)?(\d{4}\.\d{4,5})(v\d+)?$", re.I)
ARXIV_OLD_RE = re.compile(r"^(?:arxiv:)?([a-z\-]+/\d{7})$", re.I)
DOI_RE = re.compile(r"^(?:doi:)?(10\.\d{4,9}/\S+)$", re.I)
PMID_RE = re.compile(r"^pmid:(\d+)$", re.I)
PMCID_RE = re.compile(r"^pmcid:(PMC\d+)$", re.I)
S2_RE = re.compile(r"^s2:([0-9a-f]{40}|[0-9A-Z]+)$", re.I)
OR_RE = re.compile(r"^openreview:([A-Za-z0-9_\-]+)$", re.I)
BIORXIV_RE = re.compile(r"^biorxiv:(10\.1101/\S+)$", re.I)


def classify(raw: str) -> tuple[str, str]:
    """Return (kind, normalized_id). Kind in arxiv|doi|pmid|pmcid|s2|openreview|biorxiv."""
    s = raw.strip()
    for kind, rx in [
        ("biorxiv", BIORXIV_RE),
        ("pmid", PMID_RE),
        ("pmcid", PMCID_RE),
        ("s2", S2_RE),
        ("openreview", OR_RE),
        ("arxiv", ARXIV_RE),
        ("arxiv", ARXIV_OLD_RE),
        ("doi", DOI_RE),
    ]:
        m = rx.match(s)
        if m:
            return kind, m.group(1)
    sys.exit(f"could not classify id: {raw}")


def slug_id(kind: str, nid: str) -> str:
    """Filesystem-safe slug for the cache."""
    return f"{kind}_{re.sub(r'[^A-Za-z0-9._-]+', '_', nid)}"


# --- fetchers ---------------------------------------------------------


def fetch_arxiv(nid: str) -> tuple[str, bytes]:
    url = f"https://arxiv.org/pdf/{nid}.pdf"
    r = requests.get(url, headers=UA, timeout=60, allow_redirects=True)
    r.raise_for_status()
    return url, r.content


def fetch_s2(nid: str) -> tuple[str, bytes]:
    info = requests.get(
        f"https://api.semanticscholar.org/graph/v1/paper/{nid}?fields=openAccessPdf,title",
        headers=UA, timeout=20,
    )
    info.raise_for_status()
    pdf = (info.json().get("openAccessPdf") or {}).get("url")
    if not pdf:
        raise RuntimeError("no openAccessPdf for S2 id")
    r = requests.get(pdf, headers=UA, timeout=60)
    r.raise_for_status()
    return pdf, r.content


def fetch_doi(nid: str) -> tuple[str, bytes]:
    info = requests.get(
        f"https://api.semanticscholar.org/graph/v1/paper/DOI:{quote(nid, safe='')}?fields=openAccessPdf",
        headers=UA, timeout=20,
    )
    info.raise_for_status()
    pdf = (info.json().get("openAccessPdf") or {}).get("url")
    if not pdf:
        raise RuntimeError("no openAccessPdf for this DOI (likely paywalled)")
    r = requests.get(pdf, headers=UA, timeout=60)
    r.raise_for_status()
    return pdf, r.content


def fetch_pmc(pmcid: str) -> tuple[str, bytes]:
    if not pmcid.upper().startswith("PMC"):
        pmcid = "PMC" + pmcid
    url = f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf"
    r = requests.get(url, headers=UA, timeout=60, allow_redirects=True)
    r.raise_for_status()
    return url, r.content


def fetch_pmid(pmid: str) -> tuple[str, bytes]:
    info = requests.get(
        f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/elink.fcgi?dbfrom=pubmed&db=pmc&id={pmid}&retmode=json",
        headers=UA, timeout=20,
    )
    info.raise_for_status()
    try:
        link = info.json()["linksets"][0]["linksetdbs"][0]["links"][0]
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"no PMC link for PMID {pmid}: {e}") from e
    return fetch_pmc(f"PMC{link}")


def fetch_biorxiv(doi: str) -> tuple[str, bytes]:
    info = requests.get(f"https://api.biorxiv.org/details/biorxiv/{doi}", headers=UA, timeout=20)
    info.raise_for_status()
    coll = info.json().get("collection") or []
    if not coll:
        raise RuntimeError("no biorxiv record")
    latest = coll[-1]
    server = latest.get("server", "biorxiv")
    base_doi = latest["doi"]
    url = f"https://www.biorxiv.org/content/{base_doi}.full.pdf" if server == "biorxiv" else \
          f"https://www.medrxiv.org/content/{base_doi}.full.pdf"
    r = requests.get(url, headers=UA, timeout=60, allow_redirects=True)
    r.raise_for_status()
    return url, r.content


FETCHERS = {
    "arxiv": fetch_arxiv,
    "s2": fetch_s2,
    "doi": fetch_doi,
    "pmid": fetch_pmid,
    "pmcid": fetch_pmc,
    "biorxiv": fetch_biorxiv,
}


# --- main -------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id", help="canonical id: arxiv:<id> | doi:<doi> | s2:<id> | pmid:<n> | pmcid:PMC<n> | biorxiv:<doi> | bare arxiv id")
    ap.add_argument("--inbox-name", default=None, help="filename to look for in inbox/papers/ before trying remote")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    kind, nid = classify(args.id)
    slug = slug_id(kind, nid)
    PDFS.mkdir(parents=True, exist_ok=True)
    cache_path = PDFS / f"{slug}.pdf"

    # 1. cache hit
    if cache_path.exists():
        out = {"ok": True, "source": "cache", "pdf_local": str(cache_path.relative_to(WORKBENCH)),
               "pdf_url": None, "id": args.id, "normalized_id": nid, "kind": kind}
        print(json.dumps(out) if args.json else f"cache hit: {cache_path}")
        return

    # 2. inbox drop
    candidates = []
    if args.inbox_name:
        candidates.append(INBOX / args.inbox_name)
    candidates += [INBOX / f"{slug}.pdf", INBOX / f"{nid}.pdf", INBOX / f"{nid.replace('/', '_')}.pdf"]
    for c in candidates:
        if c.exists():
            cache_path.write_bytes(c.read_bytes())
            out = {"ok": True, "source": f"inbox:{c.name}", "pdf_local": str(cache_path.relative_to(WORKBENCH)),
                   "pdf_url": None, "id": args.id, "normalized_id": nid, "kind": kind}
            print(json.dumps(out) if args.json else f"inbox hit: {c.name} -> {cache_path}")
            return

    # 3. free source
    try:
        url, blob = FETCHERS[kind](nid)
        cache_path.write_bytes(blob)
        out = {"ok": True, "source": kind, "pdf_url": url, "pdf_local": str(cache_path.relative_to(WORKBENCH)),
               "id": args.id, "normalized_id": nid, "kind": kind}
        print(json.dumps(out) if args.json else f"fetched: {url} -> {cache_path}")
    except Exception as e:
        out = {"ok": False, "source": kind, "error": str(e),
               "id": args.id, "normalized_id": nid, "kind": kind,
               "hint": f"drop PDF at inbox/papers/{slug}.pdf and re-run"}
        if args.json:
            print(json.dumps(out))
        else:
            print(f"FAIL: {e}\nhint: drop PDF at inbox/papers/{slug}.pdf and re-run", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
