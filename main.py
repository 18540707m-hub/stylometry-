
from pathlib import Path
import re
import csv
import math
from collections import Counter

# Locate the project directory
ROOT = Path(__file__).resolve().parent

# Find the Joyce chapter
possible_files = [
    ROOT / "data" / "ulysses" / "chapter_01.txt",
    ROOT / "ulysses.txt",
    ROOT / "untitled.txt"
]

source = next((p for p in possible_files if p.exists()), None)

if source is None:
    raise FileNotFoundError(
        "Joyce chapter not found. Expected chapter_01.txt "
        "in data/ulysses/ or untitled.txt in project root."
    )

# Read the COMPLETE document
text = source.read_text(encoding="utf-8-sig")

if len(text.strip()) == 0:
    raise ValueError("The source text is empty.")

# Basic text processing
words = re.findall(r"\b[\w'-]+\b", text.lower())
sentences = [
    s.strip() for s in re.split(r'[.!?]+', text) if s.strip()
]

if not words:
    raise ValueError("No words detected in source document.")

# Calculate baseline stylometric features
word_count = len(words)
unique_words = len(set(words))
sentence_count = len(sentences)

word_lengths = [len(w) for w in words]
average_word_length = sum(word_lengths) / word_count

average_sentence_length = (
    word_count / sentence_count if sentence_count else 0
)

type_token_ratio = unique_words / word_count

frequencies = Counter(words)

lexical_entropy = -sum(
    (count / word_count) * math.log2(count / word_count)
    for count in frequencies.values()
)

# Create results directory
results_dir = ROOT / "results"
results_dir.mkdir(exist_ok=True)

# Save document-level features
with open(results_dir / "basic_features.csv", "w",
          newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "source_file",
        "character_count",
        "word_count",
        "unique_words",
        "sentence_count",
        "type_token_ratio",
        "average_word_length",
        "average_sentence_length",
        "lexical_entropy"
    ])
    writer.writerow([
        source.name,
        len(text),
        word_count,
        unique_words,
        sentence_count,
        type_token_ratio,
        average_word_length,
        average_sentence_length,
        lexical_entropy
    ])

# Save complete word-frequency distribution
with open(results_dir / "word_frequencies.csv", "w",
          newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["word", "frequency"])
    for word, count in frequencies.most_common():
        writer.writerow([word, count])

# Print verification
print("Analysis completed successfully.")
print("Source:", source)
print("Characters:", len(text))
print("Words:", word_count)
print("Unique words:", unique_words)
print("Sentences:", sentence_count)
print("Results saved in:", results_dir)
