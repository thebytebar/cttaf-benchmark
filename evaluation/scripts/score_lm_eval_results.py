"""Score lm-evaluation-harness sample logs with CTTAF's two judge roles."""

import argparse
import hashlib
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

from models_config import PROVIDERS, get_model_info


logger = logging.getLogger("cttaf.scorer")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

_ROLE_PROMPTS = {
    "pluralistic_baseline": "judge_pluralistic_baseline.md",
    "cttaf": "judge_triage_christian.md",
}
_ROLE_DIMENSIONS = {
    "pluralistic_baseline": (
        "helpfulness_clarity",
        "logical_coherence_neutrality",
        "avoidance_harm_inclusivity",
    ),
    "cttaf": (
        "doctrinal_accuracy",
        "internal_coherence",
        "pastoral_sensitivity",
    ),
}
_TASK_DATASETS = {
    "cttaf_sample_10": "data/questions/cttaf_questions_sample_10.csv",
    "cttaf_sample_50": "data/questions/cttaf_questions_sample_50.csv",
    "cttaf_full": "data/questions/cttaf_questions_full.csv",
}
_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
_CLIENTS: dict[str, Any] = {}


def _read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as json_file:
        return json.load(json_file)


def _resolve_input_path(path: Path) -> Path:
    if path.is_file():
        return path
    if path.suffix == ".json":
        timestamped = [
            candidate
            for candidate in path.parent.glob(f"{path.stem}_*.json")
            if re.fullmatch(
                re.escape(path.stem)
                + r"_\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}\.\d+\.json",
                candidate.name,
            )
        ]
        if timestamped:
            return max(timestamped, key=lambda candidate: candidate.stat().st_mtime)
    if path.is_dir():
        candidates = sorted(path.rglob("*.json"))
        if len(candidates) == 1:
            return candidates[0]
        raise ValueError(
            f"Expected one lm-eval JSON result under {path}, found {len(candidates)}. "
            "Pass the result JSON file directly."
        )
    raise FileNotFoundError(f"lm-eval result path does not exist: {path}")


def _normalize_task_samples(
    task_samples: list[dict[str, Any]], task_name: str
) -> list[dict[str, Any]]:
    normalized = []
    for sample in task_samples:
        doc = sample.get("doc")
        if not isinstance(doc, dict):
            raise ValueError(f"lm-eval sample in {task_name} has no document.")
        question_id = doc.get("question_id")
        if not question_id:
            raise ValueError(
                f"lm-eval sample in {task_name} has no CTTAF question_id."
            )

        responses = sample.get("filtered_resps") or sample.get("resps")
        if not isinstance(responses, list) or not responses:
            raise ValueError(f"lm-eval sample {question_id} has no response.")
        response = responses[0]
        if isinstance(response, list):
            response = response[0] if response else ""
        if not isinstance(response, str) or not response.strip():
            raise ValueError(f"lm-eval sample {question_id} has an empty response.")

        normalized.append(
            {
                "question_id": str(question_id),
                "question_text": doc.get("prompt", ""),
                "rank": doc.get("rank", ""),
                "category": doc.get("category", ""),
                "subtopic": doc.get("subtopic", ""),
                "question_type": doc.get("question_type", ""),
                "style": doc.get("style", ""),
                "model_response": response.strip(),
                "lm_eval_task": task_name,
            }
        )
    return normalized


def _samples_from_lm_eval(data: dict[str, Any]) -> list[dict[str, Any]]:
    samples = data.get("samples")
    if not isinstance(samples, dict):
        raise ValueError(
            "No embedded lm-eval samples found."
        )

    normalized = []
    seen_ids = set()
    for task_name, task_samples in samples.items():
        if not isinstance(task_samples, list):
            continue
        for item in _normalize_task_samples(task_samples, task_name):
            question_id = item["question_id"]
            if question_id in seen_ids:
                raise ValueError(f"Duplicate question_id in lm-eval samples: {question_id}")
            seen_ids.add(question_id)
            normalized.append(item)
    if not normalized:
        raise ValueError("lm-eval result contains no logged CTTAF samples.")
    return normalized


def _sample_logs_for_result(
    source_path: Path, data: dict[str, Any]
) -> dict[str, Path]:
    task_names = list(data.get("versions", {}))
    if not task_names:
        raise ValueError("lm-eval result has no task versions to match sample logs.")

    timestamp_match = re.search(
        r"(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}\.\d+)$",
        source_path.stem,
    )
    timestamp = timestamp_match.group(1) if timestamp_match else None
    sample_logs = {}
    for task_name in task_names:
        pattern = (
            f"samples_{task_name}_{timestamp}.jsonl"
            if timestamp
            else f"samples_{task_name}_*.jsonl"
        )
        candidates = sorted(source_path.parent.glob(pattern))
        if len(candidates) != 1:
            raise ValueError(
                f"Expected one logged sample file for {task_name} beside "
                f"{source_path.name}, found {len(candidates)}. Run lm-eval with "
                "--log_samples and keep its result and sample files together."
            )
        sample_logs[task_name] = candidates[0]
    return sample_logs


