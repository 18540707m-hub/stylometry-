#!/usr/bin/env python3
"""Combine analysis outputs into one JSON file for sharing or upload."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


TEXT_EXTENSIONS = {".md", ".txt", ".html", ".htm"}


def read_artifact(path: Path):
    suffix = path.suffix.lower()

    if suffix == ".json":
        with path.open("r", encoding="utf-8") as source:
            return json.load(source)

    if suffix == ".jsonl":
        rows = []
        with path.open("r", encoding="utf-8") as source:
            for line_number, line in enumerate(source, start=1):
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError as error:
                        raise ValueError(
                            f"Invalid JSONL in {path}, line {line_number}"
                        ) from error
        return rows

    if suffix == ".csv":
        text = path.read_text(encoding="utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))

    if suffix in TEXT_EXTENSIONS:
        return path.read_text(encoding="utf-8")

    return {
        "encoding": "base64",
        "content": path.read_bytes().hex(),
        "note": "Binary file stored as hexadecimal text.",
    }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("dist/ALLILUYA_Complete_Research_Data.json"),
    )
    args = parser.parse_args()

    results_dir = args.results_dir
    output = args.output
    if not results_dir.is_dir():
        raise SystemExit(f"Results directory not found: {results_dir}")

    artifact_paths = sorted(
        path for path in results_dir.rglob("*")
        if path.is_file() and path.resolve() != output.resolve()
    )
    if not artifact_paths:
        raise SystemExit(f"No output files found in {results_dir}")

    bundle = {
        "bundle_schema_version": 1,
        "description": (
            "Consolidated stylometry analysis outputs, including the "
            "category analysis, higher-coherence results, and exports."
        ),
        "source_directory": str(results_dir),
        "artifacts": {},
    }

    for path in artifact_paths:
        relative_name = path.relative_to(results_dir).as_posix()
        bundle["artifacts"][relative_name] = {
            "sha256": sha256(path),
            "content": read_artifact(path),
        }

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as destination:
        json.dump(bundle, destination, ensure_ascii=False, separators=(",", ":"))
        destination.write("\n")

    print(f"Combined {len(artifact_paths)} files into {output}")
    print(f"Output size: {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()