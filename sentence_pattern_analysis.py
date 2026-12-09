#!/usr/bin/env python3
"""Find recurring sentence frames and syntax/lexical parallels.

The module is deliberately reusable: callers may pass pre-parsed spaCy Docs
(or let this module load the configured model). It screens candidate pairs
with shared phrases, informative lexical anchors, boundary frames, and
coarse syntactic signatures, then ranks interpretable combinations.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from itertools import combinations
import json
import math
from pathlib import Path
from typing import Any

import spacy


CONTENT_POS = {"NOUN", "PROPN", "VERB", "ADJ", "ADV"}
SUBJECT_DEPS = {"nsubj", "nsubjpass", "csubj"}
OBJECT_DEPS = {"obj", "dobj", "iobj", "attr", "oprd"}
CLAUSE_DEPS = {"advcl", "ccomp", "xcomp", "relcl", "acl", "csubj", "csubjpass"}


def _ratio(left: list[str], right: list[str]) -> float:
    if not left and not right:
        return 1.0
    return SequenceMatcher(None, left, right, autojunk=False).ratio()


def _jaccard(left: set[Any], right: set[Any]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def _positions(text_tokens: list[str], anchors: list[str]) -> list[str]:
    wanted = set(anchors)
    return [token for token in text_tokens if token in wanted]


def _order_metrics(left: list[str], right: list[str], shared: list[str]) -> tuple[float | None, float, int]:
    """Return order similarity, inversion rate, and number of comparable anchors."""
    if len(shared) < 2:
        return None, 0.0, len(shared)
    lseq = _positions(left, shared)
    rseq = _positions(right, shared)
    # Compare first occurrences so repeated words do not dominate the statistic.
    lseq = list(dict.fromkeys(lseq))
    rseq = list(dict.fromkeys(rseq))
    common = [w for w in lseq if w in set(rseq)]
    if len(common) < 2:
        return None, 0.0, len(common)
    rrank = {word: index for index, word in enumerate(rseq)}
    aligned = [rrank[word] for word in common]
    pairs = list(combinations(range(len(aligned)), 2))
    inversions = sum(aligned[i] > aligned[j] for i, j in pairs)
    total = len(pairs)
    rate = inversions / total if total else 0.0
    return 1.0 - rate, rate, len(common)


def _extract_rows(sentence_rows: list[dict[str, Any]], docs: list[Any]) -> list[dict[str, Any]]:
    rows = []
    for source, doc in zip(sentence_rows, docs):
        tokens = [t for t in doc if (t.is_alpha or t.like_num) and not t.is_space]
        lemmas = [((t.lemma_ or t.text).lower().replace("’", "'")) for t in tokens]
        pos = [t.pos_ or "X" for t in tokens]
        content = [lemma for lemma, token in zip(lemmas, tokens)
                   if token.pos_ in CONTENT_POS and not token.is_stop and len(lemma) > 1]
        root = next((t for t in doc if t.dep_ == "ROOT"), None)
        root_pos = root.pos_ if root is not None else "X"
        subjects = [t for t in tokens if t.dep_ in SUBJECT_DEPS]
        objects = [t for t in tokens if t.dep_ in OBJECT_DEPS]
        verbs = [t for t in tokens if t.pos_ in {"VERB", "AUX"}]
        roles = []
        if subjects:
            roles.append((min(t.i for t in subjects), "S"))
        if verbs:
            roles.append((min(t.i for t in verbs), "V"))
        if objects:
            roles.append((min(t.i for t in objects), "O"))
        role_order = "".join(label for _, label in sorted(roles))
        is_question = bool(doc and doc[-1].text in {"?", "؟"})
        is_imperative = bool(root is not None and root.pos_ == "VERB" and not subjects)
        clause_count = sum(t.dep_ in CLAUSE_DEPS for t in tokens)
        coordination_count = sum(t.dep_ in {"conj", "cc"} for t in tokens)
        signature = "|".join((
            f"root={root_pos}", f"subject={bool(subjects)}", f"object={bool(objects)}",
            f"role_order={role_order or 'none'}", f"question={int(is_question)}",
            f"imperative={int(is_imperative)}", f"clauses={min(clause_count, 3)}",
            f"coord={min(coordination_count, 2)}",
        ))
        dep_counts = Counter(t.dep_ for t in tokens if t.dep_)
        dep_profile = {key: value / max(1, sum(dep_counts.values())) for key, value in dep_counts.items()}
        # Boundary frames preserve fixed opening/closing words around a changing slot.
        rows.append({
            "sentence_id": source.get("sentence_id"),
            "paragraph_id": source.get("paragraph_id"),
            "chapter_id": source.get("chapter_id"),
            "text": str(source.get("text", source.get("sentence", ""))),
            "tokens": lemmas,
            "content_tokens": content,
            "pos_sequence": pos,
            "syntactic_signature": signature,
            "dependency_profile": dep_profile,
            "role_order": role_order or "none",
        })
    return rows


def _ngrams(tokens: list[str], sizes=(2, 3, 4)) -> set[tuple[str, ...]]:
    return {tuple(tokens[i:i + size]) for size in sizes
            for i in range(max(0, len(tokens) - size + 1))}


def _candidate_pairs(rows: list[dict[str, Any]], max_bucket_size: int,
                     max_candidates: int) -> tuple[set[tuple[int, int]], dict[str, int]]:
    """Use inverted indexes; avoid exhaustive O(n²) comparison over a whole novel."""
    indexes: dict[tuple[Any, ...], list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        tokens = row["tokens"]
        for gram in _ngrams(tokens):
            # Keep phrases containing at least one informative token.
            if any(len(token) > 2 for token in gram):
                indexes[("ngram", *gram)].append(index)
        for token in set(row["content_tokens"]):
            indexes[("anchor", token)].append(index)
        if len(tokens) >= 4:
            indexes[("boundary", tokens[0], tokens[-1])].append(index)
        indexes[("syntax", row["syntactic_signature"])].append(index)

    pairs: set[tuple[int, int]] = set()
    skipped_large_buckets = 0
    for key in sorted(indexes, key=repr):
        members = indexes[key]
        # Large buckets are summarized separately as recurring frames, rather
        # than exploding into millions of low-specificity sentence pairs.
        if len(members) > max_bucket_size:
            skipped_large_buckets += 1
            continue
        for left, right in combinations(members, 2):
            pairs.add((left, right))
            if len(pairs) >= max_candidates:
                return pairs, {"index_bucket_count": len(indexes),
                               "skipped_large_buckets": skipped_large_buckets,
                               "candidate_cap_reached": 1}
    return pairs, {"index_bucket_count": len(indexes),
                   "skipped_large_buckets": skipped_large_buckets,
                   "candidate_cap_reached": 0}


def _pair_result(left: dict[str, Any], right: dict[str, Any],
                 idf: dict[str, float], common_phrases: set[tuple[str, ...]]) -> dict[str, Any]:
    a, b = left["tokens"], right["tokens"]
    ca, cb = set(left["content_tokens"]), set(right["content_tokens"])
    shared_content = sorted(ca & cb, key=lambda word: (-idf.get(word, 0.0), word))
    weighted_intersection = sum(idf.get(word, 0.0) for word in ca & cb)
    weighted_union = sum(idf.get(word, 0.0) for word in ca | cb)
    weighted_jaccard = weighted_intersection / weighted_union if weighted_union else 0.0
    content_jaccard = _jaccard(ca, cb)
    sequence_similarity = _ratio(a, b)
    pos_similarity = _ratio(left["pos_sequence"], right["pos_sequence"])
    dep_similarity = _jaccard(set(left["dependency_profile"]), set(right["dependency_profile"]))
    syntax_similarity = 0.65 * pos_similarity + 0.35 * dep_similarity
    order_similarity, inversion_rate, comparable_anchors = _order_metrics(a, b, shared_content)
    order_component = order_similarity if order_similarity is not None else 0.5
    prefix = 0
    for x, y in zip(a, b):
        if x != y or prefix >= 4:
            break
        prefix += 1
    suffix = 0
    for x, y in zip(reversed(a), reversed(b)):
        if x != y or suffix >= 4:
            break
        suffix += 1
    frame_similarity = 0.5 * min(prefix, 2) / 2 + 0.5 * min(suffix, 2) / 2
    left_slot = a[prefix:len(a) - suffix if suffix else len(a)]
    right_slot = b[prefix:len(b) - suffix if suffix else len(b)]
    exact_sequence = a == b
    slot_changed = left_slot != right_slot
    phrases = sorted(common_phrases, key=lambda gram: (-len(gram), tuple(gram)))[:8]
    phrase_display = [" ".join(gram) for gram in phrases]
    # Transparent weighted score: frame, syntax, lexical content, and word order
    # all contribute, so a phrase with a changing middle slot is not discarded.
    score = (0.25 * frame_similarity + 0.25 * syntax_similarity +
             0.22 * weighted_jaccard + 0.16 * sequence_similarity +
             0.08 * order_component + 0.04 * content_jaccard)
    reordered = comparable_anchors >= 2 and inversion_rate >= 0.25
    frame_repeat = prefix > 0 and suffix > 0
    if exact_sequence:
        pattern = "exact_lemma_sequence"
    elif reordered and content_jaccard >= 0.35:
        pattern = "lexical_core_with_word_order_change"
    elif frame_repeat and prefix + suffix >= 2 and slot_changed:
        pattern = "repeated_frame_with_slot_change"
    elif syntax_similarity >= 0.72 and content_jaccard < 0.65:
        pattern = "parallel_syntax_with_lexical_substitution"
    elif sequence_similarity >= 0.72 and weighted_jaccard >= 0.55:
        pattern = "near_repetition"
    elif phrase_display:
        pattern = "shared_phrase_or_ngram"
    else:
        pattern = "mixed_lexical_syntactic_similarity"
    return {
        "score": round(score, 6),
        "pattern_type": pattern,
        "left": {key: left.get(key) for key in ("sentence_id", "paragraph_id", "chapter_id", "text")},
        "right": {key: right.get(key) for key in ("sentence_id", "paragraph_id", "chapter_id", "text")},
        "metrics": {
            "weighted_content_jaccard": round(weighted_jaccard, 6),
            "content_word_jaccard": round(content_jaccard, 6),
            "token_sequence_similarity": round(sequence_similarity, 6),
            "pos_sequence_similarity": round(pos_similarity, 6),
            "dependency_profile_similarity": round(dep_similarity, 6),
            "syntax_similarity": round(syntax_similarity, 6),
            "shared_prefix_lemmas": prefix,
            "shared_suffix_lemmas": suffix,
            "boundary_frame_similarity": round(frame_similarity, 6),
            "shared_content_anchors": shared_content[:12],
            "shared_phrases": phrase_display,
            "exact_lemma_sequence": exact_sequence,
            "slot_changed": slot_changed,
            "left_slot_lemmas": left_slot,
            "right_slot_lemmas": right_slot,
            "anchor_order_similarity": round(order_similarity, 6) if order_similarity is not None else None,
            "anchor_order_inversion_rate": round(inversion_rate, 6),
            "comparable_anchor_count": comparable_anchors,
            "role_order": {"left": left["role_order"], "right": right["role_order"],
                           "same": left["role_order"] == right["role_order"]},
        },
    }


def _recurring_frames(rows: list[dict[str, Any]], minimum_count: int = 2,
                      max_examples: int = 8) -> list[dict[str, Any]]:
    frames: dict[tuple[tuple[str, ...], tuple[str, ...]], list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        tokens = row["tokens"]
        if len(tokens) < 4:
            continue
        for left_size in (1, 2):
            for right_size in (1, 2):
                if len(tokens) > left_size + right_size:
                    frames[(tuple(tokens[:left_size]), tuple(tokens[-right_size:]))].append(index)
    output = []
    for (prefix, suffix), indexes in frames.items():
        unique = sorted(set(indexes))
        if len(unique) < minimum_count:
            continue
        slots = []
        for index in unique[:max_examples]:
            tokens = rows[index]["tokens"]
            middle = tokens[len(prefix):len(tokens) - len(suffix)]
            slots.append({"sentence_id": rows[index]["sentence_id"],
                          "paragraph_id": rows[index]["paragraph_id"],
                          "chapter_id": rows[index]["chapter_id"],
                          "slot_lemmas": middle,
                          "text": rows[index]["text"]})
        output.append({
            "frame_template": " ".join(prefix) + " [VARIABLE SLOT] " + " ".join(suffix),
            "prefix_lemmas": list(prefix), "suffix_lemmas": list(suffix),
            "occurrence_count": len(unique), "examples": slots,
        })
    output.sort(key=lambda item: (-item["occurrence_count"], item["frame_template"]))
    return output[:1000]


def analyze_sentence_pairs(sentence_rows: list[dict[str, Any]], docs: list[Any] | None = None,
                           model_name: str = "en_core_web_sm", top_n: int = 1500,
                           max_candidates: int = 250000, max_bucket_size: int = 100) -> dict[str, Any]:
    """Analyze local sentence pairs and recurring boundary frames across a text."""
    if not sentence_rows:
        return {"method": "syntax_lexical_sentence_pair_patterns_v1",
                "status": "no_sentences", "summary": {"sentence_count": 0},
                "top_pairs": [], "recurring_frames": []}
    if docs is None:
        nlp = spacy.load(model_name)
        texts = [str(row.get("text", row.get("sentence", ""))) for row in sentence_rows]
        docs = list(nlp.pipe(texts, batch_size=64))
    if len(docs) != len(sentence_rows):
        raise ValueError("One parsed spaCy Doc is required for each sentence row.")

    rows = _extract_rows(sentence_rows, docs)
    document_frequency = Counter()
    for row in rows:
        document_frequency.update(set(row["content_tokens"]))
    total = max(1, len(rows))
    idf = {word: math.log((1 + total) / (1 + count)) + 1.0
           for word, count in document_frequency.items()}
    pairs, generation = _candidate_pairs(rows, max_bucket_size, max_candidates)
    results = []
    pattern_counts = Counter()
    exact_groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        exact_groups[tuple(row["tokens"])].append(row)
    exact_groups = {tokens: members for tokens, members in exact_groups.items() if len(members) >= 2}
    exact_group_records = [
        {"normalized_lemma_sequence": list(tokens), "occurrence_count": len(members),
         "sentences": [{"sentence_id": row["sentence_id"], "paragraph_id": row["paragraph_id"],
                        "chapter_id": row["chapter_id"], "text": row["text"]}
                       for row in members[:8]]}
        for tokens, members in sorted(exact_groups.items(), key=lambda item: (-len(item[1]), item[0]))[:500]
    ]
    exact_pair_count = sum(len(members) * (len(members) - 1) // 2 for members in exact_groups.values())
    for i, j in pairs:
        left, right = rows[i], rows[j]
        # Exact lemma repeats are grouped separately so they do not crowd out
        # the more informative slot changes and word-order variations.
        if left["tokens"] == right["tokens"]:
            continue
        shared_phrases = _ngrams(left["tokens"]) & _ngrams(right["tokens"])
        result = _pair_result(left, right, idf, shared_phrases)
        metrics = result["metrics"]
        passes = (
            result["pattern_type"] == "repeated_frame_with_slot_change"
            or result["pattern_type"] == "lexical_core_with_word_order_change"
            or result["pattern_type"] == "parallel_syntax_with_lexical_substitution"
            or result["score"] >= 0.32
        )
        if passes:
            results.append(result)
            pattern_counts[result["pattern_type"]] += 1
    results.sort(key=lambda item: (-item["score"], item["left"]["sentence_id"] or 0,
                                   item["right"]["sentence_id"] or 0))
    frames = _recurring_frames(rows)
    return {
        "method": "syntax_lexical_sentence_pair_patterns_v1",
        "status": "candidate_patterns_computed_not_manually_validated",
        "scope": {"sentence_count": len(rows),
                  "chapter_ids": sorted({row["chapter_id"] for row in rows if row["chapter_id"] is not None})},
        "definition": {
            "signals": ["spaCy lemma-token sequence", "content-word overlap weighted by inverse document frequency",
                        "word-order preservation/inversion among shared anchors", "POS sequence similarity",
                        "dependency-relation profile similarity", "shared opening/closing frame",
                        "shared 2-4 token phrases"],
            "candidate_generation": "Inverted indexes over informative content lemmas, repeated n-grams, sentence boundaries, and coarse syntax signatures; this screens pairs rather than exhaustively comparing every pair.",
            "score": "0.25 boundary-frame + 0.25 syntax + 0.22 weighted content overlap + 0.16 token-sequence + 0.08 anchor-order + 0.04 content Jaccard.",
            "semantic_claims": "No semantic equivalence or author/speaker attribution is inferred."
        },
        "candidate_generation": {**generation, "candidate_pair_count": len(pairs),
                                 "max_candidates": max_candidates,
                                 "max_bucket_size": max_bucket_size},
        "summary": {"candidate_pairs_scored": len(pairs),
                    "retained_pair_count": len(results),
                    "retained_pair_count_before_top_n": len(results),
                    "reported_pair_count": min(len(results), top_n),
                    "pattern_counts_before_top_n": dict(pattern_counts),
                    "exact_repetition_group_count": len(exact_groups),
                    "exact_repetition_pair_count": exact_pair_count,
                    "recurrent_frame_template_count": len(frames)},
        "top_pairs": results[:top_n],
        "exact_repetition_groups": exact_group_records,
        "recurring_frames": frames,
        "limitations": [
            "spaCy dependency and POS parses are approximate, particularly for Joyce's experimental prose and dialogue.",
            "Candidate generation is screened, not exhaustive; very frequent anchors and frames are summarized rather than expanded into every pair.",
            "The score ranks combined resemblance; it is not a probability that two sentences are related.",
            "Repeated frames can be grammatical or conversational templates and do not by themselves establish deliberate motif or common authorship."
        ],
    }



def _load_sentence_rows(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict) and isinstance(data.get("computed_features"), dict):
        rows = data["computed_features"].get("sentence", [])
    elif isinstance(data, dict) and isinstance(data.get("artifacts"), dict):
        artifact = data["artifacts"].get("sentence_features.csv", {})
        rows = artifact.get("content", []) if isinstance(artifact, dict) else []
    elif isinstance(data, dict) and isinstance(data.get("run"), dict):
        datasets = data["run"].get("source_datasets", {})
        rows = datasets.get("sentence_features", []) if isinstance(datasets, dict) else []
    else:
        raise ValueError("Input JSON must contain sentence rows or a supported full-book/research bundle.")
    rows = [row for row in rows if isinstance(row, dict) and
            (row.get("text") or row.get("sentence"))]
    if not rows:
        raise ValueError("No sentence text found in the input JSON.")
    return sorted(rows, key=lambda row: (
        int(row.get("chapter_id") or 0), int(row.get("paragraph_id") or 0),
        int(row.get("sentence_id") or 0)
    ))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Sentence-row JSON, full-book output, or consolidated research bundle.")
    parser.add_argument("--output", type=Path, default=Path("Sentence_Pattern_Analysis.json"))
    parser.add_argument("--model", default="en_core_web_sm")
    parser.add_argument("--top-n", type=int, default=1500)
    parser.add_argument("--max-candidates", type=int, default=250000)
    args = parser.parse_args()
    if args.top_n < 1 or args.max_candidates < 1:
        parser.error("--top-n and --max-candidates must be positive.")
    rows = _load_sentence_rows(args.input)
    result = analyze_sentence_pairs(rows, model_name=args.model, top_n=args.top_n,
                                    max_candidates=args.max_candidates)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                           encoding="utf-8")
    print(f"Sentences analyzed: {result['scope']['sentence_count']}")
    print(f"Candidate pairs scored: {result['summary']['candidate_pairs_scored']}")
    print(f"Patterns retained: {result['summary']['retained_pair_count']}")
    print(f"Recurring frames: {result['summary']['recurrent_frame_template_count']}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["analyze_sentence_pairs"]
