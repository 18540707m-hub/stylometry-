
from pathlib import Path
from collections import Counter
import re
import numpy as np
import pandas as pd


# ==========================================
# 1. Locate the source text
# ==========================================

ROOT = Path(__file__).parent

candidates = list(ROOT.glob("*.txt"))
candidates += list((ROOT / "data").rglob("*.txt")) if (ROOT / "data").exists() else []

if not candidates:
    raise FileNotFoundError("No .txt source file found.")

SOURCE = candidates[0]
print(f"Loading: {SOURCE.name}")

text = SOURCE.read_text(encoding="utf-8")


# ==========================================
# 2. Tokenisation
# ==========================================

words = re.findall(r"\b[\w'-]+\b", text.lower())
sentences = re.split(r'[.!?]+', text)

word_count = len(words)
sentence_count = len([s for s in sentences if s.strip()])

word_frequencies = Counter(words)


# ==========================================
# 3. Basic stylometric measurements
# ==========================================

unique_words = len(set(words))

features = {
    "word_count": word_count,
    "unique_words": unique_words,
    "sentence_count": sentence_count,
    "type_token_ratio": (
        unique_words / word_count if word_count else 0
    ),
    "average_word_length": (
        np.mean([len(w) for w in words]) if words else 0
    ),
    "average_sentence_length": (
        word_count / sentence_count if sentence_count else 0
    ),
    "lexical_entropy": (
        -sum(
            (count / word_count) * np.log2(count / word_count)
            for count in word_frequencies.values()
        ) if word_count else 0
    )
}


# ==========================================
# 4. Export results
# ==========================================

output = ROOT / "results"
output.mkdir(exist_ok=True)

pd.DataFrame([features]).to_csv(
    output / "basic_features.csv",
    index=False
)

pd.DataFrame(
    word_frequencies.most_common(100),
    columns=["word", "frequency"]
).to_csv(
    output / "word_frequencies.csv",
    index=False
)

print("\nSTYLOMETRIC ANALYSIS")
print("--------------------")

for feature, value in features.items():
    print(f"{feature}: {value}")

print("\nAnalysis completed.")
