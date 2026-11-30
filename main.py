
from pathlib import Path
import re
import math
from collections import Counter

import spacy
import pandas as pd
from bs4 import BeautifulSoup


# ============================================================
# 1. INPUT AND SETTINGS
# ============================================================

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "james-joyce_ulysses (1).html"
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

TOP_MFW = 20

if not HTML.exists():
    raise FileNotFoundError(f"HTML file not found: {HTML}")

soup = BeautifulSoup(
    HTML.read_text(encoding="utf-8-sig"), "lxml"
)

for tag in soup(["script", "style", "nav", "footer"]):
    tag.decompose()


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


paragraphs = [
    clean(p.get_text(" ", strip=True))
    for p in soup.find_all("p")
    if clean(p.get_text(" ", strip=True))
]

if not paragraphs:
    raise ValueError("No paragraphs found in HTML.")
print("\nPARAGRAPH SEGMENTATION CHECK")
print("============================")

print("Total paragraphs:", len(paragraphs))

for i, p in enumerate(paragraphs[:15], 1):
    print(f"\nPARAGRAPH {i}")
    print("Words:", len(words(p)) if 'words' in globals() else len(p.split()))
    print("Beginning:", p[:150])
    print("Ending:", p[-100:])

# ============================================================
# 2. EXTRACT ONLY THE TARGET CHAPTER
# ============================================================

START_MARKER = clean(
    "Stately, plump Buck Mulligan came from the stairhead, "
    "bearing a bowl of lather on which a mirror and a razor lay "
    "crossed."
)

END_MARKER = clean(
    "He turned his face over a shoulder, rere regardant. "
    "Moving through the air high spars of a threemaster, her "
    "sails brailed up on the crosstrees, homing, upstream, "
    "silently moving, a silent ship."
)


def find_marker(paragraph, marker):
    return re.search(
        re.escape(marker),
        paragraph,
        flags=re.IGNORECASE
    )


start_index = None
start_match = None

for i, paragraph in enumerate(paragraphs):
    match = find_marker(paragraph, START_MARKER)

    if match:
        start_index = i
        start_match = match
        break

if start_index is None:
    raise ValueError(
        "Chapter opening passage not found. "
        "Check the opening quotation against the HTML."
    )


end_index = None
end_match = None

for i in range(start_index, len(paragraphs)):
    match = find_marker(paragraphs[i], END_MARKER)

    if match:
        end_index = i
        end_match = match
        break

if end_index is None:
    raise ValueError(
        "Chapter ending passage not found. "
        "Check the ending quotation against the HTML."
    )

if end_index < start_index:
    raise ValueError("Chapter boundaries are in the wrong order.")

# Keep only the text between the exact boundaries.
# The opening sentence and complete ending sentence are included.

if start_index == end_index:

    paragraphs = [
        paragraphs[start_index][
            start_match.start():end_match.end()
        ]
    ]

else:

    selected_paragraphs = []

    selected_paragraphs.append(
        paragraphs[start_index][start_match.start():]
    )

    selected_paragraphs.extend(
        paragraphs[start_index + 1:end_index]
    )

    selected_paragraphs.append(
        paragraphs[end_index][:end_match.end()]
    )

    paragraphs = [
        p for p in selected_paragraphs if p.strip()
    ]

if not paragraphs:
    raise ValueError("Chapter extraction produced no paragraphs.")

text = "\n\n".join(paragraphs)

print("Chapter paragraphs extracted:", len(paragraphs))
print("Chapter characters extracted:", len(text))
print("Opening boundary:", paragraphs[0][:150])
print("Ending boundary:", paragraphs[-1][-150:])


# ============================================================
# 3. NLP MODEL
# ============================================================

nlp = spacy.load("en_core_web_sm")
nlp.max_length = 5_000_000


# ============================================================
# 4. HELPERS
# ============================================================

