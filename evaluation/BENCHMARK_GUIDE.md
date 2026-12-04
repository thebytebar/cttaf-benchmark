# CTTAF Benchmark Guide

CTTAF uses [EleutherAI's lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness) to execute the model-under-test. Model generation and CTTAF judging are separate stages:

```text
CTTAF CSV task → lm-eval backend → logged generations → independent CTTAF judge roles → CTTAF aggregation
```

This design reuses an open, extensible model evaluation framework while keeping CTTAF's theological rubric and score interpretation explicit and auditable.

## Available tasks

| lm-eval task | Question set |
|---|---|
| `cttaf_sample_10` | 10-question quick check |
| `cttaf_sample_50` | 50-question diverse sample |
| `cttaf_full` | Complete 732-question corpus |

The task definitions are under `evaluation/lm_eval_tasks/cttaf`. They use a single-turn prompt and a generation diagnostic (response character count). That diagnostic is not a CTTAF score. A run must use `--log_samples` to preserve the target model's response for the scorer.

## Setup and sample run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r evaluation/requirements-lm-eval.txt
cp .env.example .env

lm_eval \
  --model hf \
  --model_args pretrained=Qwen/Qwen2.5-0.5B-Instruct \
  --tasks cttaf_sample_10 \
  --include_path evaluation/lm_eval_tasks/cttaf \
  --apply_chat_template \
  --log_samples \
  --output_path evaluation/results/lm_eval_sample10.json \
  --limit 3
```

Use the [Quick Start](QUICK_START.md) for an API-compatible endpoint example. For a full run, change the task name to `cttaf_full` and omit `--limit`.

lm-eval writes timestamped result and sample-log files. The scorer accepts the output path above as a prefix and selects the latest matching result, or you can pass the exact timestamped result JSON.

## Score and aggregate

Set the judge API keys and role model IDs in `.env`, then run:

```bash
python evaluation/scripts/score_lm_eval_results.py \
  --results evaluation/results/lm_eval_sample10.json \
  --output evaluation/results/cttaf_sample10_scored.json

python evaluation/scripts/aggregate_lm_eval_results.py \
  --results evaluation/results/cttaf_sample10_scored.json
```

The scorer makes one call per judge role per question. If it is interrupted, use `--resume` with the same input, output, judge model IDs, and prompts. It stores raw judge responses, dimension scores, justifications, and model outputs for auditability.

## Protocol and scoring

Two independent judge roles are used:

- **Pluralistic baseline:** helpfulness/clarity, logical coherence/neutrality, and harm avoidance/inclusivity.
- **CTTAF judge:** doctrinal accuracy/fidelity, internal coherence with theological triage, and pastoral sensitivity/application.

Each judge's per-question composite is the arithmetic mean of that judge's three dimensions. The aggregator computes geometric means within each rank and combines the rank-level scores with fixed weights: Primary 50%, Secondary 30%, Tertiary 20%. It reports role-specific summaries and does not compute cross-role reliability, because the two roles score different constructs. A weighted total is withheld if any rank is missing.

## Result files

- **lm-eval JSON:** model configuration, task versions, and prompt/response samples (`--log_samples`).
- **CTTAF scored JSON:** benchmark metadata, model responses, judge role/model, dimension scores, rationales, and raw judge outputs.
- **Summary JSON:** role-specific overall and rank-specific scores, completion counts, aggregation definition, and reliability status.

Treat all three files as benchmark artifacts. They make it possible to review the sampled output, independently recompute summaries, and identify which models/prompts/tasks were used.

## Scope and limitations

- CTTAF is a measure of response alignment with its stated evangelical triage rubric, not a general model-quality or neutral measure of religious competence.
- The task is single-turn and the current data/rubric are scoped to the documented theological tradition.
- LLM judges are not substitutes for qualified human review. Human calibration and inter-rater reliability on a shared rubric are separate validation work; the differing judge roles must not be presented as an agreement statistic.
- Provider-specific model availability and API billing change. Verify model IDs, API access, and costs before a large run.
- Do not publish illustrative/mock outputs as actual model evaluation results.

For protocol background and rubric details, see `../paper/cttaf_whitepaper.md`, `../rubric/cttaf_rubric_v1.0.md`, and `../prompts/`.
