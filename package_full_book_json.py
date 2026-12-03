#!/usr/bin/env python3
"""Package full-book and extended results as two size-limited JSON shards.

Each shard is valid JSON and contains ordered path-addressed chunks. The source
JSON can be reconstructed by grouping chunks by ``source`` and ``path``; list
slices are concatenated by ``start``. This keeps the export usable without
duplicating the full book in either file.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Iterator


MIB = 1024 * 1024


def compact_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def split_value(source: str, path: list[str | int], value: Any,
                max_chunk_bytes: int) -> Iterator[dict[str, Any]]:
    """Yield reconstructable chunks, splitting mappings and arrays as needed."""
    if isinstance(value, dict):
        if not value:
            yield {"source": source, "path": path, "kind": "value", "data": {}}
            return
        for key, child in value.items():
            yield from split_value(source, [*path, str(key)], child, max_chunk_bytes)
        return

    if isinstance(value, list):
        yield {"source": source, "path": path, "kind": "list_begin",
               "total_items": len(value)}
        if not value:
            return
        start = 0
        batch: list[Any] = []
        batch_size = 2
        for item in value:
            item_size = len(compact_bytes(item))
            if item_size + 64 > max_chunk_bytes:
                if batch:
                    yield {"source": source, "path": path, "kind": "list_slice",
                           "start": start, "total_items": len(value), "data": batch}
                    start += len(batch)
                    batch = []
                    batch_size = 2
                yield from split_value(source, [*path, start], item, max_chunk_bytes)
                start += 1
                continue
            if batch and batch_size + item_size > max_chunk_bytes:
                yield {"source": source, "path": path, "kind": "list_slice",
                       "start": start, "total_items": len(value), "data": batch}
                start += len(batch)
                batch = []
                batch_size = 2
            batch.append(item)
            batch_size += item_size + 1
        if batch:
            yield {"source": source, "path": path, "kind": "list_slice",
                   "start": start, "total_items": len(value), "data": batch}
        return

    yield {"source": source, "path": path, "kind": "value", "data": value}


def load_chunks(source: str, path: Path, max_chunk_bytes: int) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    return list(split_value(source, [], data, max_chunk_bytes))


def make_part(part_number: int, chunks: list[dict[str, Any]], cap_bytes: int) -> dict[str, Any]:
    return {
        "format": "alleluia_full_book_json_shards_v1",
        "part": part_number,
        "total_parts": 2,
        "max_file_size_bytes": cap_bytes,
        "reassembly": "Use merge_full_book_json.py with both parts to reconstruct the original source JSON files. The two source names are full_book_analysis and extended_literary_analysis.",
        "chunks": chunks,
    }


def write_pair(chunks: list[dict[str, Any]], out_dir: Path, cap_bytes: int) -> tuple[int, int]:
    # Largest-first assignment balances the two resulting files.
    measured = [(len(compact_bytes(chunk)), chunk) for chunk in chunks]
    bins: list[list[dict[str, Any]]] = [[], []]
    totals = [0, 0]
    for size, chunk in sorted(measured, key=lambda pair: pair[0], reverse=True):
        index = 0 if totals[0] <= totals[1] else 1
        bins[index].append(chunk)
        totals[index] += size

    out_dir.mkdir(parents=True, exist_ok=True)
    destinations = [out_dir / "Full_Book_Analysis_Part1.json",
                    out_dir / "Full_Book_Analysis_Part2.json"]
    temporary: list[Path] = []
    actual_sizes: list[int] = []
    try:
        for number, (destination, part_chunks) in enumerate(zip(destinations, bins), start=1):
            fd, temp_name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=out_dir)
            temp_path = Path(temp_name)
            temporary.append(temp_path)
            with os.fdopen(fd, "wb") as stream:
                stream.write(compact_bytes(make_part(number, part_chunks, cap_bytes)))
                stream.write(b"\n")
            size = temp_path.stat().st_size
            actual_sizes.append(size)
            if size > cap_bytes:
                raise ValueError(f"Part {number} is {size / MIB:.1f} MiB, above the {cap_bytes / MIB:.0f} MiB limit.")
        for temp_path, destination in zip(temporary, destinations):
            os.replace(temp_path, destination)
        return actual_sizes[0], actual_sizes[1]
    except Exception:
        for temp_path in temporary:
            temp_path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, required=True,
                        help="Full_Book_Research_Data.json")
    parser.add_argument("--extended", type=Path, required=True,
                        help="Extended_Literary_Analysis.json")
    parser.add_argument("--output-dir", type=Path, default=Path("dist/full_book_parts"))
    parser.add_argument("--max-mib", type=int, default=450,
                        help="Maximum size of each JSON file (default: 450 MiB)")
    args = parser.parse_args()
    if args.max_mib < 1:
        parser.error("--max-mib must be at least 1")
    for path in (args.analysis, args.extended):
        if not path.is_file():
            parser.error(f"Input JSON not found: {path}")

    cap_bytes = args.max_mib * MIB
    chunk_limit = min(128 * MIB, cap_bytes // 3)
    chunks = load_chunks("full_book_analysis", args.analysis, chunk_limit)
    chunks.extend(load_chunks("extended_literary_analysis", args.extended, chunk_limit))
    sizes = write_pair(chunks, args.output_dir, cap_bytes)
    for number, size in enumerate(sizes, start=1):
        print(f"Wrote {args.output_dir / f'Full_Book_Analysis_Part{number}.json'} ({size / MIB:.1f} MiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
