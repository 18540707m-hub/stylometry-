"""
ALLILUYA - Research Reporting Layer
Version 2.1

Creates:
  results/Research_Report.html
  results/Research_Report.md
  results/Research_Data.json

Research baseline:
  50 selected metrics (M001-M050)
  Combinations of sizes 1, 2, and 3

The master registry is retained in full. Metrics without observations
are reported as unobserved, not as calculated results.
"""

import csv
import json
import math
import html
from pathlib import Path
from datetime import datetime, timezone

from metric_registry import METRIC_REGISTRY, validate_registry, registry_summary


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

OUTPUT_JSON = RESULTS / "Research_Data.json"
OUTPUT_MD = RESULTS / "Research_Report.md"
OUTPUT_HTML = RESULTS / "Research_Report.html"

SOURCE_HTML = "james-joyce_ulysses (1).html"
SELECTED_IDS = [f"M{i:03d}" for i in range(1, 51)]
EXCLUDED_IDS = [f"M{i:03d}" for i in range(51, 56)]
COMBINATION_SIZES = (1, 2, 3)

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
    "passage_anomalies.csv",
]

# metric_id: {dataset: (column_name, scale)}
# Only currently exported observations are mapped here.
METRIC_MAP = {
    "M001": {"basic_features": ("characters", "chapter"),
             "paragraph_features": ("character_count", "paragraph")},
    "M002": {"basic_features": ("words", "chapter"),
             "paragraph_features": ("word_count", "paragraph"),
             "sentence_features": ("word_count", "sentence")},
    "M003": {"basic_features": ("unique_words", "chapter"),
             "paragraph_features": ("unique_words", "paragraph"),
             "sentence_features": ("unique_words", "sentence")},
    "M004": {"basic_features": ("type_token_ratio", "chapter"),
             "paragraph_features": ("type_token_ratio", "paragraph"),
             "sentence_features": ("type_token_ratio", "sentence")},
    "M005": {"basic_features": ("mtld", "chapter"),
             "paragraph_features": ("mtld", "paragraph")},
    "M006": {"basic_features": ("hdd", "chapter"),
             "paragraph_features": ("hdd", "paragraph")},
    "M007": {"basic_features": ("entropy", "chapter"),
             "paragraph_features": ("entropy", "paragraph"),
             "sentence_features": ("entropy", "sentence")},
    "M008": {"basic_features": ("average_word_length", "chapter"),
             "paragraph_features": ("average_word_length", "paragraph"),
             "sentence_features": ("average_word_length", "sentence")},
    "M014": {"basic_features": ("sentences", "chapter"),
             "paragraph_features": ("sentence_count", "paragraph")},
    "M015": {"basic_features": ("average_sentence_length", "chapter"),
             "paragraph_features": ("average_sentence_length", "paragraph")},
    "M016": {"paragraph_features": ("sentence_length_stddev", "paragraph")},
    "M017": {"paragraph_features": ("subordinate_count", "paragraph"),
             "syntactic_features": ("subordinate_count", "sentence")},
    "M036": {"paragraph_features": ("average_dependency_distance", "paragraph"),
             "syntactic_features": ("mean_dependency_distance", "sentence")},
    "M038": {"syntactic_features": ("maximum_tree_depth", "sentence")},
    "M043": {"paragraph_features": ("noun_count", "paragraph"),
             "syntactic_features": ("noun_count", "sentence")},
    "M044": {"paragraph_features": ("verb_count", "paragraph"),
             "syntactic_features": ("verb_count", "sentence")},
    "M045": {"paragraph_features": ("adjective_count", "paragraph"),
             "syntactic_features": ("adjective_count", "sentence")},
    "M046": {"paragraph_features": ("adverb_count", "paragraph"),
             "syntactic_features": ("adverb_count", "sentence")},
}


def number(value):
    if value is None or value == "":
        return None
    try:
        x = float(value)
        if not math.isfinite(x):
            return None
        return int(x) if x.is_integer() else x
    except (ValueError, TypeError):
        return value


