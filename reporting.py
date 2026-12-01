"""ALLILUYA reporting layer, version 3.0.

Runs the 55-metric engine over analysis_pipeline.py CSV exports, computes the
relational/cross-scale metrics where the necessary units exist, and screens
all combinations of one, two and three registry objects against eight
relationship families.

Thematic groups are never inferred from paragraph position. They must be
provided by the researcher in results/thematic_groups.csv.
"""

import csv
import json
import math
import html
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from metric_registry import METRIC_REGISTRY, validate_registry, registry_summary
from metric_engine import compute_all, load_csv, words
from relationship_analysis import run_relationship_analysis, FAMILIES

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
OUTPUT_JSON = RESULTS / "Research_Data.json"
OUTPUT_MD = RESULTS / "Research_Report.md"
OUTPUT_HTML = RESULTS / "Research_Report.html"
OUTPUT_RELATIONS = RESULTS / "metric_relationships.jsonl"
OUTPUT_FAMILY_ASSESSMENTS = RESULTS / "relationship_family_assessments.jsonl"
OUTPUT_FAMILY_SUMMARY = RESULTS / "relationship_family_summary.json"
SOURCE_HTML = "james-joyce_ulysses (1).html"
SELECTED_IDS = [f"M{i:03d}" for i in range(1, 56)]
COMBINATION_SIZES = (1, 2, 3)
CSV_NAMES = [
    "basic_features", "paragraph_features", "paragraph_text", "sentence_features",
    "clause_analysis", "syntactic_features", "phrase_analysis", "paragraph_mfw",
    "paragraph_word_frequencies", "word_frequencies", "pos_analysis", "function_words",
    "repetition_analysis", "paragraph_sequential_analysis", "passage_anomalies"
]


def load_all_csvs():
    return {name: load_csv(RESULTS / f"{name}.csv") for name in CSV_NAMES}


def lexical_similarity(a, b):
    wa, wb = words(a), words(b)
    ca, cb = Counter(wa), Counter(wb)
    sa, sb = set(ca), set(cb)
    union = sa | sb
    jaccard = len(sa & sb) / len(union) if union else 0.0
    dot = sum(ca[t] * cb.get(t, 0) for t in ca)
    na = math.sqrt(sum(v*v for v in ca.values()))
    nb = math.sqrt(sum(v*v for v in cb.values()))
    cosine = dot / (na*nb) if na and nb else 0.0
    containment = len(sa & sb) / min(len(sa), len(sb)) if sa and sb else 0.0
    return {"jaccard": jaccard, "cosine": cosine, "containment": containment,
            "shared_types": len(sa & sb), "source_types": len(sa), "target_types": len(sb)}


def relation_label(scores):
    # This is a lexical-overlap classification, not a semantic reading of Joyce.
    if scores["jaccard"] >= 0.50:
        return "high_lexical_overlap"
    if scores["jaccard"] >= 0.20:
        return "moderate_lexical_overlap"
    return "low_lexical_overlap"


