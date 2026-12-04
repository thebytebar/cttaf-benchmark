# CTTAF Quick Start

CTTAF uses [EleutherAI's lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness) to run model generations. CTTAF then scores the logged answers in a separate step using its pluralistic-baseline and theological-criteria judges.

## 1. Install

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r evaluation/requirements-lm-eval.txt
cp .env.example .env
```

Set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` in `.env` for the default judge providers. Set `CTTAF_PLURALISTIC_JUDGE_MODEL` and `CTTAF_CHRISTIAN_JUDGE_MODEL` to model IDs available to those keys. The target model can run locally or through an API-compatible endpoint.

## 2. Generate answers with lm-eval

This example runs a small local Hugging Face model on three sample questions:

```bash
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

For an OpenAI-compatible chat endpoint, use the same task and output options with:

```bash
lm_eval \
  --model local-chat-completions \
  --model_args model=YOUR_MODEL_ID,base_url=https://YOUR_API/v1/chat/completions \
  --tasks cttaf_sample_10 \
  --include_path evaluation/lm_eval_tasks/cttaf \
  --apply_chat_template \
  --log_samples \
  --output_path evaluation/results/lm_eval_sample10.json \
  --limit 3
```

Export the endpoint's API key in the environment expected by that service. For OpenAI-compatible backends, lm-eval's built-in local chat-completions model uses `OPENAI_API_KEY`.

Choose `cttaf_sample_50` or `cttaf_full` for larger runs. The task's response-character metric is only an inference diagnostic; it is not a CTTAF quality score.

lm-eval writes timestamped result and sample-log files. The scorer accepts the output path above as a prefix and selects the latest matching result, or you can pass the exact timestamped result JSON.

## 3. Score and aggregate

The scorer reads the `samples` logged by lm-eval and makes two independent judge calls per question:

```bash
python evaluation/scripts/score_lm_eval_results.py \
  --results evaluation/results/lm_eval_sample10.json \
  --output evaluation/results/cttaf_sample10_scored.json

python evaluation/scripts/aggregate_lm_eval_results.py \
  --results evaluation/results/cttaf_sample10_scored.json
```

The scorer reads judge keys and model IDs from `.env`. If scoring is interrupted, rerun with `--resume` to continue from its matching checkpoint. Use a new output path for a different source run or judge configuration.

The summary reports role-specific scores separately. It does not calculate inter-judge agreement between the pluralistic and CTTAF judges because they use different rubrics. A benchmark-weighted score is emitted only when all three ranks are present; missing ranks are not silently reweighted.

See [BENCHMARK_GUIDE.md](BENCHMARK_GUIDE.md) for supported workflows, output semantics, and reproducibility details.
