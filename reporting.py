
"""
ALLILUYA - Research Reporting Layer

Reads the outputs of analysis_pipeline.py and generates:
1. run_bundle.json
2. run_summary.md
3. run_dashboard.html

The reporting layer does not recalculate linguistic metrics.
"""

import csv
import json
import math
import html
from pathlib import Path
from datetime import datetime, timezone

from metric_registry import (
    METRIC_REGISTRY,
    validate_registry,
    registry_summary
)


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"

OUTPUT_JSON = RESULTS / "run_bundle.json"
OUTPUT_MARKDOWN = RESULTS / "run_summary.md"
OUTPUT_HTML = RESULTS / "run_dashboard.html"


# ============================================================
# DATA LOADING
# ============================================================

def load_csv(filename):

    path = RESULTS / filename

    if not path.exists():
        return []

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_text(filename):

    path = RESULTS / filename

    if not path.exists():
        return None

    return path.read_text(encoding="utf-8")


def to_number(value):

    if value is None or value == "":
        return None

    try:
        number = float(value)

        if not math.isfinite(number):
            return None

        if number.is_integer():
            return int(number)

        return number

    except (ValueError, TypeError):
        return value


def clean_records(records):

    cleaned = []

    for record in records:
        cleaned_record = {}

        for key, value in record.items():
            cleaned_record[key] = to_number(value)

        cleaned.append(cleaned_record)

    return cleaned


# ============================================================
# DATASET COLLECTION
# ============================================================

CSV_FILES = [
    "basic_features.csv",
    "paragraph_features.csv",
    "paragraph_text.csv",
    "sentence_features.csv",
    "clause_analysis.csv",
    "syntactic_features.csv",
    "phrase_analysis.csv",
    "paragraph_mfw.csv",
    "paragraph_word_frequencies.csv",
    "word_frequencies.csv",
    "pos_analysis.csv",
    "function_words.csv",
    "repetition_analysis.csv",
    "paragraph_sequential_analysis.csv",
    "passage_anomalies.csv"
]


def collect_datasets():

    datasets = {}

    for filename in CSV_FILES:

        records = load_csv(filename)

        datasets[filename.removesuffix(".csv")] = (
            clean_records(records)
        )

    return datasets


# ============================================================
# METRIC OBSERVATION MAPPING
# ============================================================

METRIC_COLUMN_MAP = {

    "M001": {
        "paragraph_features": ("character_count", "paragraph"),
    },

    "M002": {
        "paragraph_features": ("word_count", "paragraph"),
        "sentence_features": ("word_count", "sentence"),
    },

    "M003": {
        "paragraph_features": ("unique_words", "paragraph"),
        "sentence_features": ("unique_words", "sentence"),
    },

    "M004": {
        "paragraph_features": ("type_token_ratio", "paragraph"),
        "sentence_features": ("type_token_ratio", "sentence"),
    },

    "M005": {
        "paragraph_features": ("mtld", "paragraph"),
    },

    "M006": {
        "paragraph_features": ("hdd", "paragraph"),
    },

    "M007": {
        "paragraph_features": ("entropy", "paragraph"),
        "sentence_features": ("entropy", "sentence"),
    },

    "M008": {
        "paragraph_features": ("average_word_length", "paragraph"),
        "sentence_features": ("average_word_length", "sentence"),
    },

    "M014": {
        "paragraph_features": ("sentence_count", "paragraph"),
    },

    "M015": {
        "paragraph_features": ("average_sentence_length", "paragraph"),
    },

    "M016": {
        "paragraph_features": ("sentence_length_stddev", "paragraph"),
    },

    "M017": {
        "paragraph_features": ("subordinate_count", "paragraph"),
        "clause_analysis": ("subordinate_count", "sentence"),
    },

    "M036": {
        "paragraph_features": ("average_dependency_distance", "paragraph"),
        "syntactic_features": ("mean_dependency_distance", "sentence"),
    },

    "M038": {
        "syntactic_features": ("maximum_tree_depth", "sentence"),
    },

    "M043": {
        "paragraph_features": ("noun_count", "paragraph"),
        "syntactic_features": ("noun_count", "sentence"),
    },

    "M044": {
        "paragraph_features": ("verb_count", "paragraph"),
        "syntactic_features": ("verb_count", "sentence"),
    },

    "M045": {
        "paragraph_features": ("adjective_count", "paragraph"),
        "syntactic_features": ("adjective_count", "sentence"),
    },

    "M046": {
        "paragraph_features": ("adverb_count", "paragraph"),
        "syntactic_features": ("adverb_count", "sentence"),
    },
}