def build_relations(engine):
    rows = []
    stext, spid = engine["sentence_text"], engine["sentence_pid"]
    ptext = engine["paragraph_text"]
    sids = sorted(stext)
    pids = sorted(ptext)
    group_by_pid = defaultdict(list)
    for g in engine["groups"]:
        for pid in g["paragraph_ids"]:
            group_by_pid[pid].append(g)

    def add(mid, scale, source_id, target_id, source_text, target_text, extra=None):
        scores = lexical_similarity(source_text, target_text)
        value = {**scores, "lexical_relation": relation_label(scores),
                 "semantic_relation": "not_manually_classified"}
        if extra: value.update(extra)
        rows.append({"metric_id": mid, "scale": scale, "source_id": source_id,
                     "target_id": target_id, "value": value,
                     "independently_validated": False})

    # M047: adjacent sentence pairs. The complete all-pairs graph can be added later;
    # adjacency gives a reproducible local transition baseline.
    for a, b in zip(sids, sids[1:]):
        add("M047", "sentence", a, b, stext[a], stext[b], {"target_scale":"sentence", "paragraph_transition": spid[a] != spid[b]})
    # M048: adjacent paragraph pairs.
    for a, b in zip(pids, pids[1:]):
        add("M048", "paragraph", a, b, ptext[a], ptext[b], {"target_scale":"paragraph"})
    # M050: sentence-to-containing-paragraph alignment.
    for sid in sids:
        pid = spid[sid]
        add("M050", "sentence", sid, pid, stext[sid], ptext.get(pid, ""), {"target_scale":"paragraph"})
    # M052: sentence-to-chapter alignment.
    chapter = "\n".join(ptext[k] for k in pids)
    for sid in sids:
        add("M052", "sentence", sid, "chapter", stext[sid], chapter, {"target_scale":"chapter"})
    # M054: paragraph-to-chapter alignment.
    for pid in pids:
        add("M054", "paragraph", pid, "chapter", ptext[pid], chapter, {"target_scale":"chapter"})

    groups = engine["groups"]
    group_text = {}
    for g in groups:
        group_text[g["group_id"]] = "\n".join(ptext[pid] for pid in g["paragraph_ids"] if pid in ptext)
    # M049: all unordered thematic-group pairs.
    for i, ga in enumerate(groups):
        for gb in groups[i+1:]:
            add("M049", "group", ga["group_id"], gb["group_id"],
                group_text[ga["group_id"]], group_text[gb["group_id"]], {"target_scale":"group"})
    # M051: sentence-to-thematic-group alignments, allowing overlap.
    for sid in sids:
        pid = spid[sid]
        for g in group_by_pid.get(pid, []):
            add("M051", "sentence", sid, g["group_id"], stext[sid], group_text[g["group_id"]], {"target_scale":"group"})
    # M053: paragraph-to-thematic-group alignments, allowing overlap.
    for pid in pids:
        for g in group_by_pid.get(pid, []):
            add("M053", "paragraph", pid, g["group_id"], ptext[pid], group_text[g["group_id"]], {"target_scale":"group"})
    # M055: thematic-group-to-chapter alignments.
    for gid, text in group_text.items():
        add("M055", "group", gid, "chapter", text, chapter, {"target_scale":"chapter"})
    return rows


def make_coverage(observations, relations):
    counts = defaultdict(Counter)
    for o in observations:
        counts[o["metric_id"]][o["scale"]] += 1
    for r in relations:
        counts[r["metric_id"]][r["scale"]] += 1
    out = {}
    for mid, metric in METRIC_REGISTRY.items():
        out[mid] = {
            "name": metric["name"], "family": metric["family"],
            "analysis_type": metric["analysis_type"], "implementation_status": metric["status"],
            "validation_status": metric["validation_status"],
            "registered_scales": metric["scales"],
            "observed_scales": sorted(counts[mid]),
            "observation_counts_by_scale": dict(counts[mid]),
            "observed_in_current_run": bool(counts[mid]),
            "independently_validated": False,
            "implementation_note": metric.get("implementation_note", "")
        }
    return out


def combination_summary():
    n = len(SELECTED_IDS)
    counts = {str(k): math.comb(n, k) for k in COMBINATION_SIZES}
    return {"selected_object_count": n, "combination_sizes": list(COMBINATION_SIZES),
            "counts_by_size": counts, "total_combinations": sum(counts.values()),
            "note": "Unordered combinations without replacement. Candidate combinations are not automatically valid morphisms or higher cells."}


