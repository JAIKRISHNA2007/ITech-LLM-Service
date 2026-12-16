# M2 Evaluation Report

Golden set: 30 questions. Rerank logit threshold: -3.563051 (calibrated on this golden set; not a held-out estimate).

Baseline: vector retrieval only, no rewrite, no gate. Improved: standalone rewrite, BM25 + vector RRF, reranking and gate. Both use the same grounded generation prompt, router and scoring; answer cache disabled during measurement.

| Metric | Baseline | Improved |
|---|---:|---:|
| Right page in top 5 | 24/24 | 24/24 |
| Right page cited | 24/24 | 23/24 |
| Answer correct (phrase match / refusal) | 30/30 | 29/30 |
| Correct I don’t know | 6/6 | 6/6 |
| Wrong I don’t know | 0/24 | 0/24 |
| Median seconds / p95 seconds | 2.00 / 5.54 | 2.03 / 5.62 |
| Mean generation tokens / question | 1408.2 (30/30 known) | 1150.4 (29/30 known) |
| Mean all reported tokens / question | 1425.1 (30/30 known) | 4015.8 (29/30 known) |
| Equivalent paid generation USD / question | $0.000495 | $0.000441 |
| API errors | 0 | 1 |

## Retrieval ablation (one stage at a time)

| Stage | Right page in top 5 |
|---|---:|
| vector | 24/24 |
| hybrid | 24/24 |
| reranked | 24/24 |

Generation usage is reported by the provider. Missing usage is not estimated as zero. Paid comparison uses equivalent Gemini 3.5 Flash-Lite rates ($0.30 input / $2.50 output per million tokens; https://ai.google.dev/gemini-api/docs/pricing and https://lmprices.com/google/gemini-3.5-flash-lite). This excludes retrieval charges and is not a bill. Exact phrase matching may miss valid paraphrases; inspect all failures in eval_details.json.

## Failures and attempted fixes

### Q17 — What was missing from individuals before SVAMITVA that led to high property disputes?
- Expected: Property cards
- Observed baseline: property card [p.18] (remaining improved failure)
- Attempted improvement: threshold calibration evaluated; inspect missed answerable question.
- Observed improved: API error: HTTPException (correct: False; page cited: False).
- API error: HTTPException. Human review: pending.

Only 1 distinct failures were observed in this run; no additional failures have been fabricated.
