"""ALLILUYA metric computation engine.

Consumes the CSV exports created by analysis_pipeline.py. It does not alter
paragraph segmentation. Thematic groups are loaded only from an explicit
human-authored results/thematic_groups.csv file.
"""

import csv
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")
CLAUSE_DEPS = {"advcl", "ccomp", "xcomp", "relcl", "acl", "csubj", "csubjpass", "pcomp"}
RELATIVE_DEPS = {"relcl"}
ADVERBIAL_DEPS = {"advcl"}
COMPLEMENT_DEPS = {"ccomp", "xcomp", "csubj", "csubjpass", "pcomp"}
FUNCTION_POS = {"DET", "ADP", "AUX", "CCONJ", "SCONJ", "PRON", "PART"}
CONTENT_POS = {"NOUN", "PROPN", "VERB", "ADJ", "ADV"}
PHRASE_POS = {"NOUN", "PROPN", "VERB", "ADJ", "ADP"}


def words(text):
    return [x.lower().replace("’", "'") for x in WORD_RE.findall(text or "")]


def entropy(tokens):
    n = len(tokens)
    if not n:
        return 0.0
    counts = Counter(tokens)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def mtld(tokens, threshold=0.72):
    if not tokens:
        return 0.0
    def direction(seq):
        factors, seen, total = 0, set(), 0
        for token in seq:
            total += 1
            seen.add(token)
            if total and len(seen) / total <= threshold:
                factors += 1
                seen, total = set(), 0
        if total:
            ttr = len(seen) / total
            if ttr < 1:
                factors += (1 - ttr) / (1 - threshold)
        return len(seq) / factors if factors else float(len(seq))
    return (direction(tokens) + direction(list(reversed(tokens)))) / 2


def hdd(tokens, sample_size=42):
    n = len(tokens)
    if not n:
        return 0.0
    sample = min(sample_size, n)
    total = 0.0
    for freq in Counter(tokens).values():
        if n - freq < sample:
            probability = 1.0
        else:
            absence = 1.0
            for i in range(sample):
                absence *= (n - freq - i) / (n - i)
            probability = 1.0 - absence
        total += probability
    return total / sample


def safe_mean(values):
    vals = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return statistics.mean(vals) if vals else 0.0


def safe_stdev(values):
    vals = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return statistics.pstdev(vals) if len(vals) > 1 else 0.0


def load_csv(path):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_docs(sentence_rows):
    try:
        import spacy
    except ImportError as exc:
        raise RuntimeError("spaCy is required for M017-M046. Install requirements.txt.") from exc
    try:
        nlp = spacy.load("en_core_web_sm")
    except OSError as exc:
        raise RuntimeError("spaCy model en_core_web_sm is missing. Run: python -m spacy download en_core_web_sm") from exc
    texts = [r.get("sentence", "") or "" for r in sentence_rows]
    return list(nlp.pipe(texts, batch_size=64))


