# ITech LLM Service — Milestones M1 & M2

**JAI KRISHNA S** | C3 Labs / AI Engineering Internship

A FastAPI service for streaming chat, structured payment extraction and document question answering. M2 extends the original M1 service with retrieval-augmented generation (RAG), source citations, confidence-based refusal and an automated evaluation gate.

## Links

- [GitHub repository](https://github.com/JAIKRISHNA2007/ITech-LLM-Service)
- [Render backend](https://itech-llm-service.onrender.com) · [Swagger UI](https://itech-llm-service.onrender.com/docs) · [Health](https://itech-llm-service.onrender.com/health)
- [Vercel M1 chat frontend](https://itech-llm-service-frontend.vercel.app)
- [Golden questions](golden.json) · [Evaluation report](report.md) · [Raw evaluation results](eval_details.json)

M1 was deployed and tested previously. M2 is deployed on Render (commit `74ca936`, 16 December 2026). Three live `/answer` tests returned HTTP 200 with the expected answer, refusal or follow-up response.

## Results at a glance

| Check | Result |
|---|---|
| Document index | 13 chunks × 2,048 dimensions |
| Automated tests | 30 passed (19 M1 + 11 M2) |
| Full improved RAG evaluation | 29/30 — 96.67% |
| Correct page retrieved | 24/24 |
| Correct page cited | 23/24 |
| Correct rejection of unanswerable questions | 6/6 |
| Working GitHub Actions evaluation | 10/10 — 100% |
| Deliberate CI gate failure | 2/10 — 20%; exit code 1 |
| Live `/answer` verification | 3/3 passed (answer, refusal, follow-up) |

## M1 — LLM service

The backend validates requests, checks its in-memory cache and calls Gemini, Groq or NVIDIA in fallback order. Chat uses server-sent events (SSE), with fallback possible before the first response chunk. Interrupted streams are not cached or combined across providers. Cached answers expire after one hour; the process holds up to 256 entries.

| Endpoint | Method | Purpose |
|---|---|---|
| `/health` | GET | Service status and configured providers |
| `/chat` | POST | Streaming conversational responses |
| `/extract` | POST | Structured name, amount and date extraction |
| `/answer` | POST | Document-grounded answers and citations |
| `/docs` | GET | Interactive API documentation |

### M1 provider benchmark

Measured on one direct streaming trial per provider, using the prompt “Explain what an LLM is in three sentences.” Cache and fallback were bypassed.

| Provider | Model | First content (s) | Total (s) | Successful trials | Status |
|---|---|---:|---:|---:|---|
| Gemini | `gemini-3.5-flash-lite` | 5.039 | 5.279 | 1/1 | OK |
| Groq | `openai/gpt-oss-20b` | 1.054 | 1.082 | 1/1 | OK |
| NVIDIA | `nvidia/nemotron-3.5-lightning-30b-a3b` | 3.667 | 4.323 | 1/1 | OK |

The earlier M1 work verified chat streaming, cache hits, provider fallback, local Docker, Render and the Vercel frontend. The Break the Bot exercise covered 29 cases and identified seven stumbles. Calendar validation was added to reject impossible dates in `/extract`, while preserving incomplete or ambiguous dates. The fix was verified with HTTP 422 for 30 February 2026, HTTP 200 for 28 February 2026, and 19 passing automated tests. Commits: `5699373`, `31f5cf6`.

## M2 — Chat with Your Document

### Document and scope

The project uses selected pages (4, 5, 9, 10, 11, 12, 14, 18, 20 and 22) of the public [SVAMITVA reform booklet (May 2023)](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/may/doc202351190201.pdf), relevant to rural land monitoring. Page 9 is rasterized to create an image-only scan test; it is a simulated scan, not an original physical scan. Page numbers are preserved. No private documents are sent to model providers.

### RAG architecture

```mermaid
flowchart TD
  subgraph Local[Local ingestion]
    A[Public PDF] --> B[Text extraction / tables / OCR]
    B --> C[120-word chunks, 30-word overlap, whole tables]
    C --> D[Embeddings and source metadata]
    D --> S[JSON chunks and NumPy vectors]
  end
  subgraph Hosted[FastAPI on Render]
    Q[Question and conversation history] --> R[Standalone question rewrite]
    R --> K{Cache hit?}
    K -->|Yes| Z[Return cached response]
    K -->|No| E[BM25 and vector search]
    S --> E
    E --> F[RRF fusion, top 20 candidates]
    F --> G[Rerank and keep top 5]
    G --> H{Score passes gate?}
    H -->|No| N[Return I don't know]
    H -->|Yes| I[M1 fallback router]
    I --> J[Grounded answer and supporting chunk IDs]
    J --> L[Backend constructs page citations]
    L --> M[Cache and return response]
    N --> M
  end
```

Ingestion runs locally so the hosted service does not need heavy OCR dependencies. The small document index is committed as `rag_data/chunks.json` and `rag_data/vectors.npy`, avoiding a separate database. Changing the embedding model requires rebuilding the entire index. Text is split into approximately 120 words with 30 words of overlap; tables remain intact. Chunks retain document, section and page metadata. The parser flags suspicious numeric or very short titles for review.

### Parser comparison

| Page type | Page(s) | Tools compared | Measured result and selection |
|---|---|---|---|
| Normal text | 4, 5, 10, 12, 14, 20, 22 | PyMuPDF, pdfplumber | Equal measured word counts on these pages; PyMuPDF selected. |
| Normal text | 11 | PyMuPDF, pdfplumber | 46 vs 47 words; pdfplumber selected. |
| Table | 18 | PyMuPDF `find_tables`, pdfplumber | 351 vs 387 words; both retained 11/11 row/header markers. pdfplumber selected. |
| Rasterized scan | 9 | RapidOCR, Gemini vision | RapidOCR returned 119 words with reference overlap 1.00; Gemini vision failed with HTTPStatusError in the final ingestion. RapidOCR selected. |

The overlap and marker checks are tool comparison indicators, not proof of perfect extraction. Table output contains repeated cells and irregular spacing, but the property-card, loan, tax and survey-infrastructure facts were retained. The OCR output retains the 400+ drone teams, approximately 2,000 skilled personnel, 1:500 scale, ±5 cm accuracy and 567 CORS stations. See [full parser comparison](rag_data/parser_comparison.md) and [parser outputs](rag_data/parser_outputs.json).

### Parser content review (16 December 2026)

The saved RapidOCR output for page 9 and pdfplumber output for page 18 were cross-checked against the corresponding text of the [original public booklet](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/may/doc202351190201.pdf). Page 9 retains the six evaluated facts (drone teams, personnel, map scale, accuracy, CORS station count and replacement of chain surveys); capitalization and line breaks differ. Page 18 retains the four before/after topics: access to bank loans, survey infrastructure, property disputes and property tax. Duplicated cells, irregular spacing and split words remain in the table. These are text-based checks, not a complete visual layout audit: the original PDF page-image service was unavailable. The scan review flag is retained and no index data or evaluation results were modified.

### Retrieval and answer generation

- Embeddings: `nvidia/nemotron-3.5-embed-1b` (2,048 dimensions).
- Hybrid retrieval: BM25 plus cosine vector similarity, combined with Reciprocal Rank Fusion (RRF).
- Reranker: `nvidia/nemotron-3.5-rerank-1b`; up to 20 candidates, best five retained.
- Confidence gate: rerank logit threshold `-3.563051`, calibrated using the 30 golden questions. A low score returns `found: false` without calling the answer-generation model.
- Follow-up questions: the M1 router rewrites the question using history before searching.
- Generation: only supplied evidence may be used; the model returns supporting chunk IDs. Python constructs citations from those chunks, rather than trusting model-invented page numbers.
- Answer cache: keyed by the rewritten question, document index version and gate threshold.

### `/answer` API

Request:

```json
{
  "question": "What was missing from individuals before SVAMITVA that led to high property disputes?",
  "history": []
}
```

The successful local Q17 retest returned `answer: "property card [p.18]"`, `found: true` and a citation with source `SVAMITVA reform booklet (May 2023).pdf`, page 18 and the retrieved table text in `quote`. The complete response is shown in the evidence section.

For an unsupported question the response is:

```json
{
  "answer": "I don't know. I could not find this in the document.",
  "found": false,
  "citations": []
}
```

## Evaluation

The golden set contains 30 questions: 12 text, 6 table, 6 scan and 6 unanswerable. Both variants use the same corrected grounded generation prompt and phrase/refusal scoring. The baseline uses vector search only; the improved pipeline uses hybrid retrieval, reranking and a gate, plus standalone rewrite when history is supplied. The answer cache is disabled during measurement.

### Baseline vs improved — final full run

| Metric | Baseline | Improved |
|---|---:|---:|
| Right page in top 5 | 24/24 | 24/24 |
| Right page cited | 24/24 | 23/24 |
| Correct answers | 30/30 (100%) | 29/30 (96.67%) |
| Correct “I don't know” | 6/6 | 6/6 |
| Wrong “I don't know” | 0/24 | 0/24 |
| Median / p95 latency (s) | 2.00 / 5.54 | 2.03 / 5.62 |
| Mean generation tokens/question | 1408.2 (30/30 known) | 1150.4 (29/30 known) |
| Mean all reported tokens/question | 1425.1 (30/30 known) | 4015.8 (29/30 known) |
| Equivalent paid generation cost/question | $0.000495 | $0.000441 |
| API errors | 0 | 1 |

The corrected baseline already retrieved all answerable pages in this small index; hybrid and reranked retrieval also achieved 24/24. The improved run had one provider failure (Q17), which succeeded on a separate retest. The recorded full-run score remains 96.67%; the evaluator exited nonzero due to the API error despite exceeding the 70% accuracy threshold. The gate threshold was calibrated in-sample, not validated on an independent test set. The equivalent paid cost uses the rates documented in [report.md](report.md), not an actual bill, and excludes retrieval charges.

### Development failures and fixes

| Issue | Before | Change and observed result |
|---|---|---|
| Retired embedding model | HTTP 410 Gone | Updated NVIDIA model IDs and regenerated all 13 vectors. |
| Q01: pilot launch date | Incorrect refusal despite relevant page | Improved grounded prompt and backend citation assembly; returned 24 April 2020, page 4. |
| Q03: surveying technology | Incorrect refusal | Same citation/generation fix; returned Drone Surveying technology, page 4. |
| Q19: drone team count | Incorrect refusal | Same fix; returned 400+, page 9. |
| Q17: property card | Full-run provider error | Retested independently; returned property card, page 18, `found: true`. |
| CI import path | `ModuleNotFoundError: main` | Changed workflow to `python -m pytest -q`; subsequent CI passed. |

The initial improved pipeline scored 22/30 (73.33%), with eight incorrect refusals. After the prompt and citation fix, it scored 29/30 (96.67%) with no incorrect refusals and one API error. This is a comparison across development runs, separate from the final controlled baseline comparison.

### Full evaluation evidence

![Full 30-question evaluation — 96.67%](evidence/full_evaluation.png)

### Successful Q17 retest

![Q17 local retest with page 18 citation](evidence/q17_retest.png)

### Automated tests

![30 automated tests passed locally](evidence/automated_tests.png)

## Continuous integration

The workflow in `.github/workflows/eval.yml` installs runtime dependencies, runs unit tests and evaluates a stratified subset of ten golden questions (4 text, 2 table, 2 scan, 2 unanswerable). The job fails if accuracy is below 70% or API errors occur. The three provider API keys are configured as GitHub Actions secrets.

| CI run | Branch | Tests | Evaluation | Outcome |
|---|---|---:|---:|---|
| [Working run #2](https://github.com/JAIKRISHNA2007/ITech-LLM-Service/actions/runs/49698744635) | `main` | 30 passed | 10/10 (100%) | Green |
| [Deliberate failure #3](https://github.com/JAIKRISHNA2007/ITech-LLM-Service/actions/runs/49703299677) | `m2-ci-gate-demo` | 30 passed | 2/10 (20%) | Red, exit code 1 |

The demo branch temporarily instructs the model to refuse even when evidence exists. All eight answerable cases failed, while the two unanswerable cases passed. This verifies the quality gate independently of unit tests or API errors. The deliberately broken prompt is not merged into `main`. The [documentation commit CI run](https://github.com/JAIKRISHNA2007/ITech-LLM-Service/actions/runs/49704609417) also completed successfully.

**Successful CI run**

![GitHub Actions green run](evidence/ci_green.png)

**Deliberate evaluation-gate failure**

![GitHub Actions red run — 20 percent, exit code 1](evidence/ci_red.png)

## Live deployment and API verification

Render deployed working commit `74ca936` on 16 December 2026. All three tests below were performed against the public `POST /answer` endpoint in [Swagger UI](https://itech-llm-service.onrender.com/docs).

| Test | Observed response | HTTP | Result |
|---|---|---:|---|
| Pilot phase launch date | 24th April 2020 [p.4]; `found: true`; source and supporting quote | 200 | Pass |
| Who invented the telephone? | I don't know. I could not find this in the document.; `found: false`; empty citations | 200 | Pass |
| Follow-up: What can beneficiaries do in that application? (DigiLocker history) | view and download the property card [p.10]; `found: true`; supporting citation | 200 | Pass |

These live checks supplement, rather than replace, the recorded 30-question evaluation. The existing Vercel M1 chatbot remains unchanged; M2 is demonstrated through the API and Swagger UI.

**Render deployment**

![Successful Render deployment](evidence/render_live.png)

**Document answer with citation**

![Live answer and page 4 citation](evidence/live_answer.png)

**Unsupported question refusal**

![Live refusal with empty citations](evidence/live_refusal.png)

**History-aware follow-up**

![Live follow-up answer and page 10 citation](evidence/live_followup.png)

## Local setup and reproduction

Python 3.10 was used for local ingestion because the selected RapidOCR package is incompatible with Python 3.14. CI uses Python 3.11. Install ingestion dependencies only on the laptop.

```cmd
python -m pip install -r requirements-ingest.txt
```

Create `.env` from `.env.example` if it does not already exist; fill in `NVIDIA_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY` and the configured model names. Never commit credentials. The committed document index can be reused without ingestion.

```cmd
python ingest.py
python -m pytest tests -q
python eval.py
python eval.py --n 10 --min-score 0.70
python -m uvicorn main:app --reload
```

Run ingestion only when rebuilding the index. Full evaluation rewrites `report.md`, `eval_details.json` and gate calibration; it requires live provider access. Open `http://127.0.0.1:8000/docs` for Swagger tests. For M1 use `POST /chat` with `{"message":"Explain what an LLM is in three sentences."}` or `POST /extract` with `{"text":"Rahul paid 500 rupees on 28 February 2026."}`. For M2 use the `/answer` request above.

### Docker and hosting

```cmd
docker build -t itech-m1-m2 .
docker run --rm --env-file .env -p 8000:8000 itech-m1-m2
```

The existing Render service uses the repository's Dockerfile or Python runtime, depending on service configuration. Runtime dependencies come from `requirements.txt`; the indexed chunks and vectors must be included in deployment. Use the existing provider environment variables and deploy the working `main` branch. The optional Vercel frontend is the M1 streaming chat interface; document answering is exposed through Swagger/API. Vercel settings: root `frontend`, build `node build.mjs`, output `dist`, `RENDER_API_URL` set to the Render backend; `VERCEL_ORIGIN` is set on the backend.

## Limitations

The corpus is small and the scanned page is simulated. Evaluation uses phrase matching and the same golden set for gate calibration; performance does not establish generalization to other documents. Retrieval adds latency and token usage. External provider quotas and failures can affect results. The cache is in-memory, the API is unauthenticated, and CORS is not access control. Avoid private documents and sensitive inputs.

## References

- [SVAMITVA reform booklet (public source)](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/may/doc202351190201.pdf)
- [Gemini API documentation](https://ai.google.dev/gemini-api/docs/openai)
- [Groq API documentation](https://console.groq.com/docs/overview)
- [NVIDIA API documentation](https://docs.api.nvidia.com/nim/reference/llm-apis)


## Additional M2 refinements - 17 December 2026

- Gemini Vision successfully retested.
- Original pages 9 and 18 visually verified.
- Native image-based page 6 successfully processed.
- Experimental automatic parser detection tested separately.
- Previously failed Q17 passed three consecutive retests.
- Additional confidence gate and question rewriting experiments completed.
- All 30 existing automated tests passed.

Original evaluation results and production implementation remain unchanged. See [M2_REFINEMENT.md](M2_REFINEMENT.md) for detailed results and remaining limitations.
