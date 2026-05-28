#!/usr/bin/env python3
"""Engine-abstracted TTS generator for the /podcast skill.

Turns a committed `<slug>.script.md` + `<slug>.manifest.json` into one audio
file at the manifest's (gitignored) `audio_path`. Render is idempotent: it
skips when the inputs are unchanged, so re-runs cost nothing.

Usage:
  tts.py render --manifest <path> [--force] [--check]

Determinism note: TTS output is NOT bit-reproducible across engine/model
versions. Determinism here = idempotent-skip keyed by `render_key`
(sha256(script) combined with canonical-json of the render params).

Chapters / karaoke transcript: a real `render` measures each spoken
segment's audio duration by parsing its MP3 frame headers in pure Python
(no new dependency, no extra API call) and writes a cumulative `chapters`
array + total `duration_sec` into the manifest. `chapters` is provenance
ONLY — it is derived, never part of `render_key`, and is recomputed on
every real render (so `--force` refreshes it; an unchanged `render_key`
still SKIPs without touching it). The viz page's optional transcript
toggle reads these timings; older manifests without `chapters` simply
show no toggle.

API keys are read from the environment ONLY (never written anywhere). A
gitignored repo-root `.env` is auto-loaded if present; real environment
variables always take precedence. Must run via `uv run python scripts/tts.py ...`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

WORKBENCH = Path(__file__).resolve().parent.parent


# --- .env loader ---------------------------------------------------------


def load_dotenv(path: Path = None) -> None:
    """Load `KEY=VALUE` lines from a gitignored repo-root `.env` into the
    process environment WITHOUT overriding variables already set (a real
    environment variable always wins). Zero-dependency; values are never
    printed or written anywhere. Silently no-ops if the file is absent.
    """
    path = path or (WORKBENCH / ".env")
    if not path.exists():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :]
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


# --- engine adapter ------------------------------------------------------


class TTSEngine(Protocol):
    """A TTS backend. Add a class (e.g. local Kokoro) without touching the
    skill or the render pipeline — just register it in ENGINES."""

    def synth(
        self, text: str, voice: str, model: str, fmt: str, params: dict
    ) -> bytes:
        ...


class OpenAIEngine:
    """OpenAI text-to-speech via the official `openai` SDK.

    Reads OPENAI_API_KEY from the environment only. The key is never logged,
    cached, or written to disk.
    """

    def synth(
        self, text: str, voice: str, model: str, fmt: str, params: dict
    ) -> bytes:
        if not os.environ.get("OPENAI_API_KEY"):
            raise RuntimeError(
                "OPENAI_API_KEY not set in environment. Export it before "
                "running a real render (the key is read from env only and "
                "never written to disk). `--check` and idempotent skips do "
                "not need a key."
            )
        try:
            from openai import OpenAI
        except ImportError as e:
            raise RuntimeError(
                "openai SDK missing — run `uv add openai`"
            ) from e
        client = OpenAI()  # picks up OPENAI_API_KEY from env
        kwargs = {
            "model": model,
            "voice": voice,
            "input": text,
            "response_format": fmt,
        }
        instructions = params.get("instructions")
        if instructions:
            kwargs["instructions"] = instructions
        speed = params.get("speed")
        if speed is not None:
            kwargs["speed"] = speed
        resp = client.audio.speech.create(**kwargs)
        return resp.read()


ENGINES: dict[str, TTSEngine] = {"openai": OpenAIEngine()}


# --- script parsing ------------------------------------------------------

_HOST_RE = re.compile(r"^\s*\*\*HOST:\*\*\s*(.+?)\s*$", re.I)
_LEARNER_RE = re.compile(r"^\s*\*\*LEARNER:\*\*\s*(.+?)\s*$", re.I)
# `## [ARC] Title` — captures the ARC tag for chaptering the transcript.
_ARC_RE = re.compile(r"^\s*##\s*\[([A-Z-]+)\]\s*.+$")


def parse_script(
    text: str, mode: str, voices: dict
) -> list[tuple[str, str, str]]:
    """Parse `<slug>.script.md` into ordered (voice, text, arc) segments.

    - single mode: all narratable prose -> the narrator voice.
    - dialogue mode: `**HOST:**` / `**LEARNER:**` lines -> host / learner
      voices. Non-tagged prose in dialogue mode is treated as narrator.

    `## [ARC] ...` headings and other markdown headings are dropped from the
    spoken text; the most recent `[ARC]` tag is carried on each segment so
    the on-page transcript can be chaptered (provenance only — `arc` never
    feeds `render_key`). Segments before any heading get arc "".
    """
    segments: list[tuple[str, str, str]] = []
    arc = ""  # most recent [ARC] tag seen

    if mode == "dialogue":
        host_v = voices.get("host", "alloy")
        learner_v = voices.get("learner", "verse")
        narrator_v = voices.get("narrator", host_v)
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("---"):
                ma = _ARC_RE.match(line)
                if ma:
                    arc = ma.group(1)
                continue
            mh = _HOST_RE.match(line)
            ml = _LEARNER_RE.match(line)
            if mh:
                _push(segments, host_v, mh.group(1), arc)
            elif ml:
                _push(segments, learner_v, ml.group(1), arc)
            else:
                _push(segments, narrator_v, _strip_md(line), arc)
        return [s for s in segments if s[1]]

    # single mode
    narrator_v = voices.get("narrator", "alloy")
    buf: list[str] = []
    buf_arc = ""  # arc in effect when this buffer started accumulating
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#") or line.startswith("---") or not line:
            if buf:
                _push(segments, narrator_v, " ".join(buf), buf_arc)
                buf = []
            ma = _ARC_RE.match(line)
            if ma:
                arc = ma.group(1)
            continue
        if not buf:
            buf_arc = arc
        buf.append(_strip_md(line))
    if buf:
        _push(segments, narrator_v, " ".join(buf), buf_arc)
    return [s for s in segments if s[1]]


def _push(
    segments: list[tuple[str, str, str]], voice: str, text: str, arc: str
) -> None:
    text = text.strip()
    if text:
        segments.append((voice, text, arc))


def _strip_md(s: str) -> str:
    """Strip light markdown so it isn't read aloud."""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    s = re.sub(r"`(.+?)`", r"\1", s)
    s = re.sub(r"\[(.+?)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"^\s*[-*]\s+", "", s)
    return s.strip()


# --- render keying -------------------------------------------------------


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_render_key(script_bytes: bytes, manifest: dict) -> str:
    """render_key = sha256(script bytes) combined with canonical-json of the
    render params. Any change to script or params invalidates the key."""
    params_blob = canonical_json(
        {
            "engine": manifest.get("engine"),
            "model": manifest.get("model"),
            "voices": manifest.get("voices"),
            "format": manifest.get("format"),
            "params": manifest.get("params"),
            "seed": manifest.get("seed"),
            "mode": manifest.get("mode"),
        }
    )
    h = hashlib.sha256()
    h.update(hashlib.sha256(script_bytes).digest())
    h.update(b"\x00")
    h.update(params_blob.encode("utf-8"))
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# --- audio assembly ------------------------------------------------------


# MPEG-1/2/2.5 Layer III frame-header tables. We only need MP3 (Layer III)
# because the manifest pins `format: mp3`; other codecs return 0.0 and the
# viz page just omits the transcript toggle (graceful, not a crash).
#
# A frame header is 4 bytes, big-endian, syncword 0xFFE (11 set bits):
#   AAAAAAAA AAABBCCD EEEEFFGH IIJJKLMM
#   B (2) = MPEG version id, C (2) = layer, E (4) = bitrate index,
#   F (2) = sample-rate index, G (1) = padding bit.
# Frame duration = samples_per_frame / sample_rate; for padded frames the
# extra byte does not change the *time* covered, so duration is unaffected.

# version id bits -> (key, samples-per-frame for Layer III)
_MPEG_VERSION = {0b00: "2.5", 0b10: "2", 0b11: "1"}  # 0b01 = reserved
# samples per Layer-III frame: 1152 for MPEG-1, 576 for MPEG-2 / 2.5
_SAMPLES_PER_FRAME = {"1": 1152, "2": 576, "2.5": 576}
# sample-rate Hz by version, indexed by the 2-bit sample-rate field
_SAMPLE_RATE = {
    "1": [44100, 48000, 32000],
    "2": [22050, 24000, 16000],
    "2.5": [11025, 12000, 8000],
}
# Layer-III bitrate (kbps) by version, indexed by the 4-bit bitrate field.
# index 0 = "free", index 15 = "bad"; both make the frame unusable.
_BITRATE_V1 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
_BITRATE_V2 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0]