def words(s):
    return re.findall(
        r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+(?:['’][A-Za-zÀ-ÖØ-öø-ÿ0-9]+)*",
        s.lower()
    )


def avg(values):
    return sum(values) / len(values) if values else 0


def entropy(tokens):
    if not tokens:
        return 0

    counts = Counter(tokens)
    n = len(tokens)

    return -sum(
        (c/n) * math.log2(c/n)
        for c in counts.values()
    )


def ttr(tokens):
    return len(set(tokens)) / len(tokens) if tokens else 0


def mtld(tokens, threshold=0.72):
    if not tokens:
        return 0

    def direction(seq):
        factors = 0
        types = set()
        count = 0

        for word in seq:
            count += 1
            types.add(word)

            if len(types) / count <= threshold:
                factors += 1
                types, count = set(), 0

        if count and len(types) / count != 1:
            factors += (
                1 - len(types) / count
            ) / (1 - threshold)

        return factors

    factors = (
        direction(tokens) + direction(tokens[::-1])
    ) / 2

    return len(tokens) / factors if factors else len(tokens)


def hdd(tokens, sample=42):
    n = len(tokens)

    if not n:
        return 0

    sample = min(sample, n)
    counts = Counter(tokens)
    expected = 0

    for f in counts.values():
        if n - f < sample:
            probability = 1
        else:
            probability = 1 - (
                math.comb(n-f, sample) /
                math.comb(n, sample)
            )

        expected += probability

    return expected / sample


def export(name, rows):
    pd.DataFrame(rows).to_csv(
        RESULTS / name,
        index=False,
        encoding="utf-8-sig"
    )


# ============================================================
# 5. LINGUISTIC CATEGORIES
# ============================================================

function_words = set("""
a an the and or but if because although while of in on at
by for from with about into through to as than that which
who whom whose what when where why how i me my we us our
you your he him his she her it its they them their am is
are was were be been being do does did have has had can
could may might must shall should will would not no nor so yet
""".split())


subordinate_labels = {
    "advcl", "ccomp", "xcomp", "relcl",
    "acl", "csubj", "csubjpass"
}


# ============================================================
# 6. DATA STORAGE
# ============================================================

all_words = []
frequencies = Counter()
pos_totals = Counter()
function_counts = Counter()

paragraph_data = []
paragraph_text_data = []
sentence_data = []
clause_data = []
syntax_data = []
phrase_data = []

paragraph_mfw = []
paragraph_word_frequencies = []

sentence_id = 0


# ============================================================
# 7. PARAGRAPH-BY-PARAGRAPH ANALYSIS
# ============================================================

for paragraph_id, paragraph in enumerate(paragraphs, 1):

    print(
        f"Analyzing paragraph {paragraph_id}/{len(paragraphs)}"
    )

    tokens = words(paragraph)

    all_words.extend(tokens)
    frequencies.update(tokens)

    # --------------------------------------------------------
    # 7A. PARAGRAPH TEXT AUDIT
    # --------------------------------------------------------

    paragraph_text_data.append({
        "paragraph_id": paragraph_id,
        "character_count": len(paragraph),
        "word_count": len(tokens),
        "paragraph_text": paragraph
    })

    # --------------------------------------------------------
    # 7B. PARAGRAPH WORD FREQUENCIES
    # --------------------------------------------------------

    word_counts = Counter(tokens)
    paragraph_total = len(tokens)

    for word, count in word_counts.items():

        paragraph_word_frequencies.append({
            "paragraph_id": paragraph_id,
            "word": word,
            "frequency": count,
            "relative_frequency": (
                count / paragraph_total if paragraph_total else 0
            )
        })

    for rank, (word, count) in enumerate(
        word_counts.most_common(TOP_MFW), 1
    ):

        paragraph_mfw.append({
            "paragraph_id": paragraph_id,
            "rank": rank,
            "word": word,
            "frequency": count,
            "relative_frequency": (
                count / paragraph_total if paragraph_total else 0
            )
        })

    # --------------------------------------------------------
    # 7C. PARAGRAPH NLP ANALYSIS
    # --------------------------------------------------------

    doc = nlp(paragraph)
    sentences = list(doc.sents)

    sentence_lengths = []
    subordinate_total = 0
    paragraph_dependency_distances = []
    paragraph_pos = Counter()

    for sentence in sentences:

        sw = words(sentence.text)

        if not sw:
            continue

        sentence_id += 1
        sentence_lengths.append(len(sw))

        parsed = [
            t for t in sentence
            if not t.is_space and not t.is_punct
        ]

        pos = Counter(
            t.pos_ for t in parsed if t.pos_
        )

        pos_totals.update(pos)
        paragraph_pos.update(pos)

        for token in parsed:
            if token.lower_ in function_words:
                function_counts[token.lower_] += 1

        subordinate = [
            t for t in parsed
            if t.dep_ in subordinate_labels
        ]

        finite = [
            t for t in parsed
            if t.pos_ in {"VERB", "AUX"}
            and "Fin" in t.morph.get("VerbForm")
        ]

        subordinate_total += len(subordinate)

        # Clause indicators
        clause_data.append({
            "paragraph_id": paragraph_id,
            "sentence_id": sentence_id,
            "sentence": sentence.text,
            "subordinate_indicators": "; ".join(
                t.text for t in subordinate
            ),
            "subordinate_count": len(subordinate),
            "finite_verbs": len(finite),
            "verb_count": sum(
                t.pos_ == "VERB" for t in parsed
            ),
            "auxiliary_count": sum(
                t.pos_ == "AUX" for t in parsed
            )
        })

        # Dependency distances
        distances = [
            abs(t.i - t.head.i)
            for t in parsed
            if t.dep_ != "ROOT"
        ]

        paragraph_dependency_distances.extend(distances)

        # Syntactic features
        syntax_data.append({
            "paragraph_id": paragraph_id,
            "sentence_id": sentence_id,
            "word_count": len(sw),
            "pos_categories": len(pos),
            "subordinate_count": len(subordinate),
            "finite_verbs": len(finite),
            "mean_dependency_distance": avg(distances),
            "maximum_tree_depth": max(
                (len(list(t.ancestors)) for t in parsed),
                default=0
            ),
            "noun_count": pos["NOUN"],
            "verb_count": pos["VERB"],
            "adjective_count": pos["ADJ"],
            "adverb_count": pos["ADV"]
        })

        # Noun phrases
        try:
            for chunk in sentence.noun_chunks:
                phrase_data.append({
                    "paragraph_id": paragraph_id,
                    "sentence_id": sentence_id,
                    "type": "noun_phrase",
                    "phrase": chunk.text,
                    "word_count": len(words(chunk.text))
                })
        except (ValueError, NotImplementedError):
            pass

        # Prepositional phrases
        for token in parsed:
            if token.dep_ == "prep":

                phrase = " ".join(
                    t.text for t in token.subtree
                )

                phrase_data.append({
                    "paragraph_id": paragraph_id,
                    "sentence_id": sentence_id,
                    "type": "prepositional_phrase",
                    "phrase": phrase,
                    "word_count": len(words(phrase))
                })

        # Sentence features
        sentence_data.append({
            "paragraph_id": paragraph_id,
            "sentence_id": sentence_id,
            "sentence": sentence.text,
            "word_count": len(sw),
            "unique_words": len(set(sw)),
            "type_token_ratio": ttr(sw),
            "entropy": entropy(sw),
            "average_word_length": avg(
                [len(w) for w in sw]
            ),
            "subordinate_count": len(subordinate),
            "finite_verbs": len(finite)
        })

    # --------------------------------------------------------
    # 7D. PARAGRAPH FEATURES
    # --------------------------------------------------------

    paragraph_data.append({
        "paragraph_id": paragraph_id,
        "character_count": len(paragraph),
        "word_count": len(tokens),
        "unique_words": len(set(tokens)),
        "sentence_count": len(sentence_lengths),
        "type_token_ratio": ttr(tokens),
        "mtld": mtld(tokens),
        "hdd": hdd(tokens),
        "entropy": entropy(tokens),
        "average_word_length": avg(
            [len(w) for w in tokens]
        ),
        "average_sentence_length": avg(sentence_lengths),
        "sentence_length_stddev": (
            pd.Series(sentence_lengths).std(ddof=0)
            if sentence_lengths else 0
        ),
        "subordinate_count": subordinate_total,
        "average_dependency_distance": avg(
            paragraph_dependency_distances
        ),
        "noun_count": paragraph_pos["NOUN"],
        "verb_count": paragraph_pos["VERB"],
        "adjective_count": paragraph_pos["ADJ"],
        "adverb_count": paragraph_pos["ADV"]
    })


# ============================================================
# 8. CHAPTER STATISTICS
# ============================================================

total_words = len(all_words)

basic = [{
    "source": HTML.name,
    "characters": len(text),
    "words": total_words,
    "unique_words": len(set(all_words)),
    "paragraphs": len(paragraphs),
    "sentences": len(sentence_data),
    "type_token_ratio": ttr(all_words),
    "mtld": mtld(all_words),
    "hdd": hdd(all_words),
    "entropy": entropy(all_words),
    "average_word_length": avg(
        [len(w) for w in all_words]
    ),
    "average_sentence_length": (
        total_words / len(sentence_data)
        if sentence_data else 0
    )
}]


# ============================================================
# 9. EXPORT MAIN DATASETS
# ============================================================

export("basic_features.csv", basic)
export("paragraph_features.csv", paragraph_data)
export("paragraph_text.csv", paragraph_text_data)
export("sentence_features.csv", sentence_data)
export("clause_analysis.csv", clause_data)
export("syntactic_features.csv", syntax_data)
export("phrase_analysis.csv", phrase_data)

export("paragraph_mfw.csv", paragraph_mfw)

export(
    "paragraph_word_frequencies.csv",
    paragraph_word_frequencies
)


# ============================================================
# 10. CHAPTER WORD FREQUENCIES AND POS
# ============================================================

export("word_frequencies.csv", [
    {
        "word": w,
        "frequency": c,
        "relative_frequency": (
            c / total_words if total_words else 0
        )
    }
    for w, c in frequencies.most_common()
])

export("pos_analysis.csv", [
    {
        "part_of_speech": p,
        "count": c
    }
    for p, c in pos_totals.most_common()
])

export("function_words.csv", [
    {
        "word": w,
        "frequency": c
    }
    for w, c in function_counts.most_common()
])


# ============================================================
# 11. REPETITION: 2- TO 5-WORD SEQUENCES
# ============================================================

ngrams = Counter()

for paragraph in paragraphs:

    tokens = words(paragraph)

    for n in range(2, 6):

        ngrams.update(
            tuple(tokens[i:i+n])
            for i in range(len(tokens)-n+1)
        )

export("repetition_analysis.csv", [
    {
        "ngram": " ".join(g),
        "length": len(g),
        "frequency": c
    }
    for g, c in ngrams.most_common()
    if c >= 2
])


# ============================================================
# 12. PARAGRAPH SEQUENTIAL ANALYSIS
# ============================================================

sequential = []

for i in range(1, len(paragraph_data)):

    previous = paragraph_data[i-1]
    current = paragraph_data[i]

    a = set(words(paragraphs[i-1]))
    b = set(words(paragraphs[i]))

    union = a | b

    sequential.append({
        "previous_paragraph": i,
        "paragraph_id": i+1,
        "word_count_change": (
            current["word_count"] - previous["word_count"]
        ),
        "ttr_change": (
            current["type_token_ratio"] -
            previous["type_token_ratio"]
        ),
        "entropy_change": (
            current["entropy"] - previous["entropy"]
        ),
        "vocabulary_similarity": (
            len(a & b) / len(union) if union else 0
        )
    })

export("paragraph_sequential_analysis.csv", sequential)


# ============================================================
# 13. PARAGRAPH ANOMALIES
# ============================================================

anomalies = []

for metric in [
    "average_sentence_length",
    "type_token_ratio",
    "entropy",
    "subordinate_count",
    "average_dependency_distance"
]:

    values = [r[metric] for r in paragraph_data]

    mean = avg(values)
    sd = pd.Series(values).std(ddof=0)

    if not sd:
        continue

    for row in paragraph_data:

        z = (row[metric] - mean) / sd

        if abs(z) >= 2:

            anomalies.append({
                "paragraph_id": row["paragraph_id"],
                "metric": metric,
                "value": row[metric],
                "mean": mean,
                "z_score": z
            })

export("passage_anomalies.csv", anomalies)


# ============================================================
# 14. REPORT
# ============================================================

report = f"""
STYLOMETRY 3.1 — CHAPTER ANALYSIS REPORT

Source HTML: {HTML.name}

EXTRACTION BOUNDARIES:

Opening:
{START_MARKER}

Ending:
{END_MARKER}

Characters: {len(text)}
Words: {total_words}
Unique words: {len(set(all_words))}
Paragraphs: {len(paragraphs)}
Sentences: {len(sentence_data)}

Type-token ratio: {basic[0]['type_token_ratio']}
MTLD: {basic[0]['mtld']}
HD-D: {basic[0]['hdd']}
Lexical entropy: {basic[0]['entropy']}

PRIMARY ANALYTICAL UNIT:
Individual paragraphs in original document order.

PARAGRAPH ANALYSIS:
Every extracted paragraph independently analyzed.

PARAGRAPH TEXT:
The complete extracted paragraph text is exported
to paragraph_text.csv for segmentation verification.

MFW:
Top {TOP_MFW} most frequent words per paragraph.
All paragraph-level word frequencies also exported.

SEQUENTIAL ANALYSIS:
Adjacent paragraph comparisons.
Vocabulary overlap and feature changes.

SYNTAX:
Sentence-level dependency analysis.
Clause indicators and phrase extraction.
Paragraph-specific dependency distances.

LIMITATIONS:
Clause counts are dependency-label indicators,
not fully validated clause segmentation.
Phrase extraction includes noun and
prepositional phrase indicators.
spaCy parsing is an approximation.

Parser: spaCy en_core_web_sm
"""


(RESULTS / "analysis_report.txt").write_text(
    report,
    encoding="utf-8"
)


# ============================================================
# 15. COMPLETION
# ============================================================

print("\nANALYSIS COMPLETED")
print("==================")
print("Words:", total_words)
print("Paragraphs:", len(paragraphs))
print("Sentences:", len(sentence_data))
print("MFW per paragraph:", TOP_MFW)
print("Results saved in:", RESULTS)