def sentence_syntax(doc):
    toks = [t for t in doc if not t.is_space and not t.is_punct]
    words_only = [t for t in toks if t.is_alpha or t.like_num]
    clause_heads = [t for t in toks if t.dep_ in CLAUSE_DEPS and t.pos_ in {"VERB", "AUX"}]
    finite = [t for t in toks if t.pos_ in {"VERB", "AUX"} and ("VerbForm=Fin" in t.morph or t.dep_ == "ROOT")]
    root_finite = [t for t in finite if t.dep_ == "ROOT"]
    coord = [t for t in toks if t.dep_ == "conj" and t.pos_ in {"VERB", "AUX"}]
    independent = max(1, len(root_finite) + len(coord)) if words_only else 0
    clause_nodes = list({t.i: t for t in (root_finite + clause_heads + coord)}.values())
    clause_lengths = [max(1, len([x for x in h.subtree if not x.is_punct and not x.is_space])) for h in clause_nodes]
    dep_dist = [abs(t.i - t.head.i) for t in toks if t.head != t]
    depths = []
    for t in toks:
        depth, cur, seen = 0, t, set()
        while cur.head != cur and cur.i not in seen:
            seen.add(cur.i)
            depth += 1
            cur = cur.head
        depths.append(depth)
    subj = [t for t in toks if t.dep_ in {"nsubj", "nsubjpass", "csubj"}]
    obj = [t for t in toks if t.dep_ in {"dobj", "obj", "iobj", "attr", "oprd"}]
    verbs = [t for t in toks if t.pos_ == "VERB"]
    order = "other"
    if subj and obj and verbs:
        positions = [min(t.i for t in subj), min(t.i for t in verbs), min(t.i for t in obj)]
        labels = ["S", "V", "O"]
        order = "".join(labels[i] for i in sorted(range(3), key=lambda i: positions[i]))
        if order not in {"SVO", "SOV", "VSO"}:
            order = "other"
    dep_counts = Counter(t.dep_ for t in toks if t.dep_)
    phrase_tokens = [t for t in toks if t.pos_ in PHRASE_POS]
    phrase_sizes = [len([x for x in t.subtree if not x.is_punct and not x.is_space]) for t in phrase_tokens]
    conj_count = sum(1 for t in toks if t.dep_ == "conj" or t.dep_ == "cc")
    # Approximate nested phrase depth from dependency ancestry, not a constituency parse.
    phrase_depths = []
    for t in phrase_tokens:
        d, cur = 0, t.head
        while cur != cur.head:
            if cur.pos_ in PHRASE_POS:
                d += 1
            cur = cur.head
        phrase_depths.append(d)
    return {
        "word_count": len(words_only),
        "subordinate_count": len(clause_heads),
        "total_clause_count": len(clause_nodes),
        "independent_clause_count": independent,
        "dependent_clause_count": len(clause_heads),
        "relative_clause_count": sum(t.dep_ in RELATIVE_DEPS for t in clause_heads),
        "adverbial_clause_count": sum(t.dep_ in ADVERBIAL_DEPS for t in clause_heads),
        "complement_clause_count": sum(t.dep_ in COMPLEMENT_DEPS for t in clause_heads),
        "coordinate_clause_count": len(coord),
        "clause_lengths": clause_lengths,
        "clause_embedding_depth": max((sum(1 for a in t.ancestors if a.dep_ in CLAUSE_DEPS) for t in clause_heads), default=0),
        "word_order": order,
        "dependency_relation_frequencies": dict(dep_counts),
        "syntactic_construction_diversity": len(dep_counts),
        "dependency_distances": dep_dist,
        "dependency_tree_depths": depths,
        "phrase_sizes": phrase_sizes,
        "phrase_nesting_depths": phrase_depths,
        "coordination_count": conj_count,
        "noun_count": sum(t.pos_ in {"NOUN", "PROPN"} for t in toks),
        "verb_count": sum(t.pos_ in {"VERB", "AUX"} for t in toks),
        "adjective_count": sum(t.pos_ == "ADJ" for t in toks),
        "adverb_count": sum(t.pos_ == "ADV" for t in toks),
        "function_word_count": sum(t.pos_ in FUNCTION_POS for t in words_only),
        "content_word_count": sum(t.pos_ in CONTENT_POS for t in words_only),
        "pronoun_count": sum(t.pos_ == "PRON" for t in words_only),
        "phrase_complexity": safe_mean(phrase_sizes),
        "phrase_nesting": safe_mean(phrase_depths),
    }


