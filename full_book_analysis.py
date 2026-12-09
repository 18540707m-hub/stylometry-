#!/usr/bin/env python3
"""Compute ALLILUYA's 55 registered measures across the complete Ulysses.

This runner reuses metric_engine.py's M001-M046 definitions, adds the existing
M047-M055 relations at their declared scales, computes chapter and book scopes,
and emits scale averages plus data-backed categorical/2-cell candidates.
Human thematic groups are read only from results/full_book_thematic_groups.csv.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
import spacy

import metric_engine as me
from metric_registry import METRIC_REGISTRY
from sentence_pattern_analysis import analyze_sentence_pairs


METRIC_NAMES = {
    "M001": "character_count", "M002": "word_count", "M003": "unique_words",
    "M004": "type_token_ratio", "M005": "mtld", "M006": "hdd", "M007": "entropy",
    "M008": "average_word_length", "M009": "hapax_count", "M010": "hapax_ratio",
    "M011": "lexical_density", "M012": "function_word_ratio", "M013": "pronoun_ratio",
    "M014": "sentence_count", "M015": "average_sentence_length", "M016": "sentence_length_stddev",
    "M017": "subordinate_count", "M018": "total_clause_count", "M019": "independent_clause_count",
    "M020": "dependent_clause_count", "M021": "relative_clause_count", "M022": "adverbial_clause_count",
    "M023": "complement_clause_count", "M024": "coordinate_clause_count", "M025": "mean_clause_length",
    "M026": "clause_length_variability", "M027": "clauses_per_sentence", "M028": "clause_embedding_depth",
    "M029": "svo_frequency", "M030": "sov_frequency", "M031": "vso_frequency",
    "M032": "other_word_order_frequency", "M033": "word_order_variability",
    "M034": "dependency_relation_frequencies", "M035": "syntactic_construction_diversity",
    "M036": "average_dependency_distance", "M037": "mean_dependency_tree_depth",
    "M038": "maximum_dependency_tree_depth", "M039": "dependency_distance_distribution",
    "M040": "phrase_complexity", "M041": "phrase_nesting", "M042": "coordination_frequency",
    "M043": "noun_count", "M044": "verb_count", "M045": "adjective_count", "M046": "adverb_count",
}
WORD_ORDER_METRICS = {"M029": "SVO", "M030": "SOV", "M031": "VSO", "M032": "other"}
NOT_SENTENCE_METRICS = {"M014", "M015", "M016", "M027", "M033"}
SCALAR_SUMMARY_METRICS = tuple(METRIC_NAMES)
CHAPTER_RE = __import__("re").compile(r"chapter-(\d+)$")


def clean_text(text: str) -> str:
    return " ".join(text.split()).strip()


def extract_chapters(path: Path) -> tuple[list[dict[str, Any]], bytes]:
    raw = path.read_bytes()
    soup = BeautifulSoup(raw.decode("utf-8-sig"), "lxml")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    chapters = []
    for section in soup.find_all("section", id=True):
        match = CHAPTER_RE.fullmatch(section.get("id", ""))
        if not match:
            continue
        paragraphs = [clean_text(p.get_text(" ", strip=True)) for p in section.find_all("p")]
        paragraphs = [p for p in paragraphs if p]
        if paragraphs:
            chapters.append({"chapter_id": int(match.group(1)), "source_id": section["id"],
                             "part_id": section.get("data-parent", "unassigned"), "paragraphs": paragraphs})
    chapters.sort(key=lambda x: x["chapter_id"])
    if not chapters:
        raise ValueError("No <section id=\"chapter-N\"> chapter sections with paragraphs were found.")
    ids = [x["chapter_id"] for x in chapters]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chapter IDs in the HTML.")
    return chapters, raw


def build_sentence_feature(text: str, doc: Any, sentence_id: int, paragraph_id: int,
                           chapter_id: int, local_sentence_id: int) -> dict[str, Any]:
    syntax = me.sentence_syntax(doc)
    lexical = me.lexical_features(text, syntax)
    return {**lexical, **syntax, "sentence_id": sentence_id, "paragraph_id": paragraph_id,
            "chapter_id": chapter_id, "local_sentence_id": local_sentence_id, "scale": "sentence", "text": text}


def aggregate_units(sentence_features: list[dict[str, Any]], paragraph_rows: list[dict[str, Any]],
                    chapter_rows: list[dict[str, Any]], book_text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    sentences_by_paragraph: dict[int, list[dict[str, Any]]] = defaultdict(list)
    sentences_by_chapter: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for sentence in sentence_features:
        sentences_by_paragraph[sentence["paragraph_id"]].append(sentence)
        sentences_by_chapter[sentence["chapter_id"]].append(sentence)

    paragraph_features = []
    paragraphs_by_chapter: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for para in paragraph_rows:
        children = sentences_by_paragraph[para["paragraph_id"]]
        syn = me.combine_syntax(children)
        text = para["text"]
        lengths = [row["word_count"] for row in children]
        feat = {**me.lexical_features(text, syn), **syn,
                "sentence_count": len(children),
                "average_sentence_length": me.safe_mean(lengths),
                "sentence_length_stddev": me.safe_stdev(lengths),
                "paragraph_id": para["paragraph_id"], "chapter_id": para["chapter_id"],
                "part_id": para.get("part_id"),
                "local_paragraph_id": para["local_paragraph_id"], "scale": "paragraph", "text": text}
        paragraph_features.append(feat)
        paragraphs_by_chapter[para["chapter_id"]].append(feat)

    chapter_features = []
    for info in chapter_rows:
        children = sentences_by_chapter[info["chapter_id"]]
        syn = me.combine_syntax(children)
        lengths = [row["word_count"] for row in children]
        text = info["text"]
        feat = {**me.lexical_features(text, syn), **syn,
                "sentence_count": len(children), "average_sentence_length": me.safe_mean(lengths),
                "sentence_length_stddev": me.safe_stdev(lengths),
                "paragraph_count": len(paragraphs_by_chapter[info["chapter_id"]]),
                "chapter_id": info["chapter_id"], "source_id": info["source_id"],
                "part_id": info.get("part_id"),
                "scale": "chapter", "text": text}
        chapter_features.append(feat)

    syn = me.combine_syntax(sentence_features)
    lengths = [row["word_count"] for row in sentence_features]
    book = {**me.lexical_features(book_text, syn), **syn,
            "sentence_count": len(sentence_features), "average_sentence_length": me.safe_mean(lengths),
            "sentence_length_stddev": me.safe_stdev(lengths),
            "paragraph_count": len(paragraph_features), "chapter_count": len(chapter_features),
            "scale": "book", "text": book_text}
    return paragraph_features, chapter_features, book, {"paragraphs_by_chapter": paragraphs_by_chapter,
                                                        "sentences_by_chapter": sentences_by_chapter,
                                                        "sentences_by_paragraph": sentences_by_paragraph}


def metric_value(mid: str, row: dict[str, Any], sentence_children: list[dict[str, Any]] | None = None) -> Any:
    if mid in WORD_ORDER_METRICS:
        child_rows = sentence_children if sentence_children is not None else [row]
        return sum(x.get("word_order", "other") == WORD_ORDER_METRICS[mid] for x in child_rows) / max(1, len(child_rows))
    return row.get(METRIC_NAMES[mid])


def observations_for_features(by_scale: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    observations = []
    for scale, rows in by_scale.items():
        for row in rows:
            children = None
            if scale == "paragraph":
                children = [x for x in by_scale["sentence"] if x["paragraph_id"] == row["paragraph_id"]]
            elif scale == "chapter":
                children = [x for x in by_scale["sentence"] if x["chapter_id"] == row["chapter_id"]]
            elif scale == "group":
                pids = set(row["paragraph_ids"])
                children = [x for x in by_scale["sentence"] if x["paragraph_id"] in pids]
            elif scale == "book":
                children = by_scale["sentence"]
            for mid, key in METRIC_NAMES.items():
                if scale == "sentence" and mid in NOT_SENTENCE_METRICS:
                    continue
                value = metric_value(mid, row, children)
                if value is None:
                    continue
                entity_field = {
                    "sentence": "sentence_id",
                    "paragraph": "paragraph_id",
                    "chapter": "chapter_id",
                    "group": "group_id",
                }.get(scale)
                entity_id = row[entity_field] if entity_field else "BOOK"
                observations.append({"metric_id": mid, "metric_name": key, "scale": scale,
                                     "entity_id": entity_id, "chapter_id": row.get("chapter_id"),
                                     "value": value, "independently_validated": False,
                                     "observation_status": "computed_not_independently_validated"})
    return observations


def lexical_similarity(left: str, right: str, cache: dict[str, Counter[str]] | None = None) -> dict[str, Any]:
    cache = cache if cache is not None else {}
    if left not in cache:
        cache[left] = Counter(me.words(left))
    if right not in cache:
        cache[right] = Counter(me.words(right))
    ca, cb = cache[left], cache[right]
    sa, sb = set(ca), set(cb)
    union = sa | sb
    jaccard = len(sa & sb) / len(union) if union else 0.0
    dot = sum(count * cb.get(word, 0) for word, count in ca.items())
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    cosine = dot / (na * nb) if na and nb else 0.0
    return {"jaccard": jaccard, "cosine": cosine,
            "containment": len(sa & sb) / min(len(sa), len(sb)) if sa and sb else 0.0,
            "shared_types": len(sa & sb), "source_types": len(sa), "target_types": len(sb),
            "lexical_relation": "high_lexical_overlap" if jaccard >= .5 else "moderate_lexical_overlap" if jaccard >= .2 else "low_lexical_overlap",
            "semantic_relation": "not_manually_classified"}


def load_full_book_groups(path: Path, paragraph_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str]:
    paragraph_ids = {row["paragraph_id"] for row in paragraph_rows}
    if not path.is_file():
        # The source ebook marks each chapter's parent part-1/2/3. Use those
        # publisher/editorial divisions as stable structural groups, not themes.
        by_part: dict[str, list[int]] = defaultdict(list)
        for row in paragraph_rows:
            by_part[row.get("part_id", "unassigned")].append(row["paragraph_id"])
        groups = [{"group_id": part_id, "theme": "", "paragraph_ids": ids,
                   "rationale": "Source-defined Ulysses part from the HTML data-parent field; structural, not thematic."}
                  for part_id, ids in sorted(by_part.items()) if part_id != "unassigned" and ids]
        return groups, "source_defined_parts" if groups else "pending_human_groups"
    groups = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            gid = (row.get("group_id") or "").strip()
            raw = row.get("paragraph_ids") or ""
            ids = []
            for item in raw.replace("|", ";").split(";"):
                item = item.strip()
                if item:
                    ids.append(int(item))
            ids = sorted(set(ids))
            if gid and ids:
                unknown = sorted(set(ids) - paragraph_ids)
                if unknown:
                    raise ValueError(f"Group {gid} references paragraph IDs outside the full-book analysis: {unknown[:10]}")
                groups.append({"group_id": gid, "theme": (row.get("theme") or "").strip(),
                               "paragraph_ids": ids, "rationale": (row.get("rationale") or "").strip()})
    return groups, "researcher_authored_full_book_groups" if groups else "pending_human_groups"


def build_relations(sentences: list[dict[str, Any]], paragraphs: list[dict[str, Any]],
                    chapters: list[dict[str, Any]], book: dict[str, Any], groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rels = []
    word_cache: dict[str, Counter[str]] = {}
    p_by_id = {r["paragraph_id"]: r for r in paragraphs}
    c_by_id = {r["chapter_id"]: r for r in chapters}
    group_by_pid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for group in groups:
        for pid in group["paragraph_ids"]:
            group_by_pid[pid].append(group)
    g_text = {g["group_id"]: "\n".join(p_by_id[pid]["text"] for pid in g["paragraph_ids"])
              for g in groups}

    def add(mid: str, scale: str, source_id: Any, target_id: Any, a: str, b: str, **extra: Any) -> None:
        rels.append({"metric_id": mid, "scale": scale, "source_id": source_id,
                     "target_id": target_id, "value": lexical_similarity(a, b, word_cache),
                     "independently_validated": False, **extra})

    ordered_s = sorted(sentences, key=lambda x: x["sentence_id"])
    ordered_p = sorted(paragraphs, key=lambda x: x["paragraph_id"])
    for a, b in zip(ordered_s, ordered_s[1:]):
        add("M047", "sentence", a["sentence_id"], b["sentence_id"], a["text"], b["text"],
            target_scale="sentence", chapter_transition=a["chapter_id"] != b["chapter_id"])
    for a, b in zip(ordered_p, ordered_p[1:]):
        add("M048", "paragraph", a["paragraph_id"], b["paragraph_id"], a["text"], b["text"], target_scale="paragraph")
    for i, ga in enumerate(groups):
        for gb in groups[i + 1:]:
            add("M049", "group", ga["group_id"], gb["group_id"], g_text[ga["group_id"]], g_text[gb["group_id"]], target_scale="group")
    for sent in ordered_s:
        para = p_by_id[sent["paragraph_id"]]
        chapter = c_by_id[sent["chapter_id"]]
        add("M050", "sentence", sent["sentence_id"], para["paragraph_id"], sent["text"], para["text"], target_scale="paragraph")
        add("M052", "sentence", sent["sentence_id"], chapter["chapter_id"], sent["text"], chapter["text"], target_scale="chapter")
        for group in group_by_pid.get(sent["paragraph_id"], []):
            add("M051", "sentence", sent["sentence_id"], group["group_id"], sent["text"], g_text[group["group_id"]], target_scale="group")
        add("EXT-SENTENCE-BOOK", "sentence", sent["sentence_id"], "BOOK", sent["text"], book["text"], target_scale="book")
    for para in ordered_p:
        chapter = c_by_id[para["chapter_id"]]
        add("M054", "paragraph", para["paragraph_id"], para["chapter_id"], para["text"], chapter["text"], target_scale="chapter")
        add("EXT-PARAGRAPH-BOOK", "paragraph", para["paragraph_id"], "BOOK", para["text"], book["text"], target_scale="book")
        for group in group_by_pid.get(para["paragraph_id"], []):
            add("M053", "paragraph", para["paragraph_id"], group["group_id"], para["text"], g_text[group["group_id"]], target_scale="group")
    for group in groups:
        # A full-book group may overlap several chapters; compare it to each nonempty chapter intersection.
        by_chapter: dict[int, list[int]] = defaultdict(list)
        for pid in group["paragraph_ids"]:
            by_chapter[p_by_id[pid]["chapter_id"]].append(pid)
        for cid, pids in by_chapter.items():
            chapter = c_by_id[cid]
            add("M055", "group", group["group_id"], cid,
                "\n".join(p_by_id[pid]["text"] for pid in pids), chapter["text"], target_scale="chapter")
    for chapter in chapters:
        add("EXT-CHAPTER-BOOK", "chapter", chapter["chapter_id"], "BOOK", chapter["text"], book["text"], target_scale="book")
    return rels


def numeric_values(value: Any) -> dict[str, float]:
    if isinstance(value, bool):
        return {"value": float(value)}
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return {"value": float(value)}
    if isinstance(value, dict):
        return {str(k): float(v) for k, v in value.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))}
    return {}


def average_summary(observations: list[dict[str, Any]], rows_by_scale: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    by_mid_scale: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for item in observations:
        by_mid_scale[item["metric_id"]][item["scale"]].append(item)
    word_weights = {scale: {row.get("sentence_id", row.get("paragraph_id", row.get("group_id", row.get("chapter_id", "BOOK")))):
                            max(0, float(row.get("word_count", 0))) for row in rows}
                    for scale, rows in rows_by_scale.items()}
    summary = {}
    for mid, meta in METRIC_REGISTRY.items():
        scale_values = {}
        for scale, vals in by_mid_scale.get(mid, {}).items():
            numeric = [x for row in vals for x in [numeric_values(row["value"])]]
            if not numeric:
                continue
            if isinstance(vals[0]["value"], dict):
                keys = sorted({key for m in numeric for key in m})
                by_key = {key: [m[key] for m in numeric if key in m] for key in keys}
                scale_values[scale] = {
                    "observation_count": len(vals),
                    "unweighted_mean_by_key": {k: statistics.fmean(v) if v else 0.0 for k, v in by_key.items()},
                    "sum_by_key": {k: sum(m.get(k, 0.0) for m in numeric) for k in keys},
                    "note": "Distribution-valued metric summarized component-wise.",
                }
                continue
            data = [numeric_values(row["value"]).get("value") for row in vals]
            data = [v for v in data if v is not None]
            ids = [row["entity_id"] for row in vals]
            weights = [word_weights.get(scale, {}).get(i, 0.0) for i in ids]
            weighted = sum(v * w for v, w in zip(data, weights)) / sum(weights) if sum(weights) else (statistics.fmean(data) if data else 0.0)
            scale_values[scale] = {
                "observation_count": len(data), "unweighted_mean": statistics.fmean(data) if data else 0.0,
                "word_weighted_mean": weighted, "median": statistics.median(data) if data else 0.0,
                "population_stdev": statistics.pstdev(data) if len(data) > 1 else 0.0,
                "minimum": min(data) if data else 0.0, "maximum": max(data) if data else 0.0,
            }
        if scale_values:
            summary[mid] = {"name": meta["name"], "family": meta["family"], "scale_averages": scale_values}
        else:
            summary[mid] = {"name": meta["name"], "family": meta["family"], "status": "pending_human_thematic_groups" if mid in {"M049", "M051", "M053", "M055"} else "no_numeric_observations"}
    return summary


def group_feature_rows(groups: list[dict[str, Any]], paragraph_rows: list[dict[str, Any]],
                       sentence_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    p_by_id = {row["paragraph_id"]: row for row in paragraph_rows}
    features = []
    for group in groups:
        selected_p = [p_by_id[pid] for pid in group["paragraph_ids"]]
        selected_s = [row for row in sentence_rows if row["paragraph_id"] in set(group["paragraph_ids"])]
        if not selected_p or not selected_s:
            continue
        text = "\n\n".join(row["text"] for row in selected_p)
        syn = me.combine_syntax(selected_s)
        lengths = [row["word_count"] for row in selected_s]
        features.append({**me.lexical_features(text, syn), **syn,
                         "sentence_count": len(selected_s), "average_sentence_length": me.safe_mean(lengths),
                         "sentence_length_stddev": me.safe_stdev(lengths),
                         "group_id": group["group_id"], "theme": group["theme"],
                         "paragraph_ids": group["paragraph_ids"], "scale": "group", "text": text})
    return features


def grouped_averages(observations: list[dict[str, Any]], rows: list[dict[str, Any]], group_key: str) -> dict[str, Any]:
    by_entity: dict[Any, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    entity_by_id = {row.get("sentence_id", row.get("paragraph_id", row.get("chapter_id", "BOOK"))): row.get(group_key) for row in rows}
    for item in observations:
        entity = item["entity_id"]
        grouping = entity_by_id.get(entity)
        if grouping is not None:
            by_entity[grouping][item["metric_id"]].append(item)
    result = {}
    for group, metrics in by_entity.items():
        result[str(group)] = {}
        for mid, values in metrics.items():
            nums = [numeric_values(x["value"]) for x in values]
            if values and isinstance(values[0]["value"], dict):
                keys = sorted({k for v in nums for k in v})
                result[str(group)][mid] = {k: statistics.fmean([v[k] for v in nums if k in v]) for k in keys}
            else:
                vals = [v["value"] for v in nums if "value" in v]
                if vals:
                    result[str(group)][mid] = statistics.fmean(vals)
    return result


def lexical_gluing_cells(by_scale: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Strengthen the existing lexical 2-cell with direct and pooled routes."""
    transitions = (("sentence", "paragraph"), ("paragraph", "chapter"), ("chapter", "book"))
    cells = []
    for lower, upper in transitions:
        parent_rows = by_scale[upper]
        child_rows = by_scale[lower]
        entity_results = []
        for parent in parent_rows:
            parent_id = parent.get("paragraph_id", parent.get("chapter_id", "BOOK"))
            if lower == "sentence":
                kids = [r for r in child_rows if r["paragraph_id"] == parent_id]
            elif lower == "paragraph":
                kids = [r for r in child_rows if r["chapter_id"] == parent_id]
            else:
                kids = child_rows
            if not kids:
                continue
            direct_tokens = me.words(parent["text"])
            direct_hist = Counter(direct_tokens)
            pooled_hist: Counter[str] = Counter()
            for kid in kids:
                pooled_hist.update(me.words(kid["text"]))
            pooled_tokens = sum(pooled_hist.values())
            direct_hapax = sum(count == 1 for count in direct_hist.values())
            pooled_hapax = sum(count == 1 for count in pooled_hist.values())
            direct = {
                "M001_character_count": len(parent["text"]),
                "M002_word_count": len(direct_tokens),
                "M003_unique_words": len(direct_hist),
                "M004_type_token_ratio": len(direct_hist) / len(direct_tokens) if direct_tokens else 0.0,
                "M007_entropy": me.entropy(direct_tokens),
                "M009_hapax_count": direct_hapax,
                "M010_hapax_ratio": direct_hapax / len(direct_tokens) if direct_tokens else 0.0,
            }
            pooled = {
                "M001_character_count": sum(len(kid["text"]) for kid in kids),
                "M002_word_count": pooled_tokens,
                "M003_unique_words": len(pooled_hist),
                "M004_type_token_ratio": len(pooled_hist) / pooled_tokens if pooled_tokens else 0.0,
                "M007_entropy": me.entropy([word for word, n in pooled_hist.items() for _ in range(n)]),
                "M009_hapax_count": pooled_hapax,
                "M010_hapax_ratio": pooled_hapax / pooled_tokens if pooled_tokens else 0.0,
            }
            comparisons = {mid: {"direct": direct[mid], "pooled_children": pooled[mid],
                                 "residual": direct[mid] - pooled[mid],
                                 "holds": math.isclose(float(direct[mid]), float(pooled[mid]), rel_tol=1e-10, abs_tol=1e-10)}
                           for mid in direct}
            entity_results.append({"parent_id": parent_id,
                                   "histogram_agrees": direct_hist == pooled_hist,
                                   "differing_word_type_count": sum(direct_hist[w] != pooled_hist[w] for w in set(direct_hist) | set(pooled_hist)),
                                   "metrics": comparisons})
        cells.append({"id": f"lexical_direct_vs_{lower}_pool_to_{upper}", "dimension": 2,
                      "status": "computed_candidate_2_cell", "source_scale": lower, "target_scale": upper,
                      "parallel_routes": [f"compute_lexical_profile_directly_at_{upper}", f"pool_{lower}_word_histograms_then_compute_profile"],
                      "metric_ids": ["M001", "M002", "M003", "M004", "M007", "M009", "M010"],
                      "entity_count": len(entity_results),
                      "histogram_agreement_count": sum(x["histogram_agrees"] for x in entity_results),
                      "all_histograms_agree": all(x["histogram_agrees"] for x in entity_results),
                      "entities": entity_results,
                      "notes": ["M003 and M004 use the union of child vocabularies and pooled token counts.",
                                "M007, M009 and M010 are recomputed after pooling the child histograms.",
                                "Character totals exclude separators inserted between child strings; the residual records that boundary convention."]})
    return cells


def lexical_higher_coherence(by_scale: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Compare iterated lexical 2-cell routes as candidate 3-cell witnesses."""
    sentences, paragraphs = by_scale["sentence"], by_scale["paragraph"]
    chapters, books = by_scale["chapter"], by_scale["book"]
    results = []
    for chapter in chapters:
        c_sentences = [r for r in sentences if r["chapter_id"] == chapter["chapter_id"]]
        c_paragraphs = [r for r in paragraphs if r["chapter_id"] == chapter["chapter_id"]]
        direct = Counter(me.words(chapter["text"]))
        via_sentences = Counter()
        for row in c_sentences:
            via_sentences.update(me.words(row["text"]))
        via_paragraphs = Counter()
        for row in c_paragraphs:
            via_paragraphs.update(me.words(row["text"]))
        results.append({"id": f"3cell_M004_chapter_{chapter['chapter_id']}", "dimension": 3,
                        "status": "computed_candidate_3_cell",
                        "target_id": f"C{chapter['chapter_id']:02d}",
                        "parallel_2_cell_routes": ["direct_chapter_profile_from_source_text",
                                                   "compose_sentence_to_paragraph_then_paragraph_to_chapter",
                                                   "pool_sentences_directly_to_chapter"],
                        "direct_vs_sentence_pool_holds": direct == via_sentences,
                        "direct_vs_composed_paragraph_pool_holds": direct == via_paragraphs,
                        "sentence_pool_vs_paragraph_composition_holds": via_sentences == via_paragraphs,
                        "direct_profile": lexical_profile_compact(direct),
                        "sentence_route_profile": lexical_profile_compact(via_sentences),
                        "composed_paragraph_route_profile": lexical_profile_compact(via_paragraphs)})
    book = books[0]
    direct_book = Counter(me.words(book["text"]))
    sentence_route = Counter()
    for row in sentences:
        sentence_route.update(me.words(row["text"]))
    paragraph_route = Counter()
    for row in paragraphs:
        paragraph_route.update(me.words(row["text"]))
    chapter_route = Counter()
    for row in chapters:
        chapter_route.update(me.words(row["text"]))
    results.append({"id": "3cell_M004_full_book", "dimension": 3,
                    "status": "computed_candidate_3_cell", "target_id": "BOOK",
                    "parallel_2_cell_routes": ["direct_book_profile_from_source_text",
                                               "compose_sentence_to_paragraph_to_chapter_to_book",
                                               "compose_chapter_to_book"],
                    "direct_vs_sentence_route_holds": direct_book == sentence_route,
                    "direct_vs_paragraph_route_holds": direct_book == paragraph_route,
                    "direct_vs_chapter_route_holds": direct_book == chapter_route,
                    "sentence_vs_paragraph_routes_hold": sentence_route == paragraph_route,
                    "paragraph_vs_chapter_routes_hold": paragraph_route == chapter_route,
                    "direct_profile": lexical_profile_compact(direct_book),
                    "sentence_route_profile": lexical_profile_compact(sentence_route),
                    "paragraph_route_profile": lexical_profile_compact(paragraph_route),
                    "chapter_route_profile": lexical_profile_compact(chapter_route)})
    return results


def lexical_profile_compact(histogram: Counter[str]) -> dict[str, Any]:
    tokens = sum(histogram.values())
    hapax = sum(count == 1 for count in histogram.values())
    return {"token_count": tokens, "type_count": len(histogram),
            "type_token_ratio": len(histogram) / tokens if tokens else 0.0,
            "entropy_bits": me.entropy([word for word, count in histogram.items() for _ in range(count)]),
            "hapax_count": hapax, "hapax_ratio": hapax / tokens if tokens else 0.0}


def build_categories_and_cells(by_scale: dict[str, list[dict[str, Any]]], observations: list[dict[str, Any]],
                                relations: list[dict[str, Any]], averages: dict[str, Any]) -> dict[str, Any]:
    categories: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for mid, meta in METRIC_REGISTRY.items():
        categories[meta["family"]].append({"metric_id": mid, "name": meta["name"], "scales": meta["scales"],
                                            "analysis_type": meta["analysis_type"],
                                            "computed_scales": sorted(averages.get(mid, {}).get("scale_averages", {})),
                                            "data_status": averages.get(mid, {}).get("status", "computed")})
    two_cells = []
    child_parent = (("sentence", "paragraph", "paragraph_id"), ("paragraph", "chapter", "chapter_id"),
                    ("chapter", "book", "chapter_id"))
    obs_index: dict[tuple[str, str, Any], dict[str, Any]] = {}
    for obs in observations:
        obs_index[(obs["metric_id"], obs["scale"], obs["entity_id"])] = obs
    for lower, upper, parent_key in child_parent:
        parent_rows = by_scale[upper]
        children = by_scale[lower]
        for parent in parent_rows:
            if upper == "paragraph":
                parent_id = parent["paragraph_id"]
            elif upper == "chapter":
                parent_id = parent["chapter_id"]
            else:
                parent_id = "BOOK"
            if lower == "chapter" and upper == "book":
                kids = children
            elif lower == "sentence" and upper == "paragraph":
                kids = [row for row in children if row["paragraph_id"] == parent_id]
            elif lower == "paragraph" and upper == "chapter":
                kids = [row for row in children if row["chapter_id"] == parent_id]
            else:
                kids = []
            if not kids:
                continue
            mismatches = []
            comparisons = []
            for mid, meta in METRIC_REGISTRY.items():
                if mid not in METRIC_NAMES:
                    continue
                pval = obs_index.get((mid, upper, parent_id), {}).get("value")
                child_ids_key = {"sentence": "sentence_id", "paragraph": "paragraph_id", "chapter": "chapter_id"}[lower]
                cvals = [obs_index.get((mid, lower, kid[child_ids_key]), {}).get("value") for kid in kids]
                cvals = [v for v in cvals if v is not None]
                if pval is None or not cvals:
                    continue
                # Two numeric routes: independently computed parent value vs child mean;
                # additive count metrics also get the stronger child-sum check.
                numbers = [v for v in cvals if isinstance(v, (int, float)) and not isinstance(v, bool)]
                pnum = pval if isinstance(pval, (int, float)) and not isinstance(pval, bool) else None
                if pnum is None or not numbers:
                    continue
                child_mean = statistics.fmean(numbers)
                residual = float(pnum) - child_mean
                additive = mid in {"M002", "M014", "M017", "M018", "M019", "M020", "M021", "M022", "M023", "M024", "M043", "M044", "M045", "M046"}
                child_sum = sum(numbers) if additive else None
                item = {"metric_id": mid, "direct_parent_value": pnum,
                        "unweighted_child_mean": child_mean, "parent_minus_child_mean": residual,
                        "aggregation_semantics": "additive_sum" if additive else "diagnostic_mean_residual"}
                if additive:
                    item["pooled_children_sum"] = child_sum
                    item["sum_residual"] = float(pnum) - child_sum
                    if not math.isclose(float(pnum), child_sum, rel_tol=1e-9, abs_tol=1e-9):
                        mismatches.append(mid)
                comparisons.append(item)
            two_cells.append({"id": f"cell_{lower}_to_{upper}_{parent_id}", "dimension": 2,
                              "status": "computed_candidate_2_cell",
                              "source_scale": lower, "target_scale": upper, "parent_id": parent_id,
                              "child_count": len(kids),
                              "parallel_routes": [f"compute_metric_directly_at_{upper}", f"aggregate_{lower}_metrics_to_{upper}"],
                              "metric_comparisons": comparisons,
                              "additive_count_cell_holds": not mismatches,
                              "additive_count_mismatches": mismatches,
                              "interpretation": "Residuals preserve the distinction between exact count gluing and non-linear metrics whose parent values need not equal unweighted child means."})

    relation_average = defaultdict(list)
    for rel in relations:
        for key, value in rel["value"].items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                relation_average[(rel["metric_id"], key)].append(float(value))
    relation_summary = {mid: {key: {"mean": statistics.fmean(values), "count": len(values)}
                              for (m, key), values in relation_average.items() if m == mid}
                        for mid in sorted({r["metric_id"] for r in relations})}
    category_profiles = {}
    for family, items in categories.items():
        category_profiles[family] = {
            item["metric_id"]: averages.get(item["metric_id"], {}).get("scale_averages", {})
            for item in items
        }
    return {
        "category_families": dict(categories),
        "data_backed_category_profiles": category_profiles,
        "scale_objects": {scale: {"object_count": len(rows), "unit_ids": [r.get("sentence_id", r.get("paragraph_id", r.get("group_id", r.get("chapter_id", "BOOK")))) for r in rows]}
                          for scale, rows in by_scale.items()},
        "aggregation_two_cells": two_cells,
        "lexical_gluing_two_cells": lexical_gluing_cells(by_scale),
        "candidate_3_cells": lexical_higher_coherence(by_scale),
        "enhanced_existing_2_cells": [
            {"existing_id": "alpha_M004_sentence_paragraph", "scope_extension": "all Ulysses sentences and paragraphs",
             "data": "lexical_gluing_two_cells[sentence→paragraph] plus metric-level residuals"},
            {"existing_id": "alpha_M004_chapter", "scope_extension": "all 18 chapter compositions and chapter→book",
             "data": "lexical_gluing_two_cells[paragraph→chapter, chapter→book] plus candidate_3_cells"},
            {"existing_family": "Lexical_Distribution_Cells.json", "scope_extension": "all 18 chapters and full book",
             "data": "M001-M046 profiles, lexical histogram cells, syntax/pronoun metrics, and book averages"},
        ],
        "relation_metric_summaries": relation_summary,
        "future_two_cell_candidates": [
            {"id": "pronoun_perspective_vs_syntactic_profile", "metric_families": ["pronoun_role", "syntax"],
             "status": "candidate", "data_basis": "M013 and M017-M046 at all applicable scales; requires interpretive validation."},
            {"id": "lexical_diversity_vs_syntactic_complexity", "metric_families": ["lexical_diversity", "clause_structure", "syntax"],
             "status": "candidate", "data_basis": "M005-M007 and M017-M042; compare within and between chapters."},
            {"id": "book_scale_composition", "metric_families": ["all intrinsic families"],
             "status": "candidate", "data_basis": "Compare sentence→paragraph, paragraph→chapter and chapter→book 2-cell residual signatures; candidate scaffold for 3-cells."},
        ],
    }


def build(input_path: Path, output_dir: Path, model_name: str, expected_chapters: int | None,
          group_file: Path) -> dict[str, Any]:
    chapters, raw = extract_chapters(input_path)
    if expected_chapters is not None and len(chapters) != expected_chapters:
        raise ValueError(f"Expected {expected_chapters} chapters, found {len(chapters)}: {[c['chapter_id'] for c in chapters]}")
    nlp = spacy.load(model_name)
    paragraph_records = []
    chapter_records = []
    pid = 0
    for chapter in chapters:
        texts = chapter["paragraphs"]
        chapter_text = "\n\n".join(texts)
        chapter_records.append({"chapter_id": chapter["chapter_id"], "source_id": chapter["source_id"],
                                "part_id": chapter["part_id"], "text": chapter_text})
        for local_pid, text in enumerate(texts, 1):
            pid += 1
            paragraph_records.append({"paragraph_id": pid, "chapter_id": chapter["chapter_id"],
                                      "part_id": chapter["part_id"], "local_paragraph_id": local_pid, "text": text})

    max_chars = max([len(r["text"]) for r in paragraph_records] + [len(x["text"]) for x in chapter_records])
    book_text = "\n\n".join(x["text"] for x in chapter_records)
    nlp.max_length = max(nlp.max_length, len(book_text) + 100, max_chars + 100)
    paragraph_docs = list(nlp.pipe((r["text"] for r in paragraph_records), batch_size=32))
    sentence_specs = []
    sentence_id = 0
    for row, doc in zip(paragraph_records, paragraph_docs):
        for local_sid, sent in enumerate(doc.sents, 1):
            text = sent.text.strip()
            if text and me.words(text):
                sentence_id += 1
                sentence_specs.append({"sentence_id": sentence_id, "paragraph_id": row["paragraph_id"],
                                       "chapter_id": row["chapter_id"], "local_sentence_id": local_sid, "text": text})
    sentence_docs = list(nlp.pipe((r["text"] for r in sentence_specs), batch_size=64))
    sentence_features = [build_sentence_feature(spec["text"], doc, spec["sentence_id"], spec["paragraph_id"],
                                                spec["chapter_id"], spec["local_sentence_id"])
                         for spec, doc in zip(sentence_specs, sentence_docs)]
    sentence_pattern_analysis = analyze_sentence_pairs(sentence_features, sentence_docs)
    paragraph_features, chapter_features, book_feature, indexes = aggregate_units(
        sentence_features, paragraph_records, chapter_records, book_text)
    book_feature["book_id"] = "BOOK"
    groups, group_status = load_full_book_groups(group_file, paragraph_records)
    group_features = group_feature_rows(groups, paragraph_features, sentence_features)
    by_scale = {"sentence": sentence_features, "paragraph": paragraph_features,
                "group": group_features,
                "chapter": chapter_features, "book": [book_feature]}
    observations = observations_for_features(by_scale)
    relations = build_relations(sentence_features, paragraph_features, chapter_features, book_feature, groups)
    for row in relations:
        if row["metric_id"].startswith("EXT-"):
            continue
        observations.append({"metric_id": row["metric_id"], "metric_name": METRIC_REGISTRY[row["metric_id"]]["name"],
                             "scale": row["scale"], "entity_id": f"{row['source_id']}->{row['target_id']}",
                             "value": row["value"], "independently_validated": False,
                             "observation_status": "computed_lexical_relation_proxy_not_manual_semantic_analysis"})
    averages = average_summary(observations, by_scale)
    categories = build_categories_and_cells(by_scale, observations, relations, averages)
    # Per-unit feature deltas are explicit for all numeric M001-M046 values.
    obs_index = {(o["metric_id"], o["scale"], o["entity_id"]): o["value"] for o in observations if o["metric_id"] in METRIC_NAMES}
    chapter_avg = {}
    paragraph_avg = {}
    for chapter in chapter_features:
        cid = chapter["chapter_id"]
        chapter_avg[cid] = {}
        for mid in METRIC_NAMES:
            chapter_avg[cid][mid] = obs_index.get((mid, "chapter", cid))
    for para in paragraph_features:
        pid = para["paragraph_id"]
        paragraph_avg[pid] = {mid: obs_index.get((mid, "paragraph", pid)) for mid in METRIC_NAMES}
    paragraph_comparisons = []
    for row in paragraph_features:
        pvals = paragraph_avg[row["paragraph_id"]]
        cvals = chapter_avg[row["chapter_id"]]
        bvals = {mid: obs_index.get((mid, "book", "BOOK")) for mid in METRIC_NAMES}
        paragraph_comparisons.append({"paragraph_id": row["paragraph_id"], "chapter_id": row["chapter_id"],
                                      "delta_from_chapter_profile": numeric_delta(pvals, cvals),
                                      "delta_from_book_profile": numeric_delta(pvals, bvals)})
    chapter_comparisons = []
    for row in chapter_features:
        cvals = chapter_avg[row["chapter_id"]]
        bvals = {mid: obs_index.get((mid, "book", "BOOK")) for mid in METRIC_NAMES}
        chapter_comparisons.append({"chapter_id": row["chapter_id"], "delta_from_book_profile": numeric_delta(cvals, bvals)})
    relation_coverage = {f"M{i:03d}": sum(1 for r in relations if r["metric_id"] == f"M{i:03d}") for i in range(47, 56)}
    missing_groups = [mid for mid in ("M049", "M051", "M053", "M055") if relation_coverage[mid] == 0]
    return {
        "schema_version": 2,
        "sentence_pattern_analysis": sentence_pattern_analysis,
        "analysis": "ALLILUYA full-book execution of 55 registered metrics plus book-scale relationship extensions.",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {"file": str(input_path), "sha256": hashlib.sha256(raw).hexdigest()},
        "method": {"parser": f"spaCy {spacy.__version__}, {model_name}",
                   "metric_definitions": "M001-M046 reuse metric_engine.py. M047-M055 reuse the current lexical-overlap operationalization; semantic relation labels remain unclassified.",
                   "aggregation": "Counts and histograms pool by sum; ratios and distributions are recomputed at the target scale. Averages include arithmetic and word-weighted means for scalar metrics.",
                   "grouping": "Researcher-authored results/full_book_thematic_groups.csv takes precedence. Otherwise, source-defined part-1/2/3 divisions are used as structural groups, never described as inferred themes."},
        "scope": {"chapter_count": len(chapter_features), "paragraph_count": len(paragraph_features),
                  "sentence_count": len(sentence_features), "book_word_count": book_feature["word_count"],
                  "chapter_ids": [c["chapter_id"] for c in chapter_features]},
        "registry": {mid: {"name": meta["name"], "family": meta["family"], "analysis_type": meta["analysis_type"],
                           "status": "computed" if mid in METRIC_NAMES or relation_coverage.get(mid, 0) else
                           "pending_human_thematic_groups" if mid in missing_groups else "computed_no_applicable_edges",
                           "observed_scales": sorted({o["scale"] for o in observations if o["metric_id"] == mid})}
                     for mid, meta in METRIC_REGISTRY.items()},
        "metric_observations": observations,
        "metric_averages": averages,
        "computed_features": {"sentence": sentence_features, "paragraph": paragraph_features,
                              "group": group_features,
                              "chapter": chapter_features, "book": {k: v for k, v in book_feature.items() if k != "text"}},
        "relations": relations,
        "relationship_coverage": {"M047_to_M055": relation_coverage, "thematic_group_status": group_status,
                                  "pending_group_metrics": missing_groups,
                                  "book_alignment_extensions": {"EXT-SENTENCE-BOOK": sum(r["metric_id"] == "EXT-SENTENCE-BOOK" for r in relations),
                                                                "EXT-PARAGRAPH-BOOK": sum(r["metric_id"] == "EXT-PARAGRAPH-BOOK" for r in relations),
                                                                "EXT-CHAPTER-BOOK": sum(r["metric_id"] == "EXT-CHAPTER-BOOK" for r in relations)}},
        "hierarchical_comparisons": {"sentence_to_paragraph": [x for x in categories["aggregation_two_cells"] if x["source_scale"] == "sentence"],
                                     "paragraph_to_chapter": [x for x in categories["aggregation_two_cells"] if x["source_scale"] == "paragraph"],
                                     "chapter_to_book": [x for x in categories["aggregation_two_cells"] if x["source_scale"] == "chapter"],
                                     "paragraph_deltas": paragraph_comparisons, "chapter_deltas": chapter_comparisons},
        "categorical_layer": categories,
        "thematic_groups": groups,
                   "limits": ["M047-M055 relation values are lexical overlap proxies, not manual semantic interpretations.",
                   "M049, M051, M053 and M055 use source-defined part groups unless researcher-authored full-book groups are supplied.",
                   "Parser-derived syntactic and pronoun-related measures require independent/manual validation, especially in experimental passages."],
    }


def numeric_delta(left: dict[str, Any], right: dict[str, Any]) -> dict[str, float | None]:
    out = {}
    for mid in METRIC_NAMES:
        a, b = left.get(mid), right.get(mid)
        if isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
            out[mid] = float(a) - float(b)
        else:
            out[mid] = None
    return out


def write_observations(path: Path, observations: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["metric_id", "metric_name", "scale", "entity_id", "chapter_id", "value", "independently_validated", "observation_status"])
        writer.writeheader()
        for row in observations:
            writer.writerow({**row, "value": json.dumps(row["value"], ensure_ascii=False, separators=(",", ":"))})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("james-joyce_ulysses (1).html"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/full_book"))
    parser.add_argument("--model", default="en_core_web_sm")
    parser.add_argument("--expected-chapters", type=int, default=18)
    parser.add_argument("--thematic-groups", type=Path, default=Path("results/full_book_thematic_groups.csv"))
    args = parser.parse_args()
    if not args.input.is_file():
        raise SystemExit(f"Full text HTML not found: {args.input}")
    result = build(args.input, args.output_dir, args.model, args.expected_chapters, args.thematic_groups)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "Full_Book_Research_Data.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (args.output_dir / "Full_Book_Sentence_Patterns.json").write_text(json.dumps(result["sentence_pattern_analysis"], ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (args.output_dir / "Full_Book_Categories_and_2_Cells.json").write_text(json.dumps(result["categorical_layer"], ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    write_observations(args.output_dir / "Full_Book_Metric_Observations.csv", result["metric_observations"])
    print(f"Full-book run: {result['scope']['chapter_count']} chapters; {result['scope']['paragraph_count']:,} paragraphs; "
          f"{result['scope']['sentence_count']:,} sentences; {result['scope']['book_word_count']:,} words.")
    print(f"Registered metrics: {len(result['registry'])}; relation edges: {len(result['relations']):,}; "
          f"aggregation 2-cells: {len(result['categorical_layer']['aggregation_two_cells']):,}.")
    if result["relationship_coverage"]["pending_group_metrics"]:
        print("Group-dependent metrics pending full_book_thematic_groups.csv:", ", ".join(result["relationship_coverage"]["pending_group_metrics"]))
    print(f"Sentence-pair candidates retained: {result['sentence_pattern_analysis']['summary']['retained_pair_count']:,}")
    print(f"Recurring frame templates: {result['sentence_pattern_analysis']['summary']['recurrent_frame_template_count']:,}")
    print(f"Outputs written to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
