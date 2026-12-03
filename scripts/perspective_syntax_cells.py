#!/usr/bin/env python3
"""Build syntax and pronoun-role 2-cell candidates from the consolidated bundle."""

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import spacy


def artifact_rows(bundle, filename):
    artifact = bundle.get("artifacts", {}).get(filename)
    if not artifact:
        raise SystemExit(f"Missing artifact in input bundle: {filename}")
    content = artifact.get("content")
    if not isinstance(content, list):
        raise SystemExit(f"{filename} does not contain row data")
    return content


def role_of(token):
    dep = token.dep_.lower()
    if dep in {"nsubj", "nsubjpass", "csubj", "csubjpass"}:
        return "subject"
    if dep in {"dobj", "obj"}:
        return "direct_object"
    if dep == "iobj":
        return "indirect_object"
    if dep in {"pobj", "obl"}:
        return "oblique_or_prepositional_object"
    if dep == "poss":
        return "possessor"
    if dep == "expl":
        return "expletive"
    return "other_or_unclassified"


def person_of(token):
    person = token.morph.get("Person")
    if person and person[0] in {"1", "2", "3"}:
        return {"1": "first", "2": "second", "3": "third"}[person[0]]

    lemma = token.lemma_.lower()
    first = {"i", "me", "my", "mine", "we", "us", "our", "ours"}
    second = {"you", "your", "yours"}
    third = {
        "he", "him", "his", "she", "her", "hers",
        "it", "its", "they", "them", "their", "theirs",
    }
    if lemma in first:
        return "first"
    if lemma in second:
        return "second"
    if lemma in third:
        return "third"
    return "unknown"


def token_counts(doc):
    return Counter(t.dep_.lower() for t in doc if not t.is_space)


def pronoun_counts(doc):
    result = Counter()
    for token in doc:
        if token.pos_ == "PRON":
            result[f"{person_of(token)}|{role_of(token)}"] += 1
    return result


def normalized(counter):
    total = sum(counter.values())
    if not total:
        return {}
    return {key: value / total for key, value in counter.items()}


def js_divergence(left, right):
    """Jensen-Shannon divergence in bits between two count vectors."""
    keys = set(left) | set(right)
    a_total, b_total = sum(left.values()), sum(right.values())
    if not a_total or not b_total:
        return None

    p = {key: left.get(key, 0) / a_total for key in keys}
    q = {key: right.get(key, 0) / b_total for key in keys}
    m = {key: (p[key] + q[key]) / 2 for key in keys}

    def kl(x):
        return sum(
            value * math.log2(value / m[key])
            for key, value in x.items()
            if value > 0
        )

    return (kl(p) + kl(q)) / 2


def as_json_counts(counter):
    return dict(sorted(counter.items()))


