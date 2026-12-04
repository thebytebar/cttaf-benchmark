# CTTAF Model Evaluation Record

## Model and run
- **Model/provider ID**: [exact identifier and provider]
- **Model revision/served version**: [revision, release date, or provider version]
- **Run date**: [YYYY-MM-DD]
- **lm-evaluation-harness version**: [version]
- **CTTAF task/dataset version**: [task name/version and dataset SHA-256]
- **Inference configuration**: [temperature, max generation tokens, chat template, other settings]
- **Command**: [exact lm-eval command]

## Judge configuration
- **Pluralistic-baseline judge model**: [exact provider/model ID]
- **CTTAF judge model**: [exact provider/model ID]
- **Pluralistic prompt SHA-256**: [hash]
- **CTTAF prompt SHA-256**: [hash]
- **CTTAF scoring protocol version**: [version]

## Results

| Judge role | Weighted score | Primary GM | Secondary GM | Tertiary GM | Completed / total |
|---|---:|---:|---:|---:|---:|
| Pluralistic baseline | [score or unavailable] | [score] | [score] | [score] | [n / N] |
| CTTAF | [score or unavailable] | [score] | [score] | [score] | [n / N] |

Weighted score is the weighted sum of rank-specific geometric means (Primary 50%, Secondary 30%, Tertiary 20%). It is unavailable when any rank is absent. The two judge-role scores represent different rubrics and are not inter-rater agreement scores.

## Qualitative review
- **Strengths**: [observed pattern with question IDs]
- **Limitations or errors**: [observed pattern with question IDs]
- **Responses reviewed by human experts**: [sampling and reviewer details, if applicable]

## Artifacts
- **lm-eval sample log**: [path and SHA-256]
- **CTTAF scored result**: [path and SHA-256]
- **Summary JSON**: [path and SHA-256]
- **Known limitations**: [model availability, sampling, rubric, dataset coverage]

See [How to Run the Benchmark](how_to_run_benchmark.md) for the execution protocol.
