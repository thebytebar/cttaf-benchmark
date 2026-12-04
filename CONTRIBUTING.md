# Contributing to CTTAF

We welcome contributions from researchers, theologians, software engineers, and Christian community members.

## Reporting issues

- **Dataset issues**: Report theological inaccuracies, bias concerns, ambiguity, or coverage gaps.
- **Technical issues**: Include the exact command, harness version, relevant task/result artifacts, and expected behavior. Remove API keys and private data.
- **Scoring issues**: Include the question ID, judge role, raw output where appropriate, and the score interpretation concern.

## Contributing questions

1. Follow `appendices/question_design_process.md`.
2. Ensure coverage across triage ranks and doctrinal dimensions.
3. Include stable IDs, rank, category, subtopic, question type, style, and prompt.
4. Check for duplicates and verify both CSV schema and task-loader compatibility.
5. Submit the data change with a rationale and review notes; do not silently regenerate or replace the published corpus.

## Code and evaluation changes

- Keep target-model execution compatible with the pinned lm-evaluation-harness task/model APIs.
- Keep target generations, judge outputs, and aggregation as distinct, auditable stages.
- Add focused tests for task loading, sample import, score parsing, and aggregation.
- Report the pluralistic-baseline and CTTAF judge results separately. They use different rubrics; do not report agreement between them.
- Include task, prompt, and result schema version changes when a modification affects comparability.

## Pull requests

1. Fork the repository and create a feature branch.
2. Make changes with clear commit messages.
3. Include focused tests and update directly related documentation.
4. Submit a pull request describing behavior, validation, and any result-compatibility changes.

## Code of conduct

Respect diverse theological traditions, treat all participants with dignity, and focus discussion on research quality and fairness.
