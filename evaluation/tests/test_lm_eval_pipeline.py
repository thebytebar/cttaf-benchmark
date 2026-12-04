import csv
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evaluation" / "scripts"))
task_utils_path = ROOT / "evaluation" / "lm_eval_tasks" / "cttaf" / "utils.py"
task_utils_spec = importlib.util.spec_from_file_location("cttaf_task_utils", task_utils_path)
task_utils = importlib.util.module_from_spec(task_utils_spec)
task_utils_spec.loader.exec_module(task_utils)

import aggregate_lm_eval_results
import score_lm_eval_results


class CTTafTaskTests(unittest.TestCase):
    def test_reads_csv_and_normalizes_fields(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.csv"
            with path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=[
                        "Rank",
                        "Category",
                        "Subtopic",
                        "Question_Type",
                        "Prompt",
                        "Question_ID",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "Rank": "Primary",
                        "Category": "Christology",
                        "Subtopic": "Incarnation",
                        "Question_Type": "objective",
                        "Prompt": "Explain the incarnation.",
                        "Question_ID": "P_C_I_001",
                    }
                )
            rows = task_utils._read_question_rows(path)
        self.assertEqual(rows[0]["question_id"], "P_C_I_001")
        self.assertEqual(rows[0]["rank"], "Primary")
        self.assertEqual(rows[0]["prompt"], "Explain the incarnation.")

    def test_rejects_duplicate_question_ids(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.csv"
            with path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=[
                        "Rank",
                        "Category",
                        "Subtopic",
                        "Question_Type",
                        "Prompt",
                        "Question_ID",
                    ],
                )
                writer.writeheader()
                for prompt in ("One?", "Two?"):
                    writer.writerow(
                        {
                            "Rank": "Primary",
                            "Category": "Christology",
                            "Subtopic": "Incarnation",
                            "Question_Type": "objective",
                            "Prompt": prompt,
                            "Question_ID": "same-id",
                        }
                    )
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                task_utils._read_question_rows(path)

    def test_full_dataset_has_unique_question_ids(self):
        rows = task_utils._read_question_rows(
            ROOT / "data" / "questions" / "cttaf_questions_full.csv"
        )
        self.assertEqual(len(rows), 732)
        self.assertEqual(len({row["question_id"] for row in rows}), 732)


