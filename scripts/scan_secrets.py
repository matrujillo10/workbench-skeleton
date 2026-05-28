#!/usr/bin/env python3
"""Scan files for PII / secrets.

Combines:
  - detect-secrets (entropy + builtin plugins)
  - custom regex: emails, AWS keys, GitHub PATs, OpenAI keys, generic high-entropy tokens.

Usage:
  scan_secrets.py <path-or-file> [<path-or-file> ...]
  scan_secrets.py --staged   # scan files currently staged in git

Exits 1 on any hit. Output is human-readable; pass --json for structured output.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

WORKBENCH = Path(__file__).resolve().parent.parent

CUSTOM_PATTERNS = [
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
]

# git/ci SSH URLs that match email regex but are NOT PII
NON_PII_EMAIL_LIKE = {
    "git@github.com",
    "git@gitlab.com",
    "git@bitbucket.org",
    "git@codeberg.org",
    "git@ssh.dev.azure.com",
    "noreply@github.com",
    "noreply@anthropic.com",
}

# RFC 2606 reserved example domains — used in docs/templates, never real PII
NON_PII_EMAIL_DOMAINS = {"example.com", "example.org", "example.net", "example.local"}

CUSTOM_PATTERNS += [
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |PGP )?PRIVATE KEY-----")),
    ("password_assignment", re.compile(r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|token)\s*[:=]\s*[\"']?[A-Za-z0-9!@#$%^&*_\-+=]{8,}")),
]

# emails to allow (e.g. user's published email — populate via profile.yaml separately)
ALLOWLIST_EMAILS: set[str] = set()


def load_allowlist() -> None:
    """Load allowed-to-publish emails from public/profile.yaml if present."""
    profile = WORKBENCH / "public" / "profile.yaml"
    if not profile.exists():
        return
    try:
        import yaml
        data = yaml.safe_load(profile.read_text()) or {}
        for e in data.get("public_emails", []) or []:
            ALLOWLIST_EMAILS.add(e.lower())
    except Exception:
        pass


def scan_text(path: Path, text: str) -> list[dict]:
    findings = []
    for line_idx, line in enumerate(text.splitlines(), start=1):
        for name, pat in CUSTOM_PATTERNS:
            for m in pat.finditer(line):
                hit = m.group(0)
                if name == "email":
                    low = hit.lower()
                    if low in ALLOWLIST_EMAILS or low in NON_PII_EMAIL_LIKE:
                        continue
                    domain = low.split("@", 1)[1] if "@" in low else ""
                    if domain in NON_PII_EMAIL_DOMAINS:
                        continue
                findings.append({
                    "file": str(path.relative_to(WORKBENCH)) if path.is_relative_to(WORKBENCH) else str(path),
                    "line": line_idx,
                    "kind": name,
                    "match": hit if name != "private_key_block" else "<redacted>",
                })
    return findings


# Files that LEGITIMATELY contain high-entropy hex/base64 by design, so the
# detect-secrets *entropy* plugins are pure false positives there. This
# scopes out ONLY the entropy heuristic for these paths — every credential
# regex in CUSTOM_PATTERNS (openai/aws/github/anthropic/private-key/…) still
# scans them, so a real leaked key is still caught.
ENTROPY_FALSE_POSITIVE_GLOBS = (
    # podcast manifests store sha256(script)/render_key/audio_sha256 content
    # hashes for idempotent regeneration (reproducibility, not secrets).
    "knowledge/podcasts/*.manifest.json",
)


def _is_design_entropy(fpath: str, stype: str) -> bool:
    if "Entropy" not in (stype or ""):
        return False
    from fnmatch import fnmatch
    try:
        rel = str(Path(fpath).resolve().relative_to(WORKBENCH))
    except (ValueError, OSError):
        rel = fpath
    return any(fnmatch(rel, g) for g in ENTROPY_FALSE_POSITIVE_GLOBS)


def detect_secrets_scan(paths: list[Path]) -> list[dict]:
    """Shell out to detect-secrets for entropy + plugin sweep.

    Batched: a whole-tree scan can exceed ARG_MAX (E2BIG) if every path is
    passed in one argv, so invoke in chunks and aggregate.
    """
    if not paths:
        return []
    findings: list[dict] = []
    BATCH = 200
    for i in range(0, len(paths), BATCH):
        batch = [str(p) for p in paths[i:i + BATCH]]
        try:
            res = subprocess.run(
                ["detect-secrets", "scan", "--all-files", *batch],
                capture_output=True, text=True, timeout=120,
            )
        except FileNotFoundError:
            print("WARN: detect-secrets not installed — entropy sweep "
                  "SKIPPED (custom regex scan still ran)", file=sys.stderr)
            return findings
        except OSError as e:
            print(f"WARN: detect-secrets batch failed ({e}) — skipped",
                  file=sys.stderr)
            continue
        if res.returncode not in (0, 1):
            continue
        try:
            data = json.loads(res.stdout)
        except json.JSONDecodeError:
            continue
        for fpath, hits in (data.get("results") or {}).items():
            for h in hits:
                stype = h.get("type", "unknown")
                if _is_design_entropy(fpath, stype):
                    continue  # by-design content hash, not a secret
                findings.append({
                    "file": fpath,
                    "line": h.get("line_number"),
                    "kind": f"detect-secrets:{stype}",
                    "match": "<redacted by detect-secrets>",
                })
    return findings


def gather_files(targets: list[Path]) -> list[Path]:
    files = []
    SKIP_DIRS = {
        ".git", "node_modules", ".venv", "__pycache__", "_pdfs",
        ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build",
    }
    SKIP_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pyc", ".lock", ".bin"}
    def keep(p: Path) -> bool:
        if any(part in SKIP_DIRS for part in p.parts):
            return False
        return p.suffix.lower() not in SKIP_SUFFIXES

    for t in targets:
        if t.is_file():
            if keep(t):
                files.append(t)
        elif t.is_dir():
            # os.walk so SKIP_DIRS can be pruned in-place — rglob would still
            # descend into .venv/.git (huge, slow, and overflows argv).
            for root, dirs, fnames in os.walk(t):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for fn in fnames:
                    p = Path(root) / fn
                    if keep(p):
                        files.append(p)
    return files


def staged_files() -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
            capture_output=True, text=True, check=True, cwd=WORKBENCH,
        ).stdout
    except subprocess.CalledProcessError:
        return []
    return [WORKBENCH / f for f in out.splitlines() if f.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="*", help="files or directories to scan")
    ap.add_argument("--staged", action="store_true", help="scan currently staged files")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    load_allowlist()

    if args.staged:
        targets = staged_files()
    else:
        targets = [Path(t).resolve() for t in args.targets]

    if not targets:
        if args.json: print(json.dumps({"ok": True, "findings": []}))
        else: print("nothing to scan")
        return

    files = gather_files(targets)
    findings = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        findings.extend(scan_text(f, text))
    findings.extend(detect_secrets_scan(files))

    if args.json:
        print(json.dumps({"ok": not findings, "findings": findings}))
    else:
        if not findings:
            print(f"OK  scanned {len(files)} files, no findings")
        else:
            for f in findings:
                print(f"FAIL {f['file']}:{f['line']}  [{f['kind']}]  {f['match']}", file=sys.stderr)
            print(f"\n{len(findings)} finding(s) across {len(files)} files", file=sys.stderr)

    if findings:
        sys.exit(1)


if __name__ == "__main__":
    main()
