"""Measure each provider directly (no router/cache); write a real README table."""
import argparse
import asyncio
from pathlib import Path
from statistics import median
from time import perf_counter
from main import providers, stream_model

PROMPT = "Explain what an LLM is in three sentences."

async def run(trials):
    rows = []
    for p in providers():
        first_times, totals, errors = [], [], []
        for i in range(trials):
            print(f"{p.name} {p.model}: trial {i+1}/{trials}", flush=True)
            start = perf_counter()
            first = None
            try:
                async with asyncio.timeout(45):
                    async for chunk in stream_model(p, [{"role": "user", "content": PROMPT}]):
                        if first is None:
                            first = perf_counter() - start
                if first is None:
                    raise ValueError("Empty output")
                first_times.append(first)
                totals.append(perf_counter() - start)
            except Exception as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                errors.append(f"HTTP {status}" if status else ("Missing API key" if not p.key else type(exc).__name__))
        ttft = f"{median(first_times):.3f}" if first_times else "—"
        total = f"{median(totals):.3f}" if totals else "—"
        detail = ", ".join(sorted(set(errors))) if errors else "OK"
        rows.append(f"| {p.name} | `{p.model}` | {ttft} | {total} | {len(totals)}/{trials} | {detail} |")
    table = "\n".join(["| Provider | Model | First content (s) | Total (s) | Successful trials | Status |", "|---|---|---:|---:|---:|---|", *rows])
    print(table)
    path = Path(__file__).with_name("README.md")
    text = path.read_text(encoding="utf-8")
    start, end = "<!-- BENCHMARK_START -->", "<!-- BENCHMARK_END -->"
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    path.write_text(before + start + "\n" + table + "\n" + end + after, encoding="utf-8")
    print("Updated README.md with actual results.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=1, choices=range(1, 11))
    asyncio.run(run(parser.parse_args().trials))