def load_datasets():
    datasets = {}
    for filename in CSV_FILES:
        path = RESULTS / filename
        if not path.exists():
            datasets[filename[:-4]] = []
            continue
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = []
            for row in csv.DictReader(f):
                rows.append({k: number(v) for k, v in row.items()})
            datasets[filename[:-4]] = rows
    return datasets


def selected_registry():
    missing = [mid for mid in SELECTED_IDS if mid not in METRIC_REGISTRY]
    if missing:
        raise RuntimeError("Missing selected registry IDs: " + ", ".join(missing))
    return {mid: METRIC_REGISTRY[mid] for mid in SELECTED_IDS}


def collect_observations(datasets, registry):
    observations = []
    for mid, dataset_map in METRIC_MAP.items():
        if mid not in registry:
            continue
        metric = registry[mid]
        for dataset_name, (column, scale) in dataset_map.items():
            for row in datasets.get(dataset_name, []):
                value = row.get(column)
                if value is None:
                    continue
                observations.append({
                    "metric_id": mid,
                    "metric_name": metric["name"],
                    "family": metric["family"],
                    "level": metric["level"],
                    "scale": scale,
                    "value": value,
                    "source_dataset": dataset_name,
                    "source_column": column,
                    "paragraph_id": row.get("paragraph_id"),
                    "sentence_id": row.get("sentence_id"),
                    "registry_status": metric["status"],
                    "independently_validated": False,
                })
    return observations


def make_coverage(observations, registry):
    result = {}
    for mid, metric in registry.items():
        obs = [o for o in observations if o["metric_id"] == mid]
        counts = {}
        for item in obs:
            counts[item["scale"]] = counts.get(item["scale"], 0) + 1
        result[mid] = {
            "name": metric["name"],
            "family": metric["family"],
            "level": metric["level"],
            "registry_status": metric["status"],
            "registered_scales": metric["scales"],
            "declared_implemented_scales": metric["implemented_scales"],
            "observed_scales": sorted(counts),
            "observation_counts_by_scale": counts,
            "observed_in_current_run": bool(obs),
            "independently_validated": False,
        }
    return result


def combination_summary():
    n = len(SELECTED_IDS)
    counts = {str(r): math.comb(n, r) for r in COMBINATION_SIZES}
    return {
        "selected_object_count": n,
        "combination_sizes": list(COMBINATION_SIZES),
        "counts_by_size": counts,
        "total_combinations": sum(counts.values()),
        "note": "Unordered combinations without replacement; counts do not establish semantic or categorical validity.",
    }