def integrity_check(datasets, engine):
    errors, warnings = [], []
    source_p = datasets["paragraph_features"]
    source_s = datasets["sentence_features"]
    pids = [int(x["paragraph_id"]) for x in source_p if x.get("paragraph_id")]
    sids = [int(x["sentence_id"]) for x in source_s if x.get("sentence_id")]
    if len(pids) != len(set(pids)): errors.append("Duplicate paragraph IDs in source CSV.")
    if len(sids) != len(set(sids)): errors.append("Duplicate sentence IDs in source CSV.")
    pwords = sum(int(float(x.get("word_count") or 0)) for x in source_p)
    swords = sum(int(float(x.get("word_count") or 0)) for x in source_s)
    if pwords != swords: warnings.append("Source paragraph and sentence word totals differ.")
    if len(engine["paragraph_features"]) != len(source_p): warnings.append("Paragraph feature count differs from source paragraph CSV.")
    if len(engine["sentence_features"]) != len(source_s): warnings.append("Sentence feature count differs from source sentence CSV.")
    group_ids = set()
    invalid_group_pids = []
    for g in engine["groups"]:
        if g["group_id"] in group_ids: errors.append(f"Duplicate thematic group ID: {g['group_id']}")
        group_ids.add(g["group_id"])
        invalid_group_pids.extend(pid for pid in g["paragraph_ids"] if pid not in set(pids))
    if invalid_group_pids: errors.append("Thematic groups contain unknown paragraph IDs: " + str(sorted(set(invalid_group_pids))))
    return {"successful": not errors, "errors": errors, "warnings": warnings,
            "checks": {"source_paragraphs":len(source_p),"source_sentences":len(source_s),
                       "paragraph_word_total":pwords,"sentence_word_total":swords,
                       "unique_paragraph_ids":len(pids)==len(set(pids)),
                       "unique_sentence_ids":len(sids)==len(set(sids)),
                       "thematic_group_count":len(engine["groups"])}}


def write_json(datasets, engine, relations, coverage, integrity, combos, family_summary):
    bundle = {
        "metadata": {"project":"ALLILUYA", "research_project":"Ulysses Chapter 1",
                     "generated_at":datetime.now(timezone.utc).isoformat(), "source_file":SOURCE_HTML,
                     "selected_metric_ids":SELECTED_IDS, "excluded_metric_ids":[]},
        "research_design": {"selected_object_count":55, "combination_analysis":combos,
            "relationship_families":FAMILIES,
            "categorical_status":"Metric candidates and relationship-family assessments are exploratory. No candidate is automatically a categorical morphism or higher cell."},
        "registry": {"summary":registry_summary(), "selected_metrics":METRIC_REGISTRY,
                     "complete_registry":METRIC_REGISTRY,
                     "validation":{"errors":validate_registry()[0],"warnings":validate_registry()[1],"successful":not validate_registry()[0]}},
        "data_validation":integrity,
        "methodology": {"primary_dataset":"Ulysses Chapter 1", "primary_unit":"Original paragraph",
            "secondary_unit":"Sentence", "parser":"spaCy en_core_web_sm",
            "tokenization":"Regex word tokens for lexical counts; spaCy tokenization and dependency parse for syntactic metrics.",
            "clause_analysis":"Dependency-based operational approximation; manual validation required.",
            "word_order":"Subject, verb and object positions inferred from dependency labels; other patterns retained as other.",
            "relationship_metrics":"Lexical overlap and vector similarity are computational proxies, not manual semantic interpretation.",
            "thematic_grouping":"Human-authored thematic_groups.csv; no automatic positional grouping.",
            "validation_note":"Computed does not mean independently validated. All observations remain unvalidated pending independent checks."},
        "thematic_groups":{"groups":engine["groups"],"status":engine["group_note"]},
        "relationship_family_summary":family_summary,
        "run":{"source_datasets":datasets,"computed_features":{"sentence":engine["sentence_features"],
             "paragraph":engine["paragraph_features"],"chapter":engine["chapter_feature"],"group":engine["group_features"]},
             "metric_observations":engine["metric_observations"],"relational_observations":relations,
             "metric_coverage":coverage}}
    with OUTPUT_JSON.open("w",encoding="utf-8") as f:
        json.dump(bundle,f,indent=2,ensure_ascii=False,allow_nan=False)


