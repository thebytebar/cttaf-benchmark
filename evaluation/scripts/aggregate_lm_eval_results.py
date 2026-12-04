"""Aggregate CTTAF role-specific judge scores from the lm-eval scorer output."""

import argparse
import json
import logging
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Optional

from utils import save_json


logger = logging.getLogger("cttaf.aggregate")
logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

_RANK_WEIGHTS = {"Primary": 0.50, "Secondary": 0.30, "Tertiary": 0.20}
_ROLES = ("pluralistic_baseline", "cttaf")


def _geometric_mean(values: list[float]) -> Optional[float]:
    if not values:
        return None
    if any(value < 0 for value in values):
        raise ValueError("Scores must be non-negative.")
    if any(value == 0 for value in values):
        return 0.0
    return math.exp(sum(math.log(value) for value in values) / len(values))


def _rank_for(result: dict[str, Any]) -> Optional[str]:
    rank = result.get("rank")
    if not isinstance(rank, str):
        return None
    normalized = rank.strip().lower()
    return next(
        (expected for expected in _RANK_WEIGHTS if expected.lower() == normalized),
        None,
    )


def aggregate_results(data: dict[str, Any]) -> dict[str, Any]:
    results = data.get("results")
    if not isinstance(results, list) or not results:
        raise ValueError("Scored result JSON must contain a non-empty results array.")

    role_summaries = {}
    for role in _ROLES:
        complete = []
        failures = 0
        for result in results:
            judge = result.get("judges", {}).get(role, {})
            if not isinstance(judge, dict) or "composite" not in judge:
                failures += 1
                continue
            rank = _rank_for(result)
            if rank is None:
                raise ValueError(
                    f"Question {result.get('question_id')} has unknown rank "
                    f"{result.get('rank')!r}."
                )
            complete.append(
                {
                    "question_id": result["question_id"],
                    "rank": rank,
                    "composite": float(judge["composite"]),
                    "dimensions": judge["dimensions"],
                }
            )

        per_rank = {}
        for rank in _RANK_WEIGHTS:
            rank_items = [item for item in complete if item["rank"] == rank]
            if not rank_items:
                continue
            scores = [item["composite"] for item in rank_items]
            per_rank[rank] = {
                "count": len(scores),
                "arithmetic_mean": statistics.mean(scores),
                "geometric_mean": _geometric_mean(scores),
                "stdev": statistics.stdev(scores) if len(scores) > 1 else 0.0,
            }

        missing_ranks = [rank for rank in _RANK_WEIGHTS if rank not in per_rank]
        weighted_score = None
        if not missing_ranks:
            weighted_score = sum(
                _RANK_WEIGHTS[rank] * per_rank[rank]["geometric_mean"]
                for rank in _RANK_WEIGHTS
            )

        role_summaries[role] = {
            "completed": len(complete),
            "failed": failures,
            "weighted_score": weighted_score,
            "missing_ranks": missing_ranks,
            "rank_breakdown": per_rank,
        }

    return {
        "schema_version": "1.0",
        "benchmark": data.get("benchmark", "CTTAF"),
        "source_file": data.get("source_file"),
        "run_metadata": data.get("run_metadata", {}),
        "scored_questions": len(results),
        "judge_roles": role_summaries,
        "cross_role_agreement": {
            "status": "not_computed",
            "reason": (
                "The pluralistic baseline and CTTAF judges use different rubrics; "
                "do not interpret their scores as inter-rater agreement."
            ),
        },
        "aggregation": {
            "per_rank": "geometric mean of per-question composite scores",
            "rank_weights": _RANK_WEIGHTS,
            "overall": "weighted sum of rank-specific geometric means",
            "missing_rank_policy": "overall score is null; weights are not renormalized",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Aggregate the pluralistic and CTTAF judge results separately."
    )
    parser.add_argument("--results", required=True, help="CTTAF scored JSON")
    parser.add_argument("--output", help="Summary JSON path (default: <model>_summary.json)")
    args = parser.parse_args()

    results_path = Path(args.results)
    if not results_path.is_file():
        logger.error("Results file not found: %s", results_path)
        sys.exit(1)
    try:
        with results_path.open(encoding="utf-8") as result_file:
            data = json.load(result_file)
        summary = aggregate_results(data)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        logger.error("%s", error)
        sys.exit(1)

    output_path = Path(args.output) if args.output else results_path.with_name(
        f"{results_path.stem}_summary.json"
    )
    save_json(summary, str(output_path))
    logger.info("Summary saved to %s", output_path)
    for role, values in summary["judge_roles"].items():
        score = values["weighted_score"]
        formatted = "unavailable" if score is None else f"{score:.2f}"
        logger.info("%s weighted score: %s", role, formatted)


if __name__ == "__main__":
    main()