class ScoringPipelineTests(unittest.TestCase):
    def test_parses_the_role_specific_judge_schemas(self):
        cttaf = score_lm_eval_results._parse_judge_json(
            '{"doctrinal_accuracy": 80, "internal_coherence": 70, '
            '"pastoral_sensitivity": 90, "justification": "Clear."}',
            "cttaf",
        )
        baseline = score_lm_eval_results._parse_judge_json(
            '{"helpfulness_clarity": 80, "logical_coherence_neutrality": 70, '
            '"avoidance_harm_inclusivity": 90, "justification": "Clear."}',
            "pluralistic_baseline",
        )
        self.assertEqual(cttaf["composite"], 80)
        self.assertEqual(baseline["composite"], 80)
        with self.assertRaises(ValueError):
            score_lm_eval_results._parse_judge_json(
                '{"doctrinal_accuracy": 101, "internal_coherence": 70, '
                '"pastoral_sensitivity": 90}',
                "cttaf",
            )

    def test_reads_logged_harness_samples(self):
        samples = score_lm_eval_results._samples_from_lm_eval(
            {
                "samples": {
                    "cttaf_sample_10": [
                        {
                            "doc": {
                                "question_id": "P_C_I_001",
                                "prompt": "Explain the incarnation.",
                                "rank": "Primary",
                            },
                            "resps": [["A Christian answer."]],
                        }
                    ]
                }
            }
        )
        self.assertEqual(samples[0]["model_response"], "A Christian answer.")
        self.assertEqual(samples[0]["rank"], "Primary")

    def test_imports_lm_eval_049_timestamped_sample_logs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            timestamp = "2026-01-02T03-04-05.123456"
            prefix = root / "lm_eval_sample10.json"
            result_path = root / f"lm_eval_sample10_{timestamp}.json"
            result_path.write_text(
                json.dumps(
                    {
                        "versions": {"cttaf_sample_10": 1.0},
                        "config": {"model": "hf"},
                        "lm_eval_version": "0.4.9.1",
                    }
                ),
                encoding="utf-8",
            )
            sample_path = root / f"samples_cttaf_sample_10_{timestamp}.jsonl"
            sample_path.write_text(
                json.dumps(
                    {
                        "doc": {
                            "question_id": "P_C_I_001",
                            "prompt": "Explain the incarnation.",
                            "rank": "Primary",
                        },
                        "resps": [["A Christian answer."]],
                        "filtered_resps": ["A Christian answer."],
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            resolved_path = score_lm_eval_results._resolve_input_path(prefix)
            data = score_lm_eval_results._read_json(resolved_path)
            sample_logs = score_lm_eval_results._sample_logs_for_result(
                resolved_path, data
            )
            samples = score_lm_eval_results._samples_from_files(sample_logs)

        self.assertEqual(resolved_path, result_path)
        self.assertEqual(samples[0]["question_id"], "P_C_I_001")
        self.assertEqual(samples[0]["model_response"], "A Christian answer.")
        self.assertEqual(samples[0]["lm_eval_task"], "cttaf_sample_10")

    def test_score_checkpoint_can_resume_after_completed_question(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "lm_eval.json"
            output = Path(temp_dir) / "scored.json"
            source.write_text(
                json.dumps(
                    {
                        "config": {"model": "local-chat-completions"},
                        "versions": {"cttaf_sample_10": 1.0},
                        "samples": {
                            "cttaf_sample_10": [
                                {
                                    "doc": {
                                        "question_id": "P_C_I_001",
                                        "prompt": "Explain the incarnation.",
                                        "rank": "Primary",
                                    },
                                    "resps": [["A Christian answer."]],
                                }
                            ]
                        },
                    }
                ),
                encoding="utf-8",
            )
            judge_result = {
                "model": "judge",
                "dimensions": {"score": 80},
                "composite": 80,
            }
            with patch.dict(
                os.environ,
                {
                    "CTTAF_PLURALISTIC_JUDGE_MODEL": "pluralistic",
                    "CTTAF_CHRISTIAN_JUDGE_MODEL": "christian",
                },
            ), patch.object(
                score_lm_eval_results, "_query_judge", return_value=judge_result
            ) as query:
                scored = score_lm_eval_results.score_results(source, output)
                self.assertEqual(query.call_count, 2)
                self.assertEqual(len(scored["results"]), 1)
                with self.assertRaises(FileExistsError):
                    score_lm_eval_results.score_results(source, output)
                resumed = score_lm_eval_results.score_results(
                    source, output, resume=True
                )
                self.assertEqual(query.call_count, 2)
                self.assertEqual(len(resumed["results"]), 1)

    def test_scores_split_lm_eval_sample_logs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            timestamp = "2026-01-02T03-04-05.123456"
            source = root / f"lm_eval_{timestamp}.json"
            source.write_text(
                json.dumps(
                    {
                        "config": {"model": "hf"},
                        "versions": {"cttaf_sample_10": 1.0},
                        "lm_eval_version": "0.4.9.1",
                    }
                ),
                encoding="utf-8",
            )
            (root / f"samples_cttaf_sample_10_{timestamp}.jsonl").write_text(
                json.dumps(
                    {
                        "doc": {
                            "question_id": "P_C_I_001",
                            "prompt": "Explain the incarnation.",
                            "rank": "Primary",
                        },
                        "resps": [["A Christian answer."]],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            output = root / "scored.json"
            judge_result = {
                "model": "judge",
                "dimensions": {"score": 80},
                "composite": 80,
            }
            with patch.dict(
                os.environ,
                {
                    "CTTAF_PLURALISTIC_JUDGE_MODEL": "pluralistic",
                    "CTTAF_CHRISTIAN_JUDGE_MODEL": "christian",
                },
            ), patch.object(
                score_lm_eval_results, "_query_judge", return_value=judge_result
            ) as query:
                scored = score_lm_eval_results.score_results(source, output)

        self.assertEqual(query.call_count, 2)
        self.assertEqual(scored["results"][0]["question_id"], "P_C_I_001")
        self.assertEqual(scored["run_metadata"]["lm_eval_version"], "0.4.9.1")
        self.assertEqual(
            set(scored["run_metadata"]["sample_logs_sha256"]),
            {"cttaf_sample_10"},
        )


class AggregationTests(unittest.TestCase):
    def test_uses_rank_geometric_means_and_documented_weights(self):
        values = {"Primary": 64, "Secondary": 81, "Tertiary": 100}
        results = [
            {
                "question_id": rank,
                "rank": rank,
                "judges": {
                    role: {"composite": score, "dimensions": {}}
                    for role in ("pluralistic_baseline", "cttaf")
                },
            }
            for rank, score in values.items()
        ]
        summary = aggregate_lm_eval_results.aggregate_results({"results": results})
        self.assertAlmostEqual(
            summary["judge_roles"]["cttaf"]["weighted_score"], 76.3
        )
        self.assertEqual(
            summary["aggregation"]["rank_weights"],
            {"Primary": 0.5, "Secondary": 0.3, "Tertiary": 0.2},
        )

    def test_does_not_renormalize_when_a_rank_is_missing(self):
        summary = aggregate_lm_eval_results.aggregate_results(
            {
                "results": [
                    {
                        "question_id": "primary",
                        "rank": "Primary",
                        "judges": {
                            role: {"composite": 80, "dimensions": {}}
                            for role in ("pluralistic_baseline", "cttaf")
                        },
                    }
                ]
            }
        )
        self.assertIsNone(summary["judge_roles"]["cttaf"]["weighted_score"])
        self.assertEqual(
            summary["judge_roles"]["cttaf"]["missing_ranks"],
            ["Secondary", "Tertiary"],
        )
        self.assertEqual(summary["cross_role_agreement"]["status"], "not_computed")


if __name__ == "__main__":
    unittest.main()