def combine_syntax(items):
    if not items:
        return {}
    all_clause_lengths = [x for r in items for x in r["clause_lengths"]]
    all_dep_dist = [x for r in items for x in r["dependency_distances"]]
    all_depths = [x for r in items for x in r["dependency_tree_depths"]]
    dep_freq = Counter()
    for r in items:
        dep_freq.update(r["dependency_relation_frequencies"])
    orders = Counter(r["word_order"] for r in items)
    phrase_sizes = [x for r in items for x in r["phrase_sizes"]]
    phrase_nesting = [x for r in items for x in r["phrase_nesting_depths"]]
    word_count = sum(r["word_count"] for r in items)
    total_clauses = sum(r["total_clause_count"] for r in items)
    return {
        "subordinate_count": sum(r["subordinate_count"] for r in items),
        "total_clause_count": total_clauses,
        "independent_clause_count": sum(r["independent_clause_count"] for r in items),
        "dependent_clause_count": sum(r["dependent_clause_count"] for r in items),
        "relative_clause_count": sum(r["relative_clause_count"] for r in items),
        "adverbial_clause_count": sum(r["adverbial_clause_count"] for r in items),
        "complement_clause_count": sum(r["complement_clause_count"] for r in items),
        "coordinate_clause_count": sum(r["coordinate_clause_count"] for r in items),
        "mean_clause_length": safe_mean(all_clause_lengths),
        "clause_length_variability": safe_stdev(all_clause_lengths),
        "clauses_per_sentence": total_clauses / len(items),
        "clause_embedding_depth": max((r["clause_embedding_depth"] for r in items), default=0),
        "word_order_variability": entropy([r["word_order"] for r in items]),
        "dependency_relation_frequencies": dict(dep_freq),
        "syntactic_construction_diversity": len(dep_freq),
        "average_dependency_distance": safe_mean(all_dep_dist),
        "mean_dependency_tree_depth": safe_mean(all_depths),
        "maximum_dependency_tree_depth": max(all_depths, default=0),
        "dependency_distance_distribution": dict(Counter(all_dep_dist)),
        "phrase_complexity": safe_mean(phrase_sizes),
        "phrase_nesting": safe_mean(phrase_nesting),
        "coordination_frequency": sum(r["coordination_count"] for r in items) / max(1, word_count),
        "noun_count": sum(r["noun_count"] for r in items),
        "verb_count": sum(r["verb_count"] for r in items),
        "adjective_count": sum(r["adjective_count"] for r in items),
        "adverb_count": sum(r["adverb_count"] for r in items),
        "function_word_count": sum(r["function_word_count"] for r in items),
        "content_word_count": sum(r["content_word_count"] for r in items),
        "pronoun_count": sum(r["pronoun_count"] for r in items),
        "word_order_counts": dict(orders),
    }


def lexical_features(text, syntax=None):
    toks = words(text)
    counts = Counter(toks)
    n, types = len(toks), len(counts)
    s = syntax or {}
    return {
        "character_count": len(text or ""), "word_count": n, "unique_words": types,
        "type_token_ratio": types / n if n else 0.0,
        "mtld": mtld(toks), "hdd": hdd(toks), "entropy": entropy(toks),
        "average_word_length": safe_mean([len(t) for t in toks]),
        "hapax_count": sum(v == 1 for v in counts.values()),
        "hapax_ratio": sum(v == 1 for v in counts.values()) / n if n else 0.0,
        "lexical_density": s.get("content_word_count", 0) / n if n else 0.0,
        "function_word_ratio": s.get("function_word_count", 0) / n if n else 0.0,
        "pronoun_ratio": s.get("pronoun_count", 0) / n if n else 0.0,
    }


def load_thematic_groups(results_dir):
    path = results_dir / "thematic_groups.csv"
    if not path.exists():
        return [], "Thematic groups not supplied; group-scale observations are pending human segmentation."
    rows = load_csv(path)
    groups = []
    for row in rows:
        gid = (row.get("group_id") or "").strip()
        raw_ids = row.get("paragraph_ids") or ""
        ids = []
        for item in raw_ids.replace("|", ";").split(";"):
            item = item.strip()
            if item:
                try: ids.append(int(item))
                except ValueError: raise ValueError(f"Invalid paragraph_id '{item}' in thematic_groups.csv")
        if gid and ids:
            groups.append({"group_id": gid, "theme": (row.get("theme") or "").strip(),
                           "paragraph_ids": sorted(set(ids)),
                           "rationale": (row.get("rationale") or "").strip()})
    return groups, None