def validate_data(datasets):
    errors, warnings = [], []
    paragraphs = datasets["paragraph_features"]
    paragraph_text = datasets["paragraph_text"]
    sentences = datasets["sentence_features"]
    syntax = datasets["syntactic_features"]
    basic = datasets["basic_features"]

    paragraph_words = sum((r.get("word_count") or 0) for r in paragraphs)
    chapter_words = basic[0].get("words") if basic else None
    sentence_words = sum((r.get("word_count") or 0) for r in sentences)

    if chapter_words is not None and paragraph_words != chapter_words:
        warnings.append("Paragraph word totals differ from chapter word total.")
    if sentence_words != paragraph_words:
        warnings.append("Sentence word totals differ from paragraph word totals.")
    if len(paragraphs) != len(paragraph_text):
        warnings.append("Paragraph feature and paragraph text record counts differ.")

    pids = [r.get("paragraph_id") for r in paragraphs]
    sids = [r.get("sentence_id") for r in sentences]
    if len(pids) != len(set(pids)):
        errors.append("Duplicate paragraph IDs.")
    if len(sids) != len(set(sids)):
        errors.append("Duplicate sentence IDs.")

    sentence_counts = {}
    for row in sentences:
        pid = row.get("paragraph_id")
        sentence_counts[pid] = sentence_counts.get(pid, 0) + 1
    sentence_mismatches = []
    for row in paragraphs:
        pid = row.get("paragraph_id")
        expected = row.get("sentence_count") or 0
        actual = sentence_counts.get(pid, 0)
        if expected != actual:
            sentence_mismatches.append({
                "paragraph_id": pid, "expected": expected, "actual": actual
            })
    if sentence_mismatches:
        warnings.append("Paragraph sentence counts differ from sentence records.")

    pos_fields = ("noun_count", "verb_count", "adjective_count", "adverb_count")
    pos_mismatches = []
    for field in pos_fields:
        p_total = sum((r.get(field) or 0) for r in paragraphs)
        s_total = sum((r.get(field) or 0) for r in syntax)
        if p_total != s_total:
            pos_mismatches.append({
                "field": field, "paragraph_total": p_total, "sentence_total": s_total
            })
    if pos_mismatches:
        warnings.append("Paragraph and sentence POS totals differ.")

    negative_values = []
    for row in paragraphs:
        for field, value in row.items():
            if isinstance(value, (int, float)) and value < 0:
                negative_values.append({
                    "paragraph_id": row.get("paragraph_id"),
                    "field": field, "value": value
                })
    if negative_values:
        errors.append("Negative numeric values found in paragraph metrics.")

    return {
        "successful": not errors,
        "errors": errors,
        "warnings": warnings,
        "checks": {
            "paragraph_word_total": paragraph_words,
            "chapter_word_total": chapter_words,
            "sentence_word_total": sentence_words,
            "paragraph_feature_records": len(paragraphs),
            "paragraph_text_records": len(paragraph_text),
            "sentence_records": len(sentences),
            "sentence_count_mismatches": sentence_mismatches,
            "pos_mismatches": pos_mismatches,
            "negative_values": negative_values,
            "unique_paragraph_ids": len(pids) == len(set(pids)),
            "unique_sentence_ids": len(sids) == len(set(sids)),
        },
    }


def write_json(datasets, observations, coverage, registry, integrity, combos):
    reg_errors, reg_warnings = validate_registry()
    analysis_report = (RESULTS / "analysis_report.txt")
    report_text = analysis_report.read_text(encoding="utf-8") if analysis_report.exists() else None

    bundle = {
        "metadata": {
            "project": "ALLILUYA",
            "research_project": "Ulysses Chapter 1",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_file": SOURCE_HTML,
            "selected_metric_ids": SELECTED_IDS,
            "excluded_metric_ids": EXCLUDED_IDS,
        },
        "research_design": {
            "selected_object_count": 50,
            "combination_analysis": combos,
            "categorical_status": (
                "Candidate 0-cell selection and combination analysis. "
                "Morphisms and higher cells require separate analysis."
            ),
        },
        "registry": {
            "summary": registry_summary(),
            "selected_metrics": registry,
            "complete_registry": METRIC_REGISTRY,
            "validation": {
                "errors": reg_errors,
                "warnings": reg_warnings,
                "successful": not reg_errors,
            },
        },
        "data_validation": integrity,
        "methodology": {
            "primary_dataset": "Ulysses Chapter 1",
            "primary_unit": "Original paragraph",
            "secondary_unit": "Sentence",
            "parser": "spaCy en_core_web_sm",
            "tokenization": "Lowercase regex tokens with internal apostrophes.",
            "entropy": "Shannon entropy, base 2.",
            "dependency_distance": "Absolute linear token distance to dependency head.",
            "clause_analysis": "Dependency-label indicators, not fully validated clause segmentation.",
            "validation_note": "An observation in the output does not mean the metric has been independently validated.",
            "analysis_pipeline_report": report_text,
        },
        "run": {
            "datasets": datasets,
            "metric_observations": observations,
            "metric_coverage": coverage,
        },
    }
    with OUTPUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=2, ensure_ascii=False, allow_nan=False)


