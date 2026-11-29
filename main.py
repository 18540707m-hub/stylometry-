
from pathlib import Path
import re
import csv
import math
from collections import Counter

import spacy


# ============================================================
# 1. PROJECT AND SOURCE FILE
# ============================================================

ROOT = Path(__file__).resolve().parent

possible_files = [
    ROOT / "data" / "ulysses" / "chapter_01.txt",
    ROOT / "ulysses.txt",
    ROOT / "untitled.txt"
]

source = next((p for p in possible_files if p.exists()), None)

if source is None:
    raise FileNotFoundError(
        "Joyce chapter not found. Expected chapter_01.txt "
        "in data/ulysses/, ulysses.txt, or untitled.txt."
    )

text = source.read_text(encoding="utf-8-sig")

if not text.strip():
    raise ValueError("The source text is empty.")

# Load the English linguistic model.
try:
    nlp = spacy.load("en_core_web_sm")
except OSError as exc:
    raise RuntimeError(
        "The spaCy English model is missing. "
        "Add this GitHub Actions step before running main.py: "
        "python -m spacy download en_core_web_sm"
    ) from exc

# Create results directory.
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)


# ============================================================
# 2. GENERAL HELPERS
# ============================================================

def save_csv(filename, headers, rows):
    """Save a list of dictionaries as a CSV file."""
    with open(RESULTS / filename, "w",
              newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=headers,
            extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)