def write_markdown(datasets, engine, relations, coverage, integrity, combos, family_summary):
    obs=engine["metric_observations"]
    observed={o["metric_id"] for o in obs}|{r["metric_id"] for r in relations}
    lines=["# ALLILUYA Research Report","","## Ulysses, Chapter 1","",
        f"Generated: {datetime.now(timezone.utc).isoformat()}","",
        "## 1. Research design","","- Selected metrics: **55 (M001-M055)**",
        "- Combination sizes: 1, 2 and 3","- Thematic groups: human-authored only; no arbitrary paragraph windows.",
        f"- Candidate combinations: **{combos['total_combinations']:,}**","",
        "| Combination size | Count |","|---:|---:|"]
    for size,count in combos["counts_by_size"].items(): lines.append(f"| {size} | {count:,} |")
    lines += ["","## 2. Dataset","",f"- Paragraphs: {len(engine['paragraph_features'])}",
        f"- Sentences: {len(engine['sentence_features'])}",f"- Thematic groups supplied: {len(engine['groups'])}",
        f"- Intrinsic metric observations: {len(obs):,}",f"- Relational/cross-scale observations: {len(relations):,}",
        f"- Metrics with at least one observation: {len(observed)} of 55","",
        "## 3. Metric coverage","","| ID | Metric | Type | Observed scales | Observations | Validation |","|---|---|---|---|---:|---|"]
    for mid,m in METRIC_REGISTRY.items():
        c=coverage[mid]; n=sum(c["observation_counts_by_scale"].values())
        lines.append(f"| {mid} | {m['name']} | {m['analysis_type']} | {', '.join(c['observed_scales']) or 'Pending'} | {n} | {c['validation_status']} |")
    lines += ["","## 4. Eight relationship families","",
        f"- Candidate combinations: {family_summary['candidate_combinations']:,}",
        f"- Candidate combination-family assessments: {family_summary['family_assessment_count']:,}",
        f"- Combinations evaluated on a shared numeric scale: {family_summary['evaluated_combinations']:,}",
        f"- Combinations not evaluable on current data: {family_summary['not_evaluable_combinations']:,}","",
        "| Family | Assessment outcomes |","|---|---|"]
    for fam,counts in family_summary["assessments_by_family"].items():
        lines.append(f"| {fam} | {', '.join(f'{k}: {v:,}' for k,v in counts.items())} |")
    lines += ["","## 5. Thematic groups","",engine["group_note"],
        "Thematic groups can overlap and differ in size. Paragraph membership is defined by the researcher, not by fixed windows.",
        "Required file: results/thematic_groups.csv with columns group_id, theme, paragraph_ids, rationale.","",
        "## 6. Data integrity","",f"- Successful: {integrity['successful']}",
        f"- Errors: {len(integrity['errors'])}",f"- Warnings: {len(integrity['warnings'])}"]
    lines += [f"- ERROR: {x}" for x in integrity["errors"]]
    lines += [f"- WARNING: {x}" for x in integrity["warnings"]]
    lines += ["","## 7. Methodological safeguards","",
        "- All 55 definitions are selected; group-dependent metrics are implemented but have no observations until thematic groups are supplied.",
        "- Implementation status is separate from independent validation status.",
        "- Clause, word-order, phrase and dependency measures are operational parser-derived approximations and require manual validation.",
        "- Relationship-family screening is exploratory. Correlation, mutual information, in-sample fit, similarity or divergence does not establish a morphism.",
        "- Predictive-family scores are in-sample diagnostics, not out-of-sample predictive evidence.",
        "- M047-M055 produce computational lexical-alignment records; semantic relation labels require human interpretation.",
        "- All 1-, 2- and 3-object combinations are candidates, not established categorical cells.","",
        "## 8. Reproducibility","","- Run main.py after analysis_pipeline.py exports its CSV files.",
        "- Files: metric_registry.py, metric_engine.py, relationship_analysis.py, reporting.py.",
        "- Full data and observations: results/Research_Data.json.",
        "- Family assessments: results/relationship_family_assessments.jsonl.",
        "- Relational records: results/metric_relationships.jsonl.",""]
    OUTPUT_MD.write_text("\n".join(lines),encoding="utf-8")