def mp3_duration_sec(data: bytes) -> float:
    """Sum the playback duration (seconds) of every MPEG Layer-III frame in
    `data`, by walking frame headers only — no decoding, no dependency.

    Robust to a leading ID3v2 tag and to occasional non-sync bytes: scans
    for the 11-bit frame sync, validates the header fields, computes the
    frame's byte length to jump to the next header. Returns 0.0 if the
    bytes are not parseable as MP3 (caller then degrades gracefully).
    """
    n = len(data)
    i = 0

    # Skip an ID3v2 tag if present: "ID3" + 2 ver bytes + 1 flags byte +
    # 4 syncsafe size bytes (7 bits each). OpenAI mp3 chunks may carry one.
    if n >= 10 and data[0:3] == b"ID3":
        size = (
            (data[6] & 0x7F) << 21
            | (data[7] & 0x7F) << 14
            | (data[8] & 0x7F) << 7
            | (data[9] & 0x7F)
        )
        i = 10 + size

    total = 0.0
    while i + 4 <= n:
        # frame sync = 11 bits set: byte0 == 0xFF, top 3 bits of byte1 set
        if data[i] != 0xFF or (data[i + 1] & 0xE0) != 0xE0:
            i += 1
            continue
        b1, b2 = data[i + 1], data[i + 2]
        ver_bits = (b1 >> 3) & 0b11
        layer_bits = (b1 >> 1) & 0b11
        ver = _MPEG_VERSION.get(ver_bits)
        # layer bits 0b01 == Layer III; anything else isn't an MP3 frame
        if ver is None or layer_bits != 0b01:
            i += 1
            continue
        br_idx = (b2 >> 4) & 0b1111
        sr_idx = (b2 >> 2) & 0b11
        padding = (b2 >> 1) & 0b1
        if br_idx == 0 or br_idx == 15 or sr_idx == 3:
            i += 1
            continue
        bitrate_kbps = (_BITRATE_V1 if ver == "1" else _BITRATE_V2)[br_idx]
        sample_rate = _SAMPLE_RATE[ver][sr_idx]
        spf = _SAMPLES_PER_FRAME[ver]
        # frame byte length (integer floor per the MPEG spec):
        #   Layer III: floor(spf/8 * bitrate / samplerate) + padding
        frame_len = (spf // 8 * bitrate_kbps * 1000) // sample_rate + padding
        if frame_len <= 0:
            i += 1
            continue
        total += spf / sample_rate
        i += frame_len
    return total


def build_chapters(
    segments: list[tuple[str, str, str]], chunks: list[bytes]
) -> list[dict]:
    """Build the cumulative chapters array from the parsed (voice, text,
    arc) segments and their per-segment audio bytes (held before concat).
    One chapter per segment; `start` is the running sum of prior segment
    durations so the on-page transcript can sync to `<audio>.currentTime`.

    Derived, not an input: never feeds `render_key`; recomputed every real
    render. Segment duration is measured from the segment's own MP3 frames
    (see `mp3_duration_sec`) — no decode, no dependency, no extra API call.
    """
    chapters: list[dict] = []
    start = 0.0
    for idx, ((_voice, text, arc), chunk) in enumerate(
        zip(segments, chunks)
    ):
        dur = round(mp3_duration_sec(chunk), 3)
        chapters.append(
            {
                "idx": idx,
                "arc": arc,
                "text": text,
                "start": round(start, 3),
                "dur": dur,
            }
        )
        start += dur
    return chapters


def concat_audio(chunks: list[bytes], fmt: str) -> bytes:
    """Concatenate per-segment audio into one track.

    MP3/Opus/AAC/FLAC frames are independently decodable, so byte
    concatenation yields a single continuous, playable track for the
    `<audio>` element. WAV would need header rewriting — keep `format` as a
    streamable codec (mp3 default).
    """
    return b"".join(chunks)


# --- render command ------------------------------------------------------


def _load_manifest(path: Path) -> dict:
    return json.loads(path.read_text())


def _save_manifest(path: Path, manifest: dict) -> None:
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")


def cmd_render(args) -> None:
    manifest_path = Path(args.manifest).resolve()
    if not manifest_path.exists():
        sys.exit(f"manifest not found: {args.manifest}")
    manifest = _load_manifest(manifest_path)

    script_path = WORKBENCH / manifest["script_path"]
    if not script_path.exists():
        sys.exit(f"script not found: {manifest['script_path']}")
    script_bytes = script_path.read_bytes()

    audio_path = WORKBENCH / manifest["audio_path"]
    render_key = compute_render_key(script_bytes, manifest)
    up_to_date = (
        manifest.get("render_key") == render_key and audio_path.exists()
    )

    if args.check:
        # NO API call. exit 0 if up-to-date, exit 3 if regen needed.
        if up_to_date:
            print("OK (up to date)")
            sys.exit(0)
        print("REGEN NEEDED")
        sys.exit(3)

    if up_to_date and not args.force:
        print("SKIP (up to date)")
        sys.exit(0)

    # real render
    engine_name = manifest["engine"]
    engine = ENGINES.get(engine_name)
    if engine is None:
        sys.exit(
            f"unknown engine '{engine_name}'; available: {sorted(ENGINES)}"
        )

    segments = parse_script(
        script_bytes.decode("utf-8"), manifest["mode"], manifest["voices"]
    )
    if not segments:
        sys.exit("script produced no spoken segments")

    fmt = manifest["format"]
    model = manifest["model"]
    params = manifest.get("params", {})

    chunks: list[bytes] = []
    for i, (voice, text, _arc) in enumerate(segments, 1):
        print(f"  synth segment {i}/{len(segments)} ({voice})")
        try:
            chunks.append(engine.synth(text, voice, model, fmt, params))
        except RuntimeError as e:
            sys.exit(f"render failed: {e}")

    audio = concat_audio(chunks, fmt)
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(audio)

    # Derived provenance — recomputed every real render, never in
    # render_key. Per-segment durations parsed from each chunk's own MP3
    # frames (no decode, no dependency, no extra API call).
    chapters = build_chapters(segments, chunks)
    total_dur = round(sum(c["dur"] for c in chapters), 3)

    manifest["script_sha256"] = sha256_bytes(script_bytes)
    manifest["render_key"] = render_key
    manifest["audio_sha256"] = sha256_bytes(audio)
    manifest["duration_sec"] = total_dur or None
    manifest["chapters"] = chapters
    manifest["generated_at"] = datetime.now(timezone.utc).isoformat()
    _save_manifest(manifest_path, manifest)

    print(f"rendered {len(segments)} segments -> {manifest['audio_path']}")
    print(f"  render_key={render_key[:16]}…  bytes={len(audio)}")


def main() -> None:
    p = argparse.ArgumentParser(prog="tts")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render")
    r.set_defaults(func=cmd_render)
    r.add_argument("--manifest", required=True, help="path to <slug>.manifest.json")
    r.add_argument("--force", action="store_true", help="re-render even if up to date")
    r.add_argument(
        "--check",
        action="store_true",
        help="no API call: exit 0 if up-to-date, exit 3 if regen needed",
    )

    args = p.parse_args()
    load_dotenv()  # repo-root .env (gitignored); real env vars still win
    args.func(args)


if __name__ == "__main__":
    main()