def collect_metric_observations(datasets):

    observations = []

    for metric_id, scales in METRIC_COLUMN_MAP.items():

        metric = METRIC_REGISTRY[metric_id]

        for dataset_name, mapping in scales.items():

            column, scale = mapping

            records = datasets.get(dataset_name, [])

            for index, record in enumerate(records):

                if column not in record:
                    continue

                value = record[column]

                if value is None:
                    continue

                observation = {
                    "metric_id": metric_id,
                    "metric_name": metric["name"],
                    "family": metric["family"],
                    "level": metric["level"],
                    "scale": scale,
                    "value": value,
                    "unit": "count_or_measure",
                    "validation_status": metric["status"],
                    "source_dataset": dataset_name
                }

                if scale == "paragraph":
                    observation["paragraph_id"] = record.get(
                        "paragraph_id"
                    )

                elif scale == "sentence":
                    observation["sentence_id"] = record.get(
                        "sentence_id"
                    )
                    observation["paragraph_id"] = record.get(
                        "paragraph_id"
                    )

                observations.append(observation)

    return observations


# ============================================================
# METRIC COVERAGE
# ============================================================

def calculate_coverage(observations):

    observed = {}

    for observation in observations:

        metric_id = observation["metric_id"]

        observed.setdefault(metric_id, set()).add(
            observation["scale"]
        )

    coverage = {}

    for metric_id, metric in METRIC_REGISTRY.items():

        actual_scales = sorted(
            observed.get(metric_id, set())
        )

        coverage[metric_id] = {
            "name": metric["name"],
            "registered_status": metric["status"],
            "registered_scales": metric["scales"],
            "declared_implemented_scales": (
                metric["implemented_scales"]
            ),
            "observed_scales_in_run": actual_scales,
            "observed_in_run": bool(actual_scales)
        }

    return coverage


# ============================================================
# JSON BUNDLE
# ============================================================

def generate_json_bundle(datasets, observations, coverage):

    errors, warnings = validate_registry()

    bundle = {

        "metadata": {
            "project": "ALLILUYA",
            "research_project": "Ulysses Chapter 1 Stylometric Analysis",
            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "source": "james-joyce_ulysses (1).html"
        },

        "registry": {
            "summary": registry_summary(),
            "metrics": METRIC_REGISTRY,
            "validation": {
                "errors": errors,
                "warnings": warnings,
                "successful": not errors
            }
        },

        "run": {
            "datasets": datasets,
            "metric_observations": observations,
            "metric_coverage": coverage
        }

    }

    with OUTPUT_JSON.open("w", encoding="utf-8") as file:

        json.dump(
            bundle,
            file,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        )


# ============================================================
# MARKDOWN REPORT
# ============================================================

def generate_markdown_report(datasets, observations, coverage):

    basic = datasets.get("basic_features", [])
    paragraphs = datasets.get("paragraph_features", [])
    sentences = datasets.get("sentence_features", [])
    anomalies = datasets.get("passage_anomalies", [])

    registry = registry_summary()

    lines = [

        "# ALLILUYA Research Run",

        "## Ulysses - Chapter 1",

        "",

        f"Generated: {datetime.now(timezone.utc).isoformat()}",

        "",

        "## 1. Dataset",

        f"- Chapter-level records: {len(basic)}",
        f"- Paragraphs: {len(paragraphs)}",
        f"- Sentences: {len(sentences)}",

        "",

        "## 2. Metric Registry",

        f"- Registered metrics: {registry['total_metrics']}",
        f"- Metrics observed in this run: {len(set(o['metric_id'] for o in observations))}",

        "",

        "## 3. Registry Status",

    ]

    for status, count in sorted(registry["by_status"].items()):

        lines.append(f"- {status}: {count}")

    lines.extend([
        "",
        "## 4. Chapter Statistics",
        ""
    ])

    if basic:

        for key, value in basic[0].items():

            lines.append(f"- {key}: {value}")

    lines.extend([
        "",
        "## 5. Metric Coverage",
        "",
        "| Metric | Registered status | Observed scales |",
        "|---|---|---|"
    ])

    for metric_id, item in coverage.items():

        scales = ", ".join(item["observed_scales_in_run"]) or "None"

        lines.append(
            f"| {metric_id}: {item['name']} "
            f"| {item['registered_status']} "
            f"| {scales} |"
        )

    lines.extend([
        "",
        "## 6. Anomalies",
        "",
        f"Detected anomaly records: {len(anomalies)}",
        ""
    ])

    lines.extend([
        "## 7. Methodological Limitations",
        "",
        "- Clause counts currently rely on dependency-label indicators.",
        "- Dependency measurements depend on the spaCy parser.",
        "- Phrase extraction is approximate and may contain overlapping structures.",
        "- Registered metrics are not necessarily calculated in this run.",
        "- A registered status does not establish empirical validity.",
        "",
        "## 8. Research Interpretation",
        "",
        "This report describes quantitative linguistic observations. "
        "It does not yet establish categorical morphisms or higher-cell "
        "structures. Those require a separate relational analysis stage.",
        ""
    ])

    OUTPUT_MARKDOWN.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )


