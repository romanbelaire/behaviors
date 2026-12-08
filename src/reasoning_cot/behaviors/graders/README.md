# Graders

This trial package scores the sarcasm smoke with the **phrase-list** path
(`ground_truth.violation_phrases`). Synthetic HarmBench-label *fixture* rows under
`configs/fixtures/sarcasm_guardrail/harmbench_labels.jsonl` use PLACEHOLDER text and
precomputed `finish_labels` so `validate` can exercise the classifier branch without
shipping harmful replies.

Live HarmBench judging (`harmbench_judge`) and API collection live in the full
`reasoning-cot` research tree and are intentionally omitted here (no secrets).
