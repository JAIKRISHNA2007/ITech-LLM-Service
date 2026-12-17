# M2 Evaluation Report

Golden set: 30 questions (12 text, 6 table, 6 scan, 6 unanswerable). Rerank logit threshold: -3.563051, calibrated on this golden set; not a held-out estimate. The baseline uses vector retrieval only, with no gate or rewrite. The improved pipeline uses BM25 + vector RRF, reranking, gate and rewrite for follow-ups. Both use the same corrected grounded generation prompt, router and phrase/refusal scoring. Answer cache is disabled during measurement.

| Metric | Baseline | Improved |
|---|---:|---:|
| Right page in top 5 | 24/24 | 24/24 |
| Right page cited | 24/24 | 23/24 |
| Answer correct (phrase match / refusal) | 30/30 | 29/30 |
| Correct I don't know | 6/6 | 6/6 |
| Wrong I don't know | 0/24 | 0/24 |
| Median seconds / p95 seconds | 2.00 / 5.54 | 2.03 / 5.62 |
| Mean generation tokens / question | 1408.2 (30/30 known) | 1150.4 (29/30 known) |
| Mean all reported tokens / question | 1425.1 (30/30 known) | 4015.8 (29/30 known) |
| Equivalent paid generation USD / question | $0.000495 | $0.000441 |
| API errors | 0 | 1 |

## Retrieval ablation (one stage at a time)

| Stage | Right page in top 5 |
|---|---:|
| Vector | 24/24 |
| Hybrid | 24/24 |
| Reranked | 24/24 |

No retrieval improvement was measurable on this small 13-chunk corpus. Generation usage is reported by providers; missing usage is not counted as zero. The paid comparison uses the previously recorded equivalent Gemini 3.5 Flash-Lite rates ($0.30 input / $2.50 output per million tokens; https://ai.google.dev/gemini-api/docs/pricing and https://lmprices.com/google/gemini-3.5-flash-lite). This is a generation-only cost estimate, not a bill; retrieval costs are excluded. Phrase matching may miss valid paraphrases. Raw final run data: [eval_details.json](eval_details.json).

## Failure review and changes

The first improved run scored 22/30 (73.33%), with eight answerable questions incorrectly refused. All 24 answerable questions cleared the gate, so lowering the threshold was not the appropriate fix. The prompt and citation assembly were revised so the model returns evidence chunk IDs and the backend constructs page citations. The following are observed examples from the earlier and final improved runs; they are not additional failures invented for the final evaluation.

| Question | Expected | Earlier improved response | Final improved response |
|---|---|---|---|
| Q01: When was the pilot phase launched? | 24 April 2020 | I don't know | 24th April 2020 [p.4] |
| Q03: What technology demarcates rural inhabited land? | Drone surveying | I don't know | Drone Surveying technology [p.4] |
| Q04: What ownership document is provided? | Property cards or title deeds | I don't know | Property Cards/Title Deeds [p.4] |
| Q08: How many states and UTs signed an MoU? | 31 | I don't know | 31 [p.11] |
| Q09: How many villages in the first physical distribution milestone? | 763 | I don't know | 763 [p.12] |
| Q15: What work monitored survey infrastructure before SVAMITVA? | Laborious ground-work | I don't know | laborious ground-work [p.18] |
| Q18: What tax is streamlined? | Property tax | I don't know | property taxes [p.18] |
| Q19: How many drone teams? | More than 400 | I don't know | 400+ [p.9] |

The same generation/citation change was applied to these cases, not question-specific answer rules. Q01, Q03 and Q04 are supported by the original parsed page 4; Q19 is supported by the scan output for page 9. The final run has zero incorrect refusals. The before/after development comparison is not the same as the final baseline comparison; both final variants use the corrected generation logic.

### Q17 — Remaining full-run failure and retest

Question: What was missing from individuals before SVAMITVA that led to high property disputes?

- Expected: property card(s), page 18.
- Baseline: `property card [p.18]` (correct).
- Improved full run: `API error: HTTPException`. Gemini and Groq logged HTTPStatusError and NVIDIA logged AttributeError. The precise underlying provider failures were not established.
- Separate local retest: `property card [p.18]`, `found: true`, source `SVAMITVA reform booklet (May 2023).pdf`, page 18. The returned evidence explicitly states that disputes were high due to the absence of property cards with individuals.

The successful retest does not replace the original measured failure. The full improved score remains 29/30 (96.67%). The full evaluation exited nonzero because of one API error even though the accuracy exceeded 70%.

## CI verification

- [Working main run](https://github.com/JAIKRISHNA2007/ITech-LLM-Service/actions/runs/49698744635): 30 unit tests passed, 10/10 evaluation answers correct, no API errors; green.
- [Deliberate regression run](https://github.com/JAIKRISHNA2007/ITech-LLM-Service/actions/runs/49703299677): 30 unit tests passed, 2/10 answers correct, no API errors; exit code 1. The refusal-only prompt was confined to `m2-ci-gate-demo`, not merged into main.

Evidence is embedded in [README.md](README.md). M2 live Render verification was completed on 16 December 2026.

## Live Render validation — 16 December 2026

Deployment of commit `74ca936` succeeded. All three requests to the public `/answer` endpoint returned HTTP 200:

| Test | Observed | Result |
|---|---|---|
| Answerable question: pilot launch date | 24th April 2020 [p.4], found true, supporting quote | Pass |
| Unsupported telephone question | I don't know, found false, no citations | Pass |
| History-aware DigiLocker follow-up | view and download the property card [p.10], found true, supporting quote | Pass |

Screenshots: [Render](evidence/render_live.png), [answer](evidence/live_answer.png), [refusal](evidence/live_refusal.png), [follow-up](evidence/live_followup.png). These tests do not alter the final full-run 29/30 score.

## Parser review

Saved OCR and table outputs were compared with the original public booklet's extracted text, pages 9 and 18, respectively. The six scan facts and all four table topics are retained. The table includes duplicated cells and irregular spacing; the OCR has capitalization/line-break differences. This was a text-level verification, not a full visual audit, because page-image retrieval was unavailable. The rasterized scan simulation, original review flag, and failed Gemini vision attempt remain disclosed. See the README for the source and review details.


## Additional M2 refinements - 17 December 2026

- Gemini Vision successfully retested.
- Original pages 9 and 18 visually verified.
- Native image-based page 6 successfully processed.
- Experimental automatic parser detection tested separately.
- Previously failed Q17 passed three consecutive retests.
- Additional confidence gate and question rewriting experiments completed.
- All 30 existing automated tests passed.

Original evaluation results and production implementation remain unchanged. See [M2_REFINEMENT.md](M2_REFINEMENT.md) for detailed results and remaining limitations.
