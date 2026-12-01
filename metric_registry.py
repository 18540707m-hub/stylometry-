
# ============================================================
# ALLILUYA
# MASTER METRIC REGISTRY
# ============================================================

METRIC_REGISTRY = {

    # ========================================================
    # 1. LEXICAL METRICS
    # ========================================================

    "M001": {
        "name": "character_count",
        "family": "lexical",
        "level": "orthographic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of characters in the textual unit."
    },

    "M002": {
        "name": "word_count",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of word tokens in the textual unit."
    },

    "M003": {
        "name": "unique_words",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of distinct word types."
    },

    "M004": {
        "name": "type_token_ratio",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "derived",
        "dependencies": ["M002", "M003"],
        "description": "Unique word types divided by total word tokens."
    },

    "M005": {
        "name": "mtld",
        "family": "lexical_diversity",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "needs_validation",
        "type": "derived",
        "description": "Measure of textual lexical diversity using the MTLD method."
    },

    "M006": {
        "name": "hdd",
        "family": "lexical_diversity",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "needs_validation",
        "type": "derived",
        "description": "Hypergeometric measure of lexical diversity."
    },

    "M007": {
        "name": "entropy",
        "family": "information_theory",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "derived",
        "description": "Shannon entropy of the word frequency distribution."
    },

    "M008": {
        "name": "average_word_length",
        "family": "lexical",
        "level": "orthographic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "derived",
        "description": "Mean character length of word tokens."
    },

    "M009": {
        "name": "hapax_count",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "dependencies": ["M002", "M003"],
        "description": "Number of word types occurring exactly once."
    },

    "M010": {
        "name": "hapax_ratio",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "dependencies": ["M009", "M002"],
        "description": "Hapax count divided by total word tokens."
    },

    "M011": {
        "name": "lexical_density",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Content-word tokens divided by all word tokens."
    },

    "M012": {
        "name": "function_word_ratio",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Function-word tokens divided by all word tokens."
    },

    "M013": {
        "name": "pronoun_ratio",
        "family": "lexical",
        "level": "lexical",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Pronoun tokens divided by all word tokens."
    },


    # ========================================================
    # 2. SENTENCE AND PARAGRAPH STRUCTURE
    # ========================================================

    "M014": {
        "name": "sentence_count",
        "family": "structural",
        "level": "syntactic",
        "scales": ["paragraph", "group", "chapter"],
        "implemented_scales": ["paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of sentences in the textual unit."
    },

    "M015": {
        "name": "average_sentence_length",
        "family": "structural",
        "level": "syntactic",
        "scales": ["paragraph", "group", "chapter"],
        "implemented_scales": ["paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "derived",
        "description": "Mean number of word tokens per sentence."
    },

    "M016": {
        "name": "sentence_length_stddev",
        "family": "structural",
        "level": "syntactic",
        "scales": ["paragraph", "group", "chapter"],
        "implemented_scales": ["paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "derived",
        "description": "Standard deviation of sentence lengths."
    },


    # ========================================================
    # 3. CLAUSE STRUCTURE
    # ========================================================

    "M017": {
        "name": "subordinate_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph"],
        "analysis_type": "intrinsic",
        "status": "needs_validation",
        "type": "primitive",
        "description": "Count of subordinate-clause dependency indicators."
    },

    "M018": {
        "name": "total_clause_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Estimated total number of clauses."
    },

    "M019": {
        "name": "independent_clause_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Number of independent clauses."
    },

    "M020": {
        "name": "dependent_clause_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Number of dependent clauses."
    },

    "M021": {
        "name": "relative_clause_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Number of relative clauses."
    },

    "M022": {
        "name": "adverbial_clause_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Number of adverbial clauses."
    },

    "M023": {
        "name": "complement_clause_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Number of complement clauses."
    },

    "M024": {
        "name": "coordinate_clause_count",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Number of coordinated clauses."
    },

    "M025": {
        "name": "mean_clause_length",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Mean number of word tokens per identified clause."
    },

    "M026": {
        "name": "clause_length_variability",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Variation in the lengths of identified clauses."
    },

    "M027": {
        "name": "clauses_per_sentence",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Mean number of clauses per sentence."
    },

    "M028": {
        "name": "clause_embedding_depth",
        "family": "clause_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Maximum depth of nested clause structures."
    },


    # ========================================================
    # 4. WORD ORDER AND SYNTACTIC CONSTRUCTIONS
    # ========================================================

    "M029": {
        "name": "svo_frequency",
        "family": "word_order",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Frequency of subject-verb-object constituent order."
    },

    "M030": {
        "name": "sov_frequency",
        "family": "word_order",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Frequency of subject-object-verb constituent order."
    },

    "M031": {
        "name": "vso_frequency",
        "family": "word_order",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Frequency of verb-subject-object constituent order."
    },

    "M032": {
        "name": "other_word_order_frequency",
        "family": "word_order",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Frequency of other identifiable constituent orders."
    },

    "M033": {
        "name": "word_order_variability",
        "family": "word_order",
        "level": "syntactic",
        "scales": ["paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Variation in constituent ordering across sentences."
    },

    "M034": {
        "name": "dependency_relation_frequencies",
        "family": "syntactic_relations",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "primitive",
        "description": "Frequency distribution of syntactic dependency relations."
    },

    "M035": {
        "name": "syntactic_construction_diversity",
        "family": "syntactic_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Diversity of identified syntactic constructions."
    },


    # ========================================================
    # 5. DEPENDENCY AND PHRASE COMPLEXITY
    # ========================================================

    "M036": {
        "name": "average_dependency_distance",
        "family": "dependency_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph"],
        "analysis_type": "intrinsic",
        "status": "needs_validation",
        "type": "derived",
        "description": "Mean linear distance between dependency heads and dependents."
    },

    "M037": {
        "name": "mean_dependency_tree_depth",
        "family": "dependency_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Mean depth of dependency trees."
    },

    "M038": {
        "name": "maximum_dependency_tree_depth",
        "family": "dependency_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence"],
        "analysis_type": "intrinsic",
        "status": "needs_validation",
        "type": "derived",
        "description": "Maximum depth of dependency trees."
    },

    "M039": {
        "name": "dependency_distance_distribution",
        "family": "dependency_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Distribution of dependency distances."
    },

    "M040": {
        "name": "phrase_complexity",
        "family": "phrase_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Structural complexity of noun, verb, adjective and prepositional phrases."
    },

    "M041": {
        "name": "phrase_nesting",
        "family": "phrase_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Depth and frequency of nested phrase structures."
    },

    "M042": {
        "name": "coordination_frequency",
        "family": "syntactic_structure",
        "level": "syntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": [],
        "analysis_type": "intrinsic",
        "status": "planned",
        "type": "derived",
        "description": "Frequency of coordination between words, phrases and clauses."
    },


    # ========================================================
    # 6. PARTS OF SPEECH
    # ========================================================

    "M043": {
        "name": "noun_count",
        "family": "part_of_speech",
        "level": "morphosyntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of noun tokens."
    },

    "M044": {
        "name": "verb_count",
        "family": "part_of_speech",
        "level": "morphosyntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of verb tokens."
    },

    "M045": {
        "name": "adjective_count",
        "family": "part_of_speech",
        "level": "morphosyntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of adjective tokens."
    },

    "M046": {
        "name": "adverb_count",
        "family": "part_of_speech",
        "level": "morphosyntactic",
        "scales": ["sentence", "paragraph", "group", "chapter"],
        "implemented_scales": ["sentence", "paragraph", "chapter"],
        "analysis_type": "intrinsic",
        "status": "implemented",
        "type": "primitive",
        "description": "Number of adverb tokens."
    },


    # ========================================================
    # 7. RELATIONAL METRICS
    # ========================================================

    "M047": {
        "name": "sentence_to_sentence_relationship",
        "family": "relational",
        "level": "syntactic_semantic",
        "scales": ["sentence"],
        "implemented_scales": [],
        "