def lexical_tokens(value):
    """Extract words while retaining apostrophes."""
    return re.findall(
        r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+(?:['’][A-Za-zÀ-ÖØ-öø-ÿ0-9]+)*",
        value.lower()
    )


def entropy(tokens):
    """Calculate Shannon lexical entropy."""
    if not tokens:
        return 0.0

    counts = Counter(tokens)
    total = len(tokens)

    return -sum(
        (count / total) * math.log2(count / total)
        for count in counts.values()
    )


def type_token_ratio(tokens):
    if not tokens:
        return 0.0
    return len(set(tokens)) / len(tokens)


def mtld(tokens, threshold=0.72):
    """Calculate a basic Measure of Textual Lexical Diversity."""
    if not tokens:
        return 0.0

    def calculate_direction(sequence):
        factors = 0
        types = set()
        token_count = 0

        for word in sequence:
            token_count += 1
            types.add(word)

            if token_count and len(types) / token_count <= threshold:
                factors += 1
                types = set()
                token_count = 0

        if token_count:
            current_ttr = len(types) / token_count
            if current_ttr != 1:
                factors += (1 - current_ttr) / (1 - threshold)

        return factors

    forward = calculate_direction(tokens)
    backward = calculate_direction(list(reversed(tokens)))
    factors = (forward + backward) / 2

    return len(tokens) / factors if factors else float(len(tokens))


def hdd(tokens, sample_size=42):
    """Calculate an approximation of HD-D lexical diversity."""
    total = len(tokens)

    if total == 0:
        return 0.0

    sample_size = min(sample_size, total)
    counts = Counter(tokens)

    expected_types = 0.0

    for frequency in counts.values():
        if total - frequency < sample_size:
            probability = 1.0
        else:
            probability = 1.0 - (
                math.comb(total - frequency, sample_size)
                / math.comb(total, sample_size)
            )

        expected_types += probability

    return expected_types / sample_size


def average(values):
    return sum(values) / len(values) if values else 0.0


def safe_number(value):
    """Make numeric values suitable for CSV output."""
    if isinstance(value, float):
        return round(value, 5)
    return value


# ============================================================
# 3. PARAGRAPH AND SENTENCE PROCESSING
# ============================================================

# Blank lines define paragraph boundaries.
paragraph_texts = [
    p.strip()
    for p in re.split(r"\n\s*\n", text)
    if p.strip()
]

if not paragraph_texts:
    paragraph_texts = [text.strip()]

all_words = lexical_tokens(text)
all_frequencies = Counter(all_words)

paragraph_rows = []
sentence_rows = []
syntactic_rows = []
clause_rows = []
phrase_rows = []

all_pos = Counter()
function_word_counts = Counter()

# Common English function words.
function_words = set("""
a an the and or but if because although while
of in on at by for from with about into through
to as than that which who whom whose what when
where why how
I me my mine we us our ours you your yours
he him his she her hers it its they them their theirs
am is are was were be been being
do does did have has had
can could may might must shall should will would
not no nor so yet
""".split())

# spaCy dependency labels used as indicators of subordinate clauses.
subordinate_labels = {
    "advcl", "ccomp", "xcomp", "relcl",
    "acl", "csubj", "csubjpass"
}

sentence_number = 0

for paragraph_number, paragraph in enumerate(paragraph_texts, start=1):

    doc = nlp(paragraph)

    paragraph_words = lexical_tokens(paragraph)
    paragraph_sentences = list(doc.sents)

    paragraph_sentence_lengths = []
    paragraph_subordinate_counts = []
    paragraph_dependency_distances = []
    paragraph_pos = Counter()

    for sent in paragraph_sentences:
        sentence_number += 1

        sent_text = sent.text.strip()
        sent_words = lexical_tokens(sent_text)

        if not sent_words:
            continue

        paragraph_sentence_lengths.append(len(sent_words))

        tokens = [
            token for token in sent
            if not token.is_space and not token.is_punct
        ]

        # ----------------------------------------------------
        # PARTS OF SPEECH
        # ----------------------------------------------------

        pos_counts = Counter(
            token.pos_ for token in tokens
            if token.pos_
        )

        all_pos.update(pos_counts)
        paragraph_pos.update(pos_counts)

        for token in tokens:
            if token.lower_ in function_words:
                function_word_counts[token.lower_] += 1

        # ----------------------------------------------------
        # CLAUSE ANALYSIS
        # ----------------------------------------------------

        subordinate_tokens = [
            token for token in tokens
            if token.dep_ in subordinate_labels
        ]

        finite_verbs = [
            token for token in tokens
            if token.pos_ in {"VERB", "AUX"}
            and "Fin" in token.morph.get("VerbForm")
        ]

        main_clause_roots = [
            token for token in tokens
            if token.dep_ == "ROOT"
        ]

        subordinate_counts = len(subordinate_tokens)
        paragraph_subordinate_counts.append(subordinate_counts)

        clause_rows.append({
            "paragraph_id": paragraph_number,
            "sentence_id": sentence_number,
            "sentence": sent_text,
            "main_clause_roots": "; ".join(
                token.text for token in main_clause_roots
            ),
            "subordinate_clause_indicators": "; ".join(
                token.text for token in subordinate_tokens
            ),
            "subordinate_clause_count": subordinate_counts,
            "finite_verb_count": len(finite_verbs),
            "verb_count": sum(
                token.pos_ == "VERB" for token in tokens
            ),
            "auxiliary_count": sum(
                token.pos_ == "AUX" for token in tokens
            )
        })

        # ----------------------------------------------------
        # SYNTACTIC COMPLEXITY
        # ----------------------------------------------------

        dependency_distances = [
            abs(token.i - token.head.i)
            for token in tokens
            if token.dep_ != "ROOT"
        ]

        mean_dependency_distance = average(dependency_distances)

        paragraph_dependency_distances.extend(
            dependency_distances
        )

        tree_depths = [
            len(list(token.ancestors))
            for token in tokens
        ]

        maximum_tree_depth = max(tree_depths, default=0)

        syntactic_rows.append({
            "paragraph_id": paragraph_number,
            "sentence_id": sentence_number,
            "word_count": len(sent_words),
            "token_count": len(tokens),
            "pos_categories": len(pos_counts),
            "subordinate_clause_count": subordinate_counts,
            "finite_verb_count": len(finite_verbs),
            "mean_dependency_distance": safe_number(
                mean_dependency_distance
            ),
            "maximum_tree_depth": maximum_tree_depth,
            "verb_count": sum(
                token.pos_ == "VERB" for token in tokens
            ),
            "noun_count": sum(
                token.pos_ == "NOUN" for token in tokens
            ),
            "adjective_count": sum(
                token.pos_ == "ADJ" for token in tokens
            ),
            "adverb_count": sum(
                token.pos_ == "ADV" for token in tokens
            )
        })

        # ----------------------------------------------------
        # PHRASE ANALYSIS
        # ----------------------------------------------------

        try:
            for chunk in sent.noun_chunks:
                phrase_rows.append({
                    "paragraph_id": paragraph_number,
                    "sentence_id": sentence_number,
                    "phrase_type": "noun_phrase",
                    "phrase": chunk.text,
                    "word_count": len(lexical_tokens(chunk.text)),
                    "root": chunk.root.text,
                    "root_pos": chunk.root.pos_
                })
        except (ValueError, NotImplementedError):
            pass

        # Prepositional phrase indicators.
        for token in tokens:
            if token.dep_ == "prep":
                phrase_tokens = list(token.subtree)
                phrase_text = " ".join(
                    item.text for item in phrase_tokens
                )

                phrase_rows.append({
                    "paragraph_id": paragraph_number,
                    "sentence_id": sentence_number,
                    "phrase_type": "prepositional_phrase",
                    "phrase": phrase_text,
                    "word_count": len(lexical_tokens(phrase_text)),
                    "root": token.text,
                    "root_pos": token.pos_
                })

        # ----------------------------------------------------
        # SENTENCE FEATURES
        # ----------------------------------------------------

        sentence_rows.append({
            "paragraph_id": paragraph_number,
            "sentence_id": sentence_number,
            "sentence": sent_text,
            "word_count": len(sent_words),
            "unique_words": len(set(sent_words)),
            "type_token_ratio": safe_number(
                type_token_ratio(sent_words)
            ),
            "lexical_entropy": safe_number(
                entropy(sent_words)
            ),
            "average_word_length": safe_number(
                average([len(w) for w in sent_words])
            ),
            "pos_categories": len(pos_counts),
            "subordinate_clause_count": subordinate_counts,
            "finite_verb_count": len(finite_verbs)
        })

    # --------------------------------------------------------
    # PARAGRAPH FEATURES
    # --------------------------------------------------------

    paragraph_rows.append({
        "paragraph_id": paragraph_number,
        "character_count": len(paragraph),
        "word_count": len(paragraph_words),
        "unique_words": len(set(paragraph_words)),
        "sentence_count": len(paragraph_sentences),
        "type_token_ratio": safe_number(
            type_token_ratio(paragraph_words)
        ),
        "mtld": safe_number(mtld(paragraph_words)),
        "hdd": safe_number(hdd(paragraph_words)),
        "lexical_entropy": safe_number(
            entropy(paragraph_words)
        ),
        "average_word_length": safe_number(
            average([len(w) for w in paragraph_words])
        ),
        "average_sentence_length": safe_number(
            average(paragraph_sentence_lengths)
        ),
        "subordinate_clause_count": sum(
            paragraph_subordinate_counts
        ),
        "average_dependency_distance": safe_number(
            average(paragraph_dependency_distances)
        ),
        "noun_count": paragraph_pos["NOUN"],
        "verb_count": paragraph_pos["VERB"],
        "adjective_count": paragraph_pos["ADJ"],
        "adverb_count": paragraph_pos["ADV"]
    })


# ============================================================
# 4. CHAPTER-LEVEL FEATURES
# ============================================================

word_count = len(all_words)
unique_words = len(set(all_words))
character_count = len(text)
sentence_count = len(sentence_rows)
paragraph_count = len(paragraph_rows)

word_lengths = [len(word) for word in all_words]

basic_features = {
    "source_file": source.name,
    "character_count": character_count,
    "word_count": word_count,
    "unique_words": unique_words,
    "sentence_count": sentence_count,
    "paragraph_count": paragraph_count,
    "type_token_ratio": safe_number(
        type_token_ratio(all_words)
    ),
    "mtld": safe_number(mtld(all_words)),
    "hdd": safe_number(hdd(all_words)),
    "average_word_length": safe_number(
        average(word_lengths)
    ),
    "average_sentence_length": safe_number(
        word_count / sentence_count if sentence_count else 0
    ),
    "lexical_entropy": safe_number(entropy(all_words))
}

save_csv(
    "basic_features.csv",
    list(basic_features.keys()),
    [basic_features]
)


# ============================================================
# 5. COMPLETE WORD FREQUENCIES
# ============================================================

word_frequency_rows = [
    {
        "word": word,
        "frequency": count,
        "relative_frequency": safe_number(count / word_count),
        "percentage": safe_number(100 * count / word_count)
    }
    for word, count in all_frequencies.most_common()
]

save_csv(
    "word_frequencies.csv",
    [
        "word", "frequency",
        "relative_frequency", "percentage"
    ],
    word_frequency_rows
)


# ============================================================
# 6. POS DISTRIBUTION
# ============================================================

total_pos = sum(all_pos.values())

pos_rows = [
    {
        "part_of_speech": pos,
        "count": count,
        "percentage": safe_number(
            100 * count / total_pos
        ) if total_pos else 0
    }
    for pos, count in all_pos.most_common()
]

save_csv(
    "pos_analysis.csv",
    ["part_of_speech", "count", "percentage"],
    pos_rows
)


# ============================================================
# 7. FUNCTION WORD DISTRIBUTION
# ============================================================

function_rows = [
    {
        "word": word,
        "frequency": count,
        "percentage_of_all_words": safe_number(
            100 * count / word_count
        ) if word_count else 0
    }
    for word, count in function_word_counts.most_common()
]

save_csv(
    "function_words.csv",
    ["word", "frequency", "percentage_of_all_words"],
    function_rows
)


# ============================================================
# 8. REPETITION AND N-GRAM ANALYSIS
# ============================================================

ngram_counts = Counter()

for paragraph in paragraph_texts:
    tokens = lexical_tokens(paragraph)

    for n in range(2, 6):
        for i in range(len(tokens) - n + 1):
            ngram = tuple(tokens[i:i + n])
            ngram_counts[ngram] += 1

repetition_rows = [
    {
        "ngram": " ".join(ngram),
        "ngram_length": len(ngram),
        "frequency": count
    }
    for ngram, count in ngram_counts.most_common()
    if count >= 2
]

save_csv(
    "repetition_analysis.csv",
    ["ngram", "ngram_length", "frequency"],
    repetition_rows
)


# ============================================================
# 9. PARAGRAPH ANOMALIES
# ============================================================

anomaly_metrics = [
    "average_sentence_length",
    "type_token_ratio",
    "lexical_entropy",
    "subordinate_clause_count",
    "average_dependency_distance"
]

anomaly_rows = []

for metric in anomaly_metrics:
    values = [
        float(row[metric])
        for row in paragraph_rows
    ]

    if len(values) < 2:
        continue

    mean_value = average(values)

    variance = average([
        (value - mean_value) ** 2
        for value in values
    ])

    std_dev = math.sqrt(variance)

    if std_dev == 0:
        continue

    for row in paragraph_rows:
        value = float(row[metric])
        z_score = (value - mean_value) / std_dev

        if abs(z_score) >= 2:
            anomaly_rows.append({
                "paragraph_id": row["paragraph_id"],
                "metric": metric,
                "value": safe_number(value),
                "chapter_mean": safe_number(mean_value),
                "z_score": safe_number(z_score)
            })

save_csv(
    "passage_anomalies.csv",
    [
        "paragraph_id",
        "metric",
        "value",
        "chapter_mean",
        "z_score"
    ],
    anomaly_rows
)


# ============================================================
# 10. SAVE PARAGRAPH, SENTENCE, CLAUSE, PHRASE AND SYNTAX DATA
# ============================================================

save_csv(
    "paragraph_features.csv",
    list(paragraph_rows[0].keys()) if paragraph_rows else [],
    paragraph_rows
)

save_csv(
    "sentence_features.csv",
    list(sentence_rows[0].keys()) if sentence_rows else [],
    sentence_rows
)

save_csv(
    "clause_analysis.csv",
    [
        "paragraph_id",
        "sentence_id",
        "sentence",
        "main_clause_roots",
        "subordinate_clause_indicators",
        "subordinate_clause_count",
        "finite_verb_count",
        "verb_count",
        "auxiliary_count"
    ],
    clause_rows
)

save_csv(
    "syntactic_features.csv",
    list(syntactic_rows[0].keys()) if syntactic_rows else [],
    syntactic_rows
)

save_csv(
    "phrase_analysis.csv",
    [
        "paragraph_id",
        "sentence_id",
        "phrase_type",
        "phrase",
        "word_count",
        "root",
        "root_pos"
    ],
    phrase_rows
)


# ============================================================
# 11. HUMAN-READABLE REPORT
# ============================================================

report = [
    "STYLOMETRY 2.0 — ANALYSIS REPORT",
    "=" * 45,
    "",
    f"Source file: {source.name}",
    f"Characters: {character_count}",
    f"Words: {word_count}",
    f"Unique words: {unique_words}",
    f"Paragraphs: {paragraph_count}",
    f"Sentences: {sentence_count}",
    "",
    "LEXICAL FEATURES",
    "-" * 30,
    f"Type-token ratio: {basic_features['type_token_ratio']}",
    f"MTLD: {basic_features['mtld']}",
    f"HD-D: {basic_features['hdd']}",
    f"Lexical entropy: {basic_features['lexical_entropy']}",
    f"Average word length: {basic_features['average_word_length']}",
    f"Average sentence length: {basic_features['average_sentence_length']}",
    "",
    "SYNTACTIC FEATURES",
    "-" * 30,
    f"POS categories detected: {len(all_pos)}",
    f"Noun phrases extracted: {sum(1 for r in phrase_rows if r['phrase_type'] == 'noun_phrase')}",
    f"Prepositional phrases extracted: {sum(1 for r in phrase_rows if r['phrase_ty