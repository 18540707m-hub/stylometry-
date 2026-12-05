#!/usr/bin/env python3
"""Offline, content-minimizing stylometry for a Diary NDJSON export.

This script uses only the Python standard library. It never makes network
requests and never writes note text, titles, source filenames, or word lists
to its reports.
"""

from __future__ import annotations

import argparse
import csv
import html
import html.parser
import json
import math
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from statistics import fmean, median
from typing import Iterable, TextIO


WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)*", re.UNICODE)
SENTENCE_RE = re.compile(r"(?<=[.!?])(?:[\"')\]]+)?\s+|\n{2,}")
TEXT_EXTENSIONS = {
    ".json", ".ndjson", ".jsonl", ".txt", ".md", ".markdown",
    ".html", ".htm", ".xml", ".csv", ".log",
}
FUNCTION_WORDS = set("""
a an the and or but if because although while of in on at by for from
with about into through to as than that which who whom whose what when
where why how i me my mine we us our ours you your yours he him his she
her hers it its they them their theirs am is are was were be been being
do does did have has had can could may might must shall should will would
not no nor so yet this these those then there here
""".split())
FIRST_PERSON = {"i", "me", "my", "mine", "we", "us", "our", "ours"}
PRONOUNS = FIRST_PERSON | {
    "you", "your", "yours", "he", "him", "his", "she", "her", "hers",
    "it", "its", "they", "them", "their", "theirs", "who", "whom",
    "whose", "which", "what", "this", "that", "these", "those",
}


