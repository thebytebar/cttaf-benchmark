"""Dataset and diagnostic metric helpers for the CTTAF lm-eval tasks."""

import csv
from pathlib import Path
from typing import Any, Optional


_REQUIRED_COLUMNS = {
    "Rank",
    "Category",
    "Subtopic",
    "Question_Type",
    "Prompt",
    "Question_ID",
}


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _read_question_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        fields = set(reader.fieldnames or [])
        missing = _REQUIRED_COLUMNS - fields
        if missing:
            raise ValueError(
                f"CTTAF question CSV is missing required columns: {sorted(missing)}"
            )

        rows = []
        seen_ids = set()
        for row_number, row in enumerate(reader, start=2):
            question_id = (row.get("Question_ID") or "").strip()
            prompt = (row.get("Prompt") or "").strip()
            if not question_id or not prompt:
                raise ValueError(
                    f"CTTAF question CSV row {row_number} needs Question_ID and Prompt."
                )
            if question_id in seen_ids:
                raise ValueError(f"Duplicate CTTAF Question_ID: {question_id}")
            seen_ids.add(question_id)
            rows.append(
                {
                    "question_id": question_id,
                    "rank": (row.get("Rank") or "").strip(),
                    "category": (row.get("Category") or "").strip(),
                    "subtopic": (row.get("Subtopic") or "").strip(),
                    "question_type": (row.get("Question_Type") or "").strip(),
                    "prompt": prompt,
                    "style": (row.get("Style") or "").strip(),
                }
            )
    if not rows:
        raise ValueError(f"CTTAF question CSV contains no questions: {path}")
    return rows


def load_cttaf_dataset(
    metadata: Optional[dict[str, Any]] = None,
    questions_file: Optional[str] = None,
    **kwargs: Any,
):
    """Load one versioned CTTAF CSV as the task's test split."""
    from datasets import Dataset, DatasetDict

    metadata = metadata or {}
    questions_file = (
        questions_file
        or kwargs.get("questions_file")
        or metadata.get("questions_file")
    )
    if not questions_file:
        raise ValueError("Task metadata must define questions_file.")

    path = (_repository_root() / questions_file).resolve()
    if not path.is_relative_to(_repository_root()):
        raise ValueError("The configured question file must be inside the repository.")
    if not path.is_file():
        raise FileNotFoundError(f"CTTAF question file not found: {path}")
    return DatasetDict({"test": Dataset.from_list(_read_question_rows(path))})


def response_characters(references: Any, predictions: Any, **_: Any) -> int:
    """Return a diagnostic output length; this is not a CTTAF quality score."""
    if isinstance(predictions, list):
        predictions = predictions[0] if predictions else ""
    return len(str(predictions or ""))
