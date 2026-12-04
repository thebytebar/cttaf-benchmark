# Running the CTTAF Benchmark

CTTAF separates model execution from theological scoring:

1. **lm-evaluation-harness** runs each target model on the versioned CTTAF task and logs the prompts and generated responses.
2. **CTTAF's scorer** reads those logged samples and independently evaluates them with the pluralistic-baseline and triage-informed Christian judge roles.
3. **CTTAF's aggregator** reports the two rubric-specific score sets separately.

This separation lets researchers use supported local Hugging Face models and OpenAI-compatible inference APIs without changing CTTAF's domain-specific rubric.

## Install

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r evaluation/requirements-lm-eval.txt
cp .env.example .env
```

Configure the two judge model IDs and the API keys for their providers in `.env`. The target model's credentials are configured separately according to its lm-eval backend.

## Validate and run a small local model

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

`--limit 3` performs actual inference on three questions. Remove it to run the selected sample in full. Use `cttaf_sample_50` or `cttaf_full` for the larger datasets.

## Use an OpenAI-compatible API

Set the endpoint's API key in the environment (the built-in lm-eval chat backend reads `OPENAI_API_KEY`), then run:

```bash
lm_eval \
  --model local-chat-completions \
  --model_args model=YOUR_MODEL_ID,base_url=https://YOUR_API/v1/chat/completions \
  --tasks cttaf_sample_50 \
  --include_path evaluation/lm_eval_tasks/cttaf \
  --apply_chat_template \
  --log_samples \
  --output_path evaluation/results/lm_eval_sample50.json
```

Other supported lm-eval backends can be used in the same way. Follow the selected backend's documentation for model IDs, authentication, tokenizers, and generation options. Do not put API keys in command-line arguments or result files.

lm-eval writes timestamped result and sample-log files. The scorer accepts the output path above as a prefix and selects the latest matching result, or you can pass the exact timestamped result JSON.

## Score and aggregate

After generation:

```bash
python evaluation/scripts/score_lm_eval_results.py \
  --results evaluation/results/lm_eval_sample50.json \
  --output evaluation/results/cttaf_sample50_scored.json

python evaluation/scripts/aggregate_lm_eval_results.py \
  --results evaluation/results/cttaf_sample50_scored.json
```

The scorer reads `CTTAF_PLURALISTIC_JUDGE_MODEL`, `CTTAF_CHRISTIAN_JUDGE_MODEL`, `OPENAI_API_KEY`, and `ANTHROPIC_API_KEY` from `.env`. Judge model IDs must be available to the configured provider keys; see `.env.example` and `evaluation/scripts/models_config.py`.

The scorer checkpoints after each question. If interrupted, rerun the same command with `--resume`; it refuses to resume if the source samples, judge models, or judge prompts changed. Use a new output path to start a distinct scoring run.

## Score interpretation

The lm-eval response-character metric is a generation diagnostic, **not** a model-quality measure. CTTAF's scorer produces:

- A mean of the three rubric dimensions for each question and judge role.
- A geometric mean across questions within each theological rank.
- A weighted sum of the three rank-specific geometric means (Primary 50%, Secondary 30%, Tertiary 20%).
- Separate summaries for the pluralistic-baseline and CTTAF judge roles.

The judge roles use different rubrics, so their scores are not interchangeable agreement ratings. The summary therefore does not report Cohen's kappa or ICC between them. The overall weighted score is null if any theological rank is absent; the rank weights are not silently renormalized.

## Reproducibility

Keep the lm-eval JSON output, the CTTAF scored JSON, the summary JSON, and the exact command. Record the model and provider version, inference parameters, question-set/task version, harness version, judge model IDs, and prompt versions with any reported result. lm-eval's sample log and CTTAF's result files contain full prompts and completions; review them for sensitive content before sharing.

The optional package set pins lm-evaluation-harness in `evaluation/requirements-lm-eval.txt`. For task and model-backend configuration details, see the [lm-evaluation-harness docs](https://lm-evaluation-harness.readthedocs.io/).
