#!/usr/bin/env python3
"""Build lexical, syntactic and pronoun-role 2-cells in the research bundle.

The script updates the input bundle in place by default. The resulting file is
one JSON bundle; the new material is stored under
artifacts["Lexical_Distribution_Cells.json"].
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)*", re.IGNORECASE)
SYNTAX_COUNT_FIELDS = (
    "subordinate_count",
    "noun_count",
    "verb_count",
    "adjective_count",
    "adverb_count",
)
POS_PROFILE_FIELDS = ("noun_count", "verb_count", "adjective_count", "adverb_count")
SUBJECT_DEPS = {"nsubj", "csubj"}
PASSIVE_SUBJECT_DEPS = {"nsubjpass", "csubjpass", "nsubj:pass", "csubj:pass"}
DIRECT_OBJECT_DEPS = {"obj", "dobj"}
INDIRECT_OBJECT_DEPS = {"iobj", "dative"}


def rows(bundle: dict[str, Any], artifact_name: str) -> list[dict[str, Any]]:
    try:
        artifact = bundle["artifacts"][artifact_name]
        value = artifact.get("content", artifact) if isinstance(artifact, dict) else artifact
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Required bundle artifact is missing: {artifact_name}") from exc
    if not isinstance(value, list):
        raise ValueError(f"Expected a row list in artifact {artifact_name}")
    return value


def as_int(row: dict[str, Any], key: str, default: int = 0) -> int:
    try:
        return int(float(row.get(key, default) or default))
    except (TypeError, ValueError):
        return default


def as_float(row: dict[str, Any], key: str, default: float = 0.0) -> float:
    try:
        return float(row.get(key, default) or default)
    except (TypeError, ValueError):
        return default


def tokens(text: str) -> list[str]:
    text = text.replace("’", "'").replace("‘", "'").lower()
    return TOKEN_RE.findall(text)


def entropy(hist: Counter[str]) -> float:
    total = sum(hist.values())
    if total == 0:
        return 0.0
    return -sum((n / total) * math.log2(n / total) for n in hist.values() if n)


def paragraph_records(bundle: dict[str, Any], episode_end: int) -> list[dict[str, Any]]:
    source = rows(bundle, "paragraph_text.csv")
    selected = [r for r in source if 1 <= as_int(r, "paragraph_id") <= episode_end]
    selected.sort(key=lambda r: as_int(r, "paragraph_id"))
    expected_ids = list(range(1, episode_end + 1))
    actual_ids = [as_int(r, "paragraph_id") for r in selected]
    if actual_ids != expected_ids:
        raise ValueError(
            f"Expected episode paragraphs 1..{episode_end}; got {len(actual_ids)} rows "
            f"with first/last IDs {actual_ids[:3]} / {actual_ids[-3:]}"
        )
    return selected


def build_lexical_cells(paragraphs: list[dict[str, Any]]) -> dict[str, Any]:
    paragraph_histograms: list[tuple[int, Counter[str]]] = []
    pooled: Counter[str] = Counter()
    direct_tokens: list[str] = []
    for row in paragraphs:
        pid = as_int(row, "paragraph_id")
        words = tokens(str(row.get("paragraph_text", "")))
        direct_tokens.extend(words)
        hist = Counter(words)
        pooled.update(hist)
        paragraph_histograms.append((pid, hist))

    direct = Counter(direct_tokens)
    differs = sorted(word for word in set(direct) | set(pooled) if direct[word] != pooled[word])
    total = sum(pooled.values())
    within = 0.0
    between = 0.0
    if total:
        for _, hist in paragraph_histograms:
            n = sum(hist.values())
            if not n:
                continue
            weight = n / total
            within += weight * entropy(hist)
            kl = 0.0
            for word, count in hist.items():
                p = count / n
                q = pooled[word] / total
                kl += p * math.log2(p / q)
            between += weight * kl
    direct_entropy = entropy(direct)
    reconstructed = within + between
    global_hapax = sum(1 for count in pooled.values() if count == 1)
    direct_hapax = sum(1 for count in direct.values() if count == 1)
    local_hapax_sum = sum(sum(1 for count in hist.values() if count == 1) for _, hist in paragraph_histograms)

    cells = [
        {
            "id": "alpha_histogram_direct_vs_pooled_paragraphs",
            "morphism_kind": "additive_aggregation",
            "source": "Ulysses_Telemachus paragraph text",
            "target": "Word-frequency histogram",
            "parallel_morphisms": ["count_episode_words_directly", "count_each_paragraph_then_pool"],
            "holds": not differs,
            "direct": {"token_count": sum(direct.values()), "type_count": len(direct), "histogram": dict(sorted(direct.items()))},
            "pooled": {"token_count": total, "type_count": len(pooled), "histogram": dict(sorted(pooled.items()))},
            "differing_words": differs,
        },
        {
            "id": "alpha_entropy_within_between_paragraphs",
            "morphism_kind": "information_theoretic_decomposition",
            "source": "Ulysses_Telemachus paragraph histograms",
            "target": "Entropy in bits",
            "parallel_morphisms": ["compute_episode_entropy_directly", "compute_within_entropy_plus_between_divergence"],
            "holds": math.isclose(direct_entropy, reconstructed, rel_tol=1e-12, abs_tol=1e-12),
            "direct_entropy_bits": direct_entropy,
            "within_child_entropy_bits": within,
            "between_child_divergence_bits": between,
            "reconstructed_entropy_bits": reconstructed,
            "absolute_residual_bits": abs(direct_entropy - reconstructed),
        },
        {
            "id": "alpha_hapax_support_after_pooling",
            "morphism_kind": "nonlinear_support_threshold",
            "source": "Ulysses_Telemachus paragraph text",
            "target": "Global hapax count and ratio",
            "parallel_morphisms": ["count_global_histogram_singletons", "pool_paragraph_histograms_then_count_singletons"],
            "holds": global_hapax == direct_hapax,
            "direct_hapax_count": direct_hapax,
            "pooled_hapax_count": global_hapax,
            "hapax_count": global_hapax,
            "token_count": total,
            "hapax_ratio": global_hapax / total if total else 0.0,
            "naive_sum_of_paragraph_hapax_counts": local_hapax_sum,
            "note": "The naive local sum is diagnostic only; repeated words across paragraphs must be pooled before the singleton threshold is applied.",
        },
    ]
    return {"two_cells": cells, "paragraph_histograms": [{"paragraph_id": pid, "token_count": sum(h.values()), "histogram": dict(sorted(h.items()))} for pid, h in paragraph_histograms], "episode_histogram": dict(sorted(pooled.items()))}


def build_syntax_cells(bundle: dict[str, Any], episode_end: int) -> list[dict[str, Any]]:
    paragraph_rows = [r for r in rows(bundle, "paragraph_features.csv") if 1 <= as_int(r, "paragraph_id") <= episode_end]
    sentence_rows = [r for r in rows(bundle, "syntactic_features.csv") if 1 <= as_int(r, "paragraph_id") <= episode_end]
    paragraph_rows.sort(key=lambda r: as_int(r, "paragraph_id"))
    sentence_rows.sort(key=lambda r: (as_int(r, "paragraph_id"), as_int(r, "sentence_id")))
    sentence_sums: dict[int, Counter[str]] = defaultdict(Counter)
    for row in sentence_rows:
        pid = as_int(row, "paragraph_id")
        for field in SYNTAX_COUNT_FIELDS:
            sentence_sums[pid][field] += as_int(row, field)
    mismatches = []
    direct_totals = Counter()
    assembled_totals = Counter()
    for row in paragraph_rows:
        pid = as_int(row, "paragraph_id")
        for field in SYNTAX_COUNT_FIELDS:
            direct = as_int(row, field)
            assembled = sentence_sums[pid][field]
            direct_totals[field] += direct
            assembled_totals[field] += assembled
            if direct != assembled:
                mismatches.append({"paragraph_id": pid, "metric": field, "paragraph_direct": direct, "sentence_sum": assembled})

    cells = [{
        "id": "syntax_sentence_to_paragraph_count_gluing",
        "morphism_kind": "cross_scale_additive_aggregation",
        "source": "Sentence-level syntax counts",
        "target": "Paragraph-level syntax counts",
        "parallel_morphisms": ["read_paragraph_count", "sum_sentence_counts_within_paragraph"],
        "metrics": list(SYNTAX_COUNT_FIELDS),
        "paragraph_count": len(paragraph_rows),
        "sentence_count": len(sentence_rows),
        "holds": not mismatches,
        "direct_episode_totals": dict(direct_totals),
        "assembled_episode_totals": dict(assembled_totals),
        "mismatch_count": len(mismatches),
        "mismatch_examples": mismatches[:25],
    }]

    # A normalized subordination rate: direct paragraph/episode rate versus
    # the word-count-weighted average of sentence rates.
    direct_words = sum(as_int(r, "word_count") for r in paragraph_rows)
    direct_sub = sum(as_int(r, "subordinate_count") for r in paragraph_rows)
    sent_words = sum(as_int(r, "word_count") for r in sentence_rows)
    sent_sub = sum(as_int(r, "subordinate_count") for r in sentence_rows)
    direct_rate = 100 * direct_sub / direct_words if direct_words else 0.0
    weighted_rate = 0.0
    if sent_words:
        weighted_rate = sum(
            (as_int(r, "word_count") / sent_words) * (100 * as_int(r, "subordinate_count") / as_int(r, "word_count"))
            for r in sentence_rows if as_int(r, "word_count") > 0
        )
    cells.append({
        "id": "syntax_subordination_rate_weighted_aggregation",
        "morphism_kind": "normalization_weighted_aggregation",
        "source": "Sentence and paragraph subordinate-clause counts",
        "target": "Subordinate clauses per 100 words",
        "parallel_morphisms": ["normalize_episode_counts", "word_weight_sentence_rates"],
        "holds": math.isclose(direct_rate, weighted_rate, rel_tol=1e-12, abs_tol=1e-12),
        "direct_rate_per_100_words": direct_rate,
        "weighted_sentence_rate_per_100_words": weighted_rate,
        "absolute_residual": abs(direct_rate - weighted_rate),
        "episode_subordinate_count": direct_sub,
        "episode_word_count": direct_words,
    })

    # Four-class POS profile from existing paragraph metrics.
    pos_counts = Counter({field: sum(as_int(r, field) for r in paragraph_rows) for field in POS_PROFILE_FIELDS})
    pos_total = sum(pos_counts.values())
    direct_profile = {field: pos_counts[field] / pos_total if pos_total else 0.0 for field in POS_PROFILE_FIELDS}
    assembled_profile = Counter()
    for row in paragraph_rows:
        n = sum(as_int(row, field) for field in POS_PROFILE_FIELDS)
        if n:
            weight = n / pos_total if pos_total else 0.0
            for field in POS_PROFILE_FIELDS:
                assembled_profile[field] += weight * as_int(row, field) / n
    assembled_profile_dict = {field: assembled_profile[field] for field in POS_PROFILE_FIELDS}
    profile_residual = max((abs(direct_profile[f] - assembled_profile_dict[f]) for f in POS_PROFILE_FIELDS), default=0.0)
    cells.append({
        "id": "syntax_pos_profile_normalization",
        "morphism_kind": "normalization_weighted_aggregation",
        "source": "Paragraph noun, verb, adjective, and adverb counts",
        "target": "Normalized four-class POS profile",
        "parallel_morphisms": ["pool_counts_then_normalize", "normalize_each_paragraph_then_weight_by_four_class_count"],
        "profile_scope": list(POS_PROFILE_FIELDS),
        "holds": profile_residual <= 1e-12,
        "pooled_counts": dict(pos_counts),
        "direct_profile": direct_profile,
        "weighted_paragraph_profile": assembled_profile_dict,
        "maximum_absolute_residual": profile_residual,
    })

    # Sequential composition (cocycle) of adjacent paragraph changes.
    seq_rows = [r for r in rows(bundle, "paragraph_sequential_analysis.csv") if 1 <= as_int(r, "paragraph_id") <= episode_end and 1 <= as_int(r, "previous_paragraph") < episode_end]
    seq_rows.sort(key=lambda r: as_int(r, "paragraph_id"))
    metric_specs = {
        "word_count": ("word_count", "word_count_change"),
        "type_token_ratio": ("type_token_ratio", "ttr_change"),
        "entropy": ("entropy", "entropy_change"),
    }
    para_index = {as_int(r, "paragraph_id"): r for r in paragraph_rows}
    sequential_results = {}
    for name, (paragraph_field, transition_field) in metric_specs.items():
        start = as_float(para_index.get(1, {}), paragraph_field)
        end = as_float(para_index.get(episode_end, {}), paragraph_field)
        direct_delta = end - start
        composed_delta = sum(as_float(r, transition_field) for r in seq_rows)
        sequential_results[name] = {
            "direct_endpoint_change": direct_delta,
            "sum_of_adjacent_changes": composed_delta,
            "absolute_residual": abs(direct_delta - composed_delta),
        }
    sequential_holds = all(v["absolute_residual"] <= 1e-8 for v in sequential_results.values())
    cells.append({
        "id": "syntax_paragraph_transition_cocycle",
        "morphism_kind": "sequential_path_composition",
        "source": "Paragraph feature state at paragraph 1",
        "target": f"Paragraph feature state at paragraph {episode_end}",
        "parallel_morphisms": ["direct_endpoint_difference", "compose_all_adjacent_paragraph_differences"],
        "metrics": sequential_results,
        "transition_count": len(seq_rows),
        "holds": sequential_holds,
    })
    return cells


def pronoun_role(token: Any) -> str:
    dep = token.dep_.lower()
    if dep in SUBJECT_DEPS or dep in PASSIVE_SUBJECT_DEPS:
        return "subject"
    if dep in DIRECT_OBJECT_DEPS:
        return "direct_object"
    if dep in INDIRECT_OBJECT_DEPS:
        return "indirect_object"
    if dep in {"pobj", "obl", "obl:arg"}:
        return "oblique_or_prepositional_object"
    if dep in {"poss", "nmod:poss"}:
        return "possessor"
    if dep == "expl":
        return "expletive"
    return "other_or_unclassified"


def argument_class(token: Any) -> str:
    if token.pos_ == "PRON":
        return "pronoun"
    if token.pos_ == "PROPN":
        return "proper_noun"
    if token.pos_ == "NOUN":
        return "noun"
    return "other"


def order_name(subject_index: int, verb_index: int, object_index: int) -> str:
    order = "".join(label for _, label in sorted(((subject_index, "S"), (verb_index, "V"), (object_index, "O"))))
    return order if order in {"SVO", "SOV", "VSO", "VOS", "OSV", "OVS"} else "other"


def build_pronoun_metrics(bundle: dict[str, Any], episode_end: int) -> dict[str, Any]:
    try:
        import spacy
    except ImportError as exc:
        raise RuntimeError("Pronoun-role analysis needs spaCy; the project bundle specifies spaCy en_core_web_sm.") from exc
    try:
        nlp = spacy.load("en_core_web_sm", disable=["ner"])
    except OSError as exc:
        raise RuntimeError("Could not load spaCy model en_core_web_sm. Install the same model used by the main analysis workflow.") from exc

    sentence_rows = [r for r in rows(bundle, "sentence_features.csv") if 1 <= as_int(r, "paragraph_id") <= episode_end]
    sentence_rows.sort(key=lambda r: (as_int(r, "paragraph_id"), as_int(r, "sentence_id")))
    docs = nlp.pipe([str(r.get("sentence", "")) for r in sentence_rows], batch_size=64)
    role_counts: Counter[str] = Counter()
    paragraph_roles: dict[int, Counter[str]] = defaultdict(Counter)
    order_counts: Counter[str] = Counter()
    order_pronominality: Counter[str] = Counter()
    order_by_paragraph: dict[int, Counter[str]] = defaultdict(Counter)
    events = []
    clauses = []
    excluded = Counter()

    for row, doc in zip(sentence_rows, docs):
        pid, sid = as_int(row, "paragraph_id"), as_int(row, "sentence_id")
        pronouns = [tok for tok in doc if tok.pos_ == "PRON"]
        sentence_roles = Counter()
        for tok in pronouns:
            role = pronoun_role(tok)
            sentence_roles[role] += 1
            role_counts[role] += 1
            paragraph_roles[pid][role] += 1
            events.append({
                "paragraph_id": pid,
                "sentence_id": sid,
                "token_index": tok.i,
                "text": tok.text,
                "lemma": tok.lemma_.lower(),
                "pos": tok.pos_,
                "dependency": tok.dep_,
                "role": role,
                "head_text": tok.head.text,
                "head_lemma": tok.head.lemma_.lower(),
                "morphology": tok.morph.to_dict(),
            })

        for verb in (tok for tok in doc if tok.pos_ == "VERB"):
            children = list(verb.children)
            passive = any(c.dep_.lower() in PASSIVE_SUBJECT_DEPS for c in children) or "Pass" in verb.morph.get("Voice")
            if passive:
                excluded["passive_clause"] += 1
                continue
            subjects = [c for c in children if c.dep_.lower() in SUBJECT_DEPS]
            objects = [c for c in children if c.dep_.lower() in DIRECT_OBJECT_DEPS]
            if len(subjects) != 1 or len(objects) != 1:
                excluded["missing_or_ambiguous_subject_or_direct_object"] += 1
                continue
            subject, obj = subjects[0], objects[0]
            order = order_name(subject.i, verb.i, obj.i)
            sub_class, obj_class = argument_class(subject), argument_class(obj)
            class_key = f"{order}|subject:{sub_class}|object:{obj_class}"
            order_counts[order] += 1
            order_pronominality[class_key] += 1
            order_by_paragraph[pid][order] += 1
            clauses.append({
                "paragraph_id": pid,
                "sentence_id": sid,
                "verb": verb.text,
                "verb_lemma": verb.lemma_.lower(),
                "subject": subject.text,
                "subject_pos": subject.pos_,
                "subject_index": subject.i,
                "object": obj.text,
                "object_pos": obj.pos_,
                "object_index": obj.i,
                "order": order,
                "subject_argument_class": sub_class,
                "object_argument_class": obj_class,
            })

    total_pronouns = sum(role_counts.values())
    return {
        "parser": "spaCy en_core_web_sm",
        "scope": {"paragraph_ids": [1, episode_end], "sentence_count": len(sentence_rows)},
        "metric_definition": "A pronoun's role is assigned from its spaCy dependency label within its sentence; raw labels are retained for review.",
        "pronoun_count": total_pronouns,
        "pronoun_role_counts": dict(sorted(role_counts.items())),
        "pronoun_role_counts_by_paragraph": {str(pid): dict(sorted(counts.items())) for pid, counts in sorted(paragraph_roles.items())},
        "pronoun_role_events_by_sentence": events,
        "word_order_clause_counts": dict(sorted(order_counts.items())),
        "word_order_by_subject_object_pronominality": dict(sorted(order_pronominality.items())),
        "word_order_counts_by_paragraph": {str(pid): dict(sorted(counts.items())) for pid, counts in sorted(order_by_paragraph.items())},
        "eligible_clauses": clauses,
        "excluded_clause_counts": dict(sorted(excluded.items())),
        "validation_status": "parser_derived_estimate_pending_manual_validation",
        "limitations": [
            "SVO/SOV-style classifications are restricted to active clauses with one detected subject and one direct object attached to a VERB.",
            "Passive, elliptical, coordinated, and ambiguous argument structures are not forced into an SVO/SOV label.",
            "Pronoun role labels depend on the parser and should be manually checked before linguistic interpretation.",
        ],
    }


def build_bundle_cell_artifact(bundle: dict[str, Any], episode_end: int) -> dict[str, Any]:
    paragraphs = paragraph_records(bundle, episode_end)
    lexical = build_lexical_cells(paragraphs)
    syntax = build_syntax_cells(bundle, episode_end)
    pronouns = build_pronoun_metrics(bundle, episode_end)
    return {
        "schema_version": 2,
        "analysis": "Lexical, cross-scale syntactic, sequential, and pronoun-role coherence witnesses.",
        "source_bundle": "ALLILUYA_Complete_Research_Data.json",
        "episode": {"id": "Ulysses_Telemachus", "first_paragraph_id": 1, "last_paragraph_id": episode_end, "paragraph_count": len(paragraphs)},
        "tokenizer": "Lowercase alphanumeric words with internal apostrophes; curly apostrophes normalized.",
        "proposed_metrics": {
            "M007": "Shannon entropy of a word-frequency histogram, in bits.",
            "within_paragraph_entropy": "Token-weighted mean of paragraph word-frequency entropies.",
            "between_paragraph_divergence": "Token-weighted generalized Jensen-Shannon divergence from the episode word-frequency distribution.",
            "pronoun_role": "Sentence-level dependency role assigned to each PRON token by spaCy en_core_web_sm.",
            "word_order_by_pronominality": "Active verb clauses classified by argument-head order and whether subject/object heads are pronouns, nouns, or proper nouns.",
        },
        "two_cells": lexical["two_cells"] + syntax,
        "pronoun_role_metrics": pronouns,
        "episode_histogram": lexical["episode_histogram"],
        "paragraph_histograms": lexical["paragraph_histograms"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Consolidated research JSON bundle")
    parser.add_argument("--output", type=Path, help="Merged output JSON (defaults to updating the input bundle)")
    parser.add_argument("--episode-end", type=int, default=363, help="Inclusive last paragraph ID for the episode")
    args = parser.parse_args()
    output = args.output or args.input

    try:
        bundle = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(bundle, dict) or not isinstance(bundle.get("artifacts"), dict):
            raise ValueError("Input must be the consolidated bundle with an 'artifacts' object.")
        cell_content = build_bundle_cell_artifact(bundle, args.episode_end)
        bundle["artifacts"]["Lexical_Distribution_Cells.json"] = {"content": cell_content}
        output.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=output.name + ".", suffix=".tmp", dir=str(output.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(bundle, handle, ensure_ascii=False, separators=(",", ":"))
                handle.write("\n")
            os.replace(temp_name, output)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Merged lexical, syntax, and pronoun-role cells into {output}")
    print(f"New bundle artifact: artifacts[\"Lexical_Distribution_Cells.json\"]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
