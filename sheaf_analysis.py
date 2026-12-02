import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")


def tokens(text):
    return [word.lower().replace("’", "'") for word in WORD_RE.findall(text or "")]


def summary(words):
    vocabulary = set(words)
    return {
        "word_count": len(words),
        "vocabulary_size": len(vocabulary),
        "type_token_ratio": len(vocabulary) / len(words) if words else 0.0,
    }


source_path = Path("results/Research_Data.json")
output_path = Path("results/Research_Data_Higher_Coherence.json")
bundle = json.loads(source_path.read_text(encoding="utf-8"))
datasets = bundle["run"]["source_datasets"]

paragraph_text = {
    int(row["paragraph_id"]): row["paragraph_text"]
    for row in datasets["paragraph_text"]
}
sentences = defaultdict(list)
for row in datasets["sentence_features"]:
    sentences[int(row["paragraph_id"])].append(row)

paragraphs = []
sentence_word_total = 0
paragraph_word_total = 0
paragraph_token_mismatches = []

for paragraph_id in sorted(paragraph_text):
    direct_tokens = tokens(paragraph_text[paragraph_id])
    sentence_rows = sorted(sentences[paragraph_id], key=lambda row: int(row["sentence_id"]))
    sentence_tokens = [
        token
        for row in sentence_rows
        for token in tokens(row["sentence"])
    ]

    direct = summary(direct_tokens)
    glued = summary(sentence_tokens)
    matches = direct_tokens == sentence_tokens

    if not matches:
        paragraph_token_mismatches.append({
            "paragraph_id": paragraph_id,
            "paragraph_direct": direct,
            "sentences_glued": glued,
        })

    paragraphs.append({
        "paragraph_id": paragraph_id,
        "sentence_count": len(sentence_rows),
        "sentence_tokens_glue_to_paragraph": matches,
        "paragraph_direct": direct,
        "sentences_glued": glued,
    })
    paragraph_word_total += direct["word_count"]
    sentence_word_total += glued["word_count"]

chapter_text = "\n".join(paragraph_text[pid] for pid in sorted(paragraph_text))
chapter_direct_tokens = tokens(chapter_text)
paragraph_glued_tokens = [
    token
    for pid in sorted(paragraph_text)
    for token in tokens(paragraph_text[pid])
]
sentence_glued_tokens = [
    token
    for pid in sorted(paragraph_text)
    for row in sorted(sentences[pid], key=lambda row: int(row["sentence_id"]))
    for token in tokens(row["sentence"])
]

report = {
    "schema_version": 1,
    "analysis": "Empirical sheaf checks for token annotations across sentence, paragraph, and chapter spans.",
    "source_file": str(source_path),
    "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
    "tokenizer": "Repository-compatible WORD_RE, lowercased, curly apostrophes normalized.",
    "checks": {
        "paragraph_count": len(paragraph_text),
        "sentence_count": len(datasets["sentence_features"]),
        "paragraphs_with_sentence_token_mismatch": len(paragraph_token_mismatches),
        "paragraph_word_count_sum": paragraph_word_total,
        "sentence_word_count_sum": sentence_word_total,
        "sentence_to_paragraph_word_counts_glue": paragraph_word_total == sentence_word_total,
        "chapter_direct": summary(chapter_direct_tokens),
        "chapter_from_paragraphs": summary(paragraph_glued_tokens),
        "chapter_from_sentences": summary(sentence_glued_tokens),
        "paragraphs_glue_to_chapter_tokens": paragraph_glued_tokens == chapter_direct_tokens,
        "sentences_glue_to_chapter_tokens": sentence_glued_tokens == chapter_direct_tokens,
    },
    "paragraph_mismatch_examples": paragraph_token_mismatches[:10],
    "paragraph_results": paragraphs,
}

output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(json.dumps(report["checks"], ensure_ascii=False, indent=2))
print(f"Created {output_path}")