class VisibleTextParser(html.parser.HTMLParser):
    """Extract visible-ish text from HTML while ignoring metadata and scripts."""

    OMIT = {"script", "style", "head", "svg", "noscript", "template", "iframe"}
    BREAKS = {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "blockquote"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.omit_depth = 0
        self.stack: list[tuple[str, bool]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key.lower(): (value or "") for key, value in attrs}
        css = attributes.get("style", "").lower().replace(" ", "")
        markers = " ".join((attributes.get("class", ""), attributes.get("id", ""))).lower()
        hidden = (
            "hidden" in attributes
            or attributes.get("aria-hidden", "").lower() == "true"
            or "display:none" in css
            or "visibility:hidden" in css
            or any(marker in markers for marker in ("metadata", "timestamp", "export-info", "note-footer"))
        )
        skip = self.omit_depth > 0 or tag in self.OMIT or hidden
        self.stack.append((tag, skip))
        if skip:
            self.omit_depth += 1
        elif tag in self.BREAKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        closing: list[tuple[str, bool]] = []
        while self.stack:
            entry = self.stack.pop()
            closing.append(entry)
            if entry[0] == tag:
                break
        for _, skipped in closing:
            if skipped and self.omit_depth:
                self.omit_depth -= 1
        if not self.omit_depth and tag in self.BREAKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.omit_depth:
            self.parts.append(data)

    def text(self) -> str:
        return re.sub(r"\s+", " ", html.unescape(" ".join(self.parts))).strip()


def html_to_text(source: str) -> str:
    parser = VisibleTextParser()
    parser.feed(source)
    return parser.text()


def text_from_json(obj: object) -> tuple[str, str]:
    """Return user-authored title and body for Diary/Keep-like JSON."""
    if isinstance(obj, dict):
        title = str(obj.get("title") or "")
        if "text" in obj:
            body = str(obj.get("text") or "")
            return title, body
        if "textContent" in obj or "listContent" in obj:
            pieces = [str(obj.get("textContent") or "").strip()]
            for item in obj.get("listContent") or []:
                if isinstance(item, dict) and item.get("text"):
                    mark = "[x] " if item.get("isChecked") else "[ ] "
                    pieces.append(mark + str(item["text"]).strip())
            return title, "\n".join(part for part in pieces if part)
        # A few exports wrap the notes in a collection field.
        for key in ("notes", "records", "entries"):
            if isinstance(obj.get(key), list):
                texts = [text_from_json(row) for row in obj[key]]
                return "", "\n\n".join("\n".join(pair).strip() for pair in texts if any(pair))
        return title, ""
    if isinstance(obj, list):
        rows = [text_from_json(row) for row in obj]
        return "", "\n\n".join("\n".join(pair).strip() for pair in rows if any(pair))
    return "", str(obj) if isinstance(obj, str) else ""


def parse_json_lines(stream: TextIO, label: str) -> Iterable[tuple[str, str]]:
    for line_number, line in enumerate(stream, 1):
        if not line.strip():
            continue
        try:
            yield text_from_json(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {label} at line {line_number}: {exc.msg}") from exc


def parse_one(name: str, raw: str) -> list[tuple[str, str]]:
    suffix = Path(name).suffix.lower()
    if suffix in {".ndjson", ".jsonl"}:
        from io import StringIO
        return list(parse_json_lines(StringIO(raw), name))
    if suffix == ".json":
        try:
            obj = json.loads(raw)
            if isinstance(obj, list):
                return [text_from_json(item) for item in obj]
            if isinstance(obj, dict):
                for key in ("notes", "records", "entries"):
                    if isinstance(obj.get(key), list):
                        return [text_from_json(item) for item in obj[key]]
            return [text_from_json(obj)]
        except json.JSONDecodeError:
            # Some exports contain one JSON record per line despite a .json name.
            from io import StringIO
            return list(parse_json_lines(StringIO(raw), name))
    if suffix in {".html", ".htm", ".xml"}:
        return [("", html_to_text(raw))]
    return [("", raw.strip())]


def source_documents(path: Path) -> Iterable[tuple[str, str]]:
    if path.is_dir():
        for file in sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_EXTENSIONS):
            if file.suffix.lower() in {".ndjson", ".jsonl"}:
                try:
                    with file.open("r", encoding="utf-8-sig", errors="replace") as stream:
                        yield from parse_json_lines(stream, file.name)
                except OSError as exc:
                    print(f"Skipping unreadable input ({file.suffix}): {exc}", file=sys.stderr)
                continue
            try:
                raw = file.read_text(encoding="utf-8-sig", errors="replace")
            except OSError as exc:
                print(f"Skipping unreadable input ({file.suffix}): {exc}", file=sys.stderr)
                continue
            yield from parse_one(file.name, raw)
    elif path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            for name in sorted(n for n in archive.namelist() if Path(n).suffix.lower() in TEXT_EXTENSIONS and not n.endswith("/")):
                with archive.open(name) as stream:
                    raw = stream.read().decode("utf-8-sig", errors="replace")
                yield from parse_one(name, raw)
    elif path.suffix.lower() in {".ndjson", ".jsonl"}:
        with path.open("r", encoding="utf-8-sig", errors="replace") as stream:
            yield from parse_json_lines(stream, path.name)
    else:
        with path.open("r", encoding="utf-8-sig", errors="replace") as stream:
            yield from parse_one(path.name, stream.read())


def entropy(tokens: list[str]) -> float:
    if not tokens:
        return 0.0
    counts = Counter(tokens)
    total = len(tokens)
    return -sum((count / total) * math.log2(count / total) for count in counts.values())


def measure(text: str) -> dict[str, float | int]:
    tokens = WORD_RE.findall(text.casefold())
    sentences = [part.strip() for part in SENTENCE_RE.split(text) if part.strip()]
    counts = Counter(tokens)
    n = len(tokens)
    function_count = sum(counts[word] for word in FUNCTION_WORDS)
    pronoun_count = sum(counts[word] for word in PRONOUNS)
    first_person_count = sum(counts[word] for word in FIRST_PERSON)
    return {
        "characters": len(text),
        "word_count": n,
        "sentence_count": len(sentences),
        "unique_words": len(counts),
        "type_token_ratio": len(counts) / n if n else 0.0,
        "word_entropy_bits": entropy(tokens),
        "mean_word_length": fmean(map(len, tokens)) if tokens else 0.0,
        "mean_sentence_length_words": n / len(sentences) if sentences else 0.0,
        "function_word_rate": function_count / n if n else 0.0,
        "pronoun_rate": pronoun_count / n if n else 0.0,
        "first_person_rate": first_person_count / n if n else 0.0,
    }


METRIC_NAMES = [
    "characters", "word_count", "sentence_count", "unique_words",
    "type_token_ratio", "word_entropy_bits", "mean_word_length",
    "mean_sentence_length_words", "function_word_rate", "pronoun_rate",
    "first_person_rate",
]


def analyze(source: Path, output: Path) -> tuple[int, int]:
    output.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    total_words = 0
    total_unique: set[str] = set()

    # Only a note's text is held transiently for measurement. It is never added
    # to the output rows; labels are generated sequence numbers, not filenames.
    for index, (title, body) in enumerate(source_documents(source), 1):
        combined = "\n".join(part.strip() for part in (title, body) if part and part.strip())
        if not combined.strip():
            continue
        metrics = measure(combined)
        rows.append({"note_number": index, **metrics})
        words = WORD_RE.findall(combined.casefold())
        total_words += len(words)
        total_unique.update(words)

    if not rows:
        raise ValueError("No readable note text found in the selected input.")

    csv_path = output / "diary_note_metrics.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["note_number", *METRIC_NAMES])
        writer.writeheader()
        writer.writerows(rows)

    summary: dict[str, object] = {
        "format": "offline-diary-stylometry-summary",
        "note_count": len(rows),
        "total_word_count": total_words,
        "corpus_unique_words": len(total_unique),
        "corpus_type_token_ratio": len(total_unique) / total_words if total_words else 0.0,
        "note_metric_means": {
            name: fmean(float(row[name]) for row in rows)
            for name in METRIC_NAMES
        },
        "note_metric_medians": {
            name: median(float(row[name]) for row in rows)
            for name in METRIC_NAMES
        },
        "privacy": "No note text, titles, source filenames, or word-frequency lists are written to the reports.",
        "analysis_scope": "Lexical and sentence-level indicators; this is an offline descriptive baseline, not an interpretation of meaning.",
    }
    (output / "diary_corpus_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return len(rows), total_words


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze Diary notes locally without writing their text into reports.")
    parser.add_argument("input", type=Path, help="Diary NDJSON/JSON export, a folder of JSON/HTML/text notes, or a ZIP of them")
    parser.add_argument("--output", type=Path, default=Path("diary-analysis"), help="local output folder (default: ./diary-analysis)")
    args = parser.parse_args()
    if not args.input.exists():
        parser.error(f"input does not exist: {args.input}")
    try:
        note_count, total_words = analyze(args.input, args.output)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"Diary analysis failed: {exc}", file=sys.stderr)
        return 1
    print(f"Analyzed {note_count} notes ({total_words:,} words).")
    print(f"Reports saved locally in: {args.output.resolve()}")
    print("No network calls were made. Reports omit note text, titles, filenames, and word lists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