def make_cell(cell_id, description, direct, pooled):
    keys = set(direct) | set(pooled)
    differences = {
        key: direct.get(key, 0) - pooled.get(key, 0)
        for key in keys
        if direct.get(key, 0) != pooled.get(key, 0)
    }
    return {
        "id": cell_id,
        "status": "computed_candidate_2_cell",
        "meaning": description,
        "parallel_routes": [
            "parse each paragraph directly",
            "parse its sentences separately and pool the results",
        ],
        "holds": not differences,
        "direct": as_json_counts(direct),
        "pooled": as_json_counts(pooled),
        "differences": differences,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", help="Path to ALLILUYA_Complete_Research_Data.json")
    parser.add_argument("--output", default="dist/Perspective_Syntax_Cells.json")
    parser.add_argument("--model", default="en_core_web_sm")
    parser.add_argument("--window-sentences", type=int, default=5)
    args = parser.parse_args()

    bundle_path = Path(args.bundle)
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    sentence_rows = artifact_rows(bundle, "sentence_features.csv")
    paragraph_rows = artifact_rows(bundle, "paragraph_text.csv")

    sentence_rows.sort(
        key=lambda row: (int(row["paragraph_id"]), int(row["sentence_id"]))
    )
    paragraph_rows.sort(key=lambda row: int(row["paragraph_id"]))

    nlp = spacy.load(args.model)

    sentence_texts = [row["sentence"] for row in sentence_rows]
    paragraph_texts = [row["paragraph_text"] for row in paragraph_rows]
    sentence_docs = list(nlp.pipe(sentence_texts, batch_size=64))
    paragraph_docs = list(nlp.pipe(paragraph_texts, batch_size=32))

    pooled_syntax = Counter()
    direct_syntax = Counter()
    pooled_roles = Counter()
    direct_roles = Counter()
    pooled_person_roles = Counter()
    direct_person_roles = Counter()
    sentence_profiles = []

    for row, doc in zip(sentence_rows, sentence_docs):
        paragraph_id = int(row["paragraph_id"])
        syntax = token_counts(doc)
        roles = pronoun_counts(doc)

        pooled_syntax.update(syntax)
        pooled_roles.update({key.split("|", 1)[1]: value for key, value in roles.items()})
        pooled_person_roles.update(roles)

        sentence_profiles.append({
            "paragraph_id": paragraph_id,
            "sentence_id": int(row["sentence_id"]),
            "text": row["sentence"],
            "pronouns": roles,
            "syntax": syntax,
        })

    for doc in paragraph_docs:
        direct_syntax.update(token_counts(doc))
        roles = pronoun_counts(doc)
        direct_person_roles.update(roles)
        direct_roles.update({key.split("|", 1)[1]: value for key, value in roles.items()})

    cells = [
        make_cell(
            "alpha_dependency_relation_counts_paragraph_vs_sentence_pool",
            "Dependency-relation counts agree between paragraph parsing and pooled sentence parsing.",
            direct_syntax,
            pooled_syntax,
        ),
        make_cell(
            "alpha_pronoun_role_counts_paragraph_vs_sentence_pool",
            "Pronoun-role counts agree between paragraph parsing and pooled sentence parsing.",
            direct_roles,
            pooled_roles,
        ),
        make_cell(
            "alpha_pronoun_person_role_profile_paragraph_vs_sentence_pool",
            "Pronoun person-by-role counts agree between paragraph parsing and pooled sentence parsing.",
            direct_person_roles,
            pooled_person_roles,
        ),
    ]

    width = max(1, args.window_sentences)
    transitions = []
    for boundary in range(1, len(sentence_profiles)):
        before = sentence_profiles[max(0, boundary - width):boundary]
        after = sentence_profiles[boundary:min(len(sentence_profiles), boundary + width)]

        before_pronouns = Counter()
        after_pronouns = Counter()
        before_syntax = Counter()
        after_syntax = Counter()
        for item in before:
            before_pronouns.update(item["pronouns"])
            before_syntax.update(item["syntax"])
        for item in after:
            after_pronouns.update(item["pronouns"])
            after_syntax.update(item["syntax"])

        # Avoid ranking boundaries with almost no pronoun evidence.
        if sum(before_pronouns.values()) < 2 or sum(after_pronouns.values()) < 2:
            pronoun_shift = None
        else:
            pronoun_shift = js_divergence(before_pronouns, after_pronouns)

        syntax_shift = js_divergence(before_syntax, after_syntax)
        left = sentence_profiles[boundary - 1]
        right = sentence_profiles[boundary]

        transitions.append({
            "after_paragraph_id": right["paragraph_id"],
            "after_sentence_id": right["sentence_id"],
            "before_sentence": left["text"][:240],
            "after_sentence": right["text"][:240],
            "pronoun_person_role_js_divergence_bits": pronoun_shift,
            "syntax_dependency_js_divergence_bits": syntax_shift,
            "interpretation_status": "candidate_for_human_review",
        })

    pronoun_ranked = sorted(
        (item for item in transitions
         if item["pronoun_person_role_js_divergence_bits"] is not None),
        key=lambda item: item["pronoun_person_role_js_divergence_bits"],
        reverse=True,
    )[:50]
    syntax_ranked = sorted(
        transitions,
        key=lambda item: item["syntax_dependency_js_divergence_bits"] or 0,
        reverse=True,
    )[:50]

    output = {
        "schema_version": 1,
        "analysis": "Chapter-wide syntax and pronoun-pattern coherence candidates.",
        "source_bundle": str(bundle_path),
        "source_bundle_sha256": hashlib.sha256(bundle_path.read_bytes()).hexdigest(),
        "scope": {
            "paragraph_count": len(paragraph_rows),
            "sentence_count": len(sentence_rows),
            "window_sentences_each_side": width,
        },
        "parser": {
            "model": args.model,
            "pronoun_role_method": "spaCy dependency labels",
            "perspective_measure": (
                "Jensen-Shannon divergence of person-by-role pronoun counts "
                "in adjacent sentence windows"
            ),
            "limitations": [
                "A pronoun-pattern change is only a candidate perspective shift.",
                "The parser does not resolve pronoun referents or narrative focalization.",
                "Possessive determiners tagged as DET are not included in PRON counts.",
                "Parser-derived roles and transition candidates need human review.",
            ],
        },
        "two_cells": cells,
        "transition_candidates": {
            "pronoun_ranked": pronoun_ranked,
            "syntax_ranked": syntax_ranked,
        },
        "three_cell_scaffold": {
            "status": "pending_shared_benchmark_and_human_labels",
            "task": "rank candidate syntax or pronoun transitions for human review",
            "shared_scorecard_fields": [
                "held_out_human_agreement",
                "precision_at_k",
                "rank_stability_under_tokenization_changes",
                "reviewer_interpretability",
            ],
            "candidate_comparison": {
                "syntax_evaluation_witness": "pending",
                "pronoun_evaluation_witness": "pending",
                "required_boundary": (
                    "same text span, transition-review task, baseline, held-out split, "
                    "and scorecard"
                ),
            },
        },
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()