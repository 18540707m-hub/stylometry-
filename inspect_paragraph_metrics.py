
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
FILE = ROOT / "results" / "paragraph_features.csv"

if not FILE.exists():
    raise FileNotFoundError(f"Missing dataset: {FILE}")

df = pd.read_csv(FILE)

print("\n=== DATASET OVERVIEW ===")
print("Paragraphs:", len(df))
print("Columns:", len(df.columns))

print("\n=== MISSING VALUES ===")
print(df.isna().sum().to_string())

print("\n=== METRIC DISTRIBUTIONS ===")

metrics = [
    "word_count",
    "unique_words",
    "type_token_ratio",
    "mtld",
    "hdd",
    "entropy",
    "average_sentence_length",
    "sentence_length_stddev",
    "subordinate_count",
    "average_dependency_distance",
]

print(df[metrics].describe().round(3).to_string())

print("\n=== SHORT PARAGRAPHS ===")

short = df[df["word_count"] < 20][
    ["paragraph_id", "word_count", "type_token_ratio", "mtld", "hdd"]
]

print(short.to_string(index=False))

print("\n=== HIGHEST MTLD VALUES ===")

print(
    df.nlargest(15, "mtld")[
        ["paragraph_id", "word_count", "unique_words", "mtld"]
    ].to_string(index=False)
)

print("\n=== MTLD / WORD COUNT RATIO ===")

df["mtld_word_ratio"] = df["mtld"] / df["word_count"].replace(0, pd.NA)

print(
    df.nlargest(15, "mtld_word_ratio")[
        ["paragraph_id", "word_count", "mtld", "mtld_word_ratio"]
    ].round(3).to_string(index=False)
)

print("\n=== HD-D AND TTR COMPARISON ===")

difference = (df["hdd"] - df["type_token_ratio"]).abs()

print("Exact or near-exact matches:", (difference < 1e-9).sum())
print("Correlation:", df["hdd"].corr(df["type_token_ratio"]))

print("\n=== PARAGRAPH LENGTH GROUPS ===")

df["length_group"] = pd.cut(
    df["word_count"],
    bins=[0, 10, 20, 40, 80, float("inf")],
    labels=["1-10", "11-20", "21-40", "41-80", "81+"],
)

print(
    df.groupby("length_group", observed=False)[
        ["type_token_ratio", "mtld", "hdd", "entropy"]
    ].mean().round(3).to_string()
)

print("\n=== DIAGNOSTIC INSPECTION COMPLETE ===")
