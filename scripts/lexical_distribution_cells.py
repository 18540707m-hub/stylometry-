#!/usr/bin/env python3
"""Build word-histogram and lexical-entropy coherence witnesses.

Usage:
    python scripts/lexical_distribution_cells.py \
        dist/ALLILUYA_Complete_Research_Data.json \
        --output dist/Lexical_Distribution_Cells.json
"""

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path


# Normalize curly apostrophes to straight apostrophes so the same word form
# receives the same key across the source text.
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")


def tokenize(text):
    normalized = text.replace("’", "'").lower()
    return WORD_RE.findall(normalized)


def artifact_content(bundle, filename):
    try:
        return bundle["artifacts"][filename]["content"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Missing artifact in input bundle: {filename}") from exc


def histogram(tokens):
    return Counter(tokens)


def merge_histograms(histograms):
    merged = Counter()
    for child_histogram in histograms:
        merged.update(child_histogram)
    return merged


def entropy_bits(counts):
    total = sum(counts.values())
    if total == 0:
        return 0.0

    return -sum(
        (count / total) * math.log2(count / total)
        for count in counts.values()
        if count
    )


def weighted_entropy_decomposition(child_histograms, parent_histogram):
    total = sum(parent_histogram.values())
    if total == 0:
        return {
            "within_child_entropy_bits": 0.0,
            "between_child_divergence_bits": 0.0,
            "reconstructed_entropy_bits": 0.0,
        }

    within = 0.0
    between = 0.0

    for child in child_histograms:
        child_total = sum(child.values())
        if child_total == 0:
            continue

        weight = child_total / total
        within += weight * entropy_bits(child)

        child_divergence = 0.0
        for word, count in child.items():
            child_probability = count / child_total
            parent_probability = parent_histogram[word] / total
            child_divergence += child_probability * math.log2(
                child_probability / parent_probability
            )
        between += weight * child_divergence

    return {
        "within_child_entropy_bits": within,
        "between_child_divergence_bits": between,
        "reconstructed_entropy_bits": within + between,
    }


def histogram_as_sorted_dict(counts):
    return dict(sorted(counts.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
    paragraph_rows = artifact_content(bundle, "paragraph_text.csv")
    paragraph_frequency_rows = artifact_content(
        bundle, "paragraph_word_frequencies.csv"
    )
    chapter_frequency_rows = artifact_content(bundle, "word_frequencies.csv")

    paragraphs = {
        int(row["paragraph_id"]): row["paragraph_text"]
        for row in paragraph_rows
    }

    # The episode boundary is paragraph 363, ending with “Usurper.”
    episode_paragraph_ids = list(range(1, 364))
    missing_ids = [pid for pid in episode_paragraph_ids if pid not in paragraphs]
    if missing_ids:
        raise ValueError(f"Missing paragraph text for IDs: {missing_ids[:10]}")

    paragraph_tokens = {
        pid: tokenize(paragraphs[pid])
        for pid in episode_paragraph_ids
    }
    paragraph_histograms = {
        pid: histogram(tokens)
        for pid, tokens in paragraph_tokens.items()
    }

    # Cell 1 compares direct counting on the concatenated episode text with
    # counting each paragraph and pooling the resulting word frequencies.
    episode_text = " ".join(paragraphs[pid] for pid in episode_paragraph_ids)
    direct_episode_histogram = histogram(tokenize(episode_text))
    pooled_paragraph_histogram = merge_histograms(
        [paragraph_histograms[pid] for pid in episode_paragraph_ids]
    )

    all_words = sorted(
        set(direct_episode_histogram) | set(pooled_paragraph_histogram)
    )
    differing_words = [
        {
            "word": word,
            "direct_count": direct_episode_histogram[word],
            "pooled_count": pooled_paragraph_histogram[word],
        }
        for word in all_words
        if direct_episode_histogram[word] != pooled_paragraph_histogram[word]
    ]

    # Compare the script's tokenizer output with the existing CSV-derived
    # frequency tables. These comparisons diagnose pipeline differences.
    exported_paragraph_histogram = Counter()
    for row in paragraph_frequency_rows:
        pid = int(row["paragraph_id"])
        if pid in paragraph_histograms:
            exported_paragraph_histogram[row["word"].replace("’", "'").lower()] += int(
                row["frequency"]
            )

    exported_chapter_histogram = Counter({
        row["word"].replace("’", "'").lower(): int(row["frequency"])
        for row in chapter_frequency_rows
    })
    script_full_histogram = merge_histograms(
        [histogram(tokenize(row["paragraph_text"])) for row in paragraph_rows]
    )

    direct_entropy = entropy_bits(direct_episode_histogram)
    decomposition = weighted_entropy_decomposition(
        [paragraph_histograms[pid] for pid in episode_paragraph_ids],
        direct_episode_histogram,
    )
    residual = (
        direct_entropy - decomposition["reconstructed_entropy_bits"]
    )

    result = {
        "schema_version": 1,
        "analysis": "Lexical frequency and entropy coherence witnesses.",
        "source_bundle": args.bundle.name,
        "tokenizer": (
            "Lowercase alphanumeric words with internal apostrophes; "
            "curly apostrophes normalized."
        ),
        "episode": {
            "id": "Ulysses_Telemachus",
            "first_paragraph_id": 1,
            "last_paragraph_id": 363,
            "paragraph_count": len(episode_paragraph_ids),
        },
        "proposed_metrics": {
            "M007": "Shannon entropy of a word-frequency histogram, in bits.",
            "within_paragraph_entropy": (
                "Token-weighted mean of paragraph word-frequency entropies."
            ),
            "between_paragraph_divergence": (
                "Token-weighted Jensen-Shannon divergence from the episode "
                "word-frequency distribution."
            ),
        },
        "two_cells": [
            {
                "id": "alpha_histogram_direct_vs_pooled_paragraphs",
                "source": "Ulysses_Telemachus paragraph text",
                "target": "Word-frequency histogram",
                "parallel_morphisms": [
                    "count_episode_words_directly",
                    "count_each_paragraph_then_pool",
                ],
                "holds": not differing_words,
                "direct": {
                    "token_count": sum(direct_episode_histogram.values()),
                    "type_count": len(direct_episode_histogram),
                    "histogram": histogram_as_sorted_dict(
                        direct_episode_histogram
                    ),
                },
                "pooled": {
                    "token_count": sum(pooled_paragraph_histogram.values()),
                    "type_count": len(pooled_paragraph_histogram),
                    "histogram": histogram_as_sorted_dict(
                        pooled_paragraph_histogram
                    ),
                },
                "differing_words": differing_words,
            },
            {
                "id": "alpha_entropy_within_between_paragraphs",
                "source": "Ulysses_Telemachus paragraph histograms",
                "target": "Entropy in bits",
                "parallel_morphisms": [
                    "compute_episode_entropy_directly",
                    "compute_within_entropy_plus_between_divergence",
                ],
                "holds": math.isclose(
                    direct_entropy,
                    decomposition["reconstructed_entropy_bits"],
                    rel_tol=0.0,
                    abs_tol=1e-12,
                ),
                "direct_entropy_bits": direct_entropy,
                **decomposition,
                "absolute_residual_bits": abs(residual),
            },
        ],
        "tokenizer_diagnostics": {
            "paragraph_frequency_export_matches_script_for_episode": (
                exported_paragraph_histogram
                == merge_histograms(
                    [paragraph_histograms[pid] for pid in episode_paragraph_ids]
                )
            ),
            "full_chapter_word_frequency_export_matches_script": (
                exported_chapter_histogram == script_full_histogram
            ),
            "exported_paragraph_frequency_token_count": sum(
                exported_paragraph_histogram.values()
            ),
            "script_full_text_token_count": sum(script_full_histogram.values()),
            "exported_chapter_frequency_token_count": sum(
                exported_chapter_histogram.values()
            ),
        },
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {args.output}")
    print(
        "Histogram cell holds:",
        result["two_cells"][0]["holds"],
    )
    print(
        "Entropy cell holds:",
        result["two_cells"][1]["holds"],
    )
    print(
        "Tokenizer matches exported chapter frequencies:",
        result["tokenizer_diagnostics"][
            "full_chapter_word_frequency_export_matches_script"
        ],
    )


if __name__ == "__main__":
    main()