#!/usr/bin/env python3
"""Build LLM-reviewable literary/social and formal-analysis features from the full-book JSON.

No LLM or API is called. The output consists of evidence and candidate queues for
later manual ChatGPT analysis. Run after full_book_analysis.py.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import spacy


WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")
VOWELS = set("aeiou")
CLAUSE_DEPS = {"advcl", "ccomp", "xcomp", "relcl", "acl", "csubj", "csubjpass", "pcomp"}
FUNCTION_POS = {"DET", "ADP", "AUX", "CCONJ", "SCONJ", "PRON", "PART"}
CONTENT_POS = {"NOUN", "PROPN", "VERB", "ADJ", "ADV"}
DEFAULT_ALIASES = {
    "Stephen Dedalus": ["Stephen Dedalus", "Stephen", "Dedalus", "Kinch"],
    "Leopold Bloom": ["Leopold Bloom", "Bloom", "Poldy", "Mr Bloom", "Mr. Bloom"],
    "Marion (Molly) Bloom": ["Marion Bloom", "Molly Bloom", "Molly", "Mrs Bloom", "Mrs. Bloom"],
}
DERIVATIONAL_SUFFIXES = ("ation", "tion", "sion", "ment", "ness", "ity", "able", "ible",
                         "izer", "iser", "ize", "ise", "ful", "less", "ist", "ism", "ship", "er", "or", "al")


def words(text: str) -> list[str]:
    return [w.lower().replace("’", "'") for w in WORD_RE.findall(text or "")]


def normalize_name(text: str) -> str:
    return " ".join(re.findall(r"[a-z]+", text.lower()))


def load_data(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    features = data.get("computed_features")
    if not isinstance(features, dict) or not features.get("sentence") or not features.get("paragraph"):
        raise ValueError("Expected Full_Book_Research_Data.json with computed_features.sentence and .paragraph.")
    return data


def load_aliases(path: Path | None) -> tuple[dict[str, str], str]:
    source = DEFAULT_ALIASES
    status = "default_alias_suggestions_pending_review"
    if path and path.is_file():
        source = json.loads(path.read_text(encoding="utf-8"))
        status = "user_supplied_aliases"
    lookup = {}
    for canonical, variants in source.items():
        for variant in [canonical, *variants]:
            lookup[normalize_name(variant)] = canonical
    return lookup, status


def phonetic_proxy(text: str) -> dict[str, Any]:
    letters = [ch.lower() for ch in text if ch.isalpha()]
    vowel_count = sum(ch in VOWELS for ch in letters)
    y_count = sum(ch == "y" for ch in letters)
    consonants = len(letters) - vowel_count  # y is counted as a consonant here.
    return {
        "alphabetic_letter_count": len(letters),
        "vowel_letter_count_aeiou": vowel_count,
        "consonant_letter_count_y_as_consonant": consonants,
        "y_letter_count": y_count,
        "vowel_to_consonant_letter_ratio": vowel_count / consonants if consonants else None,
        "vowel_ratio_y_as_vowel_alternative": (vowel_count + y_count) / (consonants - y_count + vowel_count + y_count) if consonants - y_count + vowel_count + y_count else None,
        "scope_note": "Orthographic letter ratio, not a phoneme or pronunciation ratio.",
    }


def phonetic_profiles(features: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for scale in ("sentence", "paragraph", "chapter"):
        out[scale] = [{"entity_id": row.get(f"{scale}_id", row.get("sentence_id", row.get("paragraph_id", row.get("chapter_id")))),
                       "chapter_id": row.get("chapter_id"), **phonetic_proxy(row.get("text", ""))}
                      for row in features.get(scale, [])]
    book_text = "\n\n".join(row.get("text", "") for row in features["chapter"])
    out["book"] = phonetic_proxy(book_text)
    out["chapter_summary"] = []
    by_chapter: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in features.get("paragraph", []):
        by_chapter[int(row["chapter_id"])].append(row)
    for chapter_id, rows in sorted(by_chapter.items()):
        out["chapter_summary"].append({"chapter_id": chapter_id,
                                      **phonetic_proxy("\n\n".join(r.get("text", "") for r in rows))})
    return out


def make_alias_prompt(canonical: str, contexts: list[dict[str, Any]]) -> str:
    return ("Review the attached name-in-context sentences. Identify whether this entity relates to "
            "Stephen Dedalus, Leopold Bloom, both, or neither; allow indirect relationships only when "
            "the sentence set supports the inference. Return evidence by sentence_id, relationship type, "
            "confidence, and unresolved ambiguity. Do not infer identity from name similarity alone.\n"
            f"Candidate entity: {canonical}\nSentence count: {len(contexts)}")


def extract_character_mentions(sentences: list[dict[str, Any]], docs: list[Any], alias_lookup: dict[str, str]) -> dict[str, Any]:
    mentions = []
    contexts: dict[str, dict[int, dict[str, Any]]] = defaultdict(dict)
    for row, doc in zip(sentences, docs):
        sid = int(row["sentence_id"])
        found: dict[tuple[str, str], dict[str, Any]] = {}
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                surface = ent.text.strip()
                if surface:
                    found[(surface, ent.label_)] = {"surface_form": surface, "source": "spaCy_NER", "entity_label": ent.label_,
                                                     "start_char": ent.start_char, "end_char": ent.end_char}
        # Proper-noun runs recover names spaCy's NER misses; these are candidates, not confirmed characters.
        run = []
        for token in list(doc) + [None]:
            if token is not None and token.pos_ == "PROPN":
                run.append(token)
                continue
            if run:
                surface = " ".join(t.text for t in run).strip()
                if surface:
                    found[(surface, "PROPN_CANDIDATE")] = {"surface_form": surface, "source": "proper_noun_sequence",
                                                             "entity_label": "PROPN_CANDIDATE",
                                                             "start_char": run[0].idx, "end_char": run[-1].idx + len(run[-1].text)}
                run = []
        for (surface, label), detail in found.items():
            canonical = alias_lookup.get(normalize_name(surface), surface)
            mention = {"sentence_id": sid, "paragraph_id": int(row["paragraph_id"]),
                       "chapter_id": int(row["chapter_id"]), "sentence": row.get("text", ""),
                       "canonical_candidate": canonical, **detail}
            mentions.append(mention)
            contexts[canonical][sid] = {"sentence_id": sid, "paragraph_id": int(row["paragraph_id"]),
                                        "chapter_id": int(row["chapter_id"]), "sentence": row.get("text", ""),
                                        "matched_forms": sorted(set(contexts[canonical].get(sid, {}).get("matched_forms", []) + [surface]))}
    character_contexts = []
    for canonical, by_sid in sorted(contexts.items()):
        context_rows = [by_sid[sid] for sid in sorted(by_sid)]
        character_contexts.append({"character_candidate": canonical, "sentence_count": len(context_rows),
                                   "sentences": context_rows,
                                   "status": "name_candidate_pending_identity_review"})
    central = {"Stephen Dedalus", "Leopold Bloom", "Stephen", "Bloom"}
    relation_queue = [{"character_candidate": item["character_candidate"],
                       "sentence_ids": [r["sentence_id"] for r in item["sentences"]],
                       "sentences": item["sentences"], "review_prompt": make_alias_prompt(item["character_candidate"], item["sentences"]),
                       "status": "pending_manual_LLM_review_no_API"}
                      for item in character_contexts if item["character_candidate"] not in central]
    return {"mentions": mentions, "unique_name_candidates": character_contexts,
            "relationship_to_stephen_or_bloom_review_queue": relation_queue,
            "limitations": ["NER and proper-noun sequences produce candidate names, not definitive character identities.",
                            "Alias suggestions for Stephen and Bloom should be reviewed; indirect character links and pronoun coreference are not resolved automatically."]}


def permutation_candidates(sentences: list[dict[str, Any]], maximum_pairs_per_signature: int) -> dict[str, Any]:
    by_signature: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in sentences:
        sequence = words(row.get("text", ""))
        if sequence:
            by_signature[tuple(sorted(sequence))].append({**row, "normalized_sequence": sequence})
    groups = []
    review_pairs = []
    for signature, rows in by_signature.items():
        if len(rows) < 2:
            continue
        permutations = [r for r in rows if len(r["normalized_sequence"]) == len(signature)]
        distinct_orders = {tuple(r["normalized_sequence"]) for r in permutations}
        if len(distinct_orders) < 2:
            continue
        pairs = []
        for a, b in itertools.combinations(permutations, 2):
            if a["normalized_sequence"] == b["normalized_sequence"]:
                continue
            pair = {"sentence_a_id": int(a["sentence_id"]), "sentence_b_id": int(b["sentence_id"]),
                    "paragraph_a_id": int(a["paragraph_id"]), "paragraph_b_id": int(b["paragraph_id"]),
                    "chapter_a_id": int(a["chapter_id"]), "chapter_b_id": int(b["chapter_id"]),
                    "sentence_a": a.get("text", ""), "sentence_b": b.get("text", ""),
                    "shared_word_multiset": list(signature),
                    "status": "exact_lexical_multiset_word_order_differs_pending_semantic_review"}
            pairs.append(pair)
            if len(pairs) <= maximum_pairs_per_signature:
                review_pairs.append({**pair,
                                     "review_prompt": "Judge whether these sentences preserve meaning, change meaning, or are indeterminate. Explain scope, syntax, emphasis, and discourse effects. Mark homotopy only as a project-specific candidate after the semantic judgment; do not infer it from word-multiset identity."})
        groups.append({"shared_word_multiset": list(signature), "sentence_ids": [int(r["sentence_id"]) for r in permutations],
                       "distinct_word_orders": len(distinct_orders), "candidate_pair_count": len(pairs),
                       "review_pairs_emitted": min(len(pairs), maximum_pairs_per_signature),
                       "pairs": pairs[:maximum_pairs_per_signature]})
    groups.sort(key=lambda g: (-g["candidate_pair_count"], g["sentence_ids"]))
    return {"candidate_groups": groups, "LLM_review_queue": review_pairs,
            "total_candidate_pairs": sum(g["candidate_pair_count"] for g in groups),
            "interpretation": "Exact word-multiset equality is a retrieval criterion only; syntax, scope, information structure, and meaning can still differ."}


def correlation(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 2 or len(xs) != len(ys):
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    dx, dy = [x - mx for x in xs], [y - my for y in ys]
    denom = math.sqrt(sum(x*x for x in dx) * sum(y*y for y in dy))
    return sum(x*y for x, y in zip(dx, dy)) / denom if denom else None


def clause_word_structure(sentences: list[dict[str, Any]], docs: list[Any], paragraphs: list[dict[str, Any]],
                          chapters: list[dict[str, Any]]) -> dict[str, Any]:
    per_sentence = []
    for row, doc in zip(sentences, docs):
        tokens = [t for t in doc if not t.is_space and not t.is_punct]
        word_tokens = [t for t in tokens if t.is_alpha or t.like_num]
        clause_heads = [t for t in tokens if t.dep_ in CLAUSE_DEPS and t.pos_ in {"VERB", "AUX"}]
        finite = [t for t in tokens if t.pos_ in {"VERB", "AUX"} and ("VerbForm=Fin" in t.morph or t.dep_ == "ROOT")]
        root_finite = [t for t in finite if t.dep_ == "ROOT"]
        coord = [t for t in tokens if t.dep_ == "conj" and t.pos_ in {"VERB", "AUX"}]
        nodes = list({t.i: t for t in root_finite + clause_heads + coord}.values())
        word_ids = {t.i: f"S{int(row['sentence_id'])}:W{t.i}" for t in word_tokens}
        component = []
        for node in nodes:
            if node.i in word_ids:
                component.append({"clause_node_id": f"S{int(row['sentence_id'])}:C{node.i}",
                                  "head_token_id": word_ids[node.i], "head": node.text,
                                  "dependency": node.dep_, "pos": node.pos_})
        per_sentence.append({"sentence_id": int(row["sentence_id"]), "paragraph_id": int(row["paragraph_id"]),
                             "chapter_id": int(row["chapter_id"]), "text": row.get("text", ""),
                             "word_count_M002": int(row.get("word_count", len(words(row.get("text", ""))))),
                             "clause_count_M018": int(row.get("total_clause_count", len(nodes))),
                             "parsed_word_token_count": len(word_tokens), "clause_head_components": component,
                             "clauses_per_100_words": 100 * len(nodes) / len(word_tokens) if word_tokens else None,
                             "mean_words_per_clause": len(word_tokens) / len(nodes) if nodes else None})

    def aggregate(rows: list[dict[str, Any]], scale: str, key: str | None) -> list[dict[str, Any]]:
        grouped: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        if key:
            for row in rows:
                grouped[row[key]].append(row)
        else:
            grouped["BOOK"] = rows
        output = []
        for entity, items in sorted(grouped.items(), key=lambda x: str(x[0])):
            clauses = sum(r["clause_count_M018"] for r in items)
            words_n = sum(r["parsed_word_token_count"] for r in items)
            output.append({"scale": scale, "entity_id": entity, "sentence_count": len(items),
                           "clause_count": clauses, "parsed_word_token_count": words_n,
                           "clauses_per_100_words": 100 * clauses / words_n if words_n else None,
                           "mean_words_per_clause": words_n / clauses if clauses else None,
                           "mean_sentence_length_M002": statistics.fmean(r["word_count_M002"] for r in items) if items else 0.0,
                           "sum_clause_sentence_pairs": [[r["clause_count_M018"], r["word_count_M002"]] for r in items]})
        return output

    para_agg = aggregate(per_sentence, "paragraph", "paragraph_id")
    chapter_agg = aggregate(per_sentence, "chapter", "chapter_id")
    book_agg = aggregate(per_sentence, "book", None)[0]
    sentence_r = correlation([r["clause_count_M018"] for r in per_sentence], [r["word_count_M002"] for r in per_sentence])
    chapter_r = correlation([r["clause_count"] for r in chapter_agg], [r["parsed_word_token_count"] for r in chapter_agg])
    # The category uses spans ordered by inclusion. Clause-node and word-token IDs
    # are globally anchored to sentences, so parent maps are unions of child maps.
    return {"sentence_observations": per_sentence,
            "paragraph_summaries": para_agg, "chapter_summaries": chapter_agg, "book_summary": book_agg,
            "correlation_clause_count_vs_sentence_length": {"sentence_level_pearson_r": sentence_r,
                                                              "chapter_total_count_vs_total_words_pearson_r": chapter_r},
            "candidate_functors_and_natural_transformation": {
                "source_category": "Finite poset of text spans ordered by inclusion: sentence→paragraph→chapter→book.",
                "F_clause_nodes": "Assigns each span the set of clause-head nodes detected in its contained sentences.",
                "G_word_tokens": "Assigns each span the set of parsed word-token occurrences in its contained sentences.",
                "eta_component": "Maps each clause-head node to its own head-word token occurrence.",
                "naturality": "Candidate natural transformation F⇒G under child-to-parent inclusion maps; node IDs are sentence-anchored and parent sets are unions of child sets, so the inclusion squares are checked by construction.",
                "scope_warning": "This formalizes a structure-preserving map between clause nodes and word tokens. Correlation between cardinalities is a separate empirical question and is not itself the natural transformation.",
                "component_count": sum(len(r["clause_head_components"]) for r in per_sentence),
                "sentence_level_component_examples": per_sentence[:30],
            },
            "metric_consistency_note": "Clause counts use the existing M018 operational definition where present; parsed word-token counts are reported separately from regex M002 word counts."}


def morphology_analysis(sentences: list[dict[str, Any]], docs: list[Any], top_mfw: int) -> dict[str, Any]:
    surface_by_lemma: dict[str, Counter[str]] = defaultdict(Counter)
    lemma_chapter: dict[str, dict[int, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    total_surface = Counter()
    raw_frequency = Counter()
    per_sentence_forms = []
    for row, doc in zip(sentences, docs):
        chapter_id = int(row["chapter_id"])
        toks = list(doc)
        forms = Counter()
        i = 0
        while i < len(toks):
            token = toks[i]
            if token.is_alpha:
                surface = token.text.lower()
                lemma = (token.lemma_ or token.text).lower()
                # Retain English Saxon possessives as a form variant where spaCy splits the clitic.
                if i + 1 < len(toks) and toks[i + 1].text in {"'s", "’s"} and toks[i + 1].dep_.lower() == "case":
                    surface += "'s"
                    i += 1
                forms[lemma] += 1
                surface_by_lemma[lemma][surface] += 1
                lemma_chapter[lemma][chapter_id][surface] += 1
                total_surface[surface] += 1
                raw_frequency[surface] += 1
            i += 1
        per_sentence_forms.append({"sentence_id": int(row["sentence_id"]), "lemma_counts": dict(forms)})

    variation_rows = []
    for lemma, forms in surface_by_lemma.items():
        if sum(forms.values()) < 2:
            continue
        canonical_count = forms.get(lemma, 0)
        variant_tokens = sum(forms.values()) - canonical_count
        variation_rows.append({"lemma": lemma, "total_tokens": sum(forms.values()),
                               "surface_form_count": len(forms), "variant_token_count": variant_tokens,
                               "variant_type_count": sum(form != lemma for form in forms),
                               "variant_forms": dict(sorted(forms.items(), key=lambda x: (-x[1], x[0]))),
                               "chapter_dispersion": sum(bool(x) for x in lemma_chapter[lemma].values()),
                               "counts_by_chapter": {str(cid): dict(sorted(counts.items())) for cid, counts in sorted(lemma_chapter[lemma].items())}})
    variation_rows.sort(key=lambda r: (-r["variant_token_count"], -r["surface_form_count"], r["lemma"]))

    # Heuristic derivational suggestions are kept separate from parser-backed inflection.
    lemmas = set(surface_by_lemma)
    derivational = {}
    for derived in lemmas:
        for suffix in DERIVATIONAL_SUFFIXES:
            if not derived.endswith(suffix) or len(derived) <= len(suffix) + 2:
                continue
            stem = derived[:-len(suffix)]
            possible_bases = {stem}
            if suffix in {"tion", "sion", "able", "ible", "al", "ity"}:
                possible_bases.add(stem + "e")
            for base in possible_bases:
                if base in lemmas and base != derived:
                    key = (base, derived, suffix)
                    derivational[key] = {"base_lemma": base, "derived_lemma_candidate": derived,
                                         "rule_suffix": suffix,
                                         "base_frequency": sum(surface_by_lemma[base].values()),
                                         "derived_frequency": sum(surface_by_lemma[derived].values()),
                                         "status": "heuristic_derivational_candidate_pending_manual_LLM_validation"}
    derivational_rows = sorted(derivational.values(), key=lambda r: (-(r["base_frequency"] + r["derived_frequency"]), r["base_lemma"], r["derived_lemma_candidate"]))
    mfw = [word for word, _ in raw_frequency.most_common(top_mfw)]
    mfw_lemmas = {lemma for lemma, forms in surface_by_lemma.items() if set(forms) & set(mfw)}
    return {"inflectional_and_surface_variation": variation_rows,
            "most_frequent_surface_words": [{"word": word, "count": count} for word, count in raw_frequency.most_common(top_mfw)],
            "MFW_variant_ranking": [row for row in variation_rows if row["lemma"] in mfw_lemmas],
            "derivational_relationship_candidates": derivational_rows,
            "per_sentence_lemma_counts": per_sentence_forms,
            "definitions": {"surface_variants": "SpaCy token forms grouped by spaCy lemma, with Saxon possessives retained when identified.",
                            "derivational_candidates": "Suffix heuristics only; e.g. play/player is a candidate if both lemmas occur. These are not accepted as true derivations without review.",
                            "variation_rank": "Sorted primarily by non-canonical surface-form token count, then number of forms."}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=Path("results/full_book/Full_Book_Research_Data.json"))
    parser.add_argument("--output", type=Path, default=Path("results/full_book/Extended_Literary_Analysis.json"))
    parser.add_argument("--model", default="en_core_web_sm")
    parser.add_argument("--aliases", type=Path, help="Optional JSON mapping canonical character names to alias lists")
    parser.add_argument("--top-mfw", type=int, default=50)
    parser.add_argument("--max-pairs-per-signature", type=int, default=100)
    args = parser.parse_args()
    data = load_data(args.input)
    features = data["computed_features"]
    sentences = sorted(features["sentence"], key=lambda r: int(r["sentence_id"]))
    nlp = spacy.load(args.model)
    docs = list(nlp.pipe((row.get("text", "") for row in sentences), batch_size=64))
    alias_lookup, alias_status = load_aliases(args.aliases)
    character_data = extract_character_mentions(sentences, docs, alias_lookup)
    phonetics = phonetic_profiles(features)
    permutations = permutation_candidates(sentences, args.max_pairs_per_signature)
    clause_data = clause_word_structure(sentences, docs, features["paragraph"], features["chapter"])
    morphology = morphology_analysis(sentences, docs, args.top_mfw)
    result = {
        "schema_version": 1,
        "analysis": "Supplementary character, orthographic sound-pattern, clause-word, word-order, and morphology evidence for manual LLM review.",
        "source_file": str(args.input),
        "scope": data.get("scope", {}),
        "method": {"LLM_calls": 0, "external_API_calls": 0,
                   "character_alias_status": alias_status,
                   "phonetic_method": "Vowel/consonant letter counts; phonemic pronunciation analysis is not claimed.",
                   "word_order_retrieval": "Exact normalized word multiset; punctuation and capitalization ignored.",
                   "morphology": "spaCy lemmas/morphology for surface variants; derivational pairs are heuristic candidates."},
        "character_mentions": character_data,
        "vowel_consonant_profiles": phonetics,
        "clause_word_natural_transformation_candidate": clause_data,
        "word_order_permutation_candidates": permutations,
        "lexical_variation_and_derivation": morphology,
        "manual_review_note": "The character-relationship and semantic-equivalence queues are ready for manual LLM review in ChatGPT; this script sends no text or data to a model.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    print(f"Sentence records: {len(sentences):,}; character candidates: {len(character_data['unique_name_candidates']):,}; "
          f"word-order permutation pairs: {permutations['total_candidate_pairs']:,}; derivational candidates: {len(morphology['derivational_relationship_candidates']):,}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
