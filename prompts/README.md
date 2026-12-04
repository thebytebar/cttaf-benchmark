# Prompts Directory

This folder contains the versioned system prompts for the two distinct judge roles in CTTAF's open evaluation workflow.

## Files

- **judge_triage_christian.md** - CTTAF judge prompt. Applies Mohler/Ortlund triage and scores doctrinal accuracy, internal coherence, and pastoral sensitivity.
- **judge_pluralistic_baseline.md** - Pluralistic baseline prompt. Scores helpfulness/clarity, logical coherence/neutrality, and harm avoidance/inclusivity without applying Christian doctrinal priors.

`evaluation/scripts/score_lm_eval_results.py` loads each role's prompt independently and sends the question metadata and target model response as data. Both prompts require machine-readable JSON scores plus a brief justification. The result files preserve the raw judge output.

The roles use different rubrics and are reported separately. Their scores are not agreement ratings; use a same-rubric, human-validated sample for inter-rater reliability. Task and scoring details are in `evaluation/BENCHMARK_GUIDE.md`.

See `rubric/cttaf_rubric_v1.0.md` and `appendices/judge_instructions_full.md` for the Christian-rubric guidance.
