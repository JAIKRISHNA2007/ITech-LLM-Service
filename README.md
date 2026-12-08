# Lab 1 — M1 LLM Service

A small FastAPI backend for the ITech / C3 Labs AI Engineering internship. It streams chat responses, extracts structured data, retries failed providers in priority order, and caches successful responses.

## Live deployment

- [GitHub repository](https://github.com/JAIKRISHNA2007/ITech-LLM-Service)
- [Render backend](https://itech-llm-service.onrender.com)
- [Interactive API documentation](https://itech-llm-service.onrender.com/docs)
- [Backend health check](https://itech-llm-service.onrender.com/health)
- [Vercel chat frontend (optional bonus)](https://itech-llm-service-frontend.vercel.app)

## Architecture

Client → FastAPI → Cache lookup → Gemini → Groq → NVIDIA → Response → Cache

Providers use OpenAI-compatible HTTP APIs. The router tries the next provider when a key is missing, a request fails, a timeout occurs, or extraction JSON is invalid. Chat uses real upstream streaming (SSE); fallback is possible before the first text chunk. If a stream fails after output has begun, the server sends an error event instead of mixing two answers. Cache entries expire after one hour, with a maximum of 256 entries per process; restarting the server clears them.

## Local setup (Python 3.11+)

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Fill in your API keys locally. Model names are configurable; change them if your provider account uses different models. Do not commit `.env`.

```powershell
python -m uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs for interactive endpoint documentation. To see the stream live in a PowerShell terminal, use:

```powershell
$body = '{"message":"Explain what an LLM is in three sentences."}'
$body | curl.exe -N -i -X POST http://127.0.0.1:8000/chat -H 'Content-Type: application/json' --data-binary '@-'
```

SSE responses use `token` events with a JSON `text` field, followed by `done` or `error`. The response headers show `X-Provider`, `X-Model`, and `X-Cache`. Repeat the exact request to check `HIT`.

For extraction:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/extract -ContentType 'application/json' -Body '{"text":"Rahul paid 500 rupees on 3 Dec"}' | ConvertTo-Json -Depth 5
```

Example expected data (not a measured live response): `{"name":"Rahul","amount":500,"date":"3 Dec"}`. Repeat the request to observe `cached: true`.

## Latency comparison

Prompt: "Explain what an LLM is in three sentences." First content latency and total duration are measured on direct streaming provider requests, bypassing the cache and fallback. If multiple trials are requested, the table reports medians of successful trials and error statuses separately.

```powershell
python benchmark.py --trials 1
```

The script updates this table automatically. Use `--trials 3` for more representative measurements if time and quota allow.

<!-- BENCHMARK_START -->
| Provider | Model | First content (s) | Total (s) | Successful trials | Status |
|---|---|---:|---:|---:|---|
| Gemini | `gemini-3.1-flash-lite` | — | — | 0/1 | HTTP 503 |
| Groq | `openai/gpt-oss-20b` | 0.641 | 0.745 | 1/1 | OK |
| NVIDIA | `nvidia/nemotron-3.5-lightning-30b-a3b` | 3.853 | 4.332 | 1/1 | OK |
<!-- BENCHMARK_END -->

## Tests

```powershell
python -m pip install pytest
python -m pytest -q
```

The tests mock provider responses; no API keys are required. Live provider testing and latency measurement require valid keys.

## Docker

```powershell
docker build -t itech-m1 .
docker run --rm --env-file .env -p 8000:8000 itech-m1
```

Stop any local Uvicorn process before using the same port. Test `/health`, `/chat`, and `/extract` with the running container.

## Deploy on Render

1. Push the files to a new GitHub repository; never push `.env`.
2. In Render select New → Web Service and connect that repository.
3. Select Python runtime, Free instance (if available), build command `pip install -r requirements.txt`, start command `uvicorn main:app --host 0.0.0.0 --port $PORT`.
4. Under Environment add the three API keys and model variables from `.env.example` (with real key values). Deploy.
5. Visit the deployed URL followed by `/health` and `/docs`. Test both POST endpoints and repeated requests.
6. If a card is requested, contact the instructor on Discord before entering it.

Live URL: https://itech-llm-service.onrender.com

## Vercel frontend (optional bonus)

The `frontend/` directory contains a lightweight chat page with a text box, Send button, streamed SSE answers, provider/model metadata and cache status. The first request displays "Waking up the server, please wait" until the response starts or an error occurs.

Vercel project settings:

| Setting | Value |
|---|---|
| Root directory | `frontend` |
| Framework | Other |
| Build command | `node build.mjs` |
| Output directory | `dist` |
| Environment variable | `RENDER_API_URL` = `https://itech-llm-service.onrender.com` |

On Render, set `VERCEL_ORIGIN=https://itech-llm-service-frontend.vercel.app` and redeploy the backend. The FastAPI CORS middleware permits the configured frontend origin and exposes provider, model and cache headers. The frontend receives only the backend URL at build time; provider keys remain server-side. The production frontend is available at https://itech-llm-service-frontend.vercel.app.

## Milestone M1 validation

| Check | Result |
|---|---|
| Local automated tests | 5 passed (mocked providers) |
| Local chat streaming | HTTP 200; Groq response received after Gemini failure |
| Local structured extraction | HTTP 200; name Rahul, amount 500, date 3 Dec |
| Local cache | MISS followed by HIT |
| Direct provider latency benchmark | Groq and NVIDIA succeeded; Gemini returned HTTP 503 in the latest recorded run |
| Local Docker build and run | Build completed; container health endpoint returned HTTP 200 |
| Render deployment | Deployed successfully; live chat returned HTTP 200 and completed SSE response |
| Vercel frontend | Production deployed; live chat returned Groq responses; repeated identical questions returned Cache: HIT |
| Cold-start message | Implemented in frontend source; actual sleeping-instance behavior not separately verified |

These results reflect the recorded development and deployment checks, not a continuous availability guarantee. Provider access and quotas can change. The NVIDIA benchmark confirms direct streaming access, not a live three-provider failover test. The public extraction endpoint has not been separately retested after deployment.

## Limitations

Free provider access and quotas depend on your account. Cache is per process, not durable. The public service has no user authentication; avoid sensitive inputs, monitor API quota, and do not use it as a production public API. The optional Vercel frontend is included. CORS is not authentication; direct callers can still use the public API. Avoid submitting sensitive information and monitor quotas. The frontend sends each question independently rather than maintaining model conversation history.

## Study notes

An embedding is a vector of numbers representing semantic content. Similar texts often have nearby vectors, which supports semantic search. Chunking splits documents into smaller sections so retrieval can select relevant passages rather than sending the entire document to a model. Chunk size and overlap affect context and retrieval quality.

For example, a long document can be split into overlapping passages. Each passage is embedded, stored with its source metadata, and compared with the embedding of a user's question using a similarity measure such as cosine similarity. Relevant chunks can then be supplied to an LLM as context in a retrieval-augmented generation (RAG) workflow. Chunking and embeddings are study topics for M1, not implemented features of this service.

## API documentation references

- Gemini: https://ai.google.dev/gemini-api/docs/openai
- Groq: https://console.groq.com/docs/overview
- NVIDIA: https://docs.api.nvidia.com/nim/reference/llm-apis