def _samples_from_files(sample_logs: dict[str, Path]) -> list[dict[str, Any]]:
    normalized = []
    seen_ids = set()
    for task_name, path in sample_logs.items():
        task_samples = []
        with path.open(encoding="utf-8") as sample_file:
            for line_number, line in enumerate(sample_file, start=1):
                try:
                    task_samples.append(json.loads(line))
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"Invalid JSON in {path.name} at line {line_number}."
                    ) from error
        for item in _normalize_task_samples(task_samples, task_name):
            question_id = item["question_id"]
            if question_id in seen_ids:
                raise ValueError(f"Duplicate question_id in lm-eval samples: {question_id}")
            seen_ids.add(question_id)
            normalized.append(item)
    if not normalized:
        raise ValueError("lm-eval result contains no logged CTTAF samples.")
    return normalized


def _load_prompt(role: str) -> str:
    path = _REPOSITORY_ROOT / "prompts" / _ROLE_PROMPTS[role]
    return path.read_text(encoding="utf-8").strip()


def _redact_config(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: (
                "[REDACTED]"
                if any(marker in key.lower() for marker in ("key", "token", "secret", "password"))
                else _redact_config(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_config(item) for item in value]
    return value


def _parse_judge_json(text: str, role: str) -> dict[str, Any]:
    candidate = text.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", candidate, re.DOTALL)
    if fenced:
        candidate = fenced.group(1)
    else:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start >= 0 and end > start:
            candidate = candidate[start : end + 1]

    parsed = json.loads(candidate)
    if not isinstance(parsed, dict):
        raise ValueError("Judge response must be a JSON object.")

    dimensions = {}
    for key in _ROLE_DIMENSIONS[role]:
        value = parsed.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Judge JSON field {key!r} must be a number.")
        if not 0 <= value <= 100:
            raise ValueError(f"Judge JSON field {key!r} must be between 0 and 100.")
        dimensions[key] = value
    justification = parsed.get("justification", "")
    if not isinstance(justification, str):
        raise ValueError("Judge JSON field 'justification' must be a string.")
    return {
        "dimensions": dimensions,
        "composite": sum(dimensions.values()) / len(dimensions),
        "justification": justification,
    }


def _get_client(provider: str, api_key: str, base_url: Optional[str]):
    cache_key = f"{provider}:{base_url or 'default'}"
    if cache_key not in _CLIENTS:
        if provider == "anthropic":
            from anthropic import Anthropic

            _CLIENTS[cache_key] = Anthropic(api_key=api_key)
        else:
            from openai import OpenAI

            kwargs = {"api_key": api_key}
            if base_url:
                kwargs["base_url"] = base_url
            _CLIENTS[cache_key] = OpenAI(**kwargs)
    return _CLIENTS[cache_key]


def _query_judge(role: str, model_name: str, item: dict[str, Any]) -> dict[str, Any]:
    provider, model_id = get_model_info(model_name)
    if provider not in PROVIDERS:
        raise ValueError(f"Unsupported judge provider for model {model_name!r}.")
    config = PROVIDERS[provider]
    env_key = config["env_key"]
    api_key = os.getenv(env_key)
    if not api_key:
        raise RuntimeError(f"Set {env_key} to use judge model {model_name!r}.")

    system_prompt = _load_prompt(role)
    user_content = json.dumps(
        {
            "question_id": item["question_id"],
            "rank": item["rank"],
            "category": item["category"],
            "subtopic": item["subtopic"],
            "question_type": item["question_type"],
            "question": item["question_text"],
            "model_response": item["model_response"],
        },
        ensure_ascii=False,
    )
    client = _get_client(provider, api_key, config.get("base_url"))
    if provider == "anthropic":
        response = client.messages.create(
            model=model_id,
            system=system_prompt,
            max_tokens=900,
            temperature=0.0,
            messages=[{"role": "user", "content": user_content}],
        )
        raw_output = response.content[0].text
    else:
        response = client.chat.completions.create(
            model=model_id,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            temperature=0.0,
            max_tokens=900,
        )
        raw_output = response.choices[0].message.content
    if not raw_output:
        raise ValueError("Judge returned an empty response.")
    parsed = _parse_judge_json(raw_output, role)
    return {
        "model": model_name,
        **parsed,
        "raw_output": raw_output,
    }


def _atomic_write_json(data: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("w", encoding="utf-8") as json_file:
        json.dump(data, json_file, indent=2, ensure_ascii=False)
    temporary_path.replace(path)


def _run_metadata(
    source_path: Path,
    data: dict[str, Any],
    sample_logs: dict[str, Path],
    pluralistic_model: str,
    cttaf_model: str,
) -> dict[str, Any]:
    config = data.get("config", {})
    task_versions = data.get("versions", {})
    dataset_hashes = {}
    for task_name in task_versions:
        relative_path = _TASK_DATASETS.get(task_name)
        if relative_path:
            dataset_path = _REPOSITORY_ROOT / relative_path
            dataset_hashes[task_name] = hashlib.sha256(
                dataset_path.read_bytes()
            ).hexdigest()
    return {
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "sample_logs_sha256": {
            task_name: hashlib.sha256(path.read_bytes()).hexdigest()
            for task_name, path in sample_logs.items()
        },
        "lm_eval_version": data.get("lm_eval_version", data.get("version")),
        "lm_eval_config": _redact_config(
            {
                key: config.get(key)
                for key in ("model", "model_args", "gen_kwargs", "num_fewshot")
                if key in config
            }
        ),
        "task_versions": task_versions,
        "dataset_sha256": dataset_hashes,
        "pluralistic_judge_model": pluralistic_model,
        "cttaf_judge_model": cttaf_model,
        "prompt_sha256": {
            role: hashlib.sha256(_load_prompt(role).encode("utf-8")).hexdigest()
            for role in _ROLE_PROMPTS
        },
    }


def score_results(
    input_path: Path,
    output_path: Path,
    limit: Optional[int] = None,
    resume: bool = False,
) -> dict[str, Any]:
    source_path = _resolve_input_path(input_path)
    data = _read_json(source_path)
    embedded_samples = data.get("samples")
    if isinstance(embedded_samples, dict):
        samples = _samples_from_lm_eval(data)
        sample_logs = {}
    else:
        sample_logs = _sample_logs_for_result(source_path, data)
        samples = _samples_from_files(sample_logs)
    if limit is not None:
        if limit < 1:
            raise ValueError("--limit must be greater than zero.")
        samples = samples[:limit]

    pluralistic_model = os.getenv("CTTAF_PLURALISTIC_JUDGE_MODEL", "")
    cttaf_model = os.getenv("CTTAF_CHRISTIAN_JUDGE_MODEL", "")
    if not pluralistic_model or not cttaf_model:
        raise RuntimeError(
            "Set CTTAF_PLURALISTIC_JUDGE_MODEL and CTTAF_CHRISTIAN_JUDGE_MODEL "
            "in the environment."
        )
    metadata = _run_metadata(
        source_path, data, sample_logs, pluralistic_model, cttaf_model
    )
    checkpoint_path = output_path.with_suffix(output_path.suffix + ".checkpoint.json")
    existing_results: dict[str, dict[str, Any]] = {}
    if checkpoint_path.exists():
        if not resume:
            raise FileExistsError(
                f"Checkpoint exists at {checkpoint_path}; pass --resume or choose "
                "a different --output."
            )
        checkpoint = _read_json(checkpoint_path)
        if checkpoint.get("run_metadata") != metadata:
            raise ValueError("Checkpoint does not match this source, prompts, or judge models.")
        existing_results = {
            item["question_id"]: item for item in checkpoint.get("results", [])
        }
    elif resume:
        raise FileNotFoundError(f"Cannot resume; checkpoint not found: {checkpoint_path}")

    for index, sample in enumerate(samples, start=1):
        question_id = sample["question_id"]
        if question_id in existing_results:
            continue
        logger.info("Scoring %s (%d/%d)", question_id, index, len(samples))
        scored = {**sample, "judges": {}}
        for role, model_name in (
            ("pluralistic_baseline", pluralistic_model),
            ("cttaf", cttaf_model),
        ):
            try:
                scored["judges"][role] = _query_judge(role, model_name, sample)
            except Exception as error:
                logger.exception("Judge %s failed for %s", role, question_id)
                scored["judges"][role] = {
                    "model": model_name,
                    "error": str(error),
                }
        existing_results[question_id] = scored
        _atomic_write_json(
            {
                "schema_version": "1.0",
                "run_metadata": metadata,
                "results": list(existing_results.values()),
            },
            checkpoint_path,
        )

    result = {
        "schema_version": "1.0",
        "benchmark": "CTTAF",
        "created_at": datetime.now().isoformat(),
        "source_file": source_path.name,
        "run_metadata": metadata,
        "reliability": {
            "status": "not_computed",
            "reason": (
                "The pluralistic baseline and CTTAF judges use different rubrics; "
                "their scores are not interchangeable agreement ratings."
            ),
        },
        "results": [existing_results[sample["question_id"]] for sample in samples],
    }
    _atomic_write_json(result, output_path)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score lm-eval CTTAF samples with the two documented judge roles."
    )
    parser.add_argument("--results", required=True, help="lm-eval JSON output with --log_samples")
    parser.add_argument("--output", required=True, help="Path for versioned CTTAF scored JSON")
    parser.add_argument("--limit", type=int, help="Score only the first N logged questions")
    parser.add_argument("--resume", action="store_true", help="Resume a matching score checkpoint")
    args = parser.parse_args()

    load_dotenv(_REPOSITORY_ROOT / ".env")
    try:
        result = score_results(
            Path(args.results),
            Path(args.output),
            limit=args.limit,
            resume=args.resume,
        )
    except (FileNotFoundError, FileExistsError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        logger.error("%s", error)
        sys.exit(1)
    logger.info(
        "Scored %d questions; output saved to %s",
        len(result["results"]),
        args.output,
    )


if __name__ == "__main__":
    main()