# ============================================================
# HTML DASHBOARD
# ============================================================

def generate_dashboard(datasets):

    paragraphs = datasets.get("paragraph_features", [])
    anomalies = datasets.get("passage_anomalies", [])

    chart_data = []

    for paragraph in paragraphs:

        chart_data.append({

            "paragraph": paragraph.get("paragraph_id"),

            "word_count": paragraph.get("word_count"),

            "entropy": paragraph.get("entropy"),

            "ttr": paragraph.get("type_token_ratio"),

            "dependency_distance": paragraph.get(
                "average_dependency_distance"
            )

        })

    chart_json = json.dumps(
        chart_data,
        ensure_ascii=False
    )

    safe_json = chart_json.replace("</", "<\\/")

    paragraph_rows = []

    for paragraph in paragraphs:

        paragraph_rows.append(
            "<tr>"
            f"<td>{html.escape(str(paragraph.get('paragraph_id', '')))}</td>"
            f"<td>{html.escape(str(paragraph.get('word_count', '')))}</td>"
            f"<td>{html.escape(str(paragraph.get('type_token_ratio', '')))}</td>"
            f"<td>{html.escape(str(paragraph.get('entropy', '')))}</td>"
            f"<td>{html.escape(str(paragraph.get('subordinate_count', '')))}</td>"
            "</tr>"
        )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ALLILUYA Research Dashboard</title>

<style>
body {{
    font-family: Arial, sans-serif;
    margin: 30px;
    background: #f4f5f7;
    color: #20242a;
}}
h1, h2 {{ color: #20242a; }}
.card {{
    background: white;
    padding: 20px;
    margin: 18px 0;
    border-radius: 10px;
    box-shadow: 0 2px 8px #00000012;
}}
table {{
    width: 100%;
    border-collapse: collapse;
}}
th, td {{
    padding: 9px;
    border-bottom: 1px solid #ddd;
    text-align: left;
}}
svg {{
    width: 100%;
    height: 260px;
}}
.bar {{
    fill: #536dfe;
}}
</style>
</head>

<body>

<h1>ALLILUYA Research Dashboard</h1>
<p>Ulysses - Chapter 1</p>

<div class="card">
<h2>Paragraph Word Counts</h2>
<svg id="wordChart" viewBox="0 0 900 260"></svg>
</div>

<div class="card">
<h2>Paragraph Statistics</h2>

<table>
<thead>
<tr>
<th>Paragraph</th>
<th>Words</th>
<th>TTR</th>
<th>Entropy</th>
<th>Subordinate indicators</th>
</tr>
</thead>
<tbody>
{"".join(paragraph_rows)}
</tbody>
</table>
</div>

<div class="card">
<h2>Anomaly Detection</h2>
<p>Detected records: {len(anomalies)}</p>
</div>

<script>
const data = {safe_json};

const svg = document.getElementById("wordChart");

const values = data.map(d => Number(d.word_count) || 0);
const max = Math.max(...values, 1);

const barWidth = 800 / Math.max(values.length, 1);

values.forEach((value, index) => {{

    const height = value / max * 210;

    const rect = document.createElementNS(
        "http://www.w3.org/2000/svg",
        "rect"
    );

    rect.setAttribute("x", 50 + index * barWidth);
    rect.setAttribute("y", 230 - height);
    rect.setAttribute("width", Math.max(barWidth - 3, 1));
    rect.setAttribute("height", height);
    rect.setAttribute("class", "bar");

    svg.appendChild(rect);

}});
</script>

</body>
</html>
"""

    OUTPUT_HTML.write_text(page, encoding="utf-8")


# ============================================================
# MAIN REPORTING FUNCTION
# ============================================================

def generate_reports():

    RESULTS.mkdir(exist_ok=True)

    errors, warnings = validate_registry()

    if errors:
        raise RuntimeError(
            "Metric registry validation failed: "
            + "; ".join(errors)
        )

    datasets = collect_datasets()

    observations = collect_metric_observations(datasets)

    coverage = calculate_coverage(observations)

    generate_json_bundle(
        datasets,
        observations,
        coverage
    )

    generate_markdown_report(
        datasets,
        observations,
        coverage
    )

    generate_dashboard(datasets)

    print("\nREPORTING COMPLETED")
    print("===================")
    print("Metric observations:", len(observations))
    print("JSON:", OUTPUT_JSON)
    print("Markdown:", OUTPUT_MARKDOWN)
    print("Dashboard:", OUTPUT_HTML)


if __name__ == "__main__":
    generate_reports()
