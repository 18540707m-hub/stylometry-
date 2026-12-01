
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

        # ----------------------------------------------------
        # 1. Required fields
        # ----------------------------------------------------

        for field in required_fields:
            if field not in metric:
                errors.append(
                    f"{metric_id}: missing field '{field}'"
                )

        # ----------------------------------------------------
        # 2. Duplicate names
        # ----------------------------------------------------

        name = metric.get("name")

        if name in names:
            errors.append(
                f"{metric_id}: duplicate name '{name}'"
            )

        names.add(name)

        # ----------------------------------------------------
        # 3. Implementation status
        # ----------------------------------------------------

        if metric.get("status") not in IMPLEMENTATION_STATUSES:
            errors.append(
                f"{metric_id}: invalid status"
            )

        # ----------------------------------------------------
        # 4. Metric type
        # ----------------------------------------------------

        if metric.get("type") not in VALID_METRIC_TYPES:
            errors.append(
                f"{metric_id}: invalid metric type"
            )

        # ----------------------------------------------------
        # 5. Analysis type
        # ----------------------------------------------------

        if metric.get("analysis_type") not in ANALYSIS_TYPES:
            errors.append(
                f"{metric_id}: invalid analysis type"
            )

        # ----------------------------------------------------
        # 6. Applicable scales
        # ----------------------------------------------------

        scales = metric.get("scales", [])
        implemented_scales = metric.get(
            "implemented_scales", []
        )

        for scale in scales:
            if scale not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid scale '{scale}'"
                )

        # ----------------------------------------------------
        # 7. Implemented scales
        # ----------------------------------------------------

        for scale in implemented_scales:

            if scale not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid implemented scale '{scale}'"
                )

            elif scale not in scales:
                errors.append(
                    f"{metric_id}: implemented scale "
                    "not in applicable scales"
                )

        # ----------------------------------------------------
        # 8. Relational and cross-scale validation
        # ----------------------------------------------------

        if metric.get("analysis_type") in {
            "relational",
            "cross_scale"
        }:

            source = metric.get("source_scale")
            target = metric.get("target_scale")

            if source not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid source scale"
                )

            if target not in ANALYTICAL_SCALES:
                errors.append(
                    f"{metric_id}: invalid target scale"
                )

            if source not in scales:
                errors.append(
                    f"{metric_id}: source scale "
                    "missing from scales"
                )

            if target not in scales:
                errors.append(
                    f"{metric_id}: target scale "
                    "missing from scales"
                )

        # ----------------------------------------------------
        # 9. Dependency validation
        # ----------------------------------------------------

        for dependency in metric.get("dependencies", []):

            if dependency not in METRIC_REGISTRY:
                errors.append(
                    f"{metric_id}: unknown dependency "
                    f"'{dependency}'"
                )

        # ----------------------------------------------------
        # 10. Implementation warnings
        # ----------------------------------------------------

        if metric.get("status") == "planned":
            warnings.append(
                f"{metric_id}: implementation still planned"
            )

        elif metric.get("status") == "needs_validation":
            warnings.append(
                f"{metric_id}: implementation requires validation"
            )

        elif metric.get("status") == "partial":
            warnings.append(
                f"{metric_id}: implementation is partial"
            )

    # ========================================================
    # REGISTRY SUMMARY
    # ========================================================

    total_metrics = len(METRIC_REGISTRY)

    status_counts = {}

    for metric in METRIC_REGISTRY.values():

        status = metric.get("status")

        status_counts[status] = (
            status_counts.get(status, 0) + 1
        )

    print("\n" + "=" * 55)
    print("ALLILUYA MASTER METRIC REGISTRY")
    print("=" * 55)

    print(f"\nTotal metrics: {total_metrics}")

    for status in sorted(IMPLEMENTATION_STATUSES):

        print(
            f"{status}: {status_counts.get(status, 0)}"
        )

    print(f"\nValidation errors: {len(errors)}")
    print(f"Validation warnings: {len(warnings)}")

    # ========================================================
    # VALIDATION RESULTS
    # ========================================================

    if errors:

        print("\nVALIDATION FAILED")

        for error in errors:
            print(f"ERROR: {error}")

    else:

        print("\nVALIDATION PASSED")

    if warnings:

        print("\nWARNINGS:")

        for warning in warnings:
            print(f"WARNING: {warning}")

    print("\n" + "=" * 55)

    return errors, warnings


# ============================================================
# DIRECT EXECUTION
# ============================================================

if __name__ == "__main__":

    errors, warnings = validate_registry()

    if errors:
        raise SystemExit(1)

    raise SystemExit(0)
