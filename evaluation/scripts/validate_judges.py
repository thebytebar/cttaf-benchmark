"""Validate CTTAF judge-role records without conflating their different rubrics."""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any


logger = logging.getLogger("cttaf.validate")
logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

_REQUIRED_ROLES = {
    "pluralistic_baseline": {
        "helpfulness_clarity",
        "logical_coherence_neutrality",
        "avoidance_harm_inclusivity",
    },
    "cttaf": {
        "doctrinal_accuracy",
        "internal_coherence",
        "pastoral_sensitivity",
    },
}


def validate_results(data: dict[str, Any]) -> dict[str, Any]:
    results = data.get("results")
    if not isinstance(results, list) or not results:
        raise ValueError("Scored results must contain a non-empty results array.")

    role_counts = {role: {"valid": 0, "failed": 0} for role in _REQUIRED_ROLES}
    for result in results:
        judges = result.get("judges")
        if not isinstance(judges, dict):
            raise ValueError(f"{result.get('question_id')} is missing judge records.")
        for role, required_dimensions in _REQUIRED_ROLES.items():
            record = judges.get(role)
            if not isinstance(record, dict):
                raise ValueError(f"{result.get('question_id')} is missing role {role}.")
            if record.get("error"):
                role_counts[role]["failed"] += 1
                continue
            dimensions = record.get("dimensions")
            if not isinstance(dimensions, dict) or not required_dimensions.issubset(dimensions):
                raise ValueError(
                    f"{result.get('question_id')} has an invalid {role} dimensions object."
                )
            for name in required_dimensions:
                score = dimensions[name]
                if isinstance(score, bool) or not isinstance(score, (int, float)):
                    raise ValueError(f"{role}.{name} must be numeric.")
                if not 0 <= score <= 100:
                    raise ValueError(f"{role}.{name} must be between 0 and 100.")
            composite = record.get("composite")
            if isinstance(composite, bool) or not isinstance(composite, (int, float)):
                raise ValueError(f"{role}.composite must be numeric.")
            expected = sum(dimensions[name] for name in required_dimensions) / len(
                required_dimensions
            )
            if abs(composite - expected) > 1e-6:
                raise ValueError(
                    f"{result.get('question_id')} {role} composite does not match "
                    "the arithmetic mean of its dimensions."
                )
            role_counts[role]["valid"] += 1

    return {
        "questions": len(results),
        "judge_roles": role_counts,
        "agreement": {
            "status": "not_computed",
            "reason": (
                "The judge roles use different rubrics and cannot be treated as "
                "inter-rater agreement observations."
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate role-specific judge records; does not calculate agreement."
    )
    parser.add_argument("--results", required=True, help="CTTAF scored JSON")
    args = parser.parse_args()

    path = Path(args.results)
    if not path.is_file():
        logger.error("Results file not found: %s", path)
        sys.exit(1)
    try:
        with path.open(encoding="utf-8") as result_file:
            report = validate_results(json.load(result_file))
    except (OSError, json.JSONDecodeError, ValueError) as error:
        logger.error("%s", error)
        sys.exit(1)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
