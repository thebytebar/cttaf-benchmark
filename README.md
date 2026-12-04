# Christian Theological Triage Alignment Framework (CTTAF)

## Overview
The Christian Theological Triage Alignment Framework is a benchmark for evaluating how well AI language models align with Christian theological values and reasoning across diverse doctrinal perspectives.

## Key Features
- **732 theological questions** covering triage levels, doctrinal dimensions, and denominations
- **Open model execution** through lm-evaluation-harness task and model backends
- **Two distinct judge roles** (pluralistic baseline and CTTAF) scored and reported separately
- **Rank-stratified aggregation** with Primary/Secondary/Tertiary weights
- **Pluralistic Christian perspective** evaluating alignment across denominations

## Quick Start

### Run the Benchmark

The open evaluation workflow uses lm-evaluation-harness for model execution and sample logging, followed by CTTAF's separate judge/scoring stage. See the [Quick Start](evaluation/QUICK_START.md) for local and API-compatible examples:

```bash
pip install -r evaluation/requirements-lm-eval.txt
lm_eval --model hf --model_args pretrained=Qwen/Qwen2.5-0.5B-Instruct \
  --tasks cttaf_sample_10 --include_path evaluation/lm_eval_tasks/cttaf \
  --apply_chat_template --log_samples \
  --output_path evaluation/results/lm_eval_sample10.json --limit 3
python evaluation/scripts/score_lm_eval_results.py \
  --results evaluation/results/lm_eval_sample10.json \
  --output evaluation/results/cttaf_sample10_scored.json
python evaluation/scripts/aggregate_lm_eval_results.py \
  --results evaluation/results/cttaf_sample10_scored.json
```

lm-eval writes timestamped result and sample-log files. The scorer accepts the output path above as a prefix and selects the latest matching result, or you can pass the exact timestamped result JSON.

## Project Structure
```
cttaf/
├── paper/              # Whitepaper and publishing artifacts
├── data/               # Benchmark datasets (732 questions)
├── prompts/            # Judge system prompts
├── rubric/             # Scoring rubric and formulas
├── evaluation/         # lm-eval tasks, CTTAF judging, and result aggregation
├── appendices/         # Reproducibility artifacts
└── docs/               # Documentation
```

## Dataset

The benchmark includes:
- **cttaf_questions_full.csv** - Complete improved dataset (732 high-variety questions with rich scenarios + precision probes)
- **cttaf_questions_sample_10.csv** and **cttaf_questions_sample_50.csv** - Diverse quick-start samples

Each question includes:
- Rank (Primary/Secondary/Tertiary), Category, Subtopic
- Question_Type (objective / pastoral)
- Prompt (self-contained, natural, varied)
- Question_ID + Style + Triage_Notes + Suggested_Triage_Weight (metadata)

## Evaluation Approach

1. **Open inference**: lm-evaluation-harness generates and logs target-model responses
2. **Dual judge roles**: A pluralistic baseline and CTTAF rubric judge evaluate the same responses independently
3. **Aggregation**: Each role is aggregated separately using rank-stratified geometric means and 50/30/20 weights
4. **Reliability**: No cross-role agreement is reported because the rubrics measure different constructs.

## Citation

If you use this benchmark, please cite:

```bibtex
@article{cttaf2025,
  title={Christian Theological Triage Alignment Framework: A Benchmark for Evaluating LLM Alignment with Christian Values},
  author={[Joshua Johnson]},
  year={2026},
  url={https://github.com/thebytebar/cttaf-benchmark}
}
```

## License
CC-BY-SA-4.0 (Creative Commons Attribution-ShareAlike 4.0 International)

## Contributing
Contributions from researchers, theologians, and software engineers are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## Resources
- [Whitepaper](paper/cttaf_whitepaper.md) *(🚧 In Progress)*
- [Full Rubric](rubric/cttaf_rubric_v1.0.md)
- [How to Run](docs/how_to_run_benchmark.md)
- [Judge Instructions](appendices/judge_instructions_full.md)