def write_markdown(datasets, observations, coverage, registry, integrity, combos):
    basic = datasets["basic_features"]
    paragraphs = datasets["paragraph_features"]
    sentences = datasets["sentence_features"]
    observed_ids = {o["metric_id"] for o in observations}
    summary = registry_summary()

    lines = [
        "# ALLILUYA Research Report",
        "",
        "## Ulysses - Chapter 1",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## 1. Research design",
        "",
        "- Selected metrics / candidate 0-cell objects: 50",
        "- Combination sizes: 1, 2, and 3",
        "- Candidate 1-morphisms and 2-cells: not yet established",
        "",
        f"Total combinations: **{combos['total_combinations']:,}**",
        "",
        "| Size | Combinations |",
        "|---:|---:|",
    ]
    for size, count in combos["counts_by_size"].items():
        lines.append(f"| {size} | {count:,} |")

    lines += [
        "",
        "## 2. Dataset",
        "",
        f"- Chapter records: {len(basic)}",
        f"- Paragraphs: {len(paragraphs)}",
        f"- Sentences: {len(sentences)}",
        f"- Metric observations: {len(observations)}",
        "",
        "## 3. Registry overview",
        "",
        f"- Definitions in master registry: {summary['total_metrics']}",
        f"- Selected metrics: {len(registry)}",
        f"- Selected metrics with observations: {len(observed_ids)}",
        f"- Selected metrics without observations: {len(registry) - len(observed_ids)}",
        "",
        "## 4. Selected metric coverage",
        "",
        "| ID | Metric | Family | Registry status | Observed scales |",
        "|---|---|---|---|---|",
    ]
    for mid, metric in registry.items():
        item = coverage[mid]
        scales = ", ".join(item["observed_scales"]) or "None"
        lines.append(
            f"| {mid} | {metric['name']} | {metric['family']} | "
            f"{metric['status']} | {scales} |"
        )

    lines += ["", "## 5. Chapter statistics", ""]
    if basic:
        for key, value in basic[0].items():
            lines.append(f"- {key}: {value}")

    family_counts = {}
    for metric in registry.values():
        family_counts[metric["family"]] = family_counts.get(metric["family"], 0) + 1
    lines += ["", "## 6. Metric families", "", "| Family | Selected metrics |", "|---|---:|"]
    for family, count in sorted(family_counts.items()):
        lines.append(f"| {family} | {count} |")

    lines += [
        "",
        "## 7. Data-integrity validation",
        "",
        f"- Successful: {integrity['successful']}",
        f"- Errors: {len(integrity['errors'])}",
        f"- Warnings: {len(integrity['warnings'])}",
    ]
    for item in integrity["errors"]:
        lines.append(f"- ERROR: {item}")
    for item in integrity["warnings"]:
        lines.append(f"- WARNING: {item}")

    lines += [
        "",
        "## 8. Other analyses",
        "",
        f"- Sequential paragraph comparisons: {len(datasets['paragraph_sequential_analysis'])}",
        f"- Repetition records: {len(datasets['repetition_analysis'])}",
        f"- Anomaly records: {len(datasets['passage_anomalies'])}",
        "",
        "## 9. Methodological limitations",
        "",
        "- Clause counts rely on dependency-label indicators.",
        "- Dependency measurements depend on the spaCy parser.",
        "- Phrase extraction is approximate and may contain overlapping structures.",
        "- Planned metrics are not presented as empirical observations.",
        "- Registry status does not establish empirical validity.",
        "",
        "## 10. Categorical research status",
        "",
        "The selected 50 metrics define the candidate 0-cell object collection. "
        "The next stage examines combinations of one, two, and three objects. "
        "Combinations are candidates for structural investigation, not "
        "automatically valid morphisms or cells.",
        "",
        "## 11. Reproducibility",
        "",
        f"- Source: {SOURCE_HTML}",
        "- Analysis: analysis_pipeline.py",
        "- Registry: metric_registry.py",
        "- Reporting: reporting.py",
        "- Research_Data.json contains all loaded CSV datasets and observations.",
        "",
    ]
    OUTPUT_MD.write_text("\n".join(lines), encoding="utf-8")


