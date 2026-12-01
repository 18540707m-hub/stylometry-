
# ============================================================
# ALLILUYA - MASTER METRIC REGISTRY
# ============================================================


# ============================================================
# METRIC CONSTRUCTION HELPER
# ============================================================

def make_metric(
    name,
    family,
    level,
    scales,
    implemented_scales,
    analysis_type,
    status,
    metric_type,
    description,
    dependencies=None,
    source_scale=None,
    target_scale=None
):
    return {
        "name": name,
        "family": family,
        "level": level,
        "scales": scales,
        "implemented_scales": implemented_scales,
        "analysis_type": analysis_type,
        "status": status,
        "type": metric_type,
        "description": description,
        "dependencies": dependencies or [],
        "source_scale": source_scale,
        "target_scale": target_scale
    }


# ============================================================
# MASTER REGISTRY
# ============================================================

METRIC_REGISTRY = {

    # ========================================================
    # 1. LEXICAL METRICS
    # ========================================================

    "M001": make_metric(
        "character_count", "lexical", "orthographic",
        ["sentence", "paragraph", "group", "chapter"],
        ["paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of characters in the textual unit."
    ),

    "M002": make_metric(
        "word_count", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of word tokens."
    ),

    "M003": make_metric(
        "unique_words", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of distinct word types."
    ),

    "M004": make_metric(
        "type_token_ratio", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "derived", "Unique word types divided by total word tokens.",
        ["M002", "M003"]
    ),

    "M005": make_metric(
        "mtld", "lexical_diversity", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        ["paragraph", "chapter"], "intrinsic", "needs_validation",
        "derived", "Measure of textual lexical diversity."
    ),

    "M006": make_metric(
        "hdd", "lexical_diversity", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        ["paragraph", "chapter"], "intrinsic", "needs_validation",
        "derived", "Hypergeometric measure of lexical diversity."
    ),

    "M007": make_metric(
        "entropy", "information_theory", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "derived", "Shannon entropy of the word frequency distribution."
    ),

    "M008": make_metric(
        "average_word_length", "lexical", "orthographic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "derived", "Mean character length of word tokens."
    ),

    "M009": make_metric(
        "hapax_count", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Number of word types occurring exactly once.",
        ["M002", "M003"]
    ),

    "M010": make_metric(
        "hapax_ratio", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Hapax count divided by total word tokens.",
        ["M009", "M002"]
    ),

    "M011": make_metric(
        "lexical_density", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Content-word tokens divided by all word tokens."
    ),

    "M012": make_metric(
        "function_word_ratio", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Function-word tokens divided by all word tokens."
    ),

    "M013": make_metric(
        "pronoun_ratio", "lexical", "lexical",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Pronoun tokens divided by all word tokens."
    ),

    # ========================================================
    # 2. SENTENCE AND PARAGRAPH STRUCTURE
    # ========================================================

    "M014": make_metric(
        "sentence_count", "structural", "syntactic",
        ["paragraph", "group", "chapter"],
        ["paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of sentences in the textual unit."
    ),

    "M015": make_metric(
        "average_sentence_length", "structural", "syntactic",
        ["paragraph", "group", "chapter"],
        ["paragraph", "chapter"], "intrinsic", "implemented",
        "derived", "Mean number of word tokens per sentence."
    ),

    "M016": make_metric(
        "sentence_length_stddev", "structural", "syntactic",
        ["paragraph", "group", "chapter"],
        ["paragraph", "chapter"], "intrinsic", "implemented",
        "derived", "Standard deviation of sentence lengths."
    ),

    # ========================================================
    # 3. CLAUSE STRUCTURE
    # ========================================================

    "M017": make_metric(
        "subordinate_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph"], "intrinsic", "needs_validation",
        "primitive", "Count of subordinate-clause dependency indicators."
    ),

    "M018": make_metric(
        "total_clause_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Estimated total number of clauses."
    ),

    "M019": make_metric(
        "independent_clause_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Number of independent clauses."
    ),

    "M020": make_metric(
        "dependent_clause_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Number of dependent clauses."
    ),

    "M021": make_metric(
        "relative_clause_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Number of relative clauses."
    ),

    "M022": make_metric(
        "adverbial_clause_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Number of adverbial clauses."
    ),

    "M023": make_metric(
        "complement_clause_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Number of complement clauses."
    ),

    "M024": make_metric(
        "coordinate_clause_count", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Number of coordinated clauses."
    ),

    "M025": make_metric(
        "mean_clause_length", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Mean number of word tokens per identified clause."
    ),

    "M026": make_metric(
        "clause_length_variability", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Variation in the lengths of identified clauses."
    ),

    "M027": make_metric(
        "clauses_per_sentence", "clause_structure", "syntactic",
        ["paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Mean number of clauses per sentence."
    ),

    "M028": make_metric(
        "clause_embedding_depth", "clause_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Maximum depth of nested clause structures."
    ),

    # ========================================================
    # 4. WORD ORDER AND SYNTACTIC CONSTRUCTIONS
    # ========================================================

    "M029": make_metric(
        "svo_frequency", "word_order", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Frequency of subject-verb-object constituent order."
    ),

    "M030": make_metric(
        "sov_frequency", "word_order", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Frequency of subject-object-verb constituent order."
    ),

    "M031": make_metric(
        "vso_frequency", "word_order", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Frequency of verb-subject-object constituent order."
    ),

    "M032": make_metric(
        "other_word_order_frequency", "word_order", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Frequency of other identifiable constituent orders."
    ),

    "M033": make_metric(
        "word_order_variability", "word_order", "syntactic",
        ["paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Variation in constituent ordering across sentences."
    ),

    "M034": make_metric(
        "dependency_relation_frequencies", "syntactic_relations", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "primitive", "Frequency distribution of syntactic dependency relations."
    ),

    "M035": make_metric(
        "syntactic_construction_diversity", "syntactic_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Diversity of identified syntactic constructions."
    ),

    # ========================================================
    # 5. DEPENDENCY AND PHRASE COMPLEXITY
    # ========================================================

    "M036": make_metric(
        "average_dependency_distance", "dependency_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph"], "intrinsic", "needs_validation",
        "derived", "Mean linear distance between dependency heads and dependents."
    ),

    "M037": make_metric(
        "mean_dependency_tree_depth", "dependency_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Mean depth of dependency trees."
    ),

    "M038": make_metric(
        "maximum_dependency_tree_depth", "dependency_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence"], "intrinsic", "needs_validation",
        "derived", "Maximum depth of dependency trees."
    ),

    "M039": make_metric(
        "dependency_distance_distribution", "dependency_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Distribution of dependency distances."
    ),

    "M040": make_metric(
        "phrase_complexity", "phrase_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Structural complexity of noun, verb, adjective and prepositional phrases."
    ),

    "M041": make_metric(
        "phrase_nesting", "phrase_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Depth and frequency of nested phrase structures."
    ),

    "M042": make_metric(
        "coordination_frequency", "syntactic_structure", "syntactic",
        ["sentence", "paragraph", "group", "chapter"],
        [], "intrinsic", "planned",
        "derived", "Frequency of coordination between words, phrases and clauses."
    ),

    # ========================================================
    # 6. PARTS OF SPEECH
    # ========================================================

    "M043": make_metric(
        "noun_count", "part_of_speech", "morphosyntactic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of noun tokens."
    ),

    "M044": make_metric(
        "verb_count", "part_of_speech", "morphosyntactic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of verb tokens."
    ),

    "M045": make_metric(
        "adjective_count", "part_of_speech", "morphosyntactic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of adjective tokens."
    ),

    "M046": make_metric(
        "adverb_count", "part_of_speech", "morphosyntactic",
        ["sentence", "paragraph", "group", "chapter"],
        ["sentence", "paragraph", "chapter"], "intrinsic", "implemented",
        "primitive", "Number of adverb tokens."
    ),

    # ========================================================
    # 7. SAME-SCALE RELATIONSHIPS
    # ========================================================

    "M047": make_metric(
        "sentence_to_sentence_relationship", "relational", "syntactic_semantic",
        ["sentence"],
        [], "relational", "planned",
        "derived",
        "Relationships between sentences including similarity, contrast, repetition and complementarity.",
        source_scale="sentence",
        target_scale="sentence"
    ),

    "M048": make_metric(
        "paragraph_to_paragraph_relationship", "relational", "discourse",
        ["paragraph"],
        [], "relational", "planned",
        "derived",
        "Relationships between paragraphs including transitions, similarities and contrasts.",
        source_scale="paragraph",
        target_scale="paragraph"
    ),

    "M049": make_metric(
        "group_to_group_relationship", "relational", "discourse",
        ["group"],
        [], "relational", "planned",
        "derived",
        "Relationships between paragraph groups and larger passages.",
        source_scale="group",
        target_scale="group"
    ),

    # ========================================================
    # 8. CROSS-SCALE RELATIONSHIPS
    # ========================================================

    "M050": make_metric(
        "sentence_paragraph_alignment", "cross_scale", "discourse",
        ["sentence", "paragraph"],
        [], "cross_scale", "planned",
        "derived",
        "Relationship between an individual sentence and its containing paragraph.",
        source_scale="sentence",
        target_scale="paragraph"
    ),

    "M051": make_metric(
        "sentence_group_alignment", "cross_scale", "discourse",
        ["sentence", "group"],
        [], "cross_scale", "planned",
        "derived",
        "Relationship between an individual sentence and its paragraph group.",
        source_scale="sentence",
        target_scale="group"
    ),

    "M052": make_metric(
        "sentence_chapter_alignment", "cross_scale", "discourse",
        ["sentence", "chapter"],
        [], "cross_scale", "planned",
        "derived",
        "Relationship between an individual sentence and the overall chapter profile.",
        source_scale="sentence",
        target_scale="chapter"
    ),

    "M053": make_metric(
        "paragraph_group_alignment", "cross_scale", "discourse",
        ["paragraph", "group"],
        [], "cross_scale", "planned",
        "derived",
        "Relationship between an individual paragraph and its paragraph group.",
        source_scale="paragraph",
        target_scale="group"
    ),

    "M054": make_metric(
        "paragraph_chapter_alignment", "cross_scale", "discourse",
        ["paragraph", "chapter"],
        [], "cross_scale", "planned",
        "derived",
        "Relationship between an individual paragraph and the overall chapter profile.",
        source_scale="paragraph",
        target_scale="chapter"
    ),

    "M055": make_metric(
        "group_chapter_alignment", "cross_scale", "discourse",
        ["group", "chapter"],
        [], "cross_scale", "planned",
        "derived",
        "Relationship between a paragraph group and the overall chapter profile.",
        source_scale="group",
        target_scale="chapter"
    ),

}


# ============================================================
# REGISTRY DEFINITIONS
# ============================================================

ANALYTICAL_SCALES = {
    "sentence": "Individual sentence",
    "paragraph": "Individual paragraph",
    "group": "Group of paragraphs",
    "chapter": "Entire chapter",
}

IMPLEMENTATION_STATUSES = {
    "implemented",
    "partial",
    "needs_validation",
    "planned"
}

ANALYSIS_TYPES = {
    "intrinsic",
    "relational",
    "cross_scale"
}

VALID_METRIC_TYPES = {
    "primitive",
    "derived",
    "discovered"
}


# ============================================================

# ============================================================
# REGISTRY VALIDATION
# ============================================================

def validate_registry():

    errors = []
    warnings = []
    names = set()

    required_fields = [
        "name",
        "family",
        "level",
        "scales",
        "implemented_scales",
        "analysis_type",
        "status",
        "type",
        "description",
        "dependencies",
        "source_scale",
        "target_scale"
    ]

    for metric_id, metric in METRIC_REGISTRY.items():

        # 1. Required fields
        for field in required_fields:
            if field not in metric:
                errors.append(
                    f"{metric_id}: missing field '{field}'"
                )

        if any(field not in metric for field in required_fields):
            continue

        # 2. Duplicate names
        name = metric.get("name")

        if name in names:
            errors.append(
                f"{metric_id}: duplicate name '{name}'"
            )

        names.add(name)

        # 3. Implementation status
        if metric["status"] not in IMPLEMENTATION_STATUSES:
            errors.append(
                f"{metric_id}: invalid status '{metric['status']}'"
            )

        # 4. Metric type
        if metric["type"] not in VALID_METRIC_TYPES:
            errors.append(
                f"{metric_id}: invalid metric type '{metric['type']}'"
            )

        # 5. Analysis type
        if metric["analysis_type"] not in ANALYSIS_TYPES:
            errors.append(
                f"{metric_id}: invalid analysis type "
                f"'{metric['analysis_type']}'"
            )

        # 6. Analytical scales
        for scale in metric["scales"]:
            if scale not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid analytical scale '{scale}'"
                )

        for scale in metric["implemented_scales"]:
            if scale not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid implemented scale '{scale}'"
                )

            if scale not in metric["scales"]:
                errors.append(
                    f"{metric_id}: implemented scale '{scale}' "
                    "is not listed in supported scales"
                )

        # 7. Dependencies
        for dependency in metric["dependencies"]:
            if dependency not in METRIC_REGISTRY:
                errors.append(
                    f"{metric_id}: unknown dependency '{dependency}'"
                )

        # 8. Relational and cross-scale requirements
        analysis_type = metric["analysis_type"]
        source = metric["source_scale"]
        target = metric["target_scale"]

        if analysis_type in {"relational", "cross_scale"}:

            if source not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid or missing source scale"
                )

            if target not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid or missing target scale"
                )

            if source and source not in metric["scales"]:
                errors.append(
                    f"{metric_id}: source scale not listed in scales"
                )

            if target and target not in metric["scales"]:
                errors.append(
                    f"{metric_id}: target scale not listed in scales"
                )

            if analysis_type == "relational" and source != target:
                errors.append(
                    f"{metric_id}: relational metric must use "
                    "the same source and target scale"
                )

            if analysis_type == "cross_scale" and source == target:
                errors.append(
                    f"{metric_id}: cross-scale metric must connect "
                    "different scales"
                )

        elif source is not None or target is not None:
            warnings.append(
                f"{metric_id}: intrinsic metric has source/target scales"
            )

        # 9. Implementation consistency
        if (
            metric["status"] == "implemented"
            and not metric["implemented_scales"]
        ):
            warnings.append(
                f"{metric_id}: marked implemented but has no "
                "implemented scales"
            )

        if (
            metric["status"] == "planned"
            and metric["implemented_scales"]
        ):
            warnings.append(
                f"{metric_id}: planned metric already lists "
                "implemented scales"
            )

    return errors, warnings