def write_html(engine, coverage, combos, family_summary, integrity):
    def esc(x): return html.escape(str(x if x is not None else ""))
    rows=[]
    for mid,m in METRIC_REGISTRY.items():
        c=coverage[mid]
        rows.append(f"<tr><td>{mid}</td><td>{esc(m['name'])}</td><td>{esc(m['analysis_type'])}</td><td>{esc(', '.join(c['observed_scales']) or 'Pending')}</td><td>{esc(c['validation_status'])}</td></tr>")
    family_rows="".join(f"<tr><td>{esc(k)}</td><td>{esc(json.dumps(v))}</td></tr>" for k,v in family_summary['assessments_by_family'].items())
    page=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ALLILUYA Research Report</title><style>body{{font-family:Arial,sans-serif;background:#f3f5f8;color:#20242a;line-height:1.5;margin:0;padding:24px}}main{{max-width:1200px;margin:auto}}section{{background:white;padding:20px;margin:18px 0;border-radius:9px;overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{padding:8px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}.stat{{background:#eef1f6;padding:14px;border-radius:8px}}.stat strong{{display:block;font-size:24px}}</style></head><body><main><h1>ALLILUYA Research Report</h1><p>Ulysses, Chapter 1</p><section><h2>Research baseline</h2><div class="grid"><div class="stat"><strong>55</strong>Selected metrics</div><div class="stat"><strong>{combos['total_combinations']:,}</strong>Combinations, sizes 1-3</div><div class="stat"><strong>{len(engine['paragraph_features'])}</strong>Paragraphs</div><div class="stat"><strong>{len(engine['sentence_features'])}</strong>Sentences</div><div class="stat"><strong>{len(engine['groups'])}</strong>Thematic groups</div></div></section><section><h2>Metric coverage</h2><table><tr><th>ID</th><th>Metric</th><th>Type</th><th>Observed scales</th><th>Validation</th></tr>{''.join(rows)}</table></section><section><h2>Eight relationship families</h2><p>Candidate family assessments: {family_summary['family_assessment_count']:,}</p><table><tr><th>Family</th><th>Outcomes</th></tr>{family_rows}</table></section><section><h2>Data integrity</h2><p>Successful: {integrity['successful']}</p><p>Errors: {len(integrity['errors'])}; warnings: {len(integrity['warnings'])}</p></section><section><h2>Thematic segmentation</h2><p>{esc(engine['group_note'])}</p><p>Group segmentation is human-authored. No arbitrary paragraph windows are generated.</p></section></main></body></html>'''
    OUTPUT_HTML.write_text(page,encoding="utf-8")


def generate_reports():
    errors,warnings=validate_registry()
    if errors: raise RuntimeError("Metric registry validation failed: "+"; ".join(errors))
    datasets=load_all_csvs()
    engine=compute_all(RESULTS)
    relations=build_relations(engine)
    # Relational observations are also written separately for inspection.
    with OUTPUT_RELATIONS.open("w",encoding="utf-8") as f:
        for row in relations: f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
    observations=engine["metric_observations"]
    coverage=make_coverage(observations,relations)
    integrity=integrity_check(datasets,engine)
    combos=combination_summary()
    family_summary=run_relationship_analysis(METRIC_REGISTRY,observations,OUTPUT_FAMILY_ASSESSMENTS)
    OUTPUT_FAMILY_SUMMARY.write_text(json.dumps(family_summary,indent=2,ensure_ascii=False),encoding="utf-8")
    write_json(datasets,engine,relations,coverage,integrity,combos,family_summary)
    write_markdown(datasets,engine,relations,coverage,integrity,combos,family_summary)
    write_html(engine,coverage,combos,family_summary,integrity)
    print("\nALLILUYA REPORTING COMPLETED")
    print("Selected metrics:",len(METRIC_REGISTRY))
    print("Intrinsic metric observations:",len(observations))
    print("Relational/cross-scale observations:",len(relations))
    print("Candidate combinations:",combos["total_combinations"])
    print("Family assessments:",family_summary["family_assessment_count"])
    print("Thematic groups:",len(engine["groups"]))
    print("Data integrity errors:",len(integrity["errors"]))
    print("Data integrity warnings:",len(integrity["warnings"]))


if __name__ == "__main__":
    generate_reports()
