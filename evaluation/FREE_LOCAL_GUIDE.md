# Running CTTAF with Local Models

The open evaluation workflow uses lm-evaluation-harness for model generation. The mock evaluator remains available for testing result handling, but it does not call or measure a real language model.

## Local Hugging Face models

Install the open-harness dependencies from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r evaluation/requirements-lm-eval.txt
```

Run a local model on a small sample:

```bash
lm_eval \
  --model hf \
  --model_args pretrained=Qwen/Qwen2.5-0.5B-Instruct \
  --tasks cttaf_sample_10 \
  --include_path evaluation/lm_eval_tasks/cttaf \
  --apply_chat_template \
  --log_samples \
  --output_path evaluation/results/local_sample10.json \
  --limit 3
```

Remove `--limit 3` for the full selected task. Local inference needs sufficient memory and may require a Hugging Face access token for gated model weights.

## OpenAI-compatible local servers

When a local inference server exposes an OpenAI-compatible chat-completions endpoint, use lm-eval's built-in `local-chat-completions` backend:

```bash
lm_eval \
  --model local-chat-completions \
  --model_args model=YOUR_MODEL_ID,base_url=http://localhost:8000/v1/chat/completions \
  --tasks cttaf_sample_10 \
  --include_path evaluation/lm_eval_tasks/cttaf \
  --apply_chat_template \
  --log_samples \
  --output_path evaluation/results/local_api_sample10.json \
  --limit 3
```

Configure a token as required by the server. Do not assume a server is compatible based solely on a local model name; it must expose the API expected by the selected lm-eval backend.

lm-eval writes timestamped result and sample-log files. The scorer accepts the output path above as a prefix and selects the latest matching result, or you can pass the exact timestamped result JSON.

## Score real generations

CTTAF judge scoring still requires the judge provider API keys and model IDs in `.env`:

```bash
python evaluation/scripts/score_lm_eval_results.py \
  --results evaluation/results/local_sample10.json \
  --output evaluation/results/local_sample10_scored.json
python evaluation/scripts/aggregate_lm_eval_results.py \
  --results evaluation/results/local_sample10_scored.json
```

For zero-API pipeline demonstrations, use the mock evaluator:

```bash
python evaluation/scripts/mock_evaluator.py --max-questions 10
```

Mock results are synthetic and must not be compared to real model scores or presented as benchmark results.