# ============================================================
# REGISTRY SUMMARY
# ============================================================

def registry_summary():

    summary = {
        "total_metrics": len(METRIC_REGISTRY),
        "by_status": {},
        "by_analysis_type": {},
        "by_family": {}
    }

    for metric in METRIC_REGISTRY.values():

        status = metric["status"]
        analysis_type = metric["analysis_type"]
        family = metric["family"]

        summary["by_status"][status] = (
            summary["by_status"].get(status, 0) + 1
        )

        summary["by_analysis_type"][analysis_type] = (
            summary["by_analysis_type"].get(analysis_type, 0) + 1
        )

        summary["by_family"][family] = (
            summary["by_family"].get(family, 0) + 1
        )

    return summary


# ============================================================
# VALIDATION ENTRY POINT
# ============================================================

if __name__ == "__main__":

    errors, warnings = validate_registry()

    print("\nALLILUYA MASTER METRIC REGISTRY")
    print("================================")

    summary = registry_summary()

    print("Total metrics:", summary["total_metrics"])

    print("\nImplementation status:")
    for status, count in sorted(summary["by_status"].items()):
        print(f"  {status}: {count}")

    print("\nAnalysis types:")
    for analysis_type, count in sorted(
        summary["by_analysis_type"].items()
    ):
        print(f"  {analysis_type}: {count}")

    print("\nValidation:")
    print("  Errors:", len(errors))
    print("  Warnings:", len(warnings))

    for warning in warnings:
        print("  WARNING:", warning)

    for error in errors:
        print("  ERROR:", error)

    if errors:
        raise SystemExit(1)

    print("\nRegistry validation successful.")