def write_html(datasets, observations, coverage, registry, integrity, combos):
    paragraphs = datasets["paragraph_features"]
    basic = datasets["basic_features"]
    observed_ids = {o["metric_id"] for o in observations}

    def esc(value):
        return html.escape(str(value if value is not None else ""))

    metric_rows = []
    for mid, metric in registry.items():
        scales = ", ".join(coverage[mid]["observed_scales"]) or "None"
        metric_rows.append(
            f"<tr><td>{esc(mid)}</td><td>{esc(metric['name'])}</td>"
            f"<td>{esc(metric['family'])}</td><td>{esc(metric['status'])}</td>"
            f"<td>{esc(scales)}</td></tr>"
        )

    paragraph_rows = []
    for row in paragraphs:
        paragraph_rows.append(
            "<tr>"
            f"<td>{esc(row.get('paragraph_id'))}</td>"
            f"<td>{esc(row.get('word_count'))}</td>"
            f"<td>{esc(row.get('type_token_ratio'))}</td>"
            f"<td>{esc(row.get('entropy'))}</td>"
            f"<td>{esc(row.get('subordinate_count'))}</td>"
            f"<td>{esc(row.get('average_dependency_distance'))}</td>"
            "</tr>"
        )

    chapter_rows = []
    if basic:
        for key, value in basic[0].items():
            chapter_rows.append(f"<tr><th>{esc(key)}</th><td>{esc(value)}</td></tr>")

    errors = "".join(f"<li>{esc(x)}</li>" for x in integrity["errors"]) or "<li>None</li>"
    warnings = "".join(f"<li>{esc(x)}</li>" for x in integrity["warnings"]) or "<li>None</li>"

    chart_data = [
        {"paragraph": row.get("paragraph_id"), "words": row.get("word_count") or 0}
        for row in paragraphs
    ]
    chart_json = json.dumps(chart_data, ensure_ascii=False).replace("</", "<\\/")

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ALLILUYA Research Report</title>
<style>
body{{font-family:Arial,sans-serif;background:#f3f5f8;color:#20242a;line-height:1.5;margin:0;padding:24px}}
main{{max-width:1200px;margin:auto}}
.card{{background:white;padding:20px;margin:18px 0;border-radius:9px;overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{padding:8px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}}
th{{background:#f0f2f5}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
.stat{{background:#eef1f6;padding:14px;border-radius:8px}}
.stat strong{{display:block;font-size:24px}}
.note{{color:#626b76;font-size:14px}}
svg{{width:100%;height:260px}}
.bar{{fill:#536dfe}}
</style>
</head>
<body><main>
<h1>ALLILUYA Research Report</h1>
<p>Ulysses - Chapter 1</p>
<p class="note">Generated {datetime.now(timezone.utc).isoformat()}</p>

<section class="card">
<h2>Research baseline</h2>
<div class="grid">
<div class="stat"><strong>50</strong>Selected metrics / candidate objects</div>
<div class="stat"><strong>{len(observed_ids)}</strong>Metrics with observations</div>
<div class="stat"><strong>{len(paragraphs)}</strong>Paragraphs</div>
<div class="stat"><strong>{len(datasets['sentence_features'])}</strong>Sentences</div>
<div class="stat"><strong>{combos['total_combinations']:,}</strong>Combinations, sizes 1-3</div>
</div>
</section>

<section class="card"><h2>Combination counts</h2>
<table><tr><th>Size</th><th>Count</th></tr>
<tr><td>1</td><td>{combos['counts_by_size']['1']:,}</td></tr>
<tr><td>2</td><td>{combos['counts_by_size']['2']:,}</td></tr>
<tr><td>3</td><td>{combos['counts_by_size']['3']:,}</td></tr></table>
<p class="note">Unordered combinations without replacement. Counts do not establish semantic or categorical validity.</p>
</section>

<section class="card"><h2>Chapter statistics</h2><table>{''.join(chapter_rows)}</table></section>

<section class="card"><h2>Selected 50-metric registry</h2>
<table><tr><th>ID</th><th>Metric</th><th>Family</th><th>Registry status</th><th>Observed scales</th></tr>
{''.join(metric_rows)}</table></section>

<section class="card"><h2>Paragraph word counts</h2><svg id="chart" viewBox="0 0 900 260"></svg></section>

<section class="card"><h2>Paragraph observations</h2>
<table><tr><th>Paragraph</th><th>Words</th><th>TTR</th><th>Entropy</th><th>Subordinate indicators</th><th>Dependency distance</th></tr>
{''.join(paragraph_rows)}</table></section>

<section class="card"><h2>Other analyses</h2>
<p>Sequential comparisons: {len(datasets['paragraph_sequential_analysis'])}</p>
<p>Repetition records: {len(datasets['repetition_analysis'])}</p>
<p>Anomaly records: {len(datasets['passage_anomalies'])}</p></section>

<section class="card"><h2>Data-integrity validation</h2>
<p>Successful: {integrity['successful']}</p>
<h3>Errors</h3><ul>{errors}</ul><h3>Warnings</h3><ul>{warnings}</ul></section>

<section class="card"><h2>Methodological limitations</h2>
<ul>
<li>Clause counts rely on dependency-label indicators.</li>
<li>Dependency measurements depend on the spaCy parser.</li>
<li>Phrase extraction is approximate and may contain overlapping structures.</li>
<li>Planned metrics are not presented as empirical observations.</li>
<li>Registry status does not establish empirical validity.</li>
</ul></section>

<section class="card"><h2>Categorical research status</h2>
<p>The selected 50 metrics define the candidate 0-cell object collection.
The next stage investigates combinations of one, two, and three objects.
Morphisms and higher cells require separate structural analysis.</p></section>
</main>
<script>
const data={chart_json};
const svg=document.getElementById("chart");
const vals=data.map(x=>Number(x.words)||0);
const max=Math.max(...vals,1), w=800/Math.max(vals.length,1);
vals.forEach((v,i)=>{{
 const h=v/max*210;
 const r=document.createElementNS("http://www.w3.org/2000/svg","rect");
 r.setAttribute("x",50+i*w);r.setAttribute("y",230-h);
 r.setAttribute("width",Math.max(w-3,1));r.setAttribute("height",h);
 r.setAttribute("class","bar");svg.appendChild(r);
}});
</script></body></html>"""
    OUTPUT_HTML.write_text(page, encoding="utf-8")


def generate_reports():
    registry_errors, registry_warnings = validate_registry()
    if registry_errors:
        raise RuntimeError("Registry validation failed: " + "; ".join(registry_errors))

    registry = selected_registry()
    datasets = load_datasets()
    observations = collect_observations(datasets, registry)
    coverage = make_coverage(observations, registry)
    integrity = validate_data(datasets)
    combos = combination_summary()

    write_json(datasets, observations, coverage, registry, integrity, combos)
    write_markdown(datasets, observations, coverage, registry, integrity, combos)
    write_html(datasets, observations, coverage, registry, integrity, combos)

    observed_ids = {o["metric_id"] for o in observations}
    print("\\nALLILUYA REPORTING COMPLETED")
    print("Selected metrics:", len(registry))
    print("Metrics with observations:", len(observed_ids))
    print("Metric observations:", len(observations))
    print("Combination sizes:", COMBINATION_SIZES)
    print("Total combinations:", combos["total_combinations"])
    print("Data integrity errors:", len(integrity["errors"]))
    print("Data integrity warnings:", len(integrity["warnings"]))
    print("Registry warnings:", len(registry_warnings))
    print("Created:", OUTPUT_HTML)
    print("Created:", OUTPUT_MD)
    print("Created:", OUTPUT_JSON)


if __name__ == "__main__":
    generate_reports()