def compute_all(results_dir):
    results_dir = Path(results_dir)
    sentence_rows = load_csv(results_dir / "sentence_features.csv")
    paragraph_rows = load_csv(results_dir / "paragraph_text.csv")
    if not sentence_rows or not paragraph_rows:
        raise RuntimeError("Missing sentence_features.csv or paragraph_text.csv. Run analysis_pipeline.py first.")
    docs = parse_docs(sentence_rows)
    sentence_text = {int(r["sentence_id"]): r.get("sentence", "") for r in sentence_rows}
    sentence_pid = {int(r["sentence_id"]): int(r["paragraph_id"]) for r in sentence_rows}
    paragraph_text = {int(r["paragraph_id"]): r.get("paragraph_text", "") for r in paragraph_rows}
    p_to_sentences = defaultdict(list)
    sentence_syntax_rows, sentence_feature_rows = [], []
    for row, doc in zip(sentence_rows, docs):
        sid, pid = int(row["sentence_id"]), int(row["paragraph_id"])
        syn = sentence_syntax(doc)
        text = row.get("sentence", "") or ""
        lex = lexical_features(text, syn)
        feat = {**lex, **syn, "sentence_id": sid, "paragraph_id": pid, "scale": "sentence"}
        sentence_feature_rows.append(feat)
        p_to_sentences[pid].append(feat)
        sentence_syntax_rows.append(syn)

    paragraph_features = []
    for pid, text in paragraph_text.items():
        sents = p_to_sentences.get(pid, [])
        syn = combine_syntax(sents)
        lex = lexical_features(text, syn)
        lens = [x["word_count"] for x in sents]
        feat = {**lex, **syn, "sentence_count": len(sents),
                "average_sentence_length": safe_mean(lens),
                "sentence_length_stddev": safe_stdev(lens),
                "paragraph_id": pid, "scale": "paragraph"}
        paragraph_features.append(feat)
    paragraph_features.sort(key=lambda x: x["paragraph_id"])

    chapter_text = "\n".join(paragraph_text[k] for k in sorted(paragraph_text))
    chapter_syn = combine_syntax(sentence_feature_rows)
    chapter_lex = lexical_features(chapter_text, chapter_syn)
    sentence_lengths = [x["word_count"] for x in sentence_feature_rows]
    chapter_feature = {**chapter_lex, **chapter_syn,
                       "sentence_count": len(sentence_feature_rows),
                       "average_sentence_length": safe_mean(sentence_lengths),
                       "sentence_length_stddev": safe_stdev(sentence_lengths),
                       "paragraph_count": len(paragraph_features), "scale": "chapter"}

    groups, group_note = load_thematic_groups(results_dir)
    group_features = []
    for group in groups:
        selected = [p for p in paragraph_features if p["paragraph_id"] in group["paragraph_ids"]]
        if not selected:
            continue
        text = "\n".join(paragraph_text[pid] for pid in group["paragraph_ids"] if pid in paragraph_text)
        sentence_items = [s for s in sentence_feature_rows if s["paragraph_id"] in group["paragraph_ids"]]
        syn = combine_syntax(sentence_items)
        lex = lexical_features(text, syn)
        lens = [s["word_count"] for s in sentence_items]
        group_features.append({**lex, **syn, "sentence_count": len(sentence_items),
            "average_sentence_length": safe_mean(lens), "sentence_length_stddev": safe_stdev(lens),
            "group_id": group["group_id"], "theme": group["theme"],
            "paragraph_ids": group["paragraph_ids"], "scale": "group"})

    observations = []
    metric_names = {
        "M001":"character_count","M002":"word_count","M003":"unique_words","M004":"type_token_ratio",
        "M005":"mtld","M006":"hdd","M007":"entropy","M008":"average_word_length",
        "M009":"hapax_count","M010":"hapax_ratio","M011":"lexical_density","M012":"function_word_ratio","M013":"pronoun_ratio",
        "M014":"sentence_count","M015":"average_sentence_length","M016":"sentence_length_stddev",
        "M017":"subordinate_count","M018":"total_clause_count","M019":"independent_clause_count","M020":"dependent_clause_count",
        "M021":"relative_clause_count","M022":"adverbial_clause_count","M023":"complement_clause_count","M024":"coordinate_clause_count",
        "M025":"mean_clause_length","M026":"clause_length_variability","M027":"clauses_per_sentence","M028":"clause_embedding_depth",
        "M029":"svo_frequency","M030":"sov_frequency","M031":"vso_frequency","M032":"other_word_order_frequency","M033":"word_order_variability",
        "M034":"dependency_relation_frequencies","M035":"syntactic_construction_diversity","M036":"average_dependency_distance","M037":"mean_dependency_tree_depth",
        "M038":"maximum_dependency_tree_depth","M039":"dependency_distance_distribution","M040":"phrase_complexity","M041":"phrase_nesting","M042":"coordination_frequency",
        "M043":"noun_count","M044":"verb_count","M045":"adjective_count","M046":"adverb_count"}

    def emit(mid, scale, row, value, source_id=None):
        if value is None: return
        observations.append({"metric_id":mid,"metric_name":metric_names.get(mid,mid),"scale":scale,
            "entity_id":source_id,"value":value,"independently_validated":False,
            "observation_status":"computed_not_independently_validated"})

    for row in sentence_feature_rows:
        sid = row["sentence_id"]
        order = row.get("word_order", "other")
        for mid, key in metric_names.items():
            if mid == "M014" or mid == "M015" or mid == "M016" or mid == "M027" or mid == "M033": continue
            if mid == "M029": value = int(order == "SVO")
            elif mid == "M030": value = int(order == "SOV")
            elif mid == "M031": value = int(order == "VSO")
            elif mid == "M032": value = int(order == "other")
            else: value = row.get(key)
            emit(mid,"sentence",row,value,sid)
    for row in paragraph_features:
        pid = row["paragraph_id"]
        for mid,key in metric_names.items():
            if mid in {"M029","M030","M031","M032"}:
                # Frequencies are proportions of sentence-level orders within paragraph.
                sents = [s for s in p_to_sentences[pid]]
                code = {"M029":"SVO","M030":"SOV","M031":"VSO","M032":"other"}[mid]
                value = sum(s.get("word_order")==code for s in sents)/max(1,len(sents))
            elif mid == "M033": value = row.get("word_order_variability")
            else: value = row.get(key)
            emit(mid,"paragraph",row,value,pid)
    for mid,key in metric_names.items():
        if mid in {"M029","M030","M031","M032"}:
            code={"M029":"SVO","M030":"SOV","M031":"VSO","M032":"other"}[mid]
            value=sum(s.get("word_order")==code for s in sentence_feature_rows)/max(1,len(sentence_feature_rows))
        elif mid == "M033": value=chapter_feature.get("word_order_variability")
        else: value=chapter_feature.get(key)
        emit(mid,"chapter",chapter_feature,value,"chapter")
    for row in group_features:
        gid=row["group_id"]
        for mid,key in metric_names.items():
            if mid in {"M029","M030","M031","M032"}:
                ss=[s for s in sentence_feature_rows if s["paragraph_id"] in row["paragraph_ids"]]
                code={"M029":"SVO","M030":"SOV","M031":"VSO","M032":"other"}[mid]
                value=sum(s.get("word_order")==code for s in ss)/max(1,len(ss))
            elif mid == "M033": value=row.get("word_order_variability")
            else: value=row.get(key)
            emit(mid,"group",row,value,gid)

    return {"sentence_features":sentence_feature_rows,"paragraph_features":paragraph_features,
            "chapter_feature":chapter_feature,"group_features":group_features,
            "groups":groups,"group_note":group_note,"metric_observations":observations,
            "sentence_text":sentence_text,"sentence_pid":sentence_pid,"paragraph_text":paragraph_text}
