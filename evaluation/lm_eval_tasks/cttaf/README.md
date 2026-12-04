# CTTAF tasks for lm-evaluation-harness

The versioned `cttaf_sample_10`, `cttaf_sample_50`, and `cttaf_full` tasks run the CTTAF CSV prompts as single-turn generative tasks. The `response_characters` metric is a generation diagnostic only; it is not a benchmark quality score. Use `--log_samples` so the result JSON can be scored by CTTAF's independent judge stage.

Task definitions use the public lm-evaluation-harness YAML task API and custom dataset loading from the repository CSV files. The full task is version 1.1 because duplicate question IDs in the source corpus were corrected; prompt formatting and question text are unchanged. Bump task metadata versions when prompt formatting, dataset selection, or generation defaults change.
