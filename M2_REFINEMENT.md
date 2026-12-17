# M2 — Post-submission refinement

**Date:** 17 December 2026  
**Scope:** Supplemental experiments on `m2-refinement`, based on submitted commit `69c5efe`. The production RAG pipeline, original index, golden questions, evaluation results and deployed API were not changed.

## 1. Visual parser review and vision retest

The original public SVAMITVA booklet was inspected on pages 9 and 18, and compared with the earlier extracted content.

| Page | Review | Observed limitation |
|---|---|---|
| 9 | All six golden scan facts are supported by the original page: 400+ drone teams, approximately 2,000 personnel, 1:500 map scale, ±5 cm accuracy, 567 CORS stations and replacement of chain surveys. Gemini Vision successfully transcribed the page on retest. | Earlier OCR used an artificially rasterized version of this page. The cause of the earlier vision HTTP error was not established. |
| 18 | All four before/after table topics and their meaning were checked against the original page: lending, survey infrastructure, property disputes and property tax. | Earlier extraction contained duplicate cells and irregular spacing. |
| 6 | Original image-dominant objectives page: only eight native text words; RapidOCR recovered all six objectives. | Minor spacing errors and an extra character were observed. This is native embedded image text, not a verified physical scan. |

The standalone `m2_parser_refinement.py` experiment uses a native-word threshold and table candidates from PyMuPDF and pdfplumber to select text, table or image-based extraction automatically. It recognized the original page 9 as text and page 18 as a table, preserving the selected table in one chunk. The native page 6 scan test avoids having to simulate an image from a text page. The experimental parser is not yet integrated into the production ingestion pipeline; generalization to arbitrary PDFs has not been established.

Raw comparison: [refinement/parser_comparison.json](refinement/parser_comparison.json).

## 2. Provider reliability

The previously failed Q17 was retested three times, independently bypassing the answer cache. All three attempts returned `property card [p.18]`, with `found: true`. No router changes were made because the original provider failure did not recur. Its underlying cause remains unresolved; these tests do not establish that provider failures cannot happen again.

## 3. Individual stage evaluation

| Stage | Result | Interpretation |
|---|---|---|
| Vector search | 24/24 correct pages in top five | Original full-run trace |
| Hybrid search | 24/24 correct pages in top five | No measured page-recall gain on the small corpus |
| Reranking | 24/24 correct pages in top five | No measured page-recall gain on the small corpus |
| Confidence gate | 24/24 answerable accepted and 6/6 unanswerable rejected | Original reranker scores, in-sample threshold -3.563051 |
| Gate enabled vs disabled | 6/6 unsupported questions rejected by the gate; all six also refused by the generator without the gate | Targeted retest: the gate avoided six answer-generation calls, not an observed gain in refusal accuracy |
| Rewrite disabled | Q12: original ambiguous question returned “I don't know” | Targeted test with other stages unchanged |
| Rewrite enabled | Q12: standalone question named DigiLocker and returned the correct answer with page 10 | Contextual rewriting helped this particular follow-up |

The original full-run data are retained in `eval_details.json`. The targeted gate and rewrite experiments are reproducible with `m2_stage_refinement.py`, and their individual results are stored in [refinement/stage_ablation.json](refinement/stage_ablation.json). No independent held-out accuracy estimate or complete new end-to-end evaluation is claimed.

## 4. Production boundary

The submitted baseline score remains 30/30 and the submitted improved score remains 29/30 (96.67%). The later targeted retests supplement rather than replace those results. The experimental parser has not been adopted for production indexing. The original API behavior and deployment are unchanged. No frontend changes were made.